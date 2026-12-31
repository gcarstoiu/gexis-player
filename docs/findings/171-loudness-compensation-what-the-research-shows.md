# Finding 171 — Loudness compensation: what the research shows, and the player's filter beside it

**Date:** 2026-12-31. Follows [ADR-0197](../decisions/0197-balance-and-a-fuller-equaliser.md)
(G5, G8, G12: loudness's filter, start and strength) and
[Finding 169](169-balance-and-a-fuller-equaliser-measured.md).

## Scope

- **Desk research and arithmetic only.** Nothing run on a player, nothing
  judged by ear.
- **Computed:** ISO 226:2023's formula (1) with its table 1, from the
  standard's published preview (20 Hz-8 kHz; the 10 and 12.5 kHz rows are not
  readable there); the player's filter from CamillaDSP 4.1.3's
  `loudness.rs` and `biquad.rs` (shelves at 70 Hz and 3.5 kHz, 12 dB an
  octave, the treble 4/7 of the bass), at 192 kHz.
- **Read at the source** unless marked otherwise.
- **Not read:** Holman and Kampmann, *Loudness Compensation: Use and Abuse*
  (JAES, 1978) - the AES page refused; a search excerpt says most loudness
  controls of the time overcompensate. Robinson and Dadson (1956) and Suzuki
  and Takeshima (2004) beyond the latter's abstract.

## Results

1. **The effect is well established, in the bass.** To keep the balance music
   has at 80 dB, a pure tone needs this much more than 1 kHz does:

   | Hz | 10 dB lower | 20 dB lower | 30 dB lower | 40 dB lower |
   |---|---|---|---|---|
   | 31.5 | 4.7 | 9.4 | 14.0 | 18.5 |
   | 63 | 3.7 | 7.5 | 11.1 | 14.6 |
   | 125 | 2.7 | 5.3 | 7.9 | 10.4 |
   | 250 | 1.6 | 3.1 | 4.6 | 6.0 |
   | 500 | 0.6 | 1.2 | 1.8 | 2.3 |
   | 4000 | −0.4 | −0.8 | −1.2 | −1.7 |
   | 8000 | 0.1 | 0.2 | 0.2 | 0.3 |

2. **The contours give no reason for a treble boost** between 1 and 8 kHz: the
   need stays within 2 dB of zero, and mostly below it, down to 40 dB lower.
3. **The player's filter against the need, 20 dB lower, fully in** (dB):

   | Hz | Need | Strength 7 (default) | Strength 14 |
   |---|---|---|---|
   | 31.5 | 9.4 | 6.7 | 13.2 |
   | 50 | 8.1 | 5.5 | 10.6 |
   | 100 | 6.0 | 1.4 | 3.2 |
   | 200 | 3.8 | 0.1 | 0.3 |
   | 5000 | −0.8 | 3.2 | 6.4 |

   The default is gentler than the contours in the deep bass, does almost
   nothing at 100-500 Hz, where the need is still 1-6 dB, and lifts the treble,
   which they do not ask for. No strength closes the gap at 100-500 Hz: the
   shelf's corner is fixed in 4.1.3 (v5 has `low_freq`, `high_freq`).
4. **A broader bass shelf fits better.** Fierro, Rämö and Välimäki (2019) fit
   the 2003 contours to within 1 dB below 1 kHz with one first-order low shelf
   at 122 Hz and no treble filter. Volumio's FusionDSP also has a first-order
   shelf, at 120 Hz, but adds treble (0.281 of the bass, from 10.6 kHz).
