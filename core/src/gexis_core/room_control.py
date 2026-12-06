# SPDX-License-Identifier: GPL-3.0-or-later
"""**Room correction as the player keeps it and shows it** (ADR-0175).

Between the routes and the rest: the state is read from the settings store
(`room_correction.KEY`), changed through `room_correction.Room`'s
operations, written back, published on `/state` (the summary every screen
needs: the Settings row, the *Room* control, the panel while it measures)
and given in full by `GET /room-correction` (the page and its chart).

**The stage is the equaliser's** (items 1-2): `in_path` and `stage` are what
the equaliser's controller asks for each output, so switching room
correction on or off changes the path when the equaliser is off (a moment
of silence, C7) and only the cuts when it is on; *Hear it without* only
ever changes the cuts.

**A run** (`room_run.Run`) takes the stage for itself while it measures:
the equaliser flat, the cuts none or those being checked. **The speakers'
alignment** (ADR-0188) is kept beside the measurement, with its own switch:
its delay and level play whatever room correction does, and the check can
be run on its own (`start("speakers")`).
"""
from __future__ import annotations

import asyncio
import datetime
import logging
from dataclasses import replace
from typing import Awaitable, Callable

from gexis_core import room_correction as rc
from gexis_core.room_correction import Room, RoomError

logger = logging.getLogger("gexis_core.room_control")

#: The month names for *Full range · measured 3 November*.
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December")


def day(date: str, year: bool = False) -> str:
    """*3 November* (or *3 November 2026*) from the stored ISO date."""
    try:
        d = datetime.date.fromisoformat(date)
    except (TypeError, ValueError):
        return date or ""
    return f"{d.day} {_MONTHS[d.month - 1]}" + (f" {d.year}" if year else "")



def _entry_time(entry: str | None, date: str) -> str | None:
    """`HH:MM` of a history entry (`YYYYMMDD-HHMMSS-...`) made on `date`;
    None when there is none or it is of another day."""
    if not entry or len(entry) < 15 or entry[8] != "-" or not entry[:8].isdigit() or not entry[9:15].isdigit():
        return None
    if entry[:8] != date.replace("-", ""):
        return None
    return f"{entry[9:11]}:{entry[11:13]}"

