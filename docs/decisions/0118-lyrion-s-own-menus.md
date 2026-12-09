# ADR-0118 — Lyrion's own menus, plugins included

**Status:** **Accepted** - 2026-10-05, George answered A-I (below,
*Decided*); the measurements below confirm the mechanism and do not reopen
the decisions. Drafted 2026-10-04 ahead of Phase 13f.
**Builds on:** [ADR-0030](0030-library-typed-radio-slimbrowse.md) (radio: the SlimBrowse walk, by
handle), [ADR-0028](0028-ui-serving-and-command-channel.md) (the API is open to the LAN by
decision), [ADR-0106](0106-plugins-you-install-and-update.md) (what a plugin
is today), [ADR-0022](0022-settings.md) (every setting inventoried). On
[Finding 110](../findings/110-what-lyrion-s-own-menus-hold.md).
**Phase:** 13f (`docs/DEVELOPMENT.md`).
**Amended by:** [ADR-0191](0191-lyrion-artists-list-gone-ids-and-compilations.md)
(2026-12-03, C6) — an album, artist, track or playlist id looked up before a load.
**Amended 2026-12-08** (Phase 40, George, K-U below): brought up to the
player's design as it is now - Radio's rows, lists and search; one set of
row actions with More, the library's included; portraits; Simple stays the
default.

## Context

George, 2026-10-04: *"can we make a plugin which extends the lyrion server
navigation. Basically have everything that lyrion has as navigation items,
including plugins."*

The panel's music screens are our own: Browse, Artists, Playlists, New
Music, each a query we chose, and Radio - the one place the panel walks
Lyrion's own menu tree (SlimBrowse, what iPeng and Material draw). The core
walks it and hands the panel an opaque **handle** per item; the panel never
sends a Lyrion command (ADR-0030). Everything Lyrion's plugins offer - the
streaming services, Radio Paradise, YouTube - lives in that same tree under
**My Apps**, and is out of reach today.

### What the tree holds (Finding 110)

- **The home menu:** 44 items on George's server - My Music (13), Radio
  (11), Favourites, My Apps, Search - and, **in the same tree, the player's
  own settings** (name, sleep, alarms, sync, crossfade, fixed volume…) and
  **Turn Off**.
- **My Apps**, with Qobuz, Spotty, YouTube, Radio Paradise and Sounds &
  Effects installed: lists of up to 200 albums and playlists; search as the
  front door of the streaming apps (YouTube: 11 of 15 entries); Spotty's
  **Transfer Playback**, which moves playback between devices.
- **The kinds of item:** folders (`go`, `link`, `outline`, `redirect`,
  `url`); playables (`audio`, `itemplay`); **playable containers**
  (`playlist`: open, or play / add whole); text; search inputs; one-off
  actions (`do`); context menus (`more`) on nearly every list; preset
  assignments (`set-preset-N`).

## Proposal (a starting point)

1. **Widen Radio's walker into a general one.** It enters at Lyrion's home
   menu instead of `radios`, keeps the handle model - the panel still never
   sends a command - and keeps ADR-0030's rule that an item's *resolved*
   command decides what it is (Finding 029: a station's inherited action
   plays).
2. **One generic list screen,** on the standard and bar families, drawing
   the kinds above with Lyrion's own icons: open, play, add, play next;
   two-line entries; a search box where an item asks for text.
3. **Reached from a tile of its own** - *Lyrion*, or *More* - beside our
   screens, which stay as they are.
4. **Built in, behind a setting**, rather than a new kind of plugin: ours
   run software (renderers, services) and none adds navigation.
5. **Whole branches left out by construction**, as Radio leaves out what it
   does not walk: the player's settings, Turn Off, alarms, sync.

## Decided (George, 2026-10-05)

- **A. More tiles on the home screen**, in this order: **My Music** (Lyrion's)
  before Browse; Browse, Artists, Playlists as today; **Favourites** after
  Playlists; Radio as today; **Apps** before Settings. A top-level category
  an app adds to Lyrion's home menu later gets a tile of its own, **just
  before Apps**.
- **B. Built in, behind a setting**: **Extended navigation**, in the Lyrion
  client's settings, **off by default** (ADR-0022's inventory, appended on
  his confirmation). Off, the home screen is as today.
- **C. Everything but the player's settings** - Alarm Clock, Synchronise,
  Turn Off and the rest of Lyrion's settings branches stay out. From My Music,
  **Album Artists and Playlists are left out**, since our own Artists and
  Playlists cover them; the rest of My Music stays (Music Folder, Genres,
  Years, Composers, Compilations, New Music, Albums, All Artists, Library
  Views, Remote Music Libraries, its Search).
- **D. Open, play, add to queue and play next only.** What is left for later
  is recorded below (*Not in this iteration*).
