# SPDX-License-Identifier: GPL-3.0-or-later
"""The visualisation service (Phase 5 criterion 1, ADR-0011).

Reads peppyalsa's two FIFOs and republishes on three transports. **Sole
reader by necessity**: a FIFO splits its bytes between readers, so the
vendored PeppyMeter cannot read peppyalsa's pipes while this does — it is fed
from the passthrough pipes here (ADR-0011, amended 2026-09-16).

Frame formats are Finding 024's, measured on a live stream: the meter pipe
carries one 4-byte frame (two little-endian `uint16`, left and right), the
spectrum pipe exactly `bands` × 4 bytes of little-endian `uint32`. Both sit
in 0-100 already, so nothing is rescaled here.
"""
from __future__ import annotations

import configparser
import errno
import logging
import math
import os
import stat
import struct
import time
from pathlib import Path
from dataclasses import dataclass

logger = logging.getLogger("gexis_core.meters")

METER_FRAME = 4
SPECTRUM_BANDS = 30
SPECTRUM_FRAME = SPECTRUM_BANDS * 4
#: Read generously and keep the last whole frame: both upstream consumers do
#: the same, because a backlog of levels is worthless - only the newest is
#: true of the audio playing now.
READ_CHUNK = 65536


@dataclass(frozen=True)
class Levels:
    left: int
    right: int
    bands: tuple[int, ...]

    @property
    def mono(self) -> int:
        return round((self.left + self.right) / 2)

    def to_json(self) -> dict:
        return {"left": self.left, "right": self.right, "mono": self.mono, "bands": list(self.bands)}


def parse_meter(frame: bytes) -> tuple[int, int]:
    return struct.unpack("<HH", frame)


def parse_spectrum(frame: bytes) -> tuple[int, ...]:
    return struct.unpack(f"<{len(frame) // 4}I", frame)


def ensure_fifo(path: str) -> bool:
    """Create the FIFO if it is missing, writable by anyone.

    **Every writer is a different process under a different user** -
    peppyalsa loaded inside each renderer, this daemon for the passthrough
    pair - and the renderers are not ours to run as a chosen user. A FIFO in
    `/run/gexis` carries levels and nothing else, so the mode is permissive
    and the directory is what limits reach.

    Created here, by the daemon that runs as root, rather than left to
    whoever opens first: peppyalsa creates one itself if it can, and a
    renderer that cannot write the directory would simply go blind (ADR-0011,
    amended 2026-09-22).
    """
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        try:
            os.mkfifo(path, 0o666)
        except FileExistsError:
            if not stat.S_ISFIFO(os.stat(path).st_mode):
                logger.warning("meters: %s exists and is not a FIFO", path)
                return False
        os.chmod(path, 0o666)  # mkfifo's mode is masked by umask
        return True
    except OSError as exc:
        logger.warning("meters: cannot create %s: %s", path, exc)
        return False


def open_fifo(path: str) -> int | None:
    """Non-blocking, so a pipe nobody is writing to never stalls this service
    (Finding 002: peppyalsa does not block on a missing reader either)."""
    try:
        return os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    except OSError as exc:
        logger.warning("meters: cannot open %s: %s", path, exc)
        return None


