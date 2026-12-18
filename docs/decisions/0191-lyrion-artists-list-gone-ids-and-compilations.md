# ADR-0191 — Lyrion's library: album artists under the one artists list, ids that have gone, compilations on an artist's page

**Status:** **Accepted** 2026-12-03 (George decided D1-D2; C1-C8
Claude's). Built 2026-12-04 on `fix-lyrion-gone-ids` (C3-C6) and
`fix-lyrion-artists` (D1-D2, C1-C2, C7-C8, B1-B4); not yet seen by George.
**Date:** 2026-12-03
**Raised by:** a check of a Lyrion server on 2026-12-02, diagnosed in
[Finding 165](../findings/165-lyrion-9-1-1-artists-list-unknown-ids-and-compilations.md)
**Amends:** [0038](0038-library-and-radio-on-the-panel.md) §1 (what
Artists lists), §1a (the discography's groups) and §5 (what the panel is
told when Lyrion refuses); [0118](0118-lyrion-s-own-menus.md)
(Extended navigation's handles after a rescan)

## Context

Finding 165 found three ways the core's library queries go wrong against
Lyrion 9.1.1:

1. With Lyrion's *one list of artists* setting on, Album Artists loses the
   artists filed with no album-artist tag, and Various Artists.
2. Play or Shuffle on an album, artist, track or playlist id that a rescan
   took away stops the music and empties the queue (Lyrion clears before it
   looks), then Lyrion closes the connection without a reply, and the panel
   says Lyrion is unreachable.
3. An artist's page lists compilations they only have a track on, among
   their own albums, and takes those albums' genres into the artist's genre
   tags.

1 and 3 come from the queries the core sends; 2 is Lyrion's bug, which the
core can only avoid.

## Decision

### Decided by George (2026-12-03)

- **D1 — Album Artists stays album artists.** With the one list on, the
  panel lists album artists as it does with it off, Various Artists
  included; artist pages as with it off. Over following Lyrion's one list,
  whose content changes with the roles ticked into it in Lyrion. Keeps
  ADR-0038 §1, *Artists* meaning album artists.
- **D2 — Compilations an artist only appears on are a group of their own**
  on the artist's page, after the artist's own albums, as Lyrion's own
  artist page does (ADR-0038 §1a); over leaving them out. In Browse's
  middle pane, which has no groups, they come after the own albums. An
  artist's own compilation (they are its album artist, a best-of) stays
  with their albums. The artist's genre tags come from their own albums
  only.

### Claude's

- **C1** — The core reads `pref useUnifiedArtistsList ?` with its
  once-a-minute `serverstatus` check and drops its cache when the value
  changes (`lastscan` does not change with it).
- **C2** — List off: `role_id:ALBUMARTIST`, as today (`ALBUMARTIST,ARTIST`
  would let in an artist found only on compilations). List on:
  `role_id:ALBUMARTIST,ARTIST` in the six queries that send a role, and
  Various Artists added from `artists 0 1` where the list off has it.
- **C3** — Before a play, a shuffle, an add or an insert by id, the core
  looks the id up (`titles 0 0 <kind>_id:<id>`, `playlists tracks 0 0
  playlist_id:<id>`); a count of 0 is *not found* (404) and nothing else
  is sent - not the load, not `playlist shuffle`. About 1-2 ms more per
  press. The panel says *<item> is no longer in the library*, in place of
  *Lyrion unreachable*: the 404 carries `gone`, set only by the lookup, so
  other 404s keep their own words. George sees the words in the preview.
- **C4** — A connection Lyrion closes without a reply is an error of its
  own (`LibraryRefused`, a kind of `LibraryUnavailable`). A refused load
  is looked up again: gone is *not found*, otherwise the refusal stands. A
  load is never retried.
- **C5** — A call that times out says so in its error, instead of an empty
  reason.
- **C6** — Extended navigation (ADR-0118): the same lookup before a
  `playlistcontrol` that carries a plain album, artist, track or playlist
  id, a stale one being *not found* with `gone`. **Changed while building
  (2026-12-04):** its handles are kept across a rescan, not dropped - the
  lookup already stops a load of an id that has gone, and dropping them
  would turn every tap on a page already open into an error.
- **C7** — An artist's albums are asked for with the compilation flag and
  the artist's roles (`tags:...wR`). A flagged album where the artist is not
  album artist gets the release type `COMPILATION`, and that group comes
  last whatever its years.
- **C8** — Genre tags from the artist's own albums: `genres 0 50
  album_id:<id>` for each, at once, cached as the rest; *No Genre* still
  dropped.

### Decided while building (Claude's, 2026-12-04; George sees them in the preview)

- **B1** — The group's heading is `COMPILATION`, drawn as the other release
  types Lyrion gives (`ALBUM`, `EP`), not *Compilations*.
- **B2** — With the one list on, Various Artists comes first, under `#`,
  where Lyrion's own list puts it; with it off it stays under V. The panel
  shows the same artists either way (7 and 7 on the made-up library).
- **B3** — The artist page's album count still counts the compilations
  they only appear on: they are cards on that page.
- **B4** — A compilation with no album artist goes to the group even when
  it is one artist's best-of, as Lyrion does; only one naming the artist as
  its album artist stays with their albums.
- **Not covered:** with the one list on, the home strip's most played and
  recently played artists lack Various Artists (6 against 7): Lyrion gives
  no way to place it by plays.
- **Checked** against Lyrion 9.1.1 in a container, the made-up library, the
  list off and on: switching it needs no rescan, the change shows at the
  next minute's check.

## Rejected

- **Following Lyrion's one list (D1's other option).** Composers,
  conductors or track artists would join the panel's artists once ticked in
  Lyrion, and artist pages would need another query.
- **Leaving compilations off an artist's page (D2's other option).**
- **Retrying a refused load.** A load that failed has already emptied the
  queue; a second one would do it again.