- **E. Search** is where Lyrion's search item is; text comes from the
  phone's keyboard (ADR-0121); past searches are not remembered.
- **F. Our Radio screen stays as it is.**
- **No TIDAL or Deezer**: neither is to be measured or supported for now.
- **The player's own style** (George): every new tile has an icon and a
  colour, as Browse, Artists, Playlists and Radio do; the lists look like
  ours, not Lyrion's.
- **A list or tiles switch** (George) on the screens this adds.

- **The home row scrolls** (George, 2026-10-05, asked when it was built):
  the cards keep their size, five in view and the next peeking at the
  edge; New Music keeps its height. Bars already scroll theirs.
- **My Music is every browse mode the server offers** (George, 2026-10-06:
  *"There are entries missing in My music"*; Finding 111's addendum): the
  player menu's 14 and Extended Browse Modes' others, 21 in all on his
  server, in five groups - Artists, Albums, Tracks, By category, More.
  **Disks and folders stays in** (*"Keep it in"*), though it browses the
  Lyrion server's own disks; **Playlists Folder is left out**, being our
  Playlists again (C). A mode its owner switched off stays off.
- **G. No tile for Lyrion's own top-level Search**: My Music's Search covers
  the library, and each app has its own.
- **H. The new tiles' icons and colours are drawn by Claude (Code)**, in the
  player's palette and icon style, and shown for review; George may replace
  any of them from Claude Design later (*"changing an icon or a tile is a
  smaller implementation than the navigation itself"*). A category an app
  adds later gets a generic icon and the next colour in turn.
- **I. The list / tiles switch** sits at the top right of each new screen,
  and **each list remembers its own choice on that device** - not a
  Settings row. Lists start as lists, albums and playlists as tiles.

- **J. Entries that write are hidden this iteration** (George, 2026-10-05:
  *"Not yet, next iteration"*). Finding 111 found one where context menus
  do not reach: Qobuz's *Add Release '…' to Qobuz favourites*, on an
  album's own page, opened like a folder (`qobuz items`) and writing to the
  account. **Told apart mechanically, not by its words**: its action
  carries `nextWindow: parent` - go back once it is done - where the
  page's folders carry none, and a station's play carries `nowPlaying`. A
  browse-command item whose action names any `nextWindow` but `nowPlaying`
  is an action, and is left out (read 2026-10-05 from the album page,
  without opening the entry).

### Claude Design's handover, 2026-10-06 (`design/source/13f/`)

The look is the designer's (`HANDOFF.md` there); its ten notes, answered
by George the same day:

- **Home cards at 200 px**, so the sixth peeks about 110 px (note 1).
- **No list / tiles switch** - *"it is better without the switch"* (note 2,
  reversing I): what an entry opens decides its shape - covers a grid,
  branches tinted rows or cards, tracks leaf rows.
- **Remote Music Libraries hidden with no entries, Library Views with one**
  (note 3).
- **One search field** for My Music's five searches, run together with
  kind chips; YouTube's searches the same way (note 4).
- **No artist portraits in lists** (note 5): *"let's see how it looks on
  device and then we can talk about it again. It is also a question of
  speed with several thousand portraits."*
- **A Radio Paradise mix opens to its qualities**, as drawn (note 9).
- **Row actions 48 px, labelled** (note 8); **the designer's copy** stands
  (note 10).
- **Top Tracks' "(189)" becomes "189 plays"** (note 5 of the handover).
- **The bars' letter strip is the one the bar Artists screen already has**
  (George: *"I just want to be consistent"*), not a new one (note 7).
- **Home's Artists becomes Album Artists** (George), so it is not taken for
  My Music's All Artists.

Found while reading it against the server: Lyrion gives **no letter
index** with a list, so the core builds one for artists, albums and genres
from their first letters (one query); other lists have no rail (note 6).
And **no list-level Play all or Shuffle** for lists such as Top Tracks: Play
all shows where the level was opened from something that plays whole (an
album, playlist, genre, folder); Shuffle is not offered.

### Not in this iteration (D)

- **Context menus** (`more`): add to favourites, go to the artist or album,
  an app's own extras - and the entries J hides, which belong with them.
- **Spotty's Transfer Playback**, which moves playback to another device.
- **Preset assignment** (`set-preset-N`), which rewrites a Squeezebox's
  buttons.
- **Remembered searches.**
- **One-off actions** (`do`) other than playing - none met so far is music.

## Phase 40: up to today's design (George, 2026-12-08)

Phase 40 set the menus as built against the player's design as it stood
on 2026-12-08 - Phase 31's Radio above all - on a mocked core with a
made-up tree (both families, Deep Teal and Bauhaus, the D-pad, text at
130 %). They were built as 13f drew them; what they lacked is what the
design gained since. George decided, from five mock-ups of the 10.1"
panel, one question at a time:

- **K. Lyrion's radio takes Radio's station row** (Phase 31's
  `StationRow`): the station's logo, a line of detail (what it plays now,
  as Lyrion gives it), select to play; its folders become branch rows,
  leaving screens.md §8's look. **The heart** shows on a Lyrion station
  wherever Lyrion gives its stream address, and saves it to the player's
  own Radio favourites (ADR-0180). Stations in Lyrion's Favourites and in
  the apps take the same row.
- **L. Lists take Radio's conventions:** the count as a label over the
  list, not in the crumb; a chevron on every row that opens; an end line
  under the last row (*End of <list> · n items*).
- **M. Search as Radio's:** a clear button in the field, the matched
  letters lit, each group headed with its count, and Radio's wording - a
  keyboard or the phone types; the kind chips stay (handover note 4).
- **N. One set of row actions for the library and Lyrion's menus:** Play ·
  Play next · Add · More. The library's rows gain Play next and More, and
  Add to playlist moves into More; Radio keeps Play and the heart. This
  changes the library's rows (screens.md *Row actions*, ADR-0109's bar
  rows) as well as 13f's.
