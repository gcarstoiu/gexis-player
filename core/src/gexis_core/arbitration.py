# SPDX-License-Identifier: GPL-3.0-or-later
"""Arbitration supervisor: at most one renderer holds the device (ADR-0027).

**No base slot.** Every renderer is a peer: it takes the device on its own
acquisition event and gives it up on release, LMS included. `active` is
`None` whenever nobody holds it, which is a routine state rather than an
error - LMS is deactivated on every takeover and stays deactivated until
the user activates it again, so "nothing is playing and nothing is
current" is where the system sits between sessions.

Not a stack, no history (ADR-0010, still in force): release does not hand
the device back to whoever had it before, and nothing is restored because
nothing was stored.

**Superseded premise, kept so the change is legible:** until 2026-09-12
this module implemented ADR-0010's base slot - LMS was permanently
current, `_active = None` *meant* "LMS", and release always returned
there. That model assumed squeezelite's LMS connection was structural
rather than a user session. ADR-0027 removed the assumption: LMS's player
power is now the arbitration mechanism, which makes it as absent as any
other renderer when it is off.

This module is pure policy and has no I/O of its own - it is driven by
adapters (adapters/base.py) and is unit-testable without hardware or a
running event loop's real time (see tests/test_arbitration.py).
"""
from __future__ import annotations

import asyncio
import enum
import logging
import time
from dataclasses import dataclass

from gexis_core.adapters.base import Adapter

logger = logging.getLogger("gexis_core.arbitration")

# Finding 016: the polite rung used to `asyncio.sleep(ladder.polite_grace)`
# blind, then check once - the "freed within polite grace" log line was
# measuring the sleep, not the renderer, and every LMS handoff landed at
# ~polite_grace regardless of how fast the device actually freed. Polling
# at this cadence makes that log line - and the time it feeds into
# criterion 8's numbers - an actual measurement instead.
#
# **Renamed from POLITE_POLL_INTERVAL, 2026-09-26 (ADR-0091): all three
# rungs poll now.** Finding 016's fix was only ever applied to the first
# one, and the other two were still blind sleeps - which is why the name
# said "polite". Finding 088 is what made that matter: Plexamp's device is
# free 169 ms after a kill (Finding 077) and the ladder would not have
# looked for the full `sigterm_grace`, so a takeover would have cost three
# seconds to save eleven rather than costing a fifth of one.
LADDER_POLL_INTERVAL = 0.1


#: **How long the supervisor waits on a renderer's own API while it holds the
#: lock** (ADR-0095 as amended). Found 2026-09-26: a renderer waiting for the
#: device stopped answering, the supervisor waited on it with no limit while
#: holding the lock, and every later takeover queued behind it - 68 s, until
#: the device was freed by hand. A call that runs out is treated as having
#: failed, which each caller already handles. `signal_stop` is not bounded: it
#: is a local `systemctl kill` for the built-ins and has its own reply timeout
#: for a plugin, and cancelling it could skip the kill the ladder depends on.
RENDERER_CALL_TIMEOUT_S = 2.0


async def _bounded(what: str, call, fallback=None):
    try:
        return await asyncio.wait_for(call, RENDERER_CALL_TIMEOUT_S)
    except asyncio.TimeoutError:
        logger.warning("arbitration: %s did not answer within %.0f s, going on without it",
                       what, RENDERER_CALL_TIMEOUT_S)
        return fallback


@dataclass(frozen=True)
class TimeoutLadder:
    """Escalation timings for release (criterion 4), in seconds."""

    polite_grace: float = 3.0
    sigterm_grace: float = 3.0
    sigkill_grace: float = 2.0


class ReleaseOutcome(enum.Enum):
    POLITE = "polite_stop"
    SIGTERM = "sigterm"
    SIGKILL = "sigkill"
    STILL_HELD = "still_held_after_sigkill"