class RoomControl:
    def __init__(self, store, *,
                 output: Callable[[], object | None],
                 kind: Callable[[object], str],
                 reopen: Callable[[str], Awaitable[None]],
                 sync: Callable[[], Awaitable[None]],
                 take: Callable[[], Awaitable[None]],
                 release: Callable[[], Awaitable[None]],
                 loud: Callable[[], Awaitable[None]],
                 quiet: Callable[[], Awaitable[None]],
                 eq_on: Callable[[str], bool],
                 dsd: Callable[[], bool] = lambda: False,
                 grouped: Callable[[], bool] = lambda: False,
                 busy: Callable[[], str | None] = lambda: None,
                 screen: Callable[[], bool] = lambda: True,
                 playing: Callable[[], str | None] = lambda: None,
                 address: Callable[[], str | None] = lambda: None,
                 find_mic=None, audio=None,
                 publish: Callable[[dict], None] = lambda summary: None,
                 changed: Callable[[], None] = lambda: None,
                 today: Callable[[], str] | None = None,
                 run_options: dict | None = None,
                 history=None):
        from gexis_core import room_mic
        self._store = store
        self._output = output
        self._kind = kind
        self._reopen = reopen
        self._sync = sync
        self._take = take
        self._release = release
        self._loud = loud
        self._quiet = quiet
        self._eq_on = eq_on
        self._dsd = dsd
        self._grouped = grouped
        self._busy = busy
        self._screen = screen
        self._playing = playing
        self._address = address
        self._find_mic = find_mic or room_mic.find
        self._audio = audio or (lambda mic, cal: room_mic.Audio(mic, cal))
        self._publish = publish
        self._changed = changed
        self._today = today or (lambda: datetime.date.today().isoformat())
        #: For the tests: the run's clock and sweep length.
        self._run_options = run_options or {}
        self._lock = asyncio.Lock()
        self.run = None              # the run in progress, or the last until *Done*
        self._run_stage = None       # what a run wants on the stage
        self._run_card: str | None = None
        self._ended: dict | None = None
        self._ended_run = None       # the run whose end that is
        #: ADR-0189: every measurement and speaker check kept (`room_history`);
        #: None keeps none (the tests that do not ask for it).
        self._history = history
        self._redesign_kept()
        self._seed_history()

    def _redesign_kept(self) -> None:
        """**Measurements kept from before ADR-0175's amendment** (George,
        2026-11-17): their bass, designed for each speaker alone, is designed
        again from their *Both* sweeps, once, when the player starts -
        before anything plays through the stage. One that cannot be (no
        *Both* sweeps) is kept as it is; a failure never stops the start."""
        try:
            room = self.state()
            kept = [(card, here) for card, here in room.outputs.items()
                    if here.measured is not None and here.measured.bass_from != rc.BOTH]
            if not kept:
                return
            from dataclasses import replace

            from gexis_core import room_run
            done = 0
            for card, here in kept:
                new = room_run.redesign(here.measured)
                if new is not None:
                    room = room._with(card, replace(here, measured=new))
                    done += 1
            if done:
                self._store.set(rc.KEY, room.to_settings())
                logger.info("room correction: %d kept measurement(s) redesigned from both speakers", done)
        except Exception:
            logger.exception("room correction: a kept measurement could not be redesigned")

    def _seed_history(self) -> None:
        """**A measurement kept before the history began** (ADR-0189 C2) is
        its first entry, once; a failure never stops the start."""
        if self._history is None:
            return
        try:
            room = self.state()
            seeded = 0
            for card, here in room.outputs.items():
                if here.measured is not None and here.entry is None:
                    entry = self._history.seed(card, here.measured)
                    if entry:
                        room = room._with(card, replace(here, entry=entry))
                        seeded += 1
            if seeded:
                self._store.set(rc.KEY, room.to_settings())
                logger.info("room history: %d kept measurement(s) entered", seeded)
        except Exception:
            logger.exception("room history: a kept measurement could not be entered")

    # -- reading ------------------------------------------------------------------

    def state(self) -> Room:
        return Room.from_settings(self._store.get(rc.KEY))

    def running(self) -> bool:
        """A run shows: from its start until it has ended (Cancel ends it at
        once, though putting the player back follows)."""
        return self.run is not None and self.run.ended is None

    def _active(self, card: str | None = None) -> bool:
        """A run holds the player (from its start to its end, *Keep it*'s
        storing excluded), on `card` if given."""
        return (self.run is not None and self.run.ended is None
                and (card is None or self._run_card == card))

    def in_path(self, card: str) -> bool:
        """Whether room correction needs the stage on `card`: on (*Without*
        included), or measuring there."""
        return self._active(card) or self.state().in_path(card)

    def eq_bypassed(self, card: str) -> bool:
        """While a run measures on `card`, the equaliser is flat: the room as
        it is (item 4)."""
        return self._active(card)

    def stage(self, card: str):
        """The cuts the stage plays on `card` (`equaliser.room_stage`'s
        argument)."""
        if self._active(card):
            return self._run_stage
        return self.state().stage(card)

    def frozen(self) -> str | None:
        """The reason no source may take the device (arbitration's `frozen`),
        while a run holds it - until the player is put back after it."""
        held = self.run is not None and not self.run.released
        return "the room is being measured" if held else None

    def _microphone(self) -> dict:
        status, mic = self._find_mic()
        cal = self.state().calibration()
        out = {"state": status, "name": "miniDSP UMIK-1" if status == "found" else None,
               "gain_db": mic.gain_db if mic else None}
        # `again`: kept by Phase 29 to 2 kHz only, so given again before a
        # measurement (George, 2026-11-08).
        out["calibration"] = None if cal is None else {
            "serial": rc.shown_serial(cal.serial), "angle": cal.angle, "date": cal.date, "again": not cal.full}
        return out

    def _row(self, here: rc.OutputRoom) -> str:
        """The Settings row's state (design/source/29 R01-R04, worded as
        design/source/30 draws it: the reach, or Without; ADR-0188 C2: the
        alignment when only it plays)."""
        aligned = here.aligning and here.speakers.plays
        if here.without and (here.on or here.aligning):
            return "Without · comparing, no correction"
        if here.measured is None or here.measured.nothing_to_correct:
            return "Speakers aligned" if aligned else "Not measured yet"
        if not here.on:
            return "Off · speakers aligned" if aligned else "Off"
        if here.measured.range != rc.FULL:
            return "Bass · measured for the bass only"
        return f"{'Bass' if here.reach == rc.BASS else 'Full range'} · measured {day(here.measured.date)}"

    def summary(self) -> dict | None:
        """**What `/state` carries**: enough for the Settings row, the *Room*
        control and the panel while it measures; the curves are not in it."""
        output = self._output()
        if output is None:
            return None
        here = self.state().output(output.card)
        measured = here.measured if (here.measured and not here.measured.nothing_to_correct) else None
        run = self.run
        return {
            "output": {"card": output.card, "name": output.label, "kind": self._kind(output)},
            "on": here.on,
            "without": here.without,
            # ADR-0177: how far it reaches, and how far the measurement was
            # made (one from before Phase 30 holds it at the bass).
            "reach": here.reach,
            "measured": None if measured is None else {
                "date": measured.date, "day": day(measured.date), "checked": measured.checked,
                "range": measured.range, **self._aligned(measured)},
            "row": self._row(here),
            "speakers": self._speakers(here),
            "stale": here.stale,
            "dsd": bool((here.on or here.aligning) and self._dsd()),
            "run": run.state.as_dict() if self.running() else None,
            "ended": self._ended,
        }

    def snapshot(self) -> dict | None:
        """**Everything the page draws** (`GET /room-correction`): the
        summary, the microphone and its calibration, whether a run can start
        and why not, the last measurement's chart, and a run's own."""
        out = self.summary()
        if out is None:
            return None
        output = self._output()
        here = self.state().output(output.card)
        measured = here.measured if (here.measured and not here.measured.nothing_to_correct) else None
        out["microphone"] = self._microphone()
        out["can_measure"], out["why_not"] = self._can_measure(out["microphone"])
        out["screen"] = bool(self._screen())
        out["playing"] = self._playing()
        # The panel's *Measure from your phone*: the player's page, opened
        # at Room correction (`#room`), and the address as it is typed.
        at = self._address()
        out["address"] = None if not at else {"shown": at, "url": f"http://{at}/#room"}
        out["eq_on"] = bool(self._eq_on(output.card))
        out["chart"] = rc.chart(measured)
        if measured is not None:
            out["measured"].update(self._figures(measured), year=day(measured.date, year=True),
                                   positions=measured.positions)
            out["cuts"] = {k: rc.shown(measured.cuts(k)) for k in rc.CHANNELS}
            out["above"] = {k: rc.shown(measured.above(k)) for k in rc.CHANNELS}
        out["history"] = self._history_rows(output.card, here)
        pending = getattr(self.run, "pending", None) if self.run is not None else None
        if pending is not None and self.running():
            out["pending"] = {
                "chart": rc.chart(pending), "nothing_to_cut": pending.nothing_to_cut,
                "nothing_to_correct": pending.nothing_to_correct, "checked": pending.checked,
                **self._figures(pending),
                "cuts": {k: rc.shown(pending.cuts(k)) for k in rc.CHANNELS},
                "above": {k: rc.shown(pending.above(k)) for k in rc.CHANNELS}}
        return out

    def _history_rows(self, card: str, here: rc.OutputRoom) -> list[dict]:
        """**The history** (ADR-0189 D2), newest first: each entry's
        summary - when, what, how close it came, the positions further, the
        alignment it was made with, and whether it plays now (`playing`: the
        measurement in use; `aligned`: the speaker check whose alignment
        plays). `differs`: going back would leave today's alignment behind
        (C3, the stale guard)."""
        if self._history is None:
            return []
        today = here.speakers
        rows = []
        for e in self._history.entries(card):
            a = e.alignment
            row = {"id": e.id, "kind": e.kind, "date": e.date, "day": day(e.date), "year": day(e.date, year=True),
                   "time": e.time,
                   "delay_ms": None if a is None else [round(d, 2) for d in a.delay],
                   "level_db": None if a is None else [round(g, 1) for g in a.level],
                   "distance_cm": None if a is None else a.distance_cm}
            m = e.measurement
            if e.kind == "room" and m is not None:
                row.update(playing=e.id == here.entry, checked=m.checked, within=m.within(), positions=m.positions,
                           worse=[n for n, _ in m.worse], range=m.range, peaks_down=round(m.peaks_down()),
                           differs=bool(today is not None and not m.nothing_to_cut
                                        and rc.pair_moves_db(m.delay, m.level, today.delay, today.level)
                                        > rc.STALE_DB))
            else:
                row.update(aligned=e.id == here.speakers_entry)
            rows.append(row)
        return rows

    def history_entry(self, entry_id: str) -> dict:
        """**One measurement opened** (ADR-0189 D2, H2b): its chart as its
        check measured it, its figures, its corrections."""
        output = self._output()
        if output is None or self._history is None:
            raise RoomError("No history here.")
        e = self._history.get(output.card, entry_id)
        if e is None or e.measurement is None:
            raise RoomError("No such measurement.")
        m = e.measurement
        return {"id": e.id, "chart": rc.chart(m), **self._figures(m), "checked": m.checked,
                "cuts": {k: rc.shown(m.cuts(k)) for k in rc.CHANNELS},
                "above": {k: rc.shown(m.above(k)) for k in rc.CHANNELS}}

    async def restore(self, entry_id: str, alignment: str = "its") -> dict:
        """**Going back to a measurement** (ADR-0189 C3): its correction
        plays; `alignment` "its" brings back the alignment it was measured
        with, "today" keeps today's (the stale note then says so)."""
        if alignment not in ("its", "today"):
            raise RoomError("The alignment is its or today.")
        if self._history is None:
            raise RoomError("No history here.")
        async with self._lock:
            if self._held():
                raise RoomError("Not while the room is being measured.")
            card = self._card()
            e = self._history.get(card, entry_id)
            if e is None or e.measurement is None:
                raise RoomError("No such measurement.")
            old = self.state()
            new = old.go_back(card, e.measurement, e.id, its=alignment == "its")
            await self._commit(old, new, card)
        logger.info("room: went back to %s for %s (%s alignment)", entry_id, card, alignment)
        return self.snapshot()

    @staticmethod
    def _speakers(here: rc.OutputRoom) -> dict | None:
        """**The speakers' alignment** (ADR-0188): on, when checked, the
        distance's difference (cm) and each speaker's delay (ms) and level
        (dB), and what the check found of left and right; None when never
        checked."""
        a = here.speakers
        if a is None:
            return None
        return {"on": a.on, "date": a.date, "day": day(a.date), "plays": a.plays, "distance_cm": a.distance_cm,
                "delay_ms": [round(d, 2) for d in a.delay], "level_db": [round(g, 1) for g in a.level],
                "sides": a.sides, "right_db": None if a.right_db is None else round(a.right_db, 1),
                # ADR-0192 C1: when it was checked, from its history entry.
                "time": _entry_time(here.speakers_entry or here.entry, a.date)}

    @staticmethod
    def _figures(m: rc.Measurement) -> dict:
        """The result's figures (the design's §2): *Peaks down by up to N
        dB*, *within N dB of the speaker's own balance* after and the room's
        own, the positions worse than before, and how far it was made."""
        return {"peaks_down": round(m.peaks_down()), "within": m.within(), "room_within": m.within(room=True),
                "nothing_to_cut": m.nothing_to_cut, "nothing_above": m.nothing_above, "range": m.range,
                "worse": [list(w) for w in m.worse], "dips": rc.dips_shown(m.dips),
                # ADR-0187 D11: what the check took out, per speaker.
                "taken": {k: rc.shown(m.speakers[k].taken) for k in rc.CHANNELS if k in m.speakers},
                **RoomControl._aligned(m)}

    @staticmethod
    def _aligned(m: rc.Measurement) -> dict:
        """**The speakers' timing** (ADR-0185 D2): how much further the right
        is than the left (cm; None: not timed) and the delay on each (ms); and
        their level (ADR-0187 D2): the cut on each (dB)."""
        return {"distance_cm": m.distance_cm, "delay_ms": [round(d, 2) for d in m.delay],
                "level_db": [round(g, 1) for g in m.level]}

    def _held(self) -> bool:
        """A run, or putting the player back after one."""
        return self.run is not None and not self.run.released

    def _can_measure(self, mic: dict) -> tuple[bool, str | None]:
        if self._held():
            return False, "running"
        if mic["state"] != "found":
            return False, "microphone"
        if mic["calibration"] is None or mic["calibration"]["again"]:
            return False, "calibration"
        if self._grouped():
            return False, "grouped"
        if self._busy():
            return False, "busy"
        return True, None

    def publish(self) -> None:
        self._publish(self.summary())

    # -- changing ------------------------------------------------------------------

    def _card(self) -> str:
        output = self._output()
        if output is None:
            raise RoomError("There is no output to set it for.")
        return output.card

    async def update(self, changes: dict) -> dict:
        """`on`, `without` and `reach` (ADR-0177), and `speakers` - the
        alignment's switch (ADR-0188) - for the output in use."""
        if not isinstance(changes, dict) or not changes:
            raise RoomError("Nothing to change.")
        unknown = set(changes) - {"on", "without", "reach", "speakers"}
        if unknown:
            raise RoomError(f"Unknown: {', '.join(sorted(unknown))}.")
        for key in ("on", "without", "speakers"):
            if key in changes and not isinstance(changes[key], bool):
                raise RoomError(f"{key.capitalize()} is true or false.")
        if "reach" in changes and changes["reach"] not in rc.REACHES:
            raise RoomError("Reach is bass or full.")
        async with self._lock:
            if self._held():
                raise RoomError("Not while the room is being measured.")
            card = self._card()
            old = self.state()
            new = old
            if "on" in changes:
                new = new.set_on(card, changes["on"])
                here = new.output(card)
                if not changes["on"] and not here.aligning:
                    new = new._with(card, replace(here, without=False))
            if "speakers" in changes:
                new = new.set_speakers(card, changes["speakers"])
            if "without" in changes:
                new = new.set_without(card, changes["without"])
            if "reach" in changes:
                new = new.set_reach(card, changes["reach"])
            await self._commit(old, new, card)
        return self.snapshot()

    async def _commit(self, old: Room, new: Room, card: str) -> None:
        self._store.set(rc.KEY, new.to_settings())
        path_before = self._eq_on(card) or old.in_path(card)
        path_after = self._eq_on(card) or new.in_path(card)
        if path_before != path_after:
            await self._reopen("room correction was switched " + ("on" if new.in_path(card) else "off"))
        else:
            await self._sync()
        self._changed()
        self.publish()

    async def calibration(self, text, name=None) -> dict:
        """**The 90° file given from the phone** (decision 4 as changed,
        George 2026-11-05), checked and kept by its serial."""
        cal = rc.parse_calibration(text, self._today(), name if isinstance(name, str) else None)
        async with self._lock:
            self._store.set(rc.KEY, self.state().with_calibration(cal).to_settings())
        self._changed()
        logger.info("room: calibration for %s kept", rc.shown_serial(cal.serial))
        return self.snapshot()

    # -- a run -----------------------------------------------------------------------

    async def start(self, mode: str = "measure", speakers: str | None = None) -> dict:
        """A run: the measurement, or (`mode` "speakers") the speaker check
        on its own (ADR-0188). `speakers` "kept": the measurement without
        checking the speakers, nothing having changed since their last
        check (ADR-0192 D1, C2)."""
        from gexis_core.room_run import Host, Run
        if mode not in ("measure", "speakers"):
            raise RoomError(f"Unknown: {mode}.")
        if speakers not in (None, "kept") or (speakers == "kept" and mode != "measure"):
            raise RoomError(f"Unknown: {speakers}.")
        async with self._lock:
            mic_state = self._microphone()
            ok, why = self._can_measure(mic_state)
            if not ok:
                raise RoomError({
                    "running": "The room is being measured already.",
                    "microphone": "Plug in the UMIK-1.",
                    "calibration": "Choose the microphone's calibration file again: it is needed now for the full range."
                    if mic_state["calibration"] else "Give the player the microphone's calibration file first.",
                    "grouped": "Leave the group to measure the room.",
                    "busy": "Not while an update installs.",
                }[why])
            card = self._card()
            kept = None
            if speakers == "kept":
                kept = self.state().output(card).speakers
                if kept is None or kept.distance_cm is None:
                    raise RoomError("The speakers have not been checked yet.")
            _, mic = self._find_mic()
            cal = self.state().calibration()
            audio = self._audio(mic, cal)
            self._ended = None
            self._run_card = card
            self._run_stage = None
            host = Host(take=self._run_take, stage=self._run_stage_to, loud=self._run_loud,
                        finish=self._run_finish, publish=self._run_published, align=self._run_align)
            self.run = Run(card, audio, cal, host, today=self._today, mode=mode,
                           measured=self.state().output(card).measured, kept=kept, **self._run_options)
            self._path_before = self._eq_on(card) or self.state().in_path(card)
        if hasattr(audio, "prepare"):
            await audio.prepare()
        await self.run.start()
        return self.snapshot()

    async def tap(self, what: str) -> dict:
        if what == "cancel":
            if self.run is not None:
                self.run.cancel()
            return self.snapshot()
        if what == "done" and not self.running():
            # The phone has shown how it ended; nothing left to show.
            self._ended = None
            self.publish()
            return self.snapshot()
        if not self.running():
            raise RoomError("The room is not being measured.")
        # `done` while it runs: *Nothing to correct*'s button, which ends it.
        if what not in ("start", "next", "check", "skip", "keep", "discard", "again", "done", "keep_and_measure"):
            raise RoomError(f"Unknown: {what}.")
        self.run.tap(what)
        await asyncio.sleep(0)
        return self.snapshot()

    async def _run_take(self) -> None:
        # `frozen` holds from here: the run exists and has not ended.
        await self._take()

    async def _run_stage_to(self, cuts) -> None:
        card = self._run_card
        self._run_stage = cuts
        if not self._path_before and not getattr(self, "_path_taken", False):
            self._path_taken = True
            await self._reopen("room correction measures")
        else:
            await self._sync()

    async def _run_loud(self) -> None:
        await self._loud()

    async def _run_align(self, alignment) -> None:
        """*Keep* after the check on its own (ADR-0188): the alignment
        stored at once - *Keep and measure* goes on measuring with it - and
        heard once the run has put the stage back."""
        async with self._lock:
            entry = self._history.add_speakers(self._run_card, alignment) if self._history is not None else None
            self._store.set(rc.KEY, self.state().keep_speakers(self._run_card, alignment, entry).to_settings())
        self._changed()
        logger.info("room: kept the speakers' alignment for %s", self._run_card)

    async def _run_finish(self, measurement) -> None:
        card = self._run_card
        if measurement is not None:
            async with self._lock:
                alignment = getattr(self.run, "alignment", None)
                entry = (self._history.add_measurement(card, measurement, alignment)
                         if self._history is not None else None)
                self._store.set(rc.KEY, self.state().keep(card, measurement, alignment, entry).to_settings())
            self._changed()
            logger.info("room: kept the measurement for %s", card)
        try:
            await self._quiet()
        finally:
            took = getattr(self, "_path_taken", False)
            self._path_taken = False
            # The run has ended (`_active` is false): the path and the stage
            # are the store's again.
            path_now = self._eq_on(card) or self.state().in_path(card)
            self._run_stage = None
            # **The chain written again whenever it is not the one wanted
            # now** (the review of 1.16.1): the equaliser switched off during
            # a run it had brought the stage in for was only synced - while a
            # run needs the stage nothing reopens - and the chain went on
            # sending every source into the loopback with CamillaDSP stopped.
            if (getattr(self, "_path_before", False) or took) != path_now:
                await self._reopen("room correction measured")
            else:
                await self._sync()
            await self._release()

    def _run_published(self, state, ended) -> None:
        # A run's end is taken once: its last publish, the player put back,
        # brought back an end *Done* had cleared before it (the review of
        # 1.16.1).
        if ended is not None and self._ended_run is not self.run:
            self._ended_run = self.run
            self._ended = dict(ended)
        self.publish()