- **O. More** holds Add to playlist, Add to Lyrion's favourites, Go to
  the artist and to the album, an app's own entries, and the track's
  details. It takes up D's context menus and lifts J: an app's entries
  that write to its account are offered, inside More only.
- **P. Portraits** in Lyrion's artist lists where the player has one,
  initials otherwise, loaded only for the rows in view (handover note 5,
  reopened as George had left it).
- **Q. Still left out** (D): Transfer Playback, preset buttons,
  remembered searches and one-off actions.
- **R. Navigation's default stays Simple:** Extended stays an option, as
  B had it (ADR-0022's inventory).
- **S. Home's tile for Lyrion's favourites** reads *Favourites*, in the
  player's spelling, with *Lyrion's · n items* on its second line; More
  says *Add to Lyrion's favourites*. Radio's Favourites are the player's
  own.
- **T. Not on the phone:** the phone stays a remote with Radio; browsing
  on a player without a screen is Lyrion's own apps' job.
- **U. Built from the mock-ups**, with no new handover: the bars follow
  Radio's built bar layouts, and George sees all of it on a preview before
  any release.

Found on the mock, fixed with the rest (not decisions): the slate tint is
not recoloured on the light themes; Favourites' crumb names the first
item's kind; the app album page's artist is still plain text (13f draws
a link); on the bars, sideways lists run under the rail without Radio's
fade. To read on a real server, counts only: whether Popular Artists'
names carry their plays.

### Built (2026-12-08, `ph-lyrion-menus`) - Claude's choices

Built the same day, checked against Lyrion 9.1.1 in a container with a
made-up library and TuneIn's public directory, and on a mocked core with a
made-up tree (both families, Deep Teal and Bauhaus, the D-pad, text at
130 %). George left these to Claude (2026-12-08), to be shown to him at the
end:

- **C1. More is Lyrion's own context menu, sorted by the core** (`more`,
  `context`): its play, add and play next left out (the row has them), as
  are presets, the cover shown alone and a rescan; *Save to Favorites* is
  Lyrion's favourites; a browse to an artist or an album a link (a genre or
  a year none); *More Info*'s plain lines the details, 20 at most; anything
  else an app's own entry. Lyrion's confirmation (*Cancel* / *Add …*) is
  answered by the core: the tap in More was the confirmation.
- **C2. The library's own rows have More with Simple navigation too**
  (`/library/more`, by id; `/menus/do` follows the library, not Extended).
  Their links open the library's own pages; a credit Lyrion gives a
  `role_id` (a composer) is left out there, having no page of the player's.
  In Lyrion's menus every artist link stays, opening Lyrion's level, its
  role named before the name.
- **C3. J lifted in More only**: an app's entries that write stay out of
  its lists.
- **C4. A station is an `http(s)` stream Lyrion would save as a favourite**;
  the heart keeps it as a station added by its address is kept (the same
  id), without the playing check *Add by address* makes, since Lyrion's
  listing is the station. TuneIn's addresses are playlists, which mpv
  follows (seen 2026-12-08). No hearts while Radio's favourites cannot be
  read (internet radio off).
- **C5. The one set, shown as the room allows**: words (48 px) on wide rows,
  44 px squares in Browse's columns, the artist page's Popular and a bar's
  rows - the library's 40 px raised to the touch floor. More on an album
  page is a square beside *Add to queue* (*Add* on a bar), not a third
  button.
