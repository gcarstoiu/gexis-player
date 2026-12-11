"""ADR-0195: the meter service reads evotap's ring, laid out as the
contract at the pinned release says (`crates/tap/src/ring.rs`, version 2).
The levels below are what evotap 0.1.2 published for a 1 kHz tone at
-6 dB, the right channel half the left (R2D2, 2026-12-09): peak 0.50 and
0.25, the energy in the bands around 1 kHz."""
from __future__ import annotations

import struct

from gexis_core import meters

BINS = 8
SLOTS = 4
SLOT = 40 + BINS * 2 * 4 * 2 + 8 + 4 + 4  # spectrum and hold, tail, flags, pad


def _ring(path, seq, written_ns, peaks=(0.5, 0.25), bank=None, torn=False):
    bank = bank or [[0.0] * 3 + [1.0, 0.25] + [0.0] * 3] * 2
    header = bytearray(meters.RING_HEADER)
    header[:8] = meters.RING_MAGIC
    struct.pack_into("<8I", header, 8, meters.RING_VERSION, meters.RING_HEADER, 44100, 2, 8192,
                     BINS, SLOTS, SLOT)
    struct.pack_into("<QQ", header, 48, seq, written_ns)
    body = bytearray(SLOTS * SLOT)
    at = (seq % SLOTS) * SLOT
    struct.pack_into("<QQQ", body, at, seq, written_ns, 4096)
    struct.pack_into("<2f2f", body, at + 24, *peaks, 0.35, 0.17)
    for ch in range(2):
        struct.pack_into(f"<{BINS}f", body, at + 40 + ch * BINS * 4, *bank[ch])
    struct.pack_into("<Q", body, at + 40 + BINS * 2 * 4 * 2, seq + 1 if torn else seq)
    path.write_bytes(bytes(header) + bytes(body))


def test_the_tone_reads_as_the_pipes_did(tmp_path):
    _ring(tmp_path / "evometer.gexis.100.0", seq=7, written_ns=5_000_000_000)
    source = meters.RingSource(tmp_path, bands=4, clock_ns=lambda: 5_100_000_000)
    levels = source.read()
    assert (levels.left, levels.right) == (50, 25)
    # Eight bins in four bands: the full-scale bin's band at the top, the
    # quiet ones at the bottom.
    assert levels.bands[1] == 100 and levels.bands[0] == 0 and levels.bands[3] == 0


def test_a_ring_gone_quiet_or_torn_reads_as_nothing_new(tmp_path):
    ring = tmp_path / "evometer.gexis.100.0"
    _ring(ring, seq=7, written_ns=1_000_000_000)
    stale = meters.RingSource(tmp_path, bands=4, clock_ns=lambda: 9_000_000_000)
    assert stale.read() == meters.Levels(0, 0, (0, 0, 0, 0))

    _ring(ring, seq=7, written_ns=5_000_000_000, torn=True)
    torn = meters.RingSource(tmp_path, bands=4, clock_ns=lambda: 5_100_000_000)
    assert torn.latest() is None


def test_another_tag_or_layout_is_not_read(tmp_path):
    _ring(tmp_path / "evometer.other.100.0", seq=7, written_ns=5_000_000_000)
    bad = tmp_path / "evometer.gexis.101.0"
    _ring(bad, seq=7, written_ns=5_000_000_000)
    data = bytearray(bad.read_bytes())
    struct.pack_into("<I", data, 8, 3)  # a version this reader does not know
    bad.write_bytes(bytes(data))
    source = meters.RingSource(tmp_path, bands=4, clock_ns=lambda: 5_100_000_000)
    assert source.latest() is None
