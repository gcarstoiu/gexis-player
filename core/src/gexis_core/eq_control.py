# SPDX-License-Identifier: GPL-3.0-or-later
"""**The equaliser as the player keeps it and shows it** (ADR-0162).

Between the routes and the engine: the state is read from the settings store
(`_equaliser`, backed up and wiped with every setting), changed through
`equaliser.Equaliser`'s operations, written back, published on `/state`,
and handed to the engine for the output in use.

**Switching it on or off changes the path** (D2, D5): `output.conf` is
written again and the renderers reopen it - a moment of silence. Every
other change is heard at once, in the running CamillaDSP.

**The volume gives the headroom back** (D3 as amended, George 2026-10-26):
`give_back_for` says how much, on which control; the engine says when.

**Room correction shares the stage** (ADR-0175 items 1-2): the stage is in
the path when either is on, the engine is given its cuts as well, and while
the room is measured the bands are flat.

**So do balance, loudness and crossfeed** (ADR-0197), kept for each output
beside the equaliser's own state: any of them keeps the stage in the path,
whether the equaliser is on or not; a measurement hears none of them.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from typing import Awaitable, Callable

from gexis_core import equaliser as eq
from gexis_core import outputs, volume
from gexis_core.equaliser import Equaliser, EqualiserError

#: The Settings rows kept here, for each output (ADR-0197 C5, G8): Audio's
#: Balance, Loudness, where it starts and how strong, and Crossfeed, whose
#: values are the output in use's.
OPTIONS = ("balance", "loudness", "loudness_start", "loudness_strength", "crossfeed")
#: Crossfeed's row shows names; the store keeps keys.
CROSSFEED_NAMES = {"off": "Off", "light": "Light", "medium": "Medium", "strong": "Strong"}

logger = logging.getLogger("gexis_core.eq_control")

KEY = "_equaliser"


def kind_of(output: outputs.Output) -> str:
    """The output in a word, as the editor's crumbs name it: *the DAC*,
    *HDMI*, *optical*."""
    if output.card in outputs.CONNECTORS:
        return "HDMI"
    if output.card == outputs.JACK:
        return "Headphones"
    if output.usb_id in outputs.FIXED_BY_DEFAULT_USB:
        return "Optical"
    if output.usb_id:
        return "USB DAC"
    return "DAC"


def give_back_for(value, output: outputs.Output | None, headroom: float | None = None,
                  lift: tuple | None = None, fixed: bool = False) -> volume.GiveBack | None:
    """What the volume gives back on `output` with the store's `value`:
    the headroom of its bands, and of room correction's filters as measured
    (`lift`, ADR-0177 item 7: `room_correction.Room.lift`), at its level
    control - the card's own or the software stage (`output` as
    `_with_software` gives it). None with neither on there, no boost, or no
    control to give it back at. `headroom` is the engine's, mid-change; else
    the store's."""
    if output is None or not output.control:
        return None
    here = Equaliser.from_settings(value).output(output.card)
    if headroom is None:
        if not here.stage_wanted(fixed) and not lift:
            return None
        # Loudness's share follows the level, which the engine adds when it
        # runs (`EqEngine.set_level`); here, the stage without it.
        headroom = eq.stage_headroom_db(eq.stage_for(here, fixed), lift)
    db = headroom
    if db <= 0:
        return None
    return volume.GiveBack(output.control, db, output.scale or volume.current_scale())