- **C6. A count over a list on the panel; on a bar it stays in the side
  column's crumb**, with no room over a list. Folders and files apart only
  when the folder is read whole (a paged list keeps Lyrion's order).
- **C7. Portraits as the library's**: the shared cache, asked for 20 at a
  time as rows come into view.
- **C8. Slate a family of the theme rule** (`themeRule.js`, tokens
  `--c-slate-*`), as the ink a quarter of the way to the ground; the
  app-added tile's slate literals became those tokens.
- **C9. No link in a sheet back to the page it opens on.** Lyrion's own
  *Artists* and *Random Mix* in My Music took looks of their own (seen on a
  Lyrion without Material).
- **C10. The manual's Home, Browse and album pictures re-shot** from the
  demo library; its covers changed on 2026-10-15, so those three show the
  newer covers beside the older pictures.
- **C11. A More for an id Lyrion no longer holds is gone, not
  unreachable** (2026-12-09, found on the preview): Lyrion 9.1.1's
  `albuminfo`, `artistinfo` and `trackinfo` close the connection on an
  unknown id, as its load does (Finding 165 §2). A closed connection is
  looked up, as ADR-0191 C6 does for actions; the sheet then says the
  item is no longer in the library.

## Questions owed (to George, when 13f starts) - answered above


- **A. Where it lives.** A tile beside our screens (proposed), or in place
  of some of them - and on a bar, where the home row is already six tiles.
- **B. Plugin or built in.** A setting is proposed; if so, its row goes to
  ADR-0022's inventory once confirmed. Or a new plugin kind that adds
  navigation - a larger change to ADR-0106.
- **C. What is reachable.** Which branches stay out: the settings and Turn
  Off are proposed out; My Music duplicates our own screens (in, out, or
  in as an alternative view); Favourites and presets.
- **D. Actions that are not browsing.** Spotty's Transfer Playback moves
  playback; preset assignment rewrites a Squeezebox's buttons; context menus
  add favourites. Which are offered, and how they are confirmed.
- **E. Search.** The streaming apps need typed text; the panel's keyboard is
  the user's (settled). Where the box sits, and whether a search is
  remembered.
- **F. Our curated screens.** Whether Radio becomes a view of this, or stays
  its own.

## Option: the phone as the panel's touchpad and keyboard

George, 2026-10-04: *"Can we use the phone as a mouse and keyboard for the
panel? ... Expand upwards the volume panel and add an area that would work
as a touchpad controlling the pointer on the display. When tapping inside a
search field then the phone's keyboard would pop up and allow text entry.
We can also consider multi touch gestures - i.e. two fingers up or down
control volume etc."* Then *"Yes. Add it."* - as an option for question E,
not decided.

- **Inside our own page** (proposed, of two). The phone's touchpad sends
  finger movement over its existing connection to the core; the panel's
  page draws its own pointer and turns a tap into a tap on what lies under
  it. Everything the panel shows is our page (the visualiser, a separate
  window, needs only taps to leave). The other way - a system-level virtual
  mouse and keyboard, the image's `wlrctl` already speaks the protocols -
  reaches windows we do not need and brings back a pointer the panel hides
  by design.
- **Typing:** a tap that lands in a text field makes the phone show a text
  box, and what is typed appears on the panel as it is typed; any character
  works, since the page inserts text rather than key presses.
- **The catch:** a web page opens the phone's keyboard only in direct answer
  to a tap on the phone, and the panel's "that was a text field" arrives
  after that moment - strictly so on an iPhone. So **one extra tap**: a
  *Type* field the phone shows while the panel has a text field active, or a
  keyboard button on the touchpad. To be tried on both kinds of phone.
- **Gestures**, seen by the phone first and sent as commands the core
  already takes: two fingers up or down for volume, sideways for previous
  and next, a two-finger drag to scroll a list on the panel.
- **Where:** the phone's volume sheet, extended upwards - already its
  "control the player" place - with the touchpad above the slider.
- **Nothing newly exposed:** anyone on the LAN can already control the
  player and its settings from the phone page (ADR-0028).

It answers question E for every search box on the panel, Lyrion's and
ours; it may also stand on its own, as a small phase before 13f.

**Taken up as [ADR-0121](0121-the-phone-as-the-panel-s-touchpad-and-keyboard.md)**
(accepted 2026-10-05), which answers question E.

## To measure before the ADR is accepted

- **A cold first page** from a streaming service - Finding 110's timings were
  from Lyrion's cache.
- **TIDAL's menus**, with an account, and **Deezer's** if it is to be
  supported.
- **What the context menus hold**, for each app.
- **Paging**: lists of 200+ (and Radio Now Playing's 954) on the panel's
  windowed lists - with ADR-0067's windowing, and without the scroll
  anchoring that ran the queue away (LESSONS 58).