5. **Two listening tests, both small, both on headphones, both about matching
   the louder version's balance, not preference:**
   - Fierro et al. (2019): 18 experienced listeners, 11 kept after a
     consistency check, three songs, 0-40 dB lower than about 80 dB. The bass
     they set has its median close to the contours' at every level, the
     spread growing at 40 and 50 dB.
   - Einarsson (master's thesis, Maryland, 2003): his own multi-band system,
     five pieces, 80 dB against 100 dB, blind; the number of listeners not
     given. 60 % found the compensated version closer to the original, 26 %
     no difference, 14 % the plain one. A first test, asking which sounded
     better, was dropped: taste in bass outweighed the effect.
   - None found on loudspeakers in a room, on a treble boost, or on what
     listeners keep switched on.
6. **The standard is about pure tones** in a free field, listeners aged 18 to
   25; it says it may be less valid for broad-band sound. Its data typically
   spread by 5-6 dB (Suzuki et al., 2024). The 2023 edition is within 0.6 dB
   of 2003's. The 1961 one, on Robinson and Dadson, was off by more than
   10 dB below 1 kHz.
7. **Nobody's knob knows the level.** RME gives that as the reason old
   loudness controls failed and lets the owner set the point; Yamaha has the
   owner set the loudest usual volume first; Audyssey measures the room and
   offers 0, 5, 10 and 15 dB offsets for how loud the material was mixed;
   moOde ships fixed values (−6 dB, 6 dB bass, 3 dB treble). ADR-0197's G8
   (a start set at the loudest usual volume) is the same answer.

## What it means for the player

- G8's start setting is supported. The default strength is on the careful side
  in the deep bass.
- **For a decision, nothing changed:** the treble's 4/7 has no support in the
  contours, and a broader shelf (a first-order one near 120 Hz) would follow
  them better than CamillaDSP 4.1.3's Loudness filter. Either changes how
  loudness sounds, so both are George's.

**How the filter was chosen.** Phase 42 took CamillaDSP's own Loudness filter
because it follows the volume by itself; it copies RME's, whose two shelves
sit at 70 Hz and 3.5 kHz. ADR-0197 C7 set 7 dB and 4 dB for tuning by ear. The
curves were not compared then, and that was not put to George. The research
notes of 2026-12-13 did record that FusionDSP builds its own on ISO 226:2003.

**A filter that follows the curves (computed, 2026-12-31):** one first-order
low shelf at 150 Hz, no treble filter, raised by 0.475 dB for each dB the
volume is below the start (9.5 dB at 20 dB lower). Largest error against the
need, 31.5 Hz-1 kHz: 0.2 dB at 5 dB lower, 0.3 at 10, 0.5 at 20, 0.6 at 30
and 0.9 at 40 (corrected: this said 0.4 at 20). CamillaDSP 4.1.3 has the
shelf, but not one that follows the volume, so the core sets its gain.
5.0, a beta (beta 3, 2026-12-07), lets the Loudness filter's corners be set.

**Moved with the volume (measured, 2026-12-31).** CamillaDSP 4.1.3 (upstream's
x86-64 build) on the development computer, standard input to a file at the
stream's pace, twelve bands in the stage, a tone at 50, 100 or 1000 Hz at
44.1 kHz and at 100 Hz at 192 kHz. The highest left above 1 kHz (3 kHz for
the 1 kHz tone), against the tone, over the four; the filter in use at its
default strength:

| Volume moved by | The shelf | The filter in use |
|---|---|---|
| Not moved | −70 dB | −70 dB |
| 0.5 dB every 30 ms, 0-40 dB and back | −52 dB | −36 dB |
| 2 dB at once | −46 dB | −25 dB |
| 10 dB at once | −30 dB | −10 dB |
| 20 dB at once, sent as 1 dB of gain every 30 ms | −43 dB | - |

**Through the core's own engine** (branch `loudness-curves`, the same day): the
volume from the start to 35 dB lower and back by 0.5 dB, then jumps of 10, 20
and 40 dB: −54 dB (50 Hz), −50 dB (100 Hz at 192 kHz), −66 dB (1 kHz); nothing
clipped with the tone at −1 dBFS. For scale, Finding 169 took a band's 2 dB
jump, −43 dB below its tone, as clean.

Not tested: a player, music, any judgement by ear. The filter in use is
switched out at its start, so its figures include crossing it.

**Texts to correct with it:** the manual, the FAQ and the setting's note say
the ear needs more treble too, or promise it.

## Sources

- ISO 226:2023, preview: https://cdn.standards.iteh.ai/samples/83117/7d18fe0f9ae04beaa6f5567980201e7f/ISO-PRF-226.pdf
- Suzuki, Takeshima, Kurakata (2024): https://www.jstage.jst.go.jp/article/ast/45/1/45_e23.66/_article/-char/en
- Suzuki, Takeshima (2004), abstract: https://pubmed.ncbi.nlm.nih.gov/15376658/
- Fletcher, Munson (1933): https://archive.org/details/bstj12-4-377
- Fierro, Rämö, Välimäki (2019): https://doi.org/10.5281/zenodo.3249288
- Einarsson (2003): https://drum.lib.umd.edu/bitstreams/642fde0d-04e7-40a9-b96f-271a322002d2/download
- RME ADI-2 DAC manual v1.8, 8.5: https://rme-audio.de/downloads/adi2dac_e.pdf
- Yamaha R-N800A: https://manual.yamaha.com/av/22/rn800a/en-US/8393126795.html
- Denon, Audyssey: https://manuals.denon.com/AVRS770H/NA/en/GFNFSYphwaueoj.php
- CamillaDSP 4.1.3: https://github.com/HEnquist/camilladsp/blob/v4.1.3/README.md#loudness
- moOde r1038 `V4-Loudness.yml`; FusionDSP 3.2.1 `fusion/index.js` (copies read 2026-12-13)