- **`titles ... tags:G` for the genres.** It joins genres with a comma, so
  a genre with a comma in its name would split.

## Consequences

- No 502 for an id that has gone; a stale page's Play or Shuffle leaves the
  queue and shuffle as they were.
- The 10 s seen on 2 December is not explained (Finding 165); C5 at least
  names a timeout if one happens again.
- Built on its own branches from `next`: the lookup (C3-C6) alone, D1 and
  D2 together (D1's fix brings bug 3 back with the list on). Both shown in
  the preview with Phase 37.
- Public documents: the manual's artist page (the Compilations group); the
  technical guide's library section.

## Amended 2026-12-18: a rescan reaches the panel (C9-C11)

Found by George on a test player with 1.23.0's preview: on Home's row,
albums Lyrion had lately added did nothing when tapped; older ones opened.
A scan of Lyrion's (not a full one) had given those albums new ids and kept
the others'. The panel still held the row it had read before the scan, and
the core answered each tap *not found*; the panel only logged it. Opening
another page and Home again read the row anew. 1.22.1 has the same gap: the
core drops its cache when `lastscan` changes (ADR-0038 §6), but it looks
only when a screen reads, and nothing tells the panel.

- **C9** — While Lyrion is on, the core reads `serverstatus` once a minute
  by itself, not only when a screen reads. When `lastscan` settles on a new
  value, or the one-list setting changes (C1), it raises `library_revision`
  on `/state`. Not for the first value it reads after starting: the panel
  reads everything then anyway.
- **C10** — On a new `library_revision` the panel reads Home's counts and
  row again, and forgets the artist and playlist lists and the artist
  photos it remembered, all keyed by ids.
- **C11** — An album opened from Home's row or an artist's page (both
  layouts) that answers *not found* is taken as the same sign: the panel forgets as in C10, then
  looks for the album by its title and artist, in the new row, then among
  the artist's albums, and opens it under its new id. Found nowhere, it
  says *<title> is no longer in the library* (C3's words). The core, on
  an album it does not find, reads `serverstatus` at once rather than
  within the minute, so what the panel reads next is from after the scan;
  the id that failed is never taken as the answer, and Lyrion unreachable
  keeps its own words.

Built on `fix-library-rescan`.