def read_latest_frame(fd: int, frame_size: int) -> bytes | None:
    """The newest whole frame available, or None when nothing is queued.

    **This takes the last whole frame of what one read returned, so it needs
    the read to have begun on a frame boundary.** peppyalsa used to send the
    spectrum one band at a time - thirty separate writes - which left the
    FIFO a plain byte stream with nothing marking a frame, and a poll that
    landed part-way through one spliced the tail of that frame onto the head
    of the next ([Finding 052](../../../docs/findings/052-the-spectrum-pipe-had-no-frames-in-it.md)).
    The image patches the plugin to write each frame in one call, which a
    pipe guarantees is atomic below PIPE_BUF, so the boundary is real.

    **The read is rounded down to a whole number of frames** so this side
    cannot reintroduce the splice by truncating a record at the chunk limit.
    """
    try:
        data = os.read(fd, (READ_CHUNK // frame_size) * frame_size)
    except BlockingIOError:
        return None
    except OSError as exc:
        if exc.errno == errno.EAGAIN:
            return None
        raise
    if len(data) < frame_size:
        return None
    end = len(data) - (len(data) % frame_size)
    return data[end - frame_size : end]


#: **A pipe silent this long is silence** (George, 2026-10-03: "Why doesn't
#: the spectrum lines in a visualisation go to 0 when I pause? The vu meters
#: go to 0."). The audio side sends one silent meter frame when playback
#: stops and no spectrum frame at all, so the held last frame left the bars
#: standing. A missed tick is ~33 ms; a stopped stream is a gap many times
#: that.
SILENT_AFTER_S = 0.3


class FifoSource:
    """Both pipes, polled together."""

    def __init__(self, meter_path: str, spectrum_path: str, bands: int = SPECTRUM_BANDS,
                 clock=time.monotonic) -> None:
        self._clock = clock
        self._meter_at: float | None = None
        self._spectrum_at: float | None = None
        self._meter_path = meter_path
        self._spectrum_path = spectrum_path
        self._spectrum_frame = bands * 4
        self._bands = bands
        self._meter_fd: int | None = None
        self._spectrum_fd: int | None = None
        self._last = Levels(0, 0, (0,) * bands)

    def open(self) -> None:
        if self._meter_fd is None:
            self._meter_fd = open_fifo(self._meter_path)
        if self._spectrum_fd is None:
            self._spectrum_fd = open_fifo(self._spectrum_path)

    def read(self) -> Levels:
        """The current levels. Unchanged values when a pipe has nothing new:
        silence and "no frame this tick" are different things, and only the
        source knows which - holding the last frame is what both upstream
        consumers do. Nothing for SILENT_AFTER_S is silence, and reads as
        zero."""
        self.open()
        now = self._clock()
        left, right = self._last.left, self._last.right
        bands = self._last.bands

        if self._meter_fd is not None:
            frame = read_latest_frame(self._meter_fd, METER_FRAME)
            if frame is not None:
                left, right = parse_meter(frame)
                self._meter_at = now
        if self._spectrum_fd is not None:
            frame = read_latest_frame(self._spectrum_fd, self._spectrum_frame)
            if frame is not None:
                bands = parse_spectrum(frame)
                self._spectrum_at = now
        if self._meter_at is not None and now - self._meter_at > SILENT_AFTER_S:
            left = right = 0
        if self._spectrum_at is not None and now - self._spectrum_at > SILENT_AFTER_S:
            bands = (0,) * len(bands)

        self._last = Levels(left, right, bands)
        return self._last

    def close(self) -> None:
        for fd in (self._meter_fd, self._spectrum_fd):
            if fd is not None:
                os.close(fd)
        self._meter_fd = self._spectrum_fd = None


#: **ADR-0195: the tap is evotap**, Glass's, and it publishes into a ring
#: under `/dev/shm` rather than into peppyalsa's pipes. Its layout is a
#: written contract (`crates/tap/src/ring.rs` at the pinned release; the
#: magic names it, the version counts its changes): a 256-byte header, then
#: slots of the sequence, the time, the frames so far, the peak and RMS per
#: channel, the bank per channel and its peak hold, and the sequence again.
RING_DIR = Path("/dev/shm")
RING_PREFIX = "evometer.gexis."
RING_MAGIC = b"EVOMETER"
RING_VERSION = 2
RING_HEADER = 256
#: Written within this long, a ring is live (the contract's `LIVE_NS`).
RING_LIVE_NS = 3_000_000_000


def ring_levels(peaks: tuple[float, float], bank: list[list[float]], bands: int) -> Levels:
    """The ring's levels in the pipes' units: the peak, linear, in 0-100 as
    peppyalsa's meter pipe sent it; the bank, both channels' mean, grouped
    into `bands` and set on peppyalsa's logarithmic scale
    (`SPECTRUM_DB_FULL_SCALE`), a full-scale sine reading 1.0 in its band."""
    left, right = (round(max(0.0, min(1.0, p)) * 100) for p in peaks)
    width = len(bank[0]) if bank and bank[0] else 0
    grouped = []
    for k in range(bands):
        lo = k * width // bands
        hi = max(lo + 1, (k + 1) * width // bands)
        values = [(bank[0][i] + bank[-1][i]) / 2 for i in range(lo, min(hi, width))]
        v = max(values) if values else 0.0
        db = 20 * math.log10(v) if v > 0 else -SPECTRUM_DB_FULL_SCALE
        grouped.append(max(0, min(100, round(100 + db * 100 / SPECTRUM_DB_FULL_SCALE))))
    return Levels(left, right, tuple(grouped))


class RingSource:
    """The tap's newest live ring, read at the meter service's rate, in
    `FifoSource`'s shape: the last levels held while nothing new arrives,
    zero once no ring is live."""

    def __init__(self, directory: Path = RING_DIR, bands: int = SPECTRUM_BANDS,
                 clock_ns=time.monotonic_ns) -> None:
        self._dir = directory
        self._bands = bands
        self._clock_ns = clock_ns
        self._seq = 0
        self._last = Levels(0, 0, (0,) * bands)

    def open(self) -> None:
        """Nothing is held open: each read looks at the newest live ring."""

    @staticmethod
    def _header(data: bytes) -> dict | None:
        if len(data) < RING_HEADER or data[:8] != RING_MAGIC:
            return None
        version, header, _rate, channels, _fft, bins, slots, slot_bytes = struct.unpack_from("<8I", data, 8)
        if version != RING_VERSION or header != RING_HEADER or not slots or not slot_bytes:
            return None
        seq, written = struct.unpack_from("<QQ", data, 48)
        return {"channels": channels, "bins": bins, "slots": slots, "slot_bytes": slot_bytes,
                "seq": seq, "written": written}

    def _rings(self) -> list[Path]:
        try:
            found = [(p.stat().st_mtime, p) for p in self._dir.glob(RING_PREFIX + "*")]
        except OSError:
            return []
        return [p for _, p in sorted(found, reverse=True)]

    def latest(self) -> tuple[int, Levels] | None:
        """The newest whole slot of the newest live ring, or None."""
        now = self._clock_ns()
        for path in self._rings():
            try:
                with open(path, "rb") as f:
                    head = self._header(f.read(RING_HEADER))
                    if head is None or not head["seq"] or now - head["written"] > RING_LIVE_NS:
                        continue
                    seq = head["seq"]
                    f.seek(RING_HEADER + (seq % head["slots"]) * head["slot_bytes"])
                    slot = f.read(head["slot_bytes"])
            except OSError:
                continue
            bins = head["bins"]
            # The bank and its hold for two channels, then the sequence again.
            tail = 40 + bins * 2 * 4 * 2
            if len(slot) < tail + 8:
                continue
            if struct.unpack_from("<Q", slot, 0)[0] != seq or struct.unpack_from("<Q", slot, tail)[0] != seq:
                continue  # caught mid-write: the next read has it
            peaks = struct.unpack_from("<2f", slot, 24)
            bank = [list(struct.unpack_from(f"<{bins}f", slot, 40 + ch * bins * 4)) for ch in range(2)]
            if head["channels"] < 2:
                bank, peaks = bank[:1], (peaks[0], peaks[0])
            return seq, ring_levels(peaks, bank, self._bands)
        return None

    def read(self) -> Levels:
        found = self.latest()
        if found is None:
            self._last = Levels(0, 0, (0,) * self._bands)
        elif found[0] != self._seq:
            self._seq, self._last = found
        return self._last

    def close(self) -> None:
        """Nothing is held open."""


#: **100 meter units of spectrum are this many dB.** peppyalsa's spectrum is
#: logarithmic (`logarithmic_amplitude 1`): it sends
#: `100 * log10(magnitude) / 4.82`, and a magnitude of 65535 is 96.3 dB above
#: one. So a unit is 0.963 dB, and attenuating the *spectrum* is a subtraction
#: where attenuating the linear VU level is a multiplication. Reading the two
#: as the same kind of number would put the bars in the wrong place at every
#: volume but full.
SPECTRUM_DB_FULL_SCALE = 20 * math.log10(65535)


def read_attenuation(path: Path) -> float:
    """The dB the device is cutting right now, from the file `volume.py`
    leaves it in. 0 when there is none, or when it cannot be read: a meter
    that shows the source is what this did before ADR-0057."""
    try:
        value = float(path.read_text().strip())
    except (OSError, ValueError):
        return 0.0
    return value if value > 0 else 0.0


#: **The dB a VU dial is marked for.** The faces in both packs run from −20
#: to about +3, and 0 VU sits around three quarters along the arc. Twenty dB
#: below that is the bottom stop.
VU_SCALE_DB = 20.0

#: **How much of the volume's cut the needles follow: half of it**
#: ([ADR-0146](../../../docs/decisions/0146-the-meters-follow-the-volume-again-with-a-gain.md)).
#:
#: The volume curve spans 60 dB ([ADR-0054](../../../docs/decisions/0054-one-curve-and-the-renderers-own-number.md)),
#: three times what a VU dial is drawn for. One-for-one, the needles reach
#: the bottom stop at about 40% on the slider - *"a bit quiet on the bottom
#: part"* (George, 2026-09-23) - so ADR-0057 had them follow a third. At the
#: levels people listen at, a third was invisible (5.2 dB at 80% moved them
#: 1.7 dB), and George asked for the meters to follow the volume again
#: (2026-10-13). Half: 74% of the travel at 80%, 51% at 60%, 32% at 40%.
NEEDLE_VOLUME_TRACKING = 0.5

#: **The Needles row's two choices** (ADR-0146 amended, George 2026-10-13:
#: *"switching to a real amp behaviour"*): how much of the cut the needles
#: follow. Like a real amplifier, they are on their stop by 40% volume.
NEEDLE_FOLLOW = {"Half the drop": NEEDLE_VOLUME_TRACKING, "Like a real amplifier": 1.0}

#: **Where the core leaves that choice for the meter service**, as the
#: fraction it means: one line, 0.50 or 1.00.
NEEDLE_FOLLOW_PATH = Path("/run/gexis/meter-follow")

#: **The bars follow the whole cut** (ADR-0146): their scale is logarithmic,
#: a point to the dB, so even the whole 60 dB leaves them alive far down the
#: slider - about 21 points lower at 40%.
BAR_VOLUME_TRACKING = 1.0

#: **The Gain row's range** (ADR-0146, `meter_gain`): what a reader accepts
#: from the file; the settings row holds the same bounds.
GAIN_MIN_DB, GAIN_MAX_DB = -10.0, 20.0

#: **Where the core leaves the Gain row's value for the meter service**,
#: beside the attenuation: one line, dB. A separate process reads it, and the
#: core is the only writer.
METER_GAIN_PATH = Path("/run/gexis/meter-gain")

#: The top of both scales: `meter_max` and `spectrum_max` in `output.conf`.
METER_TOP = 100


def read_gain(path: Path) -> float:
    """The Gain row's dB from the file the core writes; 0 when it is missing
    or unreadable, and held to the row's range."""
    try:
        value = float(path.read_text().strip())
    except (OSError, ValueError):
        return 0.0
    if not math.isfinite(value):
        return 0.0
    return min(GAIN_MAX_DB, max(GAIN_MIN_DB, value))


def read_needle_follow(path: Path) -> float:
    """How much of the cut the needles follow, from the file the core
    writes; half when it is missing or unreadable, and held to 0-1."""
    try:
        value = float(path.read_text().strip())
    except (OSError, ValueError):
        return NEEDLE_VOLUME_TRACKING
    if not math.isfinite(value):
        return NEEDLE_VOLUME_TRACKING
    return min(1.0, max(0.0, value))


def publish_needle_follow(choice: str | None, path: Path = NEEDLE_FOLLOW_PATH) -> None:
    """Leave the Needles row's choice where the meter service reads it, as
    the fraction it means. An unknown choice is the default, half."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{NEEDLE_FOLLOW.get(choice or '', NEEDLE_VOLUME_TRACKING):.2f}\n")
    except OSError as exc:
        logger.debug("meters: cannot publish how the needles follow: %s", exc)


def publish_gain(db: float, path: Path = METER_GAIN_PATH) -> None:
    """Leave the Gain row's value where the meter service reads it. Best
    effort: a meter that cannot read it shows no gain."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{float(db):.2f}\n")
    except (OSError, ValueError) as exc:
        logger.debug("meters: cannot publish the gain: %s", exc)


def attenuate(levels: Levels, db: float, gain_db: float = 0.0,
              needle_tracking: float = NEEDLE_VOLUME_TRACKING,
              bar_tracking: float = BAR_VOLUME_TRACKING) -> Levels:
    """`levels` as they would be after the device's own volume control, and
    the Gain row.

    **The meter tap is upstream of it.** `pcm.output` is a `type meter` over
    the card, and the volume is applied afterwards, so the needles and the
    bars show the recording rather than what is coming out of the speakers
    ([ADR-0057](../../../docs/decisions/0057-the-meters-follow-the-volume.md)).
    George, 2026-09-23: *"Shouldn't the vu meters and spectrum amplitude be
    based on volume?"*

    **The needles follow half the cut and the bars all of it** (ADR-0146);
    `needle_tracking` and `bar_tracking` say how much. At 1.0 each is the
    physically exact thing.

    **`gain_db` is then added to both** (the Gain row, ADR-0146): +6 dB
    doubles a needle and lifts a bar 6 points. Past the top is drawn at the
    top.

    **The two scales are different kinds of number.** peppyalsa's meter
    level is linear amplitude, so this is a multiplication. Its spectrum is
    logarithmic - `100·log10(magnitude)/4.82`, a unit being 0.963 dB - so it
    is a subtraction. Treating them alike would put the bars in the wrong
    place at every volume but full.

    **Nothing to do at 0 dB with no gain**, which is also what fixed output
    looks like - there the device is not attenuating, so the meters show the
    source and no special case is needed to arrange it.
    """
    db = max(0.0, db)
    if db == 0 and gain_db == 0:
        return levels
    needle_db = db * needle_tracking - gain_db
    bar_db = db * bar_tracking - gain_db
    scale = 10 ** (-needle_db / 20)
    shift = bar_db * 100 / SPECTRUM_DB_FULL_SCALE

    def needle(v: int) -> int:
        return min(METER_TOP, max(0, round(v * scale)))

    return Levels(
        needle(levels.left),
        needle(levels.right),
        # A bar at 0 is silence, which no gain lifts.
        tuple(min(METER_TOP, max(0, round(b - shift))) if b > 0 else 0 for b in levels.bands),
    )


def read_declared_size(path: str) -> int | None:
    """`size` from the spectrum engine's `[current]` section, or None."""
    try:
        parser = configparser.ConfigParser(strict=False)
        parser.read(path)
        return parser.getint("current", "size")
    except (configparser.Error, ValueError, OSError):
        return None


def resample(bands: tuple[int, ...], want: int | None) -> tuple[int, ...]:
    """`bands` folded down to `want` values, by taking each group's peak.

    **Why this exists at all.** peppyalsa measures 30 bands; a skin draws as
    many bars as its artwork has room for, which is 20 to 22
    ([Finding 049](../../../docs/findings/049-the-spectrum-draws-more-bars-than-it-has-room-for.md)).
    A FIFO carries bytes, not messages, and PeppySpectrum reads `4 * size`
    of them at a time - so a 120-byte record read 88 bytes at a time makes
    every bar show a different band from one refresh to the next
    ([Finding 051](../../../docs/findings/051-the-spectrum-pipe-and-the-bars-must-agree.md)).
    The frame that goes down the pipe has to be the frame the reader expects.

    **The peak of each group, not the mean.** A bar on a spectrum display
    stands for the loudest thing in its range; averaging would pull every
    doubled band down and make the display quieter than the music.

    **Never upward.** Asked for more values than there are measurements this
    returns what it has: the pipe would then disagree with the reader again,
    which is bad, but inventing bands is worse and it cannot happen - the
    count is capped at the band count where it is computed.
    """
    have = len(bands)
    if not want or want == have or want > have or want < 1:
        return bands
    return tuple(max(bands[(i * have) // want : ((i + 1) * have) // want]) for i in range(want))


class FifoPassthrough:
    """ADR-0011's compatibility transport, and how our own PeppyMeter is fed:
    its `data.source type = pipe` points here, not at peppyalsa.

    Opening a FIFO for writing blocks until a reader arrives, so this opens
    non-blocking and simply has nowhere to write until PeppyMeter starts.
    """

    def __init__(
        self,
        meter_path: str,
        spectrum_path: str,
        spectrum_consumer_config: str | None = None,
    ) -> None:
        self._paths = {"meter": meter_path, "spectrum": spectrum_path}
        self._fds: dict[str, int | None] = {"meter": None, "spectrum": None}
        self._consumer_config = spectrum_consumer_config
        self._config_seen: tuple[int, int] | None = None
        self._declared: int | None = None
        for path in self._paths.values():
            self._make(path)

    @staticmethod
    def _make(path: str) -> None:
        try:
            os.mkfifo(path, 0o644)
        except FileExistsError:
            pass
        except OSError as exc:
            logger.warning("meters: cannot create %s: %s", path, exc)

    def _fd(self, which: str) -> int | None:
        if self._fds[which] is None:
            try:
                self._fds[which] = os.open(self._paths[which], os.O_WRONLY | os.O_NONBLOCK)
            except OSError:
                return None  # no reader yet; normal
        return self._fds[which]

    def declared_bands(self) -> int | None:
        """How many bars the spectrum engine is about to draw, from its own
        config file. Re-read only when the file changes - the driver rewrites
        it on every skin change, and this is polled at the frame rate."""
        if not self._consumer_config:
            return None
        try:
            stat = os.stat(self._consumer_config)
        except OSError:
            return None
        key = (stat.st_mtime_ns, stat.st_size)
        if key != self._config_seen:
            self._config_seen = key
            self._declared = read_declared_size(self._consumer_config)
            logger.info("meters: the spectrum engine declares %s bars", self._declared)
        return self._declared

    def publish(self, levels: Levels) -> None:
        self._write("meter", struct.pack("<HH", levels.left, levels.right))
        bands = resample(levels.bands, self.declared_bands())
        self._write("spectrum", struct.pack(f"<{len(bands)}I", *bands))

    def _write(self, which: str, payload: bytes) -> None:
        fd = self._fd(which)
        if fd is None:
            return
        try:
            os.write(fd, payload)
        except BlockingIOError:
            # The reader is behind. Dropping this frame is correct: the next
            # one is truer than a queued stale one.
            pass
        except OSError as exc:
            logger.info("meters: %s reader went away (%s)", which, exc)
            os.close(fd)
            self._fds[which] = None

    def close(self) -> None:
        for which, fd in self._fds.items():
            if fd is not None:
                os.close(fd)
            self._fds[which] = None
