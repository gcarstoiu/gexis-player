# SPDX-License-Identifier: GPL-3.0-or-later
"""**The equaliser on the loopback** (ADR-0162 D1, D2, D6, D7; Finding 138).

While the equaliser is on for the output in use, every renderer plays into
the ALSA loopback (`outputs.render(eq=True)`), and this runs what is behind
it: CamillaDSP (`gexis-equaliser.service`, waiting for a configuration on
its websocket) and a watch on the loopback's controls.

**One stream at a time, at its own rate** (Finding 138). The loopback takes
the rate, format and channels of whoever opens it first, and cannot be held
across a change of rate - so CamillaDSP is told nothing until a renderer has
opened it. The loopback says so on *PCM Slave Active* within a few
milliseconds, with the stream's rate, format and channels beside it; this
then starts CamillaDSP at exactly those, lowered by the headroom first (D3).
When the stream ends CamillaDSP lets the loopback go by itself
(`stop_on_inactive`), so the next one can open at whatever rate it has.
Measured: 12-24 ms off a stream's start, nothing inside it.

**A change is heard at once** (D2): the bands are patched into the running
CamillaDSP, the headroom moved on its fader, which ramps. When the headroom
rises it moves first, so a boost never arrives before the room for it.

**The volume gives the headroom back** (D3 as amended, George 2026-10-26;
`volume.GiveBack`): `give_back` is told the headroom on the quiet side of
each change - after the lowering when it rises, before it when it falls -
and at once while nothing plays through CamillaDSP.

**Native DSD goes past it** (D7, decision 5): a DSD stream on the loopback is
sent on to the card untouched (`alsaloop`), and the equaliser stands aside
until the next PCM one.

**Balance, loudness and crossfeed share it** (ADR-0197): the stage is in
the path for any of them; each side's twelve band slots take the ten bands
or free ones, balance moves on two ramped faders, loudness's shelf
follows the player's level (`set_level`), and crossfeed's mixers enter
the stage only while it is on - switching it rebuilds the stage (a moment
of silence), a change of strength is heard at once.

**Room correction's cuts run in the same stage** (ADR-0175 items 1-2): the
stage is in the path when either is on, and its cuts are patched as the
bands are - switched on or off, compared (*Hear it without*), or replaced by
a new measurement, all heard at once. Its broad corrections above the bass
may raise (ADR-0177 items 6-7): they join the curve the headroom is taken
from, all of them as measured, whatever the reach or *Without* plays.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable

import aiohttp

from gexis_core import equaliser as eq
from gexis_core import outputs

logger = logging.getLogger("gexis_core.eq_engine")

UNIT = "gexis-equaliser.service"
PORT = 1234
LOOPBACK = f"hw:{outputs.LOOPBACK}"
#: The fader's ramp, and a little: how long a rising headroom is given before
#: the boost that needs it.
RAMP_S = eq.HEADROOM_RAMP_MS / 1000 + 0.03
#: How often, while a stream plays through it, CamillaDSP is asked whether it
#: still runs (`_check_running`).
CHECK_S = 2.0
#: **A stop too short to see, caught at once** (Finding 164, ADR-0162 as
#: amended 2026-12-04): a stop of the loopback's playback side of 3 ms or
#: less is over before the look its event brings, which finds the stream as
#: it was, while CamillaDSP, watching the same control, stops 5-20 ms later.
#: After such a look CamillaDSP is asked at these times (s) after it, and
#: started again on the stream if it has stopped; `CHECK_S` stays behind
#: them. Before, the music stayed silent until that check: about 2 s.
QUICK_S = (0.03, 0.1, 0.3)
#: **The `Volume` filters' ramps put back** (Finding 169): a stream starts
#: with none, so the headroom and balance begin where their faders are set;
#: once CamillaDSP runs it (asked every `RAMPS_POLL_S`, for at most
#: `RAMPS_WAIT_S`) and a chunk or two has passed (`RAMPS_AFTER_S`), they
#: ramp again for every later move.
RAMPS_WAIT_S = 1.0
RAMPS_POLL_S = 0.02
RAMPS_AFTER_S = 0.1
#: **A duck for a change heard as a step** (Finding 169): the headroom fader
#: down this much, the change made, the fader back - about 0.3 s of near
#: silence in place of a click (`equaliser.stage_moves`).
DUCK_DB = 60.0
#: **How often the stage's clipped samples are logged**, when there were any
#: (ADR-0162 D3 as amended 2026-12-05): CamillaDSP counts them from each
#: configuration it loads, one per stream, so the count is read with every
#: check and summed; a total every 10 minutes is enough to see a clip that
#: remains, and says nothing of the music.
CLIPS_S = 600.0

#: ALSA's `snd_pcm_format_t`, as *PCM Slave Format* reports it, for the
#: formats a renderer sends (asound.h).
ALSA_FORMATS = {
    2: "S16_LE", 6: "S24_LE", 10: "S32_LE", 14: "FLOAT_LE", 16: "FLOAT64_LE", 32: "S24_3LE",
    48: "DSD_U8", 49: "DSD_U16_LE", 50: "DSD_U32_LE", 51: "DSD_U16_BE", 52: "DSD_U32_BE",
}

#: **Where a stream the stage cannot run at goes**: 48 kHz, where the card
#: takes it - its highest may be 768 kHz, where the stage's cost has never
#: been measured (ADR-0162 D1 stops at 192 kHz) - else the card's highest.
LOW_RATE_TO = 48000


def playing_rate(card: str | None, rate: int, takes_rate=None) -> int:
    """**The rate CamillaDSP plays a stream at**: its own, unless the card
    lacks it (ADR-0155, ADR-0162 C3: then the card's highest, as Squeezelite's
    own resampler would - it sees the loopback now, which takes every rate)
    or the stage cannot run at it (`equaliser.runs_at`: then `LOW_RATE_TO`)."""
    takes = takes_rate or outputs.takes_rate
    if eq.runs_at(rate):
        if not card or takes(card, rate) is not False:
            return rate
    elif not card or takes(card, LOW_RATE_TO) is not False:
        return LOW_RATE_TO
    top = outputs.top_rate(card) if card else None
    return top or (rate if eq.runs_at(rate) else LOW_RATE_TO)


@dataclass(frozen=True)
class Stream:
    rate: int
    fmt: str
    channels: int

    @property
    def dsd(self) -> bool:
        return self.fmt.startswith("DSD_")


_CONTROL = re.compile(r"^numid=\d+,iface=PCM,name='PCM Slave (\w+)'(?:,device=(\d+))?(?:,subdevice=(\d+))?")


def parse_contents(text: str) -> Stream | None:
    """**What is playing into the loopback**, from `amixer contents`: the
    controls of device 1, subdevice 0 - where a stream played into device 0
    shows. None when nothing plays (or the format is one no renderer sends)."""
    values: dict[str, str] = {}
    which = None
    for line in text.splitlines():
        m = _CONTROL.match(line)
        if m:
            which = m.group(1) if (m.group(2) == "1" and (m.group(3) or "0") == "0") else None
            continue
        if which and line.strip().startswith(": values="):
            values[which] = line.split("=", 1)[1].strip()
            which = None
    if values.get("Active") != "on":
        return None
    try:
        rate, channels = int(values["Rate"]), int(values["Channels"])
        fmt = ALSA_FORMATS.get(int(values["Format"]))
    except (KeyError, ValueError):
        return None
    if fmt is None or rate <= 0 or channels <= 0:
        return None
    return Stream(rate, fmt, channels)


async def _run(*args: str, timeout: float = 5) -> str:
    proc = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.DEVNULL)
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout)
    except asyncio.TimeoutError:
        proc.kill()
        return ""
    return out.decode(errors="replace")


async def _systemctl(*args: str) -> None:
    await _run("systemctl", *args, timeout=20)


class Camilla:
    """CamillaDSP's websocket: one connection, re-made when it drops."""

    def __init__(self, url: str = f"ws://{outputs.CONTROL_HOST}:{PORT}"):
        self.url = url
        self._session: aiohttp.ClientSession | None = None
        self._ws = None
        self._lock = asyncio.Lock()

    async def connect(self, wait_s: float = 8) -> bool:
        if self._ws is not None and not self._ws.closed:
            return True
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        deadline = asyncio.get_running_loop().time() + wait_s
        while True:
            try:
                self._ws = await self._session.ws_connect(self.url, timeout=aiohttp.ClientWSTimeout(ws_close=2))
                return True
            except (aiohttp.ClientError, OSError):
                if asyncio.get_running_loop().time() > deadline:
                    return False
                await asyncio.sleep(0.1)

    async def cmd(self, name: str, arg=None):
        """One command and its answer's value; raises on an error answer.

        **A connection made earlier is made again once when it fails**
        (sofapi, 2026-12-22): CamillaDSP restarted without the core - by
        systemd after a crash, or by hand - ends the connection with the old
        process, and nothing reads it until the next command, so it still
        looks open. The next stream's first command failed on it (*Cannot
        write to closing transport*) and the music played into nothing.
        Every command sent sets a value or reads one, so sending it again is
        safe; a wait that ran out is not tried again."""
        async with self._lock:
            for again in (True, False):
                reused = self._ws is not None and not self._ws.closed
                if not await self.connect():
                    raise ConnectionError("CamillaDSP does not answer")
                try:
                    await self._ws.send_str(json.dumps(name if arg is None else {name: arg}))
                    reply = json.loads(await asyncio.wait_for(self._ws.receive_str(), 5))
                    break
                except (aiohttp.ClientError, ConnectionError, asyncio.TimeoutError, TypeError, ValueError) as exc:
                    await self._drop()
                    if not (again and reused) or isinstance(exc, asyncio.TimeoutError):
                        raise ConnectionError(f"CamillaDSP: {exc}") from exc
        answer = reply.get(name, {})
        if answer.get("result") != "Ok":
            raise RuntimeError(f"CamillaDSP refused {name}: {answer.get('result')}")
        return answer.get("value")

    async def _drop(self) -> None:
        if self._ws is not None:
            await self._ws.close()
        self._ws = None

    async def close(self) -> None:
        await self._drop()
        if self._session is not None:
            await self._session.close()
        self._session = None