class Supervisor:
    def __init__(
        self,
        adapters: dict[str, Adapter],
        *,
        device_busy,
        ladder: TimeoutLadder | None = None,
        restore_volume=None,
        on_active_change=None,
        on_handoff_change=None,
        enabled=None,
        frozen=None,
        on_session_end=None,
    ) -> None:
        """`device_busy` is a one-arg callable (sync or async), taking a
        renderer_id and returning whether *that specific renderer* still
        holds the shared ALSA device - not whether anyone does. Checking
        "anyone" is wrong here: by the time the release ladder runs, the
        incoming renderer (set active earlier in `acquire`, above) may
        already have legitimately opened the device, which would make a
        generic busy check report True forever regardless of whether the
        outgoing renderer ever released - found on hardware, 2026-09-08,
        as a false "still holds the device after SIGKILL" against
        go-librespot after it had already exited cleanly. Injected rather
        than imported directly so the state machine is testable without
        touching /proc or spawning fuser.

        `restore_volume`, if given, is an async callable taking the
        renderer_id that just acquired the device - George's decision,
        2026-09-07: each renderer keeps its own volume, restored when it
        becomes active (not reset to the boot-safe level on every
        takeover). Injected rather than imported for the same testing
        reason as `device_busy`; the lookup-remembered-or-default and
        hardware-mixer-scale logic lives in renderer_volume.py and
        __main__.py's wiring, not here - this module stays pure policy.

        `on_active_change`, if given, is a callable taking the new active
        renderer id (or None for nobody) - Phase 3 criterion 1's state
        store (state.py) hooks in here so the published model reflects a
        takeover the moment it happens, not on some later poll. Called
        after `_active` is already updated, so a callback that reads
        `self.active` back sees the new value; called synchronously, so it
        must not block - state.py's own callback is a plain dict/list
        update, no I/O.
        """
        if not adapters:
            raise ValueError("supervisor needs at least one adapter")
        # **Shared, not copied** (ADR-0089 as amended 2026-09-25). The first
        # version copied it, reasoning that the caller's dict was its own. It is
        # not: `__main__` looks renderers up in that same dict at runtime - the
        # release ladder's own `device_busy` does, and so does transport
        # dispatch - so a copy meant a plugin renderer the supervisor knew about
        # and the caller did not.
        #
        # It crashed on the hardware the first time a plugin renderer was asked
        # to give up the device: `KeyError: 'plexamp'` from inside
        # `_release_with_ladder`, which is the worst possible place for it.
        # One map, one source of truth; `register` and `forget` maintain it for
        # everyone.
        self._adapters = adapters
        #: **Every renderer's unit, kept after it is forgotten** (Finding 096).
        #: A plugin released by SIGKILL disconnects while the ladder is still
        #: polling whether its unit let go (a plugin bound to the unit it drives).
        #: Looking the unit up through `_adapters` then raised KeyError and
        #: aborted the acquisition before its volume step - which let Spotify
        #: start at the level the previous renderer had left, and a phone's next press send it
        #: to full scale (George, 2026-09-28).
        self._units = {rid: getattr(a, "unit_name", None) for rid, a in adapters.items()}
        self._device_busy = device_busy
        self._ladder = ladder or TimeoutLadder()
        self._restore_volume = restore_volume
        self._on_active_change = on_active_change
        #: Phase 4 criterion 4. Called `(outgoing, incoming)` when a
        #: takeover starts and `(None, None)` when it finishes - both
        #: edges, so a transition screen has something to appear and
        #: disappear on. Same sync, non-blocking contract as
        #: `on_active_change`.
        self._on_handoff_change = on_handoff_change
        #: ADR-0198 F9: called with the holder that let go by itself (or whose
        #: plugin went), never for a stop or takeover the core made.
        self._on_session_end = on_session_end
        #: **ADR-0077.** A one-arg predicate taking a renderer_id and saying
        #: whether that source is switched on. `None` means every renderer is,
        #: which is what the tests and every caller before ADR-0077 assume.
        #:
        #: Checked here rather than at the callers because arbitration is the
        #: one place every route into taking the device passes through - an
        #: acquisition event, `activate` from the panel, the reclaim after a
        #: session ends - and a gate at three callers is a gate missing from
        #: the fourth.
        self._enabled = enabled
        #: **No takeover while an update installs** (ADR-0105 §4 step 4, built
        #: 2026-10-07): a zero-arg callable giving the reason while the
        #: device is not to be taken, None otherwise. Unlike a switched-off
        #: renderer, one asking now is running - a phone choosing the device
        #: mid-install would play through it - so it is released, not just
        #: refused.
        self._frozen = frozen
        # None means *nobody* holds the device (ADR-0027). Until
        # 2026-09-12 this same None meant "LMS", which is why the
        # distinction is called out rather than left to the type.
        self._active: str | None = None
        #: The incoming renderer while the outgoing one's release runs - see
        #: `releasing_for`.
        self._releasing_for: str | None = None
        self._lock = asyncio.Lock()

    def register(self, adapter: Adapter) -> None:
        """**Add a renderer after construction** (ADR-0089).

        A plugin arrives minutes after this object is built and can leave at
        any moment; the three built-ins are passed in at construction and never
        move. Everything else about the supervisor is unchanged - the lock, the
        ladder, the ADR-0077 gate, `device_busy`.

        **A duplicate id is refused, not replaced.** ADR-0084's handshake
        already refuses a second session for one plugin id; this is the same
        rule stated where the consequence would be worst, because replacing the
        adapter of a renderer that currently holds the device would leave the
        release ladder talking to a connection that never acquired anything.
        """
        if adapter.renderer_id in self._adapters:
            raise ValueError(f"{adapter.renderer_id!r} is already registered")
        self._adapters[adapter.renderer_id] = adapter
        self._units[adapter.renderer_id] = getattr(adapter, "unit_name", None)
        logger.info("arbitration: %s registered", adapter.renderer_id)

    def unit_of(self, renderer_id: str) -> str | None:
        """The systemd unit a renderer plays through - still known after the
        renderer is forgotten, which is when a release ladder may be asking."""
        return self._units.get(renderer_id)

    def forget(self, renderer_id: str) -> None:
        """**The renderer is gone** (ADR-0089) - its plugin disconnected.

        Not `unregister`, because the word that matters is what happens to the
        device: a renderer that is no longer here cannot be the active one, so
        this clears `active` if it was, which publishes the change the way any
        other release does.

        **A plugin disconnecting is not the same as its renderer stopping.** If
        the plugin process dies while its renderer plays on, this makes the
        published state wrong until the next acquisition - at which point
        `device_held_by` still attributes the device to that unit and the
        ladder escalates against it. ADR-0089 takes that deliberately: the
        alternative is polling the device to second-guess our own model.

        Unknown ids are ignored. A session that is refused during the handshake
        never registered, and the disconnect path must not care.
        """
        if self._adapters.pop(renderer_id, None) is None:
            return
        logger.info("arbitration: %s is gone", renderer_id)
        if self._active == renderer_id:
            self._active = None
            self._notify_active_change()
            self._notify_session_end(renderer_id)

    @property
    def active(self) -> str | None:
        """The renderer currently holding the device, or None for nobody.

        None is routine, not an error state and not a stand-in for LMS -
        see the module docstring. Callers that compare against a renderer
        id are fine; callers that *use* the value (attributing a volume
        change, say) have to handle None explicitly.
        """
        return self._active

    @property
    def releasing_for(self) -> str | None:
        """**The renderer taking over, while the one it displaces is still
        being released**; None otherwise (code review, 2026-10-12).

        `active` already names the incoming renderer then - the release ladder
        relies on that - but the outgoing renderer's audio is still playing.
        A volume report from the incoming renderer in this window is not a
        level to write to the shared DAC: that is the blip Finding 012 moved
        the volume step after the release to remove, and a phone's own slider
        arriving as it takes over (ADR-0054's 2026-10-05 amendment) brought it
        back through the report path. Cleared before the volume step, which
        is where the incoming renderer's level is decided.
        """
        return self._releasing_for

    async def acquire(self, renderer_id: str) -> None:
        """`renderer_id`'s acquisition event fired. Apply ADR-0010 policy as
        amended by ADR-0027: whoever held the device is released (for LMS
        that is pause-then-power-off, in its adapter), no auto-resume, and
        re-acquiring the current renderer is a no-op. Acquiring when nobody
        holds the device is the ordinary cold-start case - there is simply
        nothing to release.
        """
        if renderer_id not in self._adapters:
            raise ValueError(f"unknown renderer {renderer_id!r}")
        # ADR-0077: a renderer that is switched off does not take the device,
        # whatever fired. Refused outside the lock and before anything is
        # published: nothing about this is a takeover, so there is no handoff
        # to report and nobody is released.
        if self._enabled is not None and not self._enabled(renderer_id):
            logger.info("acquire: %s is switched off, refusing", renderer_id)
            return
        reason = self._frozen() if self._frozen is not None else None
        if reason:
            logger.info("acquire: %s refused - %s; releasing it", renderer_id, reason)
            async with self._lock:
                if renderer_id != self._active:
                    await self._release_with_ladder(renderer_id)
            return
        async with self._lock:
            if renderer_id == self._active:
                logger.debug("acquire: %s already current, ignoring", renderer_id)
                return
            # ADR-0199 B3: gone or switched off while it waited for the lock.
            if renderer_id not in self._adapters or (
                    self._enabled is not None and not self._enabled(renderer_id)):
                logger.info("acquire: %s went while it waited, refusing", renderer_id)
                return
            outgoing = self._active
            # **The takeover is announced before the new renderer is**
            # (George, 2026-09-26: the transition screen should *"start showing
            # before the artwork is changed as otherwise we end up with a
            # blinking effect"*). Each notification is its own broadcast, and
            # the panel painted the incoming renderer's artwork on the first
            # and covered it with the screen on the second.
            #
            # Everything after the announcement is inside the `try` below, so
            # the `finally` that clears it covers the active change as well.
            if outgoing is not None:
                self._notify_handoff(outgoing, renderer_id)
            # ADR-0010: "release, uniformly" - no renderer is skipped.
            # Whoever was current gets released, full stop. `outgoing` is
            # None only when nobody held the device, and then there is
            # nothing to release.
            #
            # Released *before* restoring the incoming renderer's volume,
            # not after - found on hardware, 2026-09-10 (Finding 012).
            # Both write the same shared real DAC; the old order wrote the
            # incoming renderer's target volume first, which the outgoing
            # renderer's still-playing audio would carry for however long
            # its release ladder took (its own polite-stop grace is
            # seconds, not instant) - confirmed directly in gexis's log,
            # a Bluetooth->LMS handoff wrote the real DAC to LMS's 240/240
            # target 2.3s before Bluetooth's release actually completed,
            # audible as a brief loud blip on the Bluetooth audio still
            # playing. The incoming renderer generally can't produce
            # sound yet at this point anyway - the shared device is still
            # held by whoever's being released - so restoring its volume
            # only after release completes costs nothing and removes the
            # blip.
            # Phase 4 criterion 4: a takeover is in flight from here until
            # the whole sequence below finishes. Reported at both edges so
            # the UI can show a transition state for the *pair* - and
            # cleared in a `finally` because a handoff that got stuck on
            # screen because the ladder raised would be exactly the
            # unaccountable state ADR-0010 exists to prevent. Only a
            # takeover has a pair: a cold acquisition with nobody holding
            # the device reports nothing.
            try:
                self._active = renderer_id
                self._notify_active_change()
                logger.info(
                    "acquire: %s takes the device (was %s)", renderer_id, outgoing or "nobody"
                )
                await self._acquire_sequence(outgoing, renderer_id)
            finally:
                if outgoing is not None:
                    self._notify_handoff(None, None)

    async def _acquire_sequence(self, outgoing: str | None, renderer_id: str) -> None:
        """The release/restore/retry steps of an acquisition, extracted from
        `acquire` only so the handoff edges above can bracket it in a
        `finally` without indenting the whole body."""
        if outgoing is not None:
            # **Nothing in the release may skip what follows.** The volume
            # step is a safety step - Spotify's starting cap (ADR-0054 §5 as
            # amended) - and `device_freed` is the incoming renderer's retry.
            # An acquisition that died in the ladder once left Spotify at the
            # level the previous renderer had left, and a phone's next press took the DAC to
            # full scale (Finding 096).
            self._releasing_for = renderer_id
            try:
                await self._release_with_ladder(outgoing)
            except Exception:  # noqa: BLE001 - logged, and the takeover goes on
                logger.exception("release[%s] failed; the takeover goes on", outgoing)
            finally:
                self._releasing_for = None
        if self._restore_volume is not None:
            await _bounded(f"{renderer_id}'s volume", self._restore_volume(renderer_id))
        # Finding 014: give the incoming renderer a chance to retry its
        # own acquisition now that the device is confirmed free - by
        # default a no-op (adapters/base.py's device_freed docstring),
        # only SpotifyAdapter currently overrides it. Volume is
        # restored first so a renderer whose retry actually starts
        # audible playback here does so at the right level from the
        # first sample, not a beat later.
        incoming_adapter = self._adapters.get(renderer_id)
        if incoming_adapter is not None:
            await _bounded(f"{renderer_id}'s device_freed", incoming_adapter.device_freed())
        # Finding 013 §1's recurrence, 2026-09-11: give the outgoing
        # renderer a chance to come back under our own control if it
        # had to be stopped rather than relying on systemd's automatic
        # Restart= - by default a no-op, only LmsAdapter currently
        # overrides it. Called last, after the incoming renderer has
        # had its own settled chance at the device, not because that
        # guarantees success (see adapters/base.py's docstring on the
        # residual risk), just because it's the best available
        # ordering.
        # **The outgoing renderer may be gone by now** (Finding 096): a plugin
        # released by SIGKILL takes its adapter's connection with it
        # (a plugin bound to the unit it drives), and the core forgets it before
        # this line. It raised KeyError here, after Spotify was already
        # playing, on every takeover from such a plugin.
        outgoing_adapter = self._adapters.get(outgoing) if outgoing is not None else None
        if outgoing_adapter is not None:
            await _bounded(f"{outgoing}'s restart_after_release",
                           outgoing_adapter.restart_after_release())

    async def relinquish(self, renderer_id: str) -> None:
        """`renderer_id` gave up the device without anyone taking it over -
        the user deactivating the LMS player being the case ADR-0027
        creates deliberately. Leaves nobody holding it.

        **Ignored unless `renderer_id` is currently active**, which is what
        makes this safe to call from an adapter that cannot tell our own
        release apart from the user's. During a takeover the supervisor has
        already recorded the incoming renderer by the time our own
        pause-then-power-off lands, so LMS's resulting "powered off" event
        arrives for a renderer that is no longer active and correctly does
        nothing. That is deliberate: ADR-0027 declines to track *who*
        deactivated the player (George, 2026-09-12) on the grounds that the
        device's state is what matters, and this check is what makes that
        stance implementable without provenance.
        """
        if renderer_id not in self._adapters:
            raise ValueError(f"unknown renderer {renderer_id!r}")
        async with self._lock:
            if renderer_id != self._active:
                logger.debug(
                    "relinquish: %s is not current (%s is), ignoring",
                    renderer_id,
                    self._active or "nobody",
                )
                return
            self._active = None
            self._notify_active_change()
            logger.info("relinquish: %s gave up the device, nobody holds it now", renderer_id)
            self._notify_session_end(renderer_id)

    async def stop_active(self) -> str | None:
        """**Stop whoever holds the device, and leave nobody holding it** - the
        same release a takeover uses, polite stop first and the ladder after.
        For an update (ADR-0110 §4: "playback stops"), which until 2026-10-05
        paused LMS alone and left Spotify playing through the install
        (George). Returns who was stopped, or None."""
        async with self._lock:
            holder = self._active
            if holder is None:
                return None
            outcome = await self._release_with_ladder(holder)
            self._active = None
            self._notify_active_change()
            logger.info("stop: %s stopped (%s), nobody holds the device", holder, outcome.name.lower())
            return holder

    def _notify_active_change(self) -> None:
        # **A listener that raises does not stop a takeover half-way** (review,
        # 2026-10-12: a plugin's queue broke the next broadcast, and the
        # acquisition after it never finished). Logged, and the change stands.
        if self._on_active_change is not None:
            try:
                self._on_active_change(self._active)
            except Exception:  # noqa: BLE001 - the device's owner must still change
                logger.exception("arbitration: a listener failed on the change to %s", self._active)

    def _notify_session_end(self, renderer_id: str) -> None:
        if self._on_session_end is not None:
            try:
                self._on_session_end(renderer_id)
            except Exception:  # noqa: BLE001 - as above
                logger.exception("arbitration: a listener failed on %s's session end", renderer_id)

    def _notify_handoff(self, from_renderer: str | None, to_renderer: str | None) -> None:
        if self._on_handoff_change is not None:
            try:
                self._on_handoff_change(from_renderer, to_renderer)
            except Exception:  # noqa: BLE001 - as above
                logger.exception("arbitration: a listener failed on the handoff %s -> %s", from_renderer, to_renderer)

    async def _release_with_ladder(self, renderer_id: str) -> ReleaseOutcome:
        adapter = self._adapters[renderer_id]
        ladder = adapter.release_ladder or self._ladder
        t0 = time.monotonic()

        confirmed = await _bounded(f"{renderer_id}'s release", adapter.release(), fallback=False)
        if not confirmed:
            logger.warning(
                "release[%s]: adapter's own API did not confirm the action",
                renderer_id,
            )
        if not await self._busy(renderer_id):
            logger.info(
                "release[%s]: polite stop freed the device (%.1fs)",
                renderer_id,
                time.monotonic() - t0,
            )
            return ReleaseOutcome.POLITE

        if await self._freed_within(renderer_id, ladder.polite_grace):
            logger.info(
                "release[%s]: freed within polite grace (%.1fs)",
                renderer_id,
                time.monotonic() - t0,
            )
            return ReleaseOutcome.POLITE

        # **The rung, not the signal** (ADR-0091). These used to say "sending
        # SIGTERM" and "freed after SIGTERM", which stopped being true when the
        # adapter got to choose: `PluginAdapter` and `LmsAdapter` both send
        # SIGKILL on this rung, because a SIGTERM death is not a failure as far
        # as systemd is concerned and `Restart=on-failure` would never fire.
        # What was actually sent is logged by `systemd.kill_unit` itself, which
        # prints the signal - so naming it here as well was a second statement
        # of the same fact, and the wrong one.
        logger.warning(
            "release[%s]: still holds the device after polite stop, signalling it",
            renderer_id,
        )
        await adapter.signal_stop(force=False)
        if await self._freed_within(renderer_id, ladder.sigterm_grace):
            logger.warning(
                "release[%s]: freed after the first signal (%.1fs)",
                renderer_id,
                time.monotonic() - t0,
            )
            return ReleaseOutcome.SIGTERM

        logger.error(
            "release[%s]: still holds the device after the first signal, signalling harder",
            renderer_id,
        )
        await adapter.signal_stop(force=True)
        if not await self._freed_within(renderer_id, ladder.sigkill_grace):
            logger.error(
                "release[%s]: STILL holds the device after the second signal (%.1fs)",
                renderer_id,
                time.monotonic() - t0,
            )
            return ReleaseOutcome.STILL_HELD
        logger.error(
            "release[%s]: freed after the second signal (%.1fs)", renderer_id, time.monotonic() - t0
        )
        return ReleaseOutcome.SIGKILL

    async def _freed_within(self, renderer_id: str, grace: float) -> bool:
        """Whether `renderer_id` lets go of the device inside `grace` seconds.

        **Every rung of the ladder waits through this, and none of them
        sleeps the grace blind.** That was Finding 016's defect in the
        polite rung - the "freed within polite grace" line was timing the
        sleep rather than the renderer - and the fix was only ever applied
        there. ADR-0091 carries it to the other two, because Finding 088
        made the difference material: a killed Plexamp frees the device in
        169 ms, and a blind `sigterm_grace` sleep would have made a takeover
        cost three seconds to save eleven.

        Sleeps *then* checks, so a caller that has already asked can call
        this without paying for a duplicate check - the polite rung does
        exactly that. **A grace of 0 therefore waits and checks nothing**,
        which is the reading George asked for when LMS stopped waiting out
        squeezelite's `-C` timer: escalate now, do not look first.
        """
        deadline = time.monotonic() + grace
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            await asyncio.sleep(min(LADDER_POLL_INTERVAL, remaining))
            if not await self._busy(renderer_id):
                return True

    async def _busy(self, renderer_id: str) -> bool:
        result = self._device_busy(renderer_id)
        if asyncio.iscoroutine(result):
            return await result
        return result
