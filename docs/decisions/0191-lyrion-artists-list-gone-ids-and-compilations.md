# ADR-0191 — Lyrion's library: album artists under the one artists list, ids that have gone, compilations on an artist's page

**Status:** **Accepted** 2026-12-03 (George decided D1-D2; C1-C8
Claude's). Not built.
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
