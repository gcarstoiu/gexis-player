# Finding 165 — Lyrion 9.1.1 against the library's queries: the one artists list hides album artists, an unknown id empties the queue and closes the connection, compilations reach artist pages

**Date:** 2026-12-03. **For:** ADR-0038 (the library on the panel) and
ADR-0118 (Lyrion's own menus); the decisions are ADR-0191. Three behaviours
seen while checking a Lyrion server on 2 December, each reproduced and
traced to Lyrion's source.

## Scope

- **Server:** Lyrion Music Server 9.1.1, the community Docker image
  (x86-64), in a container on R2D2 reachable from R2D2 only; its source
  read at the same version.
- **Player:** Squeezelite in a second container, its output discarded.
- **Library:** made up for the test - nine albums: three artists, one with
  no album-artist tag, one sampler of several artists tagged as a
  compilation, one album as a FLAC with an embedded CUE sheet. Full rescans
  only.
- **Core:** `next` at e77cc0c9, its `LmsLibrary` and Extended navigation's
  `menus` driven by scripts; raw JSON-RPC beside it.
- **Not covered:** a real library; a Raspberry Pi (the arm64 build); other
  Lyrion versions; an incremental scan's ids; a player's virtual library;
  Lyrion's settings other than the one list (various-artists detection off,
  user-defined roles, grouping releases by type); the Material skin's own
  settings.

## 1. The one artists list hides album artists

With Lyrion's *one list of artists* setting on (`useUnifiedArtistsList`
1), the core's Album Artists fell from 7 to 5: the artist with no
album-artist tag and Various Artists went, and the CUE album (no
album-artist tag) left its artist's page. Off, all 7.

**Cause.** An artist on an album with no ALBUMARTIST tag is filed with the
role ARTIST. `role_id:ALBUMARTIST` takes ARTIST in too only while the one
list is off (`Slim/Control/Queries.pm`, the artists and albums queries); on,
it also drops compilations, and Lyrion's own Various Artists row is skipped
whenever a role is given. Lyrion's own menus never send this: with the list
on they hide Album Artists and list artists with no role. The core sends
`role_id:ALBUMARTIST` in six places (`library.py`: counts, recently played,
album titles, the artwork sweep, the artist list, an artist's albums).

**Measured fix.** `role_id:ALBUMARTIST,ARTIST` while the list is on, and
Various Artists read from `artists 0 1` (its first row when compilations
exist): 7 artists in both states. Sending `ALBUMARTIST,ARTIST` with the list
off is not the same as today: it lets an artist found only on compilations
in (8).

## 2. An unknown id empties the queue, then the connection closes

`playlistcontrol cmd:load album_id:<id>` with an id a rescan took away:
Lyrion **stops the music and empties the queue**, then fails on the missing
album (`Can't call method "title" on an undefined value`) and **closes the
connection without a reply** within 1-5 ms. `cmd:add` and `cmd:insert`
close the same way but leave the queue; `artist_id` the same. Unknown
`track_id` and `playlist_id` get a normal reply with a count of 0, but a
load of them empties the queue as well. Lookups (`titles 0 0
album_id:<id>`, `albums`, `artists`, `playlists tracks`) answer a count of
0 for every kind.

**Cause.** `Slim/Control/Commands.pm` stops and clears the queue before the
lookup, then uses the lookup unchecked; the JSON-RPC handler answers any
failed request by closing the socket. Lyrion's bug (clearing first, the
crash) and Lyrion's design (closing).

**Through the core:** the close becomes `LibraryUnavailable("Server
disconnected")` in 2 ms, then a 502 and the panel's *Lyrion unreachable*.
Play and Shuffle send `playlist shuffle` first, so shuffle may change too.
Extended navigation does the same with its handles, which are never dropped
after a rescan. The core's comment that Lyrion answers an unknown id with
no count was never measured (Finding 029 has no unknown-id case).

**No 10 s hang** in more than 30 failing calls. A hang simulated against
the core ended at the session's 10 s with an error that has no reason;
other reads went on meanwhile (under 10 ms each). What made the
2 December check wait 10 s is not established.

**Measured fix.** A lookup before anything is sent (`titles 0 0
<kind>_id:<id>`, `playlists tracks 0 0 playlist_id:<id>`), and a not-found
on a count of 0: the queue kept its 3 tracks and shuffle was unchanged, for
1-2 ms more per press.

## 3. An artist's page lists compilations they only appear on

An artist with one track on the sampler: their page lists the sampler as
an ALBUM among their own, first because it was the newest, and their
genre tags take the sampler's genre. With the list on it is hidden today,
and comes back with section 1's fix.

**Cause.** Track artists on a compilation keep the role ARTIST, on purpose
in Lyrion; `albums artist_id:<id> role_id:ALBUMARTIST` matches ARTIST too,
with no compilation filter; `genres artist_id:<id>` counts every track in
any role. Lyrion's own artist page puts compilation-flagged albums in a
group of their own. The core never asks for the compilation flag (`w`) or
the artist's roles on the album (`R`).

**Measured fix.** With `w` and `R`, the sampler comes back flagged and with
the artist as track artist only (role 1), their own albums unflagged with
album artist (5): the sampler grouped as a compilation, their albums
unchanged, genre tags from their own albums only (`genres 0 50
album_id:<id>` per album; `titles ... tags:G` would split a genre holding
a comma). Various Artists' own page unchanged.