class EqualiserControl:
    def __init__(self, store, engine, *,
                 output: Callable[[], outputs.Output | None],
                 fixed: Callable[[], bool],
                 reopen: Callable[[str], Awaitable[None]],
                 publish: Callable[[dict], None] = lambda snapshot: None,
                 changed: Callable[[], None] = lambda: None,
                 room_in_path: Callable[[str], bool] = lambda card: False,
                 room_stage: Callable[[str], object] = lambda card: None,
                 bypassed: Callable[[str], bool] = lambda card: False):
        self._store = store
        self._engine = engine
        self._output = output
        self._fixed = fixed
        self._reopen = reopen
        self._publish = publish
        self._changed = changed
        self._room_in_path = room_in_path
        self._room_stage = room_stage
        self._bypassed = bypassed
        self._lock = asyncio.Lock()

    # -- reading ---------------------------------------------------------------

    def state(self) -> Equaliser:
        return Equaliser.from_settings(self._store.get(KEY))

    def in_path(self, card: str) -> bool:
        """Whether this output's stage is in the path for the equaliser's
        state - on, or balance, loudness or crossfeed (ADR-0197)."""
        return self.state().output(card).stage_wanted(bool(self._fixed()))

    def option(self, key: str):
        """A Settings row's value (`OPTIONS`) for the output in use."""
        output = self._output()
        here = self.state().output(output.card) if output is not None else eq.OutputEq()
        if key == "crossfeed":
            return CROSSFEED_NAMES[here.crossfeed]
        return getattr(here, key)

    def summary(self) -> str:
        """The Settings row's value: *Off*, or the setting in use."""
        output = self._output()
        if output is None:
            return "No output"
        e = self.state()
        here = e.output(output.card)
        if not here.on:
            return "Off"
        return "Custom" if here.sel == eq.CUSTOM else (e.name_of(here.sel) or "Flat")

    def snapshot(self) -> dict | None:
        """**What every screen draws from** (`/state`'s `equaliser`, and
        `GET /equaliser`): the output in use and what it keeps, the presets
        and the owner's list, the headroom, and what stands the equaliser
        aside now."""
        output = self._output()
        if output is None:
            return None
        e = self.state()
        here = e.output(output.card)
        engine = self._engine.status()
        fixed = bool(self._fixed())
        given = None if fixed else give_back_for(self._store.get(KEY), output, fixed=fixed)
        # What keeps the stage in the path besides the equaliser (ADR-0197):
        # with it off, the editor no longer says bit-perfect.
        keeping = [k for k, v in (("balance", bool(here.balance)), ("loudness", here.loudness and not fixed),
                                  ("crossfeed", here.crossfeed != "off"),
                                  ("room", self._room_in_path(output.card))) if v]
        return {
            "output": {"card": output.card, "name": output.label, "kind": kind_of(output)},
            "on": here.on,
            "sel": here.sel,
            "name": "Custom" if here.sel == eq.CUSTOM else e.name_of(here.sel),
            "from": here.source,
            "from_name": e.name_of(here.source),
            "gains": list(here.gains),
            "kind": here.kind,
            "pbands": eq.pbands_as_dict(here.pbands),
            # The setting's own lowering (its bands, on), as the editor shows it.
            "headroom_db": eq.stage_headroom_db(eq.stage_for(replace(here, on=True), fixed, extras=False)),
            # D3 as amended: the volume makes the headroom up, all of it up
            # to `given_up_to` per cent of the slider.
            "gives_back": given is not None,
            "given_up_to": volume.given_back_up_to(given),
            "fixed": fixed,
            "dsd": bool(here.on and engine.get("dsd")),
            "bands": list(eq.BANDS),
            "range": [eq.GAIN_MIN, eq.GAIN_MAX],
            "presets": [{"key": p.key, "name": p.name, "gains": list(p.gains)} for p in eq.PRESETS],
            "own": [o.as_dict() for o in e.own],
            "own_max": eq.OWN_MAX,
            "limits": {"bands": eq.P_MAX, "freq": list(eq.P_FREQ), "gain": list(eq.P_GAIN), "q": list(eq.P_Q),
                       "types": list(eq.TYPES)},
            "balance": here.balance,
            "loudness": here.loudness,
            "loudness_start": here.loudness_start,
            "loudness_strength": here.loudness_strength,
            "crossfeed": here.crossfeed,
            "stage_kept_by": keeping,
        }

    # -- changing ----------------------------------------------------------------

    def _card(self) -> str:
        output = self._output()
        if output is None:
            raise EqualiserError("There is no output to set it for.")
        return output.card

    async def _commit(self, new: Equaliser, card: str, reopen: str | None = None) -> None:
        self._store.set(KEY, new.to_settings())
        if reopen:
            # The path changes: the file again, the renderers again; the
            # engine follows inside it (`sync`, from the rewrite).
            await self._reopen(reopen)
        else:
            await self.sync()
        self._changed()

    async def update(self, changes: dict) -> dict:
        """`on`, `sel`, `make_parametric`, `gains`, `band` with `gain`,
        `pbands`, `balance`, `loudness`, `loudness_start`,
        `loudness_strength`, `crossfeed`, for the output in use; several at
        once apply in that order."""
        if not isinstance(changes, dict) or not changes:
            raise EqualiserError("Nothing to change.")
        unknown = set(changes) - {"on", "sel", "make_parametric", "gains", "band", "gain", "pbands", *OPTIONS}
        if unknown:
            raise EqualiserError(f"Unknown: {', '.join(sorted(unknown))}.")
        async with self._lock:
            card = self._card()
            old = self.state()
            new = old
            if "on" in changes:
                if not isinstance(changes["on"], bool):
                    raise EqualiserError("On is true or false.")
                new = new.set_on(card, changes["on"])
            if "sel" in changes:
                new = new.choose(card, changes["sel"])
            if changes.get("make_parametric"):
                new = new.make_parametric(card)
            if "gains" in changes:
                new = new.set_gains(card, changes["gains"])
            if "band" in changes:
                if "gain" not in changes:
                    raise EqualiserError("A band needs its gain.")
                new = new.set_band(card, changes["band"], changes["gain"])
            if "pbands" in changes:
                new = new.set_pbands(card, changes["pbands"])
            if "balance" in changes:
                new = new.set_balance(card, changes["balance"])
            if "loudness" in changes:
                new = new.set_loudness(card, changes["loudness"])
            if "loudness_start" in changes:
                new = new.set_loudness_start(card, changes["loudness_start"])
            if "loudness_strength" in changes:
                new = new.set_loudness_strength(card, changes["loudness_strength"])
            if "crossfeed" in changes:
                new = new.set_crossfeed(card, changes["crossfeed"])
            await self._commit(new, card, reopen=self._path_change(old, new, card))
        return self.snapshot()

    def _path_change(self, old: Equaliser, new: Equaliser, card: str) -> str | None:
        """**Why the path changes, if it does**: the stage comes into it or
        leaves it. With room correction in the path the stage stays, and
        switching the equaliser is a change of bands (ADR-0175); so with
        balance, loudness or crossfeed (ADR-0197)."""
        fixed = bool(self._fixed())
        before = old.output(card).stage_wanted(fixed) or self._room_in_path(card)
        after = new.output(card).stage_wanted(fixed) or self._room_in_path(card)
        if before == after:
            return None
        if new.output(card).on != old.output(card).on:
            return "the equaliser was switched on" if new.output(card).on else "the equaliser was switched off"
        return "the stage was needed for balance, loudness or crossfeed" if after else \
            "balance, loudness and crossfeed no longer need the stage"

    async def set_option(self, key: str, value) -> dict:
        """A Settings row of Audio's (`OPTIONS`), for the output in use."""
        if key not in OPTIONS:
            raise EqualiserError(f"Unknown: {key}.")
        return await self.update({key: value})

    async def add_profile(self, name: str, pbands, credit: str | None = None) -> dict:
        """**A headphone profile added** (ADR-0197 G6): one of the owner's,
        parametric, and in use on this output."""
        async with self._lock:
            card = self._card()
            new, own = self.state().add_profile(card, name, pbands, credit)
            await self._commit(new, card)
        return {"saved": own.as_dict(), "equaliser": self.snapshot()}

    async def save_as(self, name) -> dict:
        async with self._lock:
            card = self._card()
            new, own = self.state().save_as(card, name)
            await self._commit(new, card)
        return {"saved": own.as_dict(), "equaliser": self.snapshot()}

    async def rename(self, key: str, name) -> dict:
        async with self._lock:
            card = self._card()
            await self._commit(self.state().rename(key, name), card)
        return self.snapshot()

    async def delete(self, key: str) -> dict:
        async with self._lock:
            card = self._card()
            await self._commit(self.state().delete(key), card)
        return self.snapshot()

    # -- the engine --------------------------------------------------------------

    async def sync(self, restart: bool = False) -> None:
        """The engine to the output in use: on with its bands, or out of
        the path. `restart` after `output.conf` was written under it. Called
        by the rewrite of the output's chain, after the file and before the
        renderers start."""
        output = self._output()
        fixed = bool(self._fixed())
        here = self.state().output(output.card) if output is not None else None
        card = output.card if (output is not None and (here.stage_wanted(fixed)
                                                          or self._room_in_path(output.card))) else None
        play = None
        if card is not None:
            # A measurement flattens the bands and hears the speakers as they
            # are: no balance, loudness or crossfeed either (ADR-0197 C6).
            measuring = self._bypassed(output.card)
            play = eq.stage_for(here, fixed, bands=not measuring, extras=not measuring,
                                loudness_ref_db=volume.percent_db(here.loudness_start))
        room = self._room_stage(output.card) if card is not None else None
        try:
            await self._engine.configure(card, play if play is not None else eq.FLAT, restart=restart, room=room)
        except Exception:  # noqa: BLE001 - a broken engine must not take the core down
            logger.exception("equaliser: the engine did not follow")
        self.publish()

    def publish(self) -> None:
        self._publish(self.snapshot())