class EqEngine:
    """Runs the equaliser for whichever output has it on.

    `configure(card, play, room)` is all the core calls: the card the
    stage is on for (None when it is not in the path), what the stage plays
    (`equaliser.StagePlay`, or the ten bands' gains), and room correction's
    filters (`equaliser.room_stage`'s argument); `set_level` tells it the
    player's level, which loudness follows. `on_change` hears the state
    worth showing (whether DSD is standing it aside)."""

    def __init__(self, *, camilla: Camilla | None = None,
                 systemctl: Callable[..., Awaitable[None]] = _systemctl,
                 run: Callable[..., Awaitable[str]] = _run,
                 on_change: Callable[[dict], None] = lambda status: None,
                 give_back: Callable[[float], Awaitable[None]] | None = None,
                 takes_rate: Callable[[str, int], bool | None] = outputs.takes_rate,
                 cards: Path = Path("/proc/asound/cards")):
        self._camilla = camilla or Camilla()
        self._systemctl = systemctl
        self._run = run
        self._on_change = on_change
        self._give_back = give_back
        #: The headroom the volume was last told to give back; None: tell it
        #: whatever it is (`_start`) - at first too, as a core started again
        #: may find the last one's still given back (ADR-0198 F24).
        self._given: float | None = None
        self._takes_rate = takes_rate
        self._cards = cards
        self._card: str | None = None
        self._play = eq.StagePlay()
        #: The player's level in dB on its volume's scale, for loudness
        #: (ADR-0197 G5); None until the core says.
        self._level_db: float | None = None
        self._room = eq.room_stage(None)
        self._delays = eq.room_delays(None)   # each speaker's, ms (ADR-0185 D2)
        self._levels = eq.room_levels(None)   # each speaker's, dB (ADR-0187 D2)
        self._lift = None   # room correction's filters as measured, for the headroom
        self._watch: asyncio.Task | None = None
        self._stream: Stream | None = None
        #: What CamillaDSP has now: (play, headroom, room, delays, levels,
        #: loudness's gain) - on its way to the level's while it moves in
        #: parts (`_pushing`).
        self._applied: tuple | None = None
        #: How the running configuration was built, to build it again when
        #: crossfeed comes or goes (a pipeline of another shape).
        self._built: tuple | None = None
        self._push: asyncio.Task | None = None
        #: The ramps put back after a stream's start (`_ramps_on`): live
        #: changes wait for it, as they ride on the ramps.
        self._ramping: asyncio.Task | None = None
        #: A stream being started: a change made meanwhile is the push's,
        #: given back once the stage has it (ADR-0199 A2).
        self._starting = False
        self._forward: asyncio.subprocess.Process | None = None
        self._status: dict = {}
        #: One look or restart at a time: the quick check runs beside the
        #: watch's own looks.
        self._looking = asyncio.Lock()
        #: The quick check after a look that found the stream as it was
        #: (`QUICK_S`): one at a time, run again when another such look
        #: comes meanwhile.
        self._quick: asyncio.Task | None = None
        self._quick_again = False
        #: When the loopback last said something, and when the stream last
        #: stopped (the event loop's clock): the log's gaps.
        self._event_at: float | None = None
        self._gone_at: float | None = None
        #: CamillaDSP's count at the last check (None: not read since the
        #: core started); the sum since `_clips_since`.
        self._clips_seen: int | None = None
        #: Starts on the stream playing that did not reach CamillaDSP, made
        #: again by the check every `CHECK_S` (sofapi, 2026-12-22).
        self._start_failed = 0
        self._clips = 0
        self._clips_since: float | None = None

    # -- what the core calls ------------------------------------------------

    async def configure(self, card: str | None, gains, restart: bool = False, room=None) -> None:
        """`restart` after `output.conf` was rewritten under a running
        CamillaDSP, which reads ALSA's configuration only when it starts.
        `gains`: a `StagePlay`, or the ten bands alone."""
        play = gains if isinstance(gains, eq.StagePlay) else eq.stage_for(eq.OutputEq(True, gains=eq.gains_from(gains)))
        self._room = eq.room_stage(room)
        self._delays = eq.room_delays(room)
        self._levels = eq.room_levels(room)
        self._lift = eq.room_lift(room)
        if card is None:
            if self._card is not None or self._watch is not None:
                self._card = None
                await self._stop()
            await self._give(0.0)
            return
        started = self._card is None
        moved = self._card is not None and self._card != card
        self._card, self._play = card, play
        ran = started or moved or restart
        if ran:
            await self._start(restart=not started)
        if self._applied is None and (ran or not self._starting):
            # Nothing plays through it: given back now, and the next stream
            # starts lowered by it. A start just made ended the stream that
            # was starting, so its give-back is made here (review of ADR-0199
            # A2, 2026-12-17): `_start` asked for the volume to be told again.
            await self._give(self._headroom())
        else:
            self._kick()

    def set_level(self, level_db: float | None) -> None:
        """**The player's level** (dB on its volume's scale), which loudness
        follows (ADR-0197 G5): its boost, and the headroom for it, move as
        the volume does - the room for a boost taken where the volume has
        room to give it back."""
        if level_db is not None:
            level_db = round(float(level_db), 1)
        if level_db == self._level_db:
            return
        self._level_db = level_db
        if self._play.loudness and self._applied is not None:
            self._kick()
        elif self._play.loudness and self._card is not None and not self._starting:
            asyncio.ensure_future(self._give(self._headroom()))

    def headroom(self) -> float:
        """The headroom the stage wants now (`equaliser.stage_headroom_db`)."""
        return self._headroom()

    def _headroom(self, play: eq.StagePlay | None = None) -> float:
        """The headroom for `play` (what plays now when None)."""
        return eq.stage_headroom_db(self._play if play is None else play, self._lift, self._level_db)

    def status(self) -> dict:
        return dict(self._status)

    def _loopback_loaded(self) -> bool:
        try:
            return f"[{outputs.LOOPBACK}" in self._cards.read_text()
        except OSError:
            return False

    # -- running -------------------------------------------------------------

    async def _start(self, restart: bool) -> None:
        # **The volume told again, whatever the headroom** (the review of
        # 1.16.1): a change of output or volume type restarts the stage, and
        # the same number was not passed on, so the give-back stayed on the
        # control it had left; the volume compares the whole target.
        self._given = None
        await self._end_stream()
        await self._camilla.close()
        if not self._loopback_loaded():
            # Loaded at boot (modules-load.d); a player updated since its last
            # boot has the file and not yet the card.
            await self._run("modprobe", "snd-aloop")
        await self._systemctl("restart" if restart else "start", UNIT)
        if self._watch is None or self._watch.done():
            self._watch = asyncio.create_task(self._watching())
        else:
            asyncio.create_task(self._look())
        self._set_status()
        logger.info("equaliser: on for %s", self._card)

    async def suspend(self) -> None:
        """**Everything the engine holds on the loopback let go** - its watch
        (`alsactl monitor` keeps the module in use), CamillaDSP, DSD's
        forward - so `snd-aloop` can be loaded again with the group's card
        (ADR-0166; sofapi, 2026-10-28: the reload failed under the watch).
        The card is kept: the next `configure(..., restart=True)` brings it
        back."""
        watch = self._watch
        await self._stop()
        if watch is not None:
            try:
                await asyncio.wait_for(asyncio.shield(watch), 3)
            except (asyncio.CancelledError, asyncio.TimeoutError):
                pass

    async def _stop(self) -> None:
        if self._watch is not None:
            self._watch.cancel()
            self._watch = None
        if self._quick is not None:
            self._quick.cancel()
            self._quick = None
        await self._end_stream()
        await self._camilla.close()
        await self._systemctl("stop", UNIT)
        self._set_status()
        logger.info("equaliser: out of the path")

    async def _watching(self) -> None:
        """`alsactl monitor` on the loopback, for as long as the equaliser is
        on; every *PCM Slave* change is looked at, and between them, every
        `CHECK_S`, whether CamillaDSP still runs."""
        while True:
            try:
                proc = await asyncio.create_subprocess_exec(
                    "stdbuf", "-oL", "alsactl", "monitor", LOOPBACK,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
            except OSError as exc:
                logger.warning("equaliser: cannot watch the loopback: %s", exc)
                await asyncio.sleep(5)
                continue
            try:
                # Subscribed before the first look, so a stream that starts
                # in between is not missed (Finding 138's first run was).
                await asyncio.sleep(0.2)
                await self._look()
                assert proc.stdout is not None
                while True:
                    try:
                        line = await asyncio.wait_for(proc.stdout.readline(), CHECK_S)
                    except asyncio.TimeoutError:
                        await self._check_running()
                        continue
                    if not line:
                        break
                    if b"PCM Slave" in line:
                        self._event_at = asyncio.get_running_loop().time()
                        if not await self._look():
                            self._soon()
            except asyncio.CancelledError:
                proc.kill()
                raise
            finally:
                if proc.returncode is None:
                    proc.kill()
            logger.warning("equaliser: the loopback's monitor exited; again in 2 s")
            await asyncio.sleep(2)

    async def _look(self) -> bool:
        """What plays into the loopback, followed: False when it reads as
        before."""
        async with self._looking:
            return await self._looked()

    async def _looked(self) -> bool:
        stream = parse_contents(await self._run("amixer", "-D", LOOPBACK, "contents"))
        if stream == self._stream:
            return False
        was = self._stream
        await self._end_stream()
        self._stream = stream
        self._log_change(was, stream)
        if stream is None or self._card is None:
            self._set_status()
            return True
        if stream.dsd:
            await self._forward_dsd(stream)
        else:
            await self._start_stream(stream)
        self._set_status()
        return True

    def _ms_since(self, at: float | None) -> str:
        if at is None:
            return "?"
        return f"{(asyncio.get_running_loop().time() - at) * 1000:.0f}"

    def _log_change(self, was: Stream | None, now: Stream | None) -> None:
        """**Each stop of the stream and its return, with the gap** (Finding
        164's follow-up, 2026-12-04): a hiccup heard can be matched to what
        the loopback did - gone and back (a close and an open, or a stop
        long enough to see) - or to CamillaDSP stopping under it
        (`_check_running`)."""
        if was is not None and now is None:
            self._gone_at = asyncio.get_running_loop().time()
            logger.info("equaliser: the %d Hz stream stopped", was.rate)
        elif was is None and now is not None and self._gone_at is not None:
            logger.info("equaliser: a %d Hz stream again, %s ms after the last one stopped",
                        now.rate, self._ms_since(self._gone_at))
            self._gone_at = None
        elif was is not None and now is not None:
            logger.info("equaliser: the %d Hz stream gave way to %d Hz %s at once", was.rate, now.rate, now.fmt)

    def _soon(self) -> None:
        """The quick check (`QUICK_S`) after a look that found the stream as
        it was."""
        if self._quick is not None and not self._quick.done():
            self._quick_again = True
            return
        self._quick = asyncio.create_task(self._quickly())

    async def _quickly(self) -> None:
        while True:
            self._quick_again = False
            waited = 0.0
            for at in QUICK_S:
                await asyncio.sleep(at - waited)
                waited = at
                if await self._check_running(quick=True):
                    break
            if not self._quick_again:
                return

    async def _check_running(self, quick: bool = False) -> bool:
        """**CamillaDSP still runs under the stream it was given** (sofapi,
        2026-11-15). Leaving a group, Lyrion's stream stopped and started
        again between two looks at the loopback, which then read as it had;
        CamillaDSP, watching the same control, had stopped for good
        (`stop_on_inactive`), and the music played into nothing until a
        pause. Asked every `CHECK_S` while a stream plays, and `quick`ly
        after a look that found the stream as it was (`QUICK_S`); when it
        has stopped and the loopback still carries that stream, it is
        started on it again. True when it was."""
        async with self._looking:
            stream = self._stream
            if stream is None or stream.dsd or self._card is None:
                return False
            if self._applied is None:
                # **A start that did not reach CamillaDSP** (sofapi,
                # 2026-12-22): the stream played into nothing until it
                # changed. Made again here; logged at its first failure
                # and when it reaches it (`_load_stream`).
                if self._starting:
                    return False
                await self._start_stream(stream)
                self._set_status()
                return self._applied is not None
            try:
                state = await self._camilla.cmd("GetState")
            except (ConnectionError, RuntimeError):
                return False
            if state == "Running" and not quick:
                await self._count_clips()
            if state != "Inactive" or stream is not self._stream:
                return False
            now = parse_contents(await self._run("amixer", "-D", LOOPBACK, "contents"))
            if now != stream:
                await self._looked()
                return False
            since = self._ms_since(self._event_at)
            if quick:
                logger.info("equaliser: CamillaDSP stopped under the %d Hz stream, caught %s ms after "
                            "the loopback's event; started on it again", stream.rate, since)
            else:
                logger.warning("equaliser: CamillaDSP had stopped under the %d Hz stream; started on it "
                               "again by the check every %g s, %s ms after the loopback's last event",
                               stream.rate, CHECK_S, since)
            self._applied = None
            await self._start_stream(stream)
            self._set_status()
            return True

    async def _count_clips(self) -> None:
        """CamillaDSP's clipped samples, summed and logged every `CLIPS_S`
        when there were any (ADR-0162 D3 as amended 2026-12-05)."""
        try:
            count = await self._camilla.cmd("GetClippedSamples")
        except (ConnectionError, RuntimeError):
            return
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            return
        # **CamillaDSP 4.1.3 counts for as long as it runs**, through every
        # configuration loaded (sofapi, 2026-12-06: 324 at each read, its
        # process up since 2 December). Read first, it is where the count
        # stands - the unit outlives the core; lower than last time,
        # CamillaDSP was restarted and counts from 0.
        if self._clips_seen is not None:
            self._clips += count - self._clips_seen if count >= self._clips_seen else count
        self._clips_seen = count
        now = time.monotonic()
        if self._clips_since is None:
            self._clips_since = now
        elif now - self._clips_since >= CLIPS_S:
            if self._clips:
                logger.warning("equaliser: %d samples clipped in the last %.0f minutes",
                               self._clips, (now - self._clips_since) / 60)
            self._clips, self._clips_since = 0, now

    def _config(self, stream: Stream, play, room, delays, levels, loud, ramps: bool = True) -> dict:
        config = eq.camilla_config(stream.rate, stream.fmt, stream.channels, play, outputs.EQ_OUT, room, delays,
                                   levels, ramps, loud)
        to = playing_rate(self._card, stream.rate, self._takes_rate)
        if to != stream.rate:
            config["devices"].update(samplerate=to, capture_samplerate=stream.rate,
                                     chunksize=eq.chunksize(to),
                                     resampler={"type": "AsyncSinc", "profile": "Balanced"})
        return config

    async def _balance(self, play) -> None:
        """Balance's two faders (ramped)."""
        for side, cut in zip((eq.LEFT, eq.RIGHT), eq.balance_cuts(play.balance)):
            await self._camilla.cmd("SetFaderVolume", [eq.BALANCE_FADERS[side], -cut])

    async def _start_stream(self, stream: Stream) -> None:
        self._starting = True
        try:
            await self._load_stream(stream)
        finally:
            self._starting = False
        self._kick()

    async def _load_stream(self, stream: Stream) -> None:
        play = self._play
        loud = eq.loudness_gain(play, self._level_db)
        headroom = self._headroom()
        room, delays, levels = self._room, self._delays, self._levels
        config = self._config(stream, play, room, delays, levels, loud, ramps=False)
        if config["devices"]["samplerate"] != stream.rate:
            logger.info("equaliser: %d Hz converted to %d Hz for %s", stream.rate,
                        config["devices"]["samplerate"], self._card)
        # Nothing is heard before CamillaDSP runs, so the order does not
        # matter here - only that a change still walking has ended.
        await self._give(headroom)
        # A previous start's ramps must not reach this configuration first.
        self._stop_ramping()
        try:
            await self._camilla.cmd("SetFaderVolume", [eq.HEADROOM_FADER, -headroom])
            await self._balance(play)
            await self._camilla.cmd("SetConfigJson", json.dumps(config))
            self._applied = (play, headroom, room, delays, levels, loud)
            self._built = (stream, play.crossfeed)
            self._ramping = asyncio.create_task(self._ramps_on())
            logger.info("equaliser: %d Hz %s, %d channels, lowered %.1f dB",
                        stream.rate, stream.fmt, stream.channels, headroom)
            if self._start_failed:
                logger.info("equaliser: started on the stream by the check every %g s, after %d tries",
                            CHECK_S, self._start_failed + 1)
            self._start_failed = 0
        except (ConnectionError, RuntimeError) as exc:
            self._applied = None
            if not self._start_failed:
                logger.warning("equaliser: could not start on the stream (%s); tried again every %g s",
                               exc, CHECK_S)
            self._start_failed += 1

    def _stop_ramping(self) -> None:
        if self._ramping is not None and not self._ramping.done():
            self._ramping.cancel()
        self._ramping = None

    async def _ramps_on(self) -> None:
        """The `Volume` filters' ramps back once CamillaDSP runs the stream
        it was just given (made without them, `RAMPS_WAIT_S`); after the
        wait without its running, back all the same - the stream's start
        then ramps as it did before."""
        loop = asyncio.get_running_loop()
        end = loop.time() + RAMPS_WAIT_S
        try:
            while loop.time() < end:
                if await self._camilla.cmd("GetState") == "Running":
                    await asyncio.sleep(RAMPS_AFTER_S)
                    break
                await asyncio.sleep(RAMPS_POLL_S)
            await self._camilla.cmd("PatchConfig", {"filters": eq.ramps_on()})
        except (ConnectionError, RuntimeError) as exc:
            logger.warning("equaliser: the faders' ramps were not put back (%s)", exc)

    async def _end_stream(self) -> None:
        self._stop_ramping()
        self._start_failed = 0
        self._stream = None
        self._applied = None
        self._built = None
        if self._forward is not None:
            if self._forward.returncode is None:
                self._forward.terminate()
                try:
                    await asyncio.wait_for(self._forward.wait(), 2)
                except asyncio.TimeoutError:
                    self._forward.kill()
            self._forward = None

    async def _forward_dsd(self, stream: Stream) -> None:
        """Native DSD, untouched, from the loopback to the card."""
        try:
            self._forward = await asyncio.create_subprocess_exec(
                "alsaloop", "-C", f"{LOOPBACK},1,0", "-P", f"hw:{self._card}",
                "-f", stream.fmt, "-r", str(stream.rate), "-c", str(stream.channels),
                "-S", "captshift", "-t", "50000",
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            logger.info("equaliser: DSD %d Hz goes past it to %s", stream.rate, self._card)
        except OSError as exc:
            logger.warning("equaliser: cannot send DSD on: %s", exc)

    # -- live changes (D2) ------------------------------------------------------

    def _kick(self) -> None:
        """Bring CamillaDSP to the stage wanted now: one change in flight,
        the latest wanted after it, so a dragged band never queues up."""
        if self._push is None or self._push.done():
            self._push = asyncio.create_task(self._pushing())

    async def _pushing(self) -> None:
        while self._applied is not None and self._stream is not None and not self._stream.dsd:
            if self._ramping is not None and not self._ramping.done():
                # A stream just started: its ramps first (`_ramps_on`).
                await asyncio.wait({self._ramping})
                continue
            play, headroom, room = self._play, self._headroom(), self._room
            delays, levels = self._delays, self._levels
            # The level matters only to loudness: a volume moved without it
            # sends CamillaDSP nothing.
            loud = eq.loudness_gain(play, self._level_db)
            if (play, headroom, room, delays, levels, loud) == self._applied:
                return
            old_play, old_headroom, old_room, old_delays, old_levels, old_loud = self._applied
            channels = self._stream.channels
            xf_on = play.crossfeed != "off" and channels == 2
            was_on = old_play.crossfeed != "off" and channels == 2
            # Small moves at once, a far one in parts, a step ducked
            # (Finding 169): the fader stays lowered by the most any part
            # needs until the last is in.
            moves = eq.stage_moves(old_play, play, channels == 2)
            duck = moves is None
            part = False
            if duck:
                moves = (play,)
            elif abs(loud - old_loud) > eq.LOUDNESS_PART_DB + 1e-9:
                # **Loudness follows the volume in parts** (Finding 171), the
                # level read again before each; the headroom comes down only
                # after the last.
                part = True
                loud = round(old_loud + math.copysign(eq.LOUDNESS_PART_DB, loud - old_loud), 2)
                headroom = max(headroom, old_headroom)
            low = max([old_headroom, headroom] + [self._headroom(m) for m in moves[:-1]])
            if duck:
                low += DUCK_DB
            try:
                if headroom < old_headroom:
                    # The volume gives back less before the stage rises.
                    await self._give(headroom)
                if low > old_headroom:
                    await self._camilla.cmd("SetFaderVolume", [eq.HEADROOM_FADER, -low])
                    await asyncio.sleep(RAMP_S)
                if xf_on != was_on:
                    # Crossfeed's mixers come or go: another pipeline, built
                    # again, under the duck (ADR-0197 G7).
                    await self._camilla.cmd("SetConfigJson",
                                            json.dumps(self._config(self._stream, play, room, delays, levels, loud)))
                    self._built = (self._stream, play.crossfeed)
                else:
                    before = old_play
                    for i, move in enumerate(moves):
                        last = i == len(moves) - 1
                        changed = {}
                        for side in (eq.LEFT, eq.RIGHT):
                            for slot, (now, was) in enumerate(zip(move.slots[side], before.slots[side])):
                                if now != was:
                                    changed[eq.slot_name(side, slot)] = {
                                        "parameters": eq.slot_filter(now)["parameters"]}
                        if last:
                            changed.update(self._others(old_play, play, room, old_room, delays, old_delays,
                                                        levels, old_levels, loud, old_loud, channels, xf_on))
                        if changed:
                            await self._camilla.cmd("PatchConfig", {"filters": changed})
                        before = move
                        if not last:
                            await asyncio.sleep(eq.GLIDE_S)
                if play.balance != old_play.balance:
                    await self._balance(play)
                if low != headroom:
                    await self._camilla.cmd("SetFaderVolume", [eq.HEADROOM_FADER, -headroom])
                await self._give(headroom)
                self._applied = (play, headroom, room, delays, levels, loud)
                if part:
                    await asyncio.sleep(eq.GLIDE_S)
            except (ConnectionError, RuntimeError) as exc:
                logger.warning("equaliser: a change did not reach CamillaDSP (%s)", exc)
                return

    @staticmethod
    def _others(old_play, play, room, old_room, delays, old_delays, levels, old_levels, loud, old_loud, channels,
                xf_on) -> dict:
        """PatchConfig's filters for room correction, loudness and crossfeed's
        strength: what changed beside the band slots."""
        changed = {}
        for channel in range(min(channels, len(eq.ROOM_CHANNELS))):
            for slot, (now, was) in enumerate(zip(room[channel], old_room[channel])):
                if now != was:
                    freq, gain, q = now
                    changed[eq.room_filter_name(channel, slot)] = {"parameters": {"freq": freq, "gain": gain, "q": q}}
            if delays[channel] != old_delays[channel]:
                changed[eq.room_delay_name(channel)] = {"parameters": {"delay": delays[channel]}}
            if levels[channel] != old_levels[channel]:
                changed[eq.room_level_name(channel)] = {"parameters": {"gain": levels[channel]}}
        if loud != old_loud:
            changed["loudness"] = {"parameters": eq.loudness_filter(loud)["parameters"]}
        if xf_on and play.crossfeed != old_play.crossfeed:
            changed.update({k: {"parameters": v["parameters"]} for k, v in eq.crossfeed_filters(play.crossfeed).items()})
        return changed

    async def _give(self, headroom: float) -> None:
        """The volume told to give `headroom` back, once per change."""
        if self._give_back is None or headroom == self._given:
            return
        try:
            await self._give_back(headroom)
            self._given = headroom
        except Exception:  # noqa: BLE001 - the volume must not stop the equaliser
            logger.exception("equaliser: the volume did not give %.1f dB back", headroom)

    def _set_status(self) -> None:
        status = {"running": self._card is not None,
                  "dsd": bool(self._stream and self._stream.dsd),
                  "rate": self._stream.rate if self._stream else None}
        if status != self._status:
            self._status = status
            self._on_change(dict(status))
