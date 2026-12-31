# Gexis Player — User Manual

**Written for the release it ships with.** The screenshots use a demonstration library of
public-domain works: the album covers are paintings by Hokusai, Van Gogh,
Klimt, Kandinsky, Monet, Seurat, Marc, Rousseau, Hiroshige, Mucha, Gauguin
and others, the portraits are of the composers, and the lyrics are
Schiller's *Ode to Joy* (1785). The addresses shown are examples.

Gexis Player is a music player for the Raspberry Pi with a high-quality
DAC; it needs a Raspberry Pi 4 or newer, and the Pi 4 is the model it is
built and tested on. It plays your Lyrion (Logitech Media Server) library,
internet radio, Spotify Connect, AirPlay, Bluetooth, Plexamp and Roon, one at a time, and switches to
whichever one you start. Several players can play the same music together,
in sync, in several rooms (section 6). You control it
from its own touch screen (the *panel*), from any phone or computer on the
same network (the *phone page*), or from the apps you already use: a
Lyrion app, Spotify, AirPlay from an iPhone, iPad or Mac, Roon, or your
phone's Bluetooth.

## Contents

1. [The panel at a glance](#1-the-panel-at-a-glance)
2. [Now Playing](#2-now-playing)
3. [The library](#3-the-library)
4. [Lyrion's own menus (Extended navigation)](#4-lyrions-own-menus-extended-navigation)
5. [When another source takes over](#5-when-another-source-takes-over)
6. [Several rooms together](#6-several-rooms-together)
7. [The idle screen and the visualiser](#7-the-idle-screen-and-the-visualiser)
8. [The phone page](#8-the-phone-page)
9. [Bar screens](#9-bar-screens)
10. [Settings](#10-settings)
11. [Updates](#11-updates)

---

## 1. The panel at a glance

The panel shows one of two places at a time:

- **Now Playing**: the track, its cover and the controls, whenever something
  plays.
- **The library**: your music, starting at **Home**.

The **mini strip** along the bottom of the library always shows what is
playing; tap it to go back to Now Playing. On Now Playing, the **Home**
button (bottom left) opens the library at Home, and the **Minimise**
chevron (top left) goes back to exactly where you were in the library.

![Home](images/panel-home.webp)

*Home: the cards along the top, the newest albums underneath, and the mini
strip at the bottom. The row of cards scrolls sideways.*

After Lyrion scans the music, Home reads its row again within a minute. An
album tapped on a page shown before the scan still opens, and one that is no
longer in the library says so.

**With the Lyrion client switched off** there is no library, and the
panel's home is the **waiting screen**: the clock, the date and the player's
name over the same picture as the idle screen, and each source waiting to be
played to pulsing at the foot - its mark, its name and its state, as under
the library. Start music from a phone
and the panel moves to Now Playing. Settings is the button in the top right
corner, and beside it **Radio** opens internet radio (see [Radio](#radio)).

![The waiting screen](images/panel-waiting.webp)

*The waiting screen, with the Lyrion client off: a public-domain wallpaper,
the four sources, and the picture's credit at the foot.*

Everything on the panel works by touch: tap to open, swipe to scroll. Lists
with many entries have a **letter rail** down the right-hand side; tap a
letter to jump there.

## 2. Now Playing

![Now Playing](images/panel-nowplaying-track.webp)

| Part | What it does |
| --- | --- |
| Cover | The album's art. With none from the source, the player looks one up. |
| Chevron (top left) | Minimise: back to the library where you left it; with the Lyrion client off, to Radio. |
| Tabs | **Track**, **Lyrics**, **Artist**, **Release** (below). |
| Visualiser button (top right) | Shows the visualiser (section 7). |
| Progress bar | Elapsed and remaining time. Tap or drag to move through the track with Lyrion, Spotify and Roon; Bluetooth, AirPlay, Plexamp and radio do not offer it. For music from the Lyrion library it shows how loud the song is from start to end; a song played for the first time starts with a plain bar, which grows into that shape. *Progress bar* in Settings, Display, chooses a solid shape, separate bars or a plain bar. |
| Home (bottom left, a house) | The library, at Home. |
| Home Assistant (a light bulb, once an address is set) | Your dashboard (section 7). |
| Shuffle, previous, play/pause, next, repeat | As offered by the source playing. A source that cannot do something has that button greyed out. |
| Volume (bottom right) | Opens the volume drawer. |
| Queue (bottom right) | Lyrion's queue, with the number of tracks still to come. |

**Track** shows the title, artist, album and year, and, when the song has
synchronised lyrics, the current line with the one before and the one after.
When a long line leaves no room, the line before gives way first, then the
one after. Tap the artist's name to open their page in the library.

![Lyrics](images/panel-nowplaying-lyrics.webp)

**Lyrics** shows the whole text, following the music when the lyrics are
synchronised.

![Artist](images/panel-nowplaying-artist.webp)

**Artist** shows a short biography, the artist's genres and similar artists.
Tap the artist's name for their page in the library, and a similar artist the
library has for theirs. On **Track** and **Release**, the album's title opens
the album's page.

![Release](images/panel-nowplaying-release.webp)

**Release** shows the album's year, number of tracks, length and label,
with a note about the release when one is available.

### A radio station

A station from Radio (see [Radio](#radio)) shows on Now Playing with a few
differences:

- **The lines.** A station that sends what it plays as *Artist - Title*
  shows the title and the artist, with the station's name where the album
  would be; a line in any other form is the title, whole. A station that
  sends nothing has its name as the title.
- **The heart** beside the title adds the station to the favourites, or
  takes it out.
- **The quality line** under them: the stream's format, its bitrate and the
  station's country (*AAC · 128 kb/s · Germany*). There is no progress bar:
  a live station has no position.
- **The picture**: a cover the player finds for the song, else the
  station's logo, else the radio mark.
- **Stop, not Pause.** A live station cannot be paused: Stop stops it, and
  Play starts it afresh. Another source taking over stops it too.
- **Previous and Next** step through the favourites while a favourite plays,
  like a radio's presets; after the last comes the first again. For any
  other station they are greyed out.
- **Release** is greyed out, and so are **Lyrics** and **Artist** while the
  station sends nothing.
- **When the stream drops**, the player tries again by itself:
  *Reconnecting · try 2 of 3*. After three tries it stops and says *The
  station is not answering* (*Tried three times. Play tries again.*).

### The queue

![Queue](images/panel-queue.webp)

The queue lists what Lyrion will play next, with the time left. Tap a track
to play it; **Clear** empties the queue; **Play from** starts a playlist.

### The volume drawer

![Volume](images/panel-volume.webp)

Drag the slider or tap along it. A drawer opened on the screen stays until
it is closed - a tap outside it - or the visualiser takes over or Home opens.
A change made elsewhere (a phone, a Lyrion app) can open the drawer too
(*Settings → Display → Show volume when changed elsewhere*); a drawer opened
that way closes by itself after *Volume drawer auto-hide*, stays open while
the phone's pointer rests on it, and ignores touches for a moment, so a tap
meant for what was under it does not set the level. While Lyrion plays,
muting the player in a Lyrion app or from Home Assistant mutes it here too,
and unmuting there brings the level back.

With **Volume** set to *Fixed*, the player always plays at full level
for an amplifier that sets the volume; the button then shows a padlock and
the drawer explains why. Mute still works there, where the output has a
volume control of its own (the HiFiBerry has; some USB DACs have none): the
drawer's speaker silences the output, the button shows the crossed speaker
while it is muted, and unmuting brings back the full level. *Maximum volume* and Spotify's *Starting volume* do
not apply in Fixed, and their rows are hidden. Changing the volume type
while music plays stops playback, and the sources reconnect on the new type,
so the level never jumps mid-track; the source that comes back starts no
louder than its *Starting volume*.

Under the volume sits the **equaliser**: the setting in use (*Rock ·
preset*), its switch, and the settings as a row of buttons to change to -
the presets, then your own. **Edit** opens the whole equaliser (see
[The equaliser](#the-equaliser)). Under it, once the room has been measured,
**room correction**: *Without · Bass · Full range*, each a tap and heard at
once - *Without* to compare, *Bass* or *Full range* for how far it reaches -
and when it is off, **Open** goes to its page (see [Room
correction](#room-correction)). Last, **Loudness**: one slider, *Off* at
the left, then how strong it is, 1 to 20 dB, heard after a moment's dip
once it is let go. Turned on, or off, while nothing else uses the
equaliser's stage (see *Loudness* in [Settings → Audio](#10-settings)), it
reopens the output instead, so what is playing stops; start it again if it
does not carry on. Under its name, where it starts (*Starts below 65%*),
set in *Settings → Audio*. It is hidden with *Volume* on *Fixed*.

Between them, when other Gexis players are on the network, **Other players**
and **Add players**, to play the same music on them; grouped, the volume is
the group's, with each player's own level under it (section 6).

## 3. The library

The library is your Lyrion server's music. Home offers:

| Card | Opens |
| --- | --- |
| My Music | Lyrion's own library views (only with Extended navigation, section 4). |
| Browse | Three columns: artist, album, tracks. |
| Album Artists | Every album artist, with their portrait. |
| Playlists | Your Lyrion playlists. |
| Favourites | Lyrion's favourites, marked *Lyrion's* on the card - not Radio's favourite stations (Extended navigation). |
| New Music | The newest albums (also the row under the cards). |
| Radio | Internet radio: your favourite stations and a public directory to browse and search, with *Lyrion's radio* inside it (below). With internet radio switched off, Lyrion's radio directory. |
| Apps | Lyrion's apps, such as streaming services (Extended navigation). |
| Settings | The player's settings (section 10). |

### Browse

![Browse](images/panel-browse.webp)

Pick an artist, then an album, then a track. An artist's albums are newest
first, and compilations they only have tracks on come after their own. A
tap on a row shows its actions, and the row turns teal while they show:

- **Play** plays it now;
- **Play next** puts it right after the track that is playing;
- **Add** adds it to the end of the queue;
- **More** (**⋯**) opens a sheet: *Add to playlist*, *Add to Lyrion's
  favourites* (or *Remove*), *Go to the artist* and *Go to the album*, and
  the details Lyrion keeps - the file's format, bit rate and sample rate, how
  often it was played.

Every track, album, artist and playlist row has these four, here and in
Lyrion's own menus (section 4): in words where the row is wide, as symbols
in Browse's columns and on a bar.

### Album Artists and the artist page

![Album Artists](images/panel-album-artists.webp)

Artists are grouped by letter; tap a letter on the rail to jump. The list
is the same with Lyrion's *one list of artists* setting on or off; with it
on, Various Artists comes first, under #.

![Artist page](images/panel-artist-page.webp)

An artist's page shows their portrait, genres and albums. It also has
**Play** and **Shuffle** for everything by them, a biography, their
*Popular* tracks and similar artists; a similar artist the library has opens
their page. A tap on a Popular track shows its actions, as anywhere else.

The albums are grouped by release type, as Lyrion files them, newest first.
Compilations the artist only has tracks on come last, in a group of their
own, *Compilation*; a compilation of their own, such as a best-of, stays
with their albums. The genres come from their own albums only.

### Album page

![Album page](images/panel-album-page.webp)

**Play album**, **Add to queue** and **More** (**⋯**, the album's sheet),
and the tracks with their lengths. A track by someone other than the
album's artist - a guest on one song, every track of a compilation - shows
that artist under its title. Tap a track to show its actions; **Play**
plays it.

### Playlists

![Playlists](images/panel-playlists.webp)

![A playlist](images/panel-playlist.webp)

### Radio

**Radio** is internet radio: stations from a public directory,
radio-browser.info, and your own favourites among them. It needs no account
and no Lyrion server. *Settings → Sources → Internet radio* switches it on or
off and sets the country *Popular here* lists.

**Favourites** come first, as numbered tiles in your order, up to seven in a
row. Tap a tile to select it: **Play** plays it, and its heart takes it out
of the favourites. The one playing says *PLAYING*. **All 7** (the number is
how many there are) opens the whole list, numbered: tap a station to select
it, then **Play**, **Move up** or **Move down**. Its heart takes it out at
once; the row stays, struck through, with **Undo** in the heart's place until
the list is left. With none yet, *No favourites yet* says how to add one: the
heart on any station. Favourites are the player's own, kept with its
settings, so a backup carries them; there can be up to 200, and they are
separate from Lyrion's.

**Browse**, under them:

| Card | Opens |
| --- | --- |
| Popular here | The most played stations of the country set in Settings; at first, the time zone's. |
| By genre | Genres A to Z (the 200 with the most stations), each with its number of stations. |
| By country | *Your country* first, then every country A to Z, with a letter rail. |
| By language | Languages, the most stations first. |
| Lyrion's radio | Lyrion's own radio directory, as below; only while the Lyrion client is on. |

A genre, a country or a language opens its stations, the most played first;
more arrive as the list scrolls, and its end says how many there were (*End
of Jazz · 1,240 stations*).

**Search**: tap **Search stations** at the top and type a station's name,
on a keyboard plugged into the player or on the phone (section 8). Results
come as you type, from the second letter, with the letters that match picked
out. Search looks at stations' names only.

**A station** shows its logo, its name, and its country, format and bitrate
(*Germany · MP3 · 128 kb/s*). Tap it once to select it and show **Play**;
only Play plays it. The heart adds it to the favourites, or takes it out, at
once, selected or not.

**When the directory cannot be reached**, a line at the top says so, with
**Try again**: the lists show what was seen in the last day, or, with nothing
kept from the last day, browsing is greyed out. The favourites play either
way.

**With the Lyrion client off**, or its *Navigation* on *Off*, the waiting
screen has a **Radio** button beside Settings: it opens Radio, without
*Lyrion's radio*, and Back returns to the waiting screen. Playing a station
opens Now Playing, whose Minimise chevron comes back to Radio. While
something plays, the mini strip shows at the foot of Radio; tap it for Now
Playing.

**Lyrion's radio** is Lyrion's radio directory, by category, in Radio's own
look: its folders as rows that open, its stations with their logos and
what they play now. Tap a station for **Play**. Its heart keeps it among
Radio's favourite stations, beside the directory's - where Lyrion gives the
station's address, and while internet radio is on.

![Lyrion's radio](images/panel-radio.webp)

## 4. Lyrion's own menus (Extended navigation)

Choose **Extended** in **Settings → Sources → Lyrion Client → Navigation** and
Home gains **My Music**, **Favourites** and **Apps**: everything your Lyrion
server offers, including the apps it has installed.

![My Music](images/panel-mymusic.webp)

**My Music** groups Lyrion's library views:

| Group | Views |
| --- | --- |
| Artists | All Artists, Composers, Popular Artists, New Artists, Recently Played Artists |
| Albums | Albums, Random Albums, Compilations, Works, New Music, Recently Updated Albums, Popular Albums |
| By category | Genres, Years, Music Folder, Disks and folders |
| Tracks | Top Tracks, Flop Tracks |
| More | Search |

**Apps** lists the apps installed on your Lyrion server (streaming services,
internet radio and so on), each with its own logo and menus. A service's
first page can take a second or two to arrive; the panel says which service
it is waiting for. A service's playlist opens as a page of its tracks, each
with its artist under the title (a single artist's album shows titles only),
and its button says *Play playlist*.

**Lists** look like Radio's: how many there are over the list (*140
albums*), a chevron on every row that opens, *End of …* under the last one.
A folder in hand shows its folders, then its files. Artists have their
portraits where the player has one, read only for the rows in view; the
others keep their initials.

**More** (**⋯**, section 3) on a row opens Lyrion's own menu for it, sorted:
*Add to playlist* for the library's own tracks and albums, *Add to Lyrion's
favourites*, the artist and the album, a service's own entries - for
example adding an album to that service's favourites, which changes your
account there - and the details.

**Favourites** are Lyrion's (the card says *Lyrion's*); a station in them
shows as Radio's, with its heart.

**Search**: tap a search field and type with a keyboard or on your phone
(section 8); results arrive as you type, the letters you typed lit, each
kind with how many it found. **×** clears the field. A service's *Search*
opens straight on its field, and chosen from the phone's remote it brings
up the phone's keyboard. My Music's Search looks for artists, albums,
works, songs and playlists at once.

A few things are left out on purpose:

- Lyrion's player settings, alarms and sync;
- album artists and playlists, which have their own cards on Home;
- Transfer Playback, preset buttons, past searches and one-off actions.

An album a service cannot stream in your region shows its tracks as *Not
available*.

## 5. When another source takes over

Only one source plays at a time. When you start Spotify, AirPlay, Bluetooth,
Plexamp or Roon from your phone, that source **takes over**: Lyrion pauses, a short
transition screen shows who took the player, and Now Playing shows the new
source. When that session ends, the player can give itself back to Lyrion
(*Settings → Handoff → Reclaim Lyrion when a session ends*, off by default), or
you can start Lyrion again from the panel.

Spotify and AirPlay never start louder than the **Starting volume** you set,
however loud the app was last time, so a takeover never starts at full
volume. Spotify starts at the level that was playing, if that is lower, and
the phone's slider moves to it; what the phone sends in the first three
seconds does not change the sound. AirPlay starts at the iPhone's own level,
if that is lower.

With two phones connected over Bluetooth, the volume follows the one
playing: a second phone connecting does not change it, and the panel's
volume drives the phone that plays.

### Spotify

The player is a speaker in the Spotify app on every phone, tablet and
computer on the same network, under its own name: tap the devices button
where the music plays and choose it. Spotify Connect needs Spotify Premium.

- **Spotify refuses some accounts.** The player connects, then skips every
  track without sound. This comes from Spotify, not the player, and no
  update can change it: Spotify has started refusing some accounts - most
  often new ones, or ones not used on such a player for a while - on
  independent Spotify Connect receivers like the player's. The FAQ has a
  test for an account; meanwhile AirPlay or Bluetooth from the Spotify app
  play.
- **Spotify's own receiver, as a plugin.** *Spotify Soloist*, in Settings →
  Plugins → Add plugins, is Spotify's own receiver for players like this
  one. It needs Spotify Premium and a key of your own: open
  developer.spotify.com/dashboard/soloist (the *Get a key* link under the
  *Spotify key* row), sign in, generate an API key and paste it into that
  row, then switch the plugin on. The player downloads Spotify Soloist from
  Spotify and appears in the Spotify app under its own name, lossless where
  your account has it. While the plugin is on, the player's own Spotify is
  off and its switch says so; switching the plugin off brings it back.
  - The *Spotify key* row says whether Spotify accepted the key, once a
    phone has connected - Spotify only judges it then.
  - The Spotify app's volume moves the player's volume; the music reaches
    the player untouched, with Spotify's loudness levelling off.
  - *Starting volume* shows under Spotify Soloist too while it is on: the
    same setting as under Spotify Connect, the loudest a phone starts at
    when it takes the player over.
  - *Send crash reports to Spotify* is off as it comes. Spotify Soloist's
    crash reports hold a copy of its memory, which may include your sign-in
    and what was playing.

### AirPlay, from an iPhone, iPad or Mac

The player is in the AirPlay list of every iPhone, iPad and Mac (macOS 10.15
or later) on the same network, under its own name. On an iPhone or iPad, tap
the AirPlay button where the music plays and choose the player; on a Mac,
choose it as the sound output.

- **Now Playing** shows the title, artist, album, cover and progress the
  Apple device sends.
- **Play, pause and skip are on the Apple device**: the player does not
  offer them for AirPlay yet.
- **The volume**: the Apple device's slider moves the player's volume. The
  player's own volume moves only the player, so the two sliders can differ.
  With Volume on *Fixed*, the Apple device's slider does not change the
  level.
- **The sound** arrives at 44.1 or 48 kHz, as AirPlay sends it; AirPlay does
  not carry high-resolution audio.
- **A new player has AirPlay on**; a player updated from an earlier release
  has it off until it is switched on in *Settings → Plugins*.
- **It is marked *Limited testing*** beside its name: it has not yet been
  played to from an iPhone, iPad or Mac on the test players, so some of the
  above is as designed rather than as seen. Problem reports help.

AirPlay is a trademark of Apple Inc., registered in the U.S. and other countries and regions.

### Roon

With **Roon** switched on in *Settings → Plugins*, the player is a Roon
device. Switching it on downloads Roon Bridge, Roon Labs' own software, from
Roon Labs; it keeps itself up to date, under Roon's terms. It plays from a
Roon Core on the same network.

- **In Roon**, under *Settings → Audio*, the player appears under its name
  with two outputs called *Loopback PCM*: enable the top one, and name the
  zone as you like.
- **Now Playing and the controls**: in Roon, under *Settings → Extensions*,
  enable *Gexis Player* with the player's name. Once Roon has played to the
  player, Now Playing shows the title, artist, album, cover and progress, and
  play, pause, skip and the position work from the player's screen and the
  phone. Without the extension, Roon still plays, and the player shows only
  that Roon is playing.
- **The sound** goes through the player's own output at the rate Roon sends,
  so the equaliser and groups work as for every source.
- **The volume** is the player's own: Roon sends at full level.
- **When another source takes over**, the player asks Roon to pause, and
  Roon takes the player again when play is pressed in Roon.
- **Without the plugin**, Roon can still play to the player over AirPlay
  (see the FAQ).

## 6. Several rooms together

Gexis players on the same home network can play the same music together, in
sync - a **group**. It works for every source: Lyrion, Spotify, AirPlay,
Bluetooth, Plexamp, internet radio and what plugins add. AirPlay can also send to several
players itself, picked together in the Apple device's AirPlay list: that is
for players not in a group here. With a group, choose one of its players in
the AirPlay list, and the whole group plays.

**Making a group.** On the phone, tap the player's name at the top for
*Gexis players*: every other player has **Join**. Joining a player to this
one makes a group; the player joined stops what it was playing, says
*Joining · catching up*, and plays the group's music a moment later. On the
panel, open the volume drawer: under the volume, *Other players* and
**Add players**. On a bar, the tray's **Group** button. A group lasts until
it is undone, a restart included.

**Another group** shows as a group: its players together, the one that
leads tagged *Leads*, and what it plays. From a player in no group, **Join
this group** (on a bar, **Join**) joins it whole: that group's leader adds
this player, and it plays along. Its players are not joined one by one from
outside the group; a player already in a group has no Join on another one -
leave or undo yours first.

**The order.** Every list of players is in alphabetical order, a group's
volume included, so a player keeps its place whichever player the list is
opened on - the one you are on too, with its check. A group's players stay
together, in alphabetical order, where its first player falls.

**Can't group from here.** A player that this one cannot reach on the
network, though another player can, is still listed, with what it is
doing, and opens as usual from the phone. It cannot be grouped with this
one, so it has no Join; it says *Can't group from here*. The network
between the two is the cause (see the FAQ).

![The group on the phone](images/phone-group.webp)

**What a group plays.** Music started on any player of the group plays on
all of them, and that player **leads** (tagged *Leads*). A player in a group
plays nothing of its own: to play alone, it leaves the group. Every player
of the group shows the group's Now Playing, marked *with Kitchen, Study*;
tap the mark for the group. Play, pause and skip work from any of them.

**Volume.** Each player keeps its own level. Grouped, the volume control is
the group's **All** slider: it moves every player the same share of its way
up or down, so a louder room stays louder and all of them reach the top and
the bottom together. Each player's own row sets that one alone, and
its speaker mutes it. A player on *Fixed* volume (an amplifier sets the
level) is not moved; its mute still works where its output has a control of
its own. Moving the volume in Spotify, or in a plugin that hands its volume
over, moves the group; a Lyrion app sets each player's own, as Lyrion's own
sync does.

![The group volume in the panel's volume drawer](images/panel-group.webp)

**Remove, Leave, Undo.** **Remove** takes another player out of the group;
**Leave group** takes this one out; **Undo group** ends the group, asking
first, and the music stays on the player that leads. The player that leads
cannot be removed or leave: *Undo group* ends its group. **Spotify on the
player that leads keeps playing** when a player joins or leaves: it pauses
for the moment the group takes to change, and the phone keeps the player.

**A moment late.** In a group every player plays the music about a second
after it arrives, so that all play it together; a pause or a skip is heard
that much later. A player playing alone has no such delay.

**The player that leads switched off.** The others fall silent and stay
grouped (*Grouped · silent*). Music started on one of them makes it lead.

**Lyrion.** While the group plays Lyrion and all its players use the same
Lyrion server, Lyrion's own sync plays it: gapless, bit-perfect, native DSD
as each player plays it alone, and the players are synced in Lyrion's apps
too. Syncing Gexis players in a Lyrion app groups them here, and unsyncing
one there takes it out. With players on different Lyrion servers, Lyrion
plays through the group like every other source: not gapless between
tracks, and DSD as PCM.

**Each player is still itself**: its own equaliser, its own visualiser
showing what it plays, its own output. A player without a screen is grouped
from the phone. A player older than this release says *Update to join*.

![The group in the bar's tray](images/bar-group.webp)

## 7. The idle screen and the visualiser

After a while with nothing touched, the panel shows the **idle screen**: a
clock, the weather and a changing background picture. A touch brings back
what was there. *Settings → Display* sets when it appears and what it shows.
Between sunset and sunrise, the current weather shows the **moon** where it
would show the sun, lit as it is tonight where the player is; the forecast
days keep their sun.

The **visualiser** shows a VU meter, a spectrum, a turntable or a tape deck
from a collection of skins, drawn from the music as it plays. Open it with the
visualiser button on Now Playing or from the phone; touch the screen to close
it. A skin with controls of its own - play and pause, stop, next and
previous, volume and mute, a progress bar, shuffle and repeat - takes a
touch on them instead; its stop button pauses. A spectrum's bars run from the deep bass on the left
to the top of the treble on the right (20 Hz to 20 kHz), the same at every
sample rate. Each bar shows the music's own level in its range, so a
recording with little treble has short bars on the right; the needles can
follow the volume (*Visualiser tweaks*, section 10), the bars do not. Where
a skin has a place for it, a badge names the file's format for music from
Lyrion (FLAC, MP3, DSD...) or shows the source's mark for the others
(Spotify, Bluetooth, AirPlay, radio, Roon), as on the panel.

### A Home Assistant dashboard

The panel can show a **Home Assistant dashboard** - the room's lights,
blinds, scenes, whatever the dashboard holds - full screen, and everything on
it works by touch. The dashboard itself is made in Home Assistant; the player
only needs its address, set in *Settings → Display → Home Assistant
dashboard*.

- **To bring it up:** the dashboard button, a light bulb - in the pull-down controls on a
  bar, beside the visualiser button on Now Playing elsewhere, and on the phone
  page - or Home Assistant itself (an automation can call
  `POST /panel/dashboard/show` on the player). With *Dashboard instead of the
  idle screen* on, it comes up where the idle screen would during the times
  set.
- **While it is up**, the music goes on; a new track, a pause or the idle
  screen does not take the dashboard down. The volume drawer still shows over it, and
  display standby still turns the screen off. A link that would open a new
  window does nothing on the panel; links within the dashboard work.
- **The visualiser takes over from it**: opened from the phone, or coming on
  by itself after the visualiser's timeout while music plays, it takes the
  dashboard down and shows in its place.
- **Another source takes it down too**: when Spotify takes over from Lyrion,
  for example, the player's own screen comes back.
- **To dismiss it:** the tab on the right edge of the screen, the phone's
  button, or `POST /panel/dashboard/hide`. A dashboard the schedule put up
  goes when its time ends, and the idle screen follows.

**What Home Assistant needs.** The player changes nothing in Home Assistant;
two things are set there, by whoever runs it:

1. **Allow it to be shown inside another page.** In Home Assistant 2026.10
   and later: *Settings → System → Network → HTTP server → More options*,
   turn off **Send X-Frame-Options**, then *Save and restart*. Keep that
   page open until Home Assistant is back: a change it does not see confirmed
   within five minutes is rolled back to the previous setting. (Before
   2026.10: `use_x_frame_options: false` under `http:` in
   `configuration.yaml`, then a restart; from 2026.10 that line is read once
   and then ignored.) Until this is done, the panel says so instead of
   showing the dashboard.
2. **Let the player in.** Either add the player's network to Home
   Assistant's *trusted networks* (`auth_providers` in `configuration.yaml`,
   with `allow_bypass_login: true`), so the dashboard opens without a login;
   or sign in once on the panel - Home Assistant then keeps the player signed
   in. To sign in, tap a field on the panel and type on a USB keyboard
   plugged into the player, or on the phone: while a field on the screen is
   chosen, the remote offers the phone's keyboard (tap *Typing on the
   player's screen* if it is not up). The phone types the characters the player's keyboard layout has (a US layout
   unless set otherwise); one it lacks is left out, and the phone says so.

Home Assistant's own header and side bar show unless the dashboard or the
user's profile in Home Assistant hides them. On a bar (1480 × 320), a
dashboard made for that shape reads best.

### A page from Home Assistant

Home Assistant can also put a **page of its own on the screen for a while**
- the cameras when the doorbell rings, for example - without touching the
dashboard set above. It is off until *Pages from Home Assistant* is switched
on in *Settings → Display*, for each player.

- **To bring it up:** Home Assistant's action *Show a page on the screen*
  (`gexis.show_page`, with the integration below), or `POST
  /panel/page/show` on the player. The page shows over whatever is on the
  screen - Now Playing, the library, the idle screen, the dashboard or the
  visualiser - and the music plays on. A screen in standby wakes for it.
- **It goes** at a touch anywhere on the screen or any key on a remote, at
  the end of its time (as long as Home Assistant asks, up to an hour; 10
  minutes unless it says), when Home Assistant takes it down (*Hide the page*,
  `gexis.hide_page`), or when the switch is turned off. Then what was there
  comes back: the same screen, the visualiser if it was up, and standby if
  the screen was off.
- **Asking the player for something else** - the visualiser, the dashboard,
  a view or *Screen off* from the phone - takes the page down first.
- **When the player gets hot** (80 °C, or the Pi slowing itself), it takes
  the page down: the music comes first. Live video takes much of a Pi 4's
  processor, as the Pi 4 decodes it without its video hardware: for
  cameras, show few of them, in their small streams (640 × 360 rather than
  1280 × 720).

- **A page kept loaded:** Home Assistant can give the player one page to
  keep loaded and hidden (*Keep a page loaded*, `gexis.preload_page`), so
  that showing it is at once - a doorbell does not wait for Home Assistant
  to load. Shown, it is only revealed; gone, it is only hidden again. It
  takes about 60-90 MB of memory and, idle, nothing measurable of the
  processor; it is loaded again after a restart, and unloaded while the
  switch is off. The page itself has to stop its own video while hidden:
  it cannot tell it is hidden, so it goes by Home Assistant's state.

Home Assistant needs the same two things as for the dashboard: to allow its
pages to be shown inside another page, and to let the player in. A player
whose dashboard shows can show its pages. A page that cannot be shown is
refused, and Home Assistant's action says why.

### The player in Home Assistant

Home Assistant can show each player as a media player and control it, with
the *Gexis Player* integration
([gexis-player-homeassistant](https://github.com/gcarstoiu/gexis-player-homeassistant)).
It is installed in Home Assistant by whoever runs it; the player changes
nothing there.

1. With HACS, add `https://github.com/gcarstoiu/gexis-player-homeassistant`
   under *Custom repositories* (type *Integration*), download *Gexis Player*
   and restart Home Assistant.
2. The player then shows under *Settings → Devices & services* as
   discovered: confirm it. One that does not show is added by its address -
   *Add integration → Gexis Player*, its name on the network (for example
   `livingroom.local`) and port 8090.

What Home Assistant gets:
- **A media player**: playing, paused or idle; title, artist, album, artwork
  and position; play, pause, next and previous when the source playing
  has them, shuffle, repeat and seeking where it has them - shown as on the
  player, greyed in the card while one cannot be used (Next on the last
  track); volume and mute, and with Fixed volume mute alone where the output
  has a volume control of its own; the source playing (each source is taken
  over from its own app, as on the player).
- **Internet radio**, on a player with it switched on: the favourites are
  the media player's sources, the station directory is in Home Assistant's
  media browser with its search, and *Favourite station*
  (`gexis.radio_favourite`) is the heart.
- **Groups**: Home Assistant's own *Join* and *Unjoin* group players as the
  phone does - the player that leads, unjoined, ends its group - and the
  group's players are listed, the one that leads first; *Set the group's
  volume* (`gexis.set_group_volume`) and *Mute the group*
  (`gexis.mute_group`) are the group's *All* slider and mute.
- **The equaliser**, on any player: a switch, *Equaliser*, and *Equaliser
  setting*, the setting in use - the presets, then your own.
- **On a player with a screen, four switches**: *Screen* (off is display
  standby), *Dashboard* (the dashboard above, up or down; unavailable until
  its address is set), *Visualiser* (unavailable when the output cannot feed
  the meters) and *Idle screen* (unavailable while the idle screen is
  switched off); **and three buttons**: *Home*, *Now
  playing* and *Lyrics*, which open them on the screen (the last two while a
  source is active).
- **On a player with a screen, pages**: three actions, *Show a page on the
  screen* (`gexis.show_page`: the page's address, a name for it, and for how
  long), *Hide the page* (`gexis.hide_page`) and *Keep a page loaded*
  (`gexis.preload_page`: the address, or none), and a binary sensor, *Page*,
  on while one shows, its name, why the last one went and whether one is
  kept loaded among its attributes; unavailable while *Pages from Home Assistant* is off on the
  player (*A page from Home Assistant*, above).
- **On a player with a screen, a D-pad**: a remote, *D-pad*, whose commands
  `up`, `down`, `left`, `right`, `ok`, `back` and `home` move around the
  screen (*Moving around with a D-pad or a keyboard*, below).
- **A card for dashboards**: *Gexis Player*, in Home Assistant's card
  picker once the integration is installed, laid out as the phone's remote
  with a list to move to another player: what plays with its artwork and
  the transport; for the player's screen the D-pad, with Home, Lyrics, Back
  and Meters at its corners, then Standby, Idle screen, Playing and Room,
  each left out where the phone leaves it out; the volume, with mute and
  the equaliser's setting, beside the button that opens the equaliser. A
  player without a screen gets a large cover and a bar to move through the
  track. Grouped, it shows the group as the phone does: in the list, with
  Join, Remove, Leave group and Undo group, and the group's volume beside
  each player's own; and a Radio view lists the favourites. In the player's own look, or Home Assistant's
  (*look: home-assistant*); full, or compact with the D-pad folded away. It goes on a dashboard edited by hand (Home
  Assistant's new *Overview* takes favourite entities, not cards): *Settings
  → Dashboards → Add dashboard → New dashboard from scratch* if there is
  none, then on it the pencil, *+* in a section, the *By card* tab, and a
  search for *Gexis*.

It needs Home Assistant 2026.3 or later and a player on 1.5.0 or later (the
D-pad 1.6.0 or later; the equaliser, seeking and mute with Fixed volume
1.7.0 or later, with the integration's 0.5.0; pages 1.15.0 or later, with
the integration's 0.6.0; groups 1.8.0 or later and internet radio 1.17.0 or
later, with the integration's 0.7.0); an older player is found and asked to update. With Home Assistant's own
*Lyrion Music Server* integration also set up, the player shows there too,
as Lyrion's player.

### Moving around with a D-pad or a keyboard

The screen can be used without touching it: with Home Assistant's *D-pad*
(above), or a USB keyboard plugged into the player.

- The **arrows** move a teal ring to the next control in that direction;
  **OK** (Enter) presses it, as a tap does; **Back** (Escape) closes what is
  open - a sheet, the volume, the tray - or goes back one step, and on Now
  Playing minimises it. On Home it does nothing.
- The ring shows at the first press, where it was last on that screen, or on
  the screen's main control (Play/Pause on Now Playing). A touch and the
  idle screen hide it. The phone's remote moves it too (section 8).
- On a slider, Left and Right change the value; Up and Down leave it.
- A long text, such as an artist's biography opened with OK, scrolls with Up
  and Down before the ring moves on.
- In the queue, Right on a track shows **Remove**; OK removes the track and
  Left goes back to it.
- On the A-Z letters beside the artists, the letter itself lights up instead
  of the ring.
- On a bar, Up from the top row brings the tray down.
- While the screen is dark, or the visualiser or the idle screen is up, the
  first press from Home Assistant only wakes the screen.
- Over the Home Assistant dashboard, the keys go to Home Assistant's own
  page; Back from Home Assistant's *D-pad* takes the dashboard down.
- Over a page from Home Assistant, any key takes the page down, and does
  nothing else.
- Setup and updates are done from the phone.

## 8. The phone page

Open the player's address in a phone's browser, for example
**http://gexis.local:8090** (the name is your player's, chosen at setup).
Nothing needs installing; the phone and the player only need to be on the
same network. A computer's browser opens it too; there a sideways scroll
over a slider, with two fingers on the touchpad, moves it.

The phone page is a **remote** for the player. At the top, the player's
name with what it is doing (*Playing · Lyrion*, *Paused · Spotify*,
*Idle*) and a switch between three pages, **Remote**, **Radio** (internet
radio: your favourite stations, and the directory's to browse and search)
and **Settings**. Tap
the name for every Gexis player on the network, each with what it is
doing, and choose one to open its remote in the same tab. **Join** beside a
player plays the same music on it (section 6); grouped, the list starts
with the group, and the volume row is the group's, with a button beside it
for each player's own level.

### The remote, with a screen

![Phone: the remote](images/phone-remote.webp)

For a player with a screen, the remote has, from the top:

- **what is playing**: the cover, the track and the artist, beside them
  previous, play or pause and next, and under them the progress bar: tap or
  drag it to move through the track, as on the screen (section 2). Shuffle
  and repeat are on the player's own screen.
- **the touch area**, which drives the player's screen from across the room.
  Its corners are **Home**, **Lyrics**, **Back** and **Meters** (the
  visualiser); the one the screen shows is lit. The switch at its top
  chooses how:
  - **Trackpad**: a pointer on the player's screen, moved like a laptop's
    touchpad.

    | Gesture | Does |
    | --- | --- |
    | One finger | Moves the pointer on the screen. |
    | Tap | Presses what the pointer is on. |
    | Two fingers up or down, or sideways | Scroll what is under the pointer. |
    | Two fingers along a slider | Move the slider: sideways, or up and down on an equaliser band. |
    | One finger along the line at the right or the bottom | Scrolls with one finger. |
    | Pinch | Zooms the screen in or out around the pointer. |

    Whatever the pointer is over that can be pressed is outlined. The
    pointer hides after a few seconds of rest.
  - **D-pad**: the four arrows and OK, as buttons. A teal ring on the screen
    shows where you are, as with Home Assistant's D-pad.

  The phone remembers which of the two you used last.
- **quick actions**: **Standby** (the screen off until a touch, music
  starting or Standby again wakes it; the player keeps playing), **Idle
  screen** (while the idle screen is switched on), **Playing** (Now Playing,
  or back to the strip when it is up) and **Room** (the Home Assistant
  dashboard, once its address is set). While in standby the views are dimmed,
  and any of them, a corner or the touch area wakes the screen.
- **the volume**: tap the bar, or drag along it; a swipe up or down that
  starts on it scrolls the page instead, and in the group's volume sheet
  scrolls the list or closes the sheet. The speaker at its left mutes and
  unmutes; the equaliser's setting is named in the middle. With
  *Fixed output* the bar is the panel's locked row: the level is set on the
  amplifier, and the speaker still mutes (where the output has a volume
  control of its own, as the HiFiBerry has).

Tap a text field on the screen (a search, for example), or press OK on one
with the D-pad, and the phone's own keyboard comes up: what you type appears
on the screen.

### The remote, without a screen

![Phone: the remote for a player without a screen](images/phone-remote-noscreen.webp)

For a player without a screen there is nothing to drive, so the remote has
a large cover, the track, a bar to move through it (drag or tap; with Lyrion,
Spotify and Roon), larger controls and the volume.

### The equaliser

![Phone: the equaliser](images/phone-eq-sheet.webp)

The button beside the volume opens the **equaliser**: its switch, the
settings as a row of buttons (the presets, then your own), and what it does
to the level. **Edit bands in Settings** opens the whole equaliser, where on
the phone each band is a row, a slider sideways from 0. Swipe it down, or tap
above it, to close it.

Beside it, once the room has been measured, the **Room** button, which
names how far it reaches (*Full* or *Bass*): a tap switches room correction
between that and *Without* (amber), to compare; when it is off it opens room
correction's page. Room correction is measured from the phone: see [Room
correction](#room-correction).

After it, the **Loudness** button, *On* or *Off*: a tap opens its sheet,
with the panel's slider, *Off* to 20 dB, and while it is on, **Where it
starts, in Settings**. It is hidden with *Volume* on *Fixed*.

### Radio on the phone

**Radio**, the second page, is internet radio (see [Radio](#radio)), laid
out for the phone:

- **Search stations** at the top: type a station's name on the phone's
  keyboard; results come as you type.
- Under it, **Popular here**, **By genre**, **By country** and **By
  language**, in a row that scrolls sideways. *Lyrion's radio* is on the
  player's screen only.
- Then the **favourites**, numbered, in your order. Tap one to select it and
  show **Play**. Its heart takes it out, and the page says so, with **Undo**,
  for a few seconds.
- **Edit**, over the favourites, puts them in order: drag a station by the
  grip at its left; the minus at its right takes it out, with Undo. **Done**
  goes back.
- **Add by address**, beside Edit, adds a station the directory does not
  have: its address (starting `http://` or `https://`) and a name, then
  **Check and add**. The player plays it out loud first - the sheet says
  *Checking · playing it on* and the player's name - and keeps it only if it
  plays within 20 seconds; it then goes on playing, and the page says *…
  played, and is in your favourites*. One that does not play says *It did
  not play* and is not kept; **Try again** asks once more. A station added
  this way shows *Added by address* where the others show their country.
- While something plays, the mini player sits at the foot; tap it for the
  Remote.
- When the directory cannot be reached, a line above the row of choices
  says so, as on the panel; the favourites still play.

On the **Remote** page, a station has **Stop** in place of pause, the heart
beside the controls, and previous and next for the favourites, as on Now
Playing (see [A radio station](#a-radio-station)).

### Settings on the phone

![Phone: Settings](images/phone-settings.webp)

**Settings** has every setting, and the phone is the easier place to type a
name, a password or a key. *Settings → Display → Touchpad* has **Phone
touchpad** (off, the remote's touch area offers the D-pad alone, and no
typing), **Pointer speed** and **Pointer style** (Dot or Arrow).

## 9. Bar screens

On a wide, short *bar* screen (such as the tested 1280 × 400 and 1480 × 320) the same player is
laid out in strips: Now Playing on one line, and the library's lists run
sideways. A tray pulled down from the top holds Home, the volume and the
visualiser. On Now Playing, the **Minimise** button on the artwork points
right, to the mini strip it leaves you with, and sits where the library's
Back button does, at its size. With the Lyrion client off, the waiting
screen keeps the clock in a column on the left with the source tiles beside
it.

![Bar: Now Playing](images/bar-nowplaying-track.webp)

![Bar: Home](images/bar-library-home.webp)

![Bar: the waiting screen](images/bar-waiting.webp)

Pulled down from the top of any screen, the tray: Home, the visualiser,
the equaliser's button and the volume. It stays until it is closed - tap
below it, or push it back up - or the visualiser takes over or Home opens.
The equaliser's button names the setting in use; tapped, it opens a second
band under the first with the switch, the settings to change to,
**Edit**, and **Loudness** with its slider, *Off* to 20 dB. Beside it, once the room has been measured, **Room · Full range**
(or *Bass*, how far it reaches): a tap switches between it and *Without*, to
compare; *Room · Off* opens room correction's page. Then, with other Gexis players on the network, the **Group**
button: its band adds players to play the same music, and grouped it holds
each player's own level, Leave and Undo group (section 6).

![Bar: the tray](images/bar-tray.webp)

The library's lists run sideways, with a strip of letters to jump along
them.

![Bar: Album Artists](images/bar-artists.webp)

An artist's page and an album's: the picture on the left, what can be
played on the right. An artist's albums run newest first, with compilations
they only have tracks on last.

![Bar: an artist](images/bar-artist.webp)

![Bar: an album](images/bar-album.webp)

**Radio** on a bar opens on tiles - Favourites, Popular here, By genre, By
country, By language, Search, and *Lyrion's radio* while the Lyrion client
is on - and each list runs sideways in two rows of cards. A selected
favourite has **Play**, **Earlier** and **Later**, as the cards run down,
then across. With the Lyrion client off, the waiting screen's **Radio**
button opens it, and Now Playing's chevron goes back to it.

## 10. Settings

Settings is reached from the **Settings** card on Home, or on the phone
page. It is grouped into eight areas, listed down the left-hand side on the
panel.

![Settings](images/panel-settings.webp)

Tap a row to change it. A row that only applies in some cases (for example,
Spotify's *Starting volume* while Spotify is off) is hidden until it does.
Changes take effect at once unless the row says otherwise.

### Library — *Your own music, and where it is read from*

The **Lyrion Server** (a music server on the player itself) is switched
and set here. It reads only the music locations switched on, none at first:

| Setting | What it does |
|---|---|
| Lyrion Server: On | The server's own switch, also on the Plugins page. Off, it stops and its other rows are hidden; its library, folders and shares are kept for when it is on again. Its download, version and *Remove* are on the Plugins page only. |
| Lyrion Server: More for your library | Where everything else about the library is: a link to the server's own page, and to three apps that control it - Squeezer (Android), Lyrion (Android, F-Droid) and LyrPlay (iPhone). The links show on a phone, not on the panel. |
| Lyrion Server: Library | Read only: what the server is doing - starting, adding its add-ons, reading your music with a progress bar - and once ready, how many songs and albums it holds. The section's heading says the same in a word. |
| Lyrion Server: Music folder | The player's own Music folder, shared on the network as *Music*. Its note says how much room is free and how much there is in all. Below 4 GB free the Music share takes no new files, and the note says so, until more than 4.5 GB is free. |
| Lyrion Server: USB drives | Folders on USB drives plugged into the player. It cannot be switched on while no drive is plugged in, and says so; switched on already, it stays on. |
| Lyrion Server: USB folders | Shown with *USB drives* on. Each drive plugged in: tick it to add all of it, or open it and tick folders at any depth, then *Add*. A drive not chosen yet reads *Not added yet*; the folders of an unplugged drive are kept for 7 days. |
| Lyrion Server: Network shares | The shares added, each with its *Forget*. |
| Lyrion Server: Add share | Folders on a NAS or a computer (SMB or NFS): a scan lists the servers on the network, or add one by its address. Tick a share, or open an SMB share and tick folders at any depth, then *Add*. Shares already added are not listed again. |

Taking a location away later - a switch turned off, a USB folder removed, a
share forgotten - makes Lyrion clear its library and scan everything again,
which for a large library takes hours. A network share whose server does not
answer reads *Not mounted: the server did not answer*; the other shares are
still mounted.

### Sources — *Renderers and services*

| Setting | What it does |
| --- | --- |
| Lyrion Client: Enabled | Plays your Lyrion server's music. |
| Lyrion Client: Server | Which Lyrion server. Servers announce themselves on the network, each shown by its machine's name, else the library name set in Lyrion, else its address; typing an address is the fallback. Choosing another one restarts the player's software, so it is used at once. |
| Lyrion Client: Navigation | How you move around your library on the screen, one choice: **Simple** - the home tiles, albums, artists, playlists and radio; **Extended** - Lyrion's own menus as well: My Music, Favourites, Apps (section 4); **Off** - only what is playing, the sources and internet radio, with no library to browse; Lyrion's apps on your phone still play to the player. |
| Spotify Connect: Enabled | The player appears as a Spotify Connect device. |
| Spotify Connect: Starting volume | The loudest Spotify starts at when it takes over. Hidden with Volume on *Fixed*. With Spotify Soloist on, shown under Spotify Soloist instead (the same setting). |
| Bluetooth: Enabled | The player accepts Bluetooth audio. |
| Bluetooth: Pairing | *Confirmation required* shows a six-digit code on the panel to accept; a device with no code to show (no screen or keypad) is accepted on the panel too, before it plays. *PIN-free* pairs anything in range. |
| Bluetooth: Discoverable | Whether phones can find the player: *Always* (the default), *3 min after boot* or *Off*. With *Pairing* on *Confirmation required*, a new phone still has to be accepted on the screen. |
| Bluetooth: Trusted devices | Remembered devices; forget one here. |
| Bluetooth: Auto-trust on pair | Remembers a device once paired, so it reconnects by itself. Off, the panel asks again each time it connects. |
| Internet radio: On | Stations from a public directory, and your own favourites. Works with Lyrion off. The heading says *Ready* once the directory has answered, and *Directory unreachable* while it cannot be reached. |
| Internet radio: Popular here | The country whose stations *Popular here* lists; at first, the time zone's. The list shows the countries the directory has stations in, each with its number of stations, and marks the time zone's *From your time zone*; while the directory cannot be reached, it shows every country. |

Plugins add their own rows here once switched on: **Plexamp** (claim the
player into your Plex account), and with it **Information from Plex**: on,
the player looks in your Plex library first, then on the internet, for an
artist's biography, picture, similar artists and *Popular* tracks, and for
an album's cover when a source sends none with a track (Bluetooth often does
not); *Find portraits and covers* takes your Plex library's first too. For
lyrics it comes after LRCLIB: the player shows your Plex library's where
LRCLIB has none, or none timed, while the lyrics are on screen. Timed lyrics
come first: the first time a track's lyrics are shown, the player looks for
up to 10 seconds before showing plain lyrics in their place. It
uses the Plex server Plexamp plays from, through Plexamp's own sign-in, and
only while that server is on your home network. It is greyed with *Claim
Plexamp first* until Plexamp is claimed.

### Handoff — *Who gets the player*

| Setting | What it does |
| --- | --- |
| Restore transport on return | What Lyrion does when it gets the player back: *Play only if playing* (it resumes only if it was playing when it was taken), *Always pause* or *Always play*. |
| Reclaim Lyrion when a session ends | Off by default. On, when Spotify, Bluetooth or Plexamp stops, Lyrion takes the player back; a phone that locks can end a Spotify session and switch the player to Lyrion without warning. Lyrion switched off in its app, or a change of output or volume type, does not bring it back. |
| Show transition screen | The short animation when one source takes over from another. |
| Transition screen length | How long it stays up. |

### Audio — *Level and output*

| Setting | What it does |
| --- | --- |
| Output | Where the sound goes. If the chosen output is an HDMI port and its device disappears (a receiver switched off), the headphone jack plays until it is back, on its own volume rather than Fixed, and the row says so; the player returns to HDMI by itself. Likewise, if a chosen USB DAC or optical adapter is switched off, unplugged or not found at start, another output plays until it is back, on its own volume starting no louder than the *Starting volume*, never Fixed, and the row says so. A USB DAC is shown by its maker, with a line saying what it reports it can take (for example *USB 2.0 · up to 768 kHz / 32-bit · native DSD*). An HDMI port shows what is on it - the screen by its model, a TV or receiver by its own name - and the sound it takes (for example *LG TV · up to 192 kHz / 24-bit*), or *takes no sound* for a display without any. Over HDMI the sound is not bit-perfect; HDMI has no volume control of its own, so its volume is Software or Fixed, and the visualiser moves only on Software. A USB-to-optical adapter is a USB sound card too: the one tested here (a Realtek *USB SPDIF Adapter*, into a DAC's optical input) is marked *Tested*, and since it has no volume control and feeds a device with its own, its volume starts at *Fixed* - the DAC or amplifier sets the level - unless *Software* is chosen. On a card that lacks a track's rate (that adapter takes 44.1, 48, 96 and 192 kHz, not 88.2 or 176.4), Lyrion's music is converted to the card's highest rate, 192 kHz, and Plexamp converts it itself; every rate the card takes still reaches it unchanged. A change of output while music plays stops playback; start it again when ready. |
| Sound card board | Most boards and every USB DAC are found by themselves. A board that is not (it does not show under Output) can be chosen here. *Tested* beside a board means played and measured by the project, or reported working by owners; a problem an owner reported shows as a line under it; other boards carry no mark. The same goes for *Output* and for the screens under *Attached screen*. |
| Volume | How the level is set. *Hardware* (default): by the sound card's own volume control, bit-perfect at every level. *Software*: by the player recalculating the sound, on any output; not bit-perfect below 100 %. *Fixed*: always full level, for an amplifier that sets the volume itself; it asks first. Any change of volume type stops playback while the sources reconnect on it. On a DAC that takes DSD natively (some USB DACs), *Fixed* also plays DSD files from Lyrion as DSD, unconverted, and the Fixed choice says so; otherwise DSD files are converted to PCM. A DSD file of more than two channels is always converted, and folded down to stereo. The visualiser stays still during DSD. On an output with no volume control of its own, such as HDMI, Hardware is greyed out and Software is used in its place. The level carries across between Hardware and Software. |
| Maximum volume | The loudest the player will go, on any input. At 80, 100 % on every control means that level. Hidden with Volume on *Fixed*. |
| Volume curve | How the slider's travel maps to loudness. *Cubic* (half travel is −15.5 dB) is the usual shape; *Linear* puts half travel at −30 dB. |
| Balance | Left-right balance, for the output in use: a slider from L to R, up to 12 dB quieter on one side in 0.5 dB steps; **Centre** puts it back. The side it leans away from is turned down; the centre changes nothing. The row says *Centre*, or the side turned down (*Left −2 dB*). With room correction, which already matches the speakers' level, it is for a seat that is not in the middle; it adds to that match, which its sheet names (*Room correction already turns the right speaker down 1.5 dB*). Moving it off the centre, or back to it, while nothing else uses the equaliser's stage (as for *Loudness*) reopens the output, so what is playing stops; otherwise it moves smoothly. |
| Loudness | Fuller bass when the volume is low, as ears hear less of it then; it fades out as the volume rises. How loud a place on the slider sounds depends on the speakers, the amplifier and the room, so where it starts and how strong it is can be set below. Switching it is heard after a moment's dip in the sound while something else uses the equaliser's stage - the equaliser, room correction or the speakers' alignment, *Balance* off centre or *Crossfeed*; with none of them, switching it on or off reopens the output, so what is playing stops. Also set from one slider, *Off* to 20 dB, in the volume drawer, the bar's equaliser band and the phone's Loudness sheet. For the output in use; hidden with Volume on *Fixed*, where the player does not know the level. |
| Loudness starts below | Shown while Loudness is on. The volume, in per cent of the slider, at and above which Loudness adds nothing; below it, more as the volume goes down. 65 % by default. Play at the loudest you usually listen and tap **Use the volume now** in its sheet. For the output in use. |
| Loudness strength | Shown while Loudness is on. The bass it adds when the music is 20 dB quieter than where it starts, 1 to 20 dB in 0.5 dB steps; less above that, more below, up to 20 dB. 9.5 dB, the default, follows how ears hear. A change is heard after a moment's dip. For the output in use. |
| Crossfeed | For headphones: a little of each side reaches the other ear, filtered, as it would from speakers. *Off*, *Light* (650 Hz at 9.5 dB), *Medium* (700 Hz at 6 dB) or *Strong* (700 Hz at 4.5 dB), for the output in use. Another strength is heard after a moment's dip in the sound, and so is switching it on or off while something else uses the equaliser's stage (as for *Loudness*); with nothing else, switching it on or off reopens the output, so what is playing stops. |
| Equaliser | Opens the equaliser, for the output in use; the row says what it uses (*Rock*, *Custom*) or *Off*. See below. |
| Room correction | Opens room correction, for the output in use; the row says *Full range · measured 3 November* (or *Bass*), *Without*, *Off*, *Speakers aligned* (the speakers' delay and level alone) or *Not measured yet*. See below. |

#### The equaliser

![The equaliser](images/panel-equaliser.webp)

Ten bands, an octave apart from 31 Hz to 16 kHz, each from −12 to +12 dB;
or, for a setting of your own, **free bands** (see below).
**Each output keeps its own**: the DAC, HDMI and optical each remember
whether the equaliser is on and which setting it uses, and the page says
which output it is setting.

- **On or off**, at the top. Off, with nothing else using the equaliser's
  stage, the sound is untouched, bit-perfect, as it always was. Switching
  it on or off then reopens the output, so what is playing stops; start it
  again if it does not carry on. While room correction or the speakers'
  alignment, *Balance* off centre, *Loudness* or *Crossfeed* uses the stage,
  it is heard after a moment's dip instead, and off is no longer
  bit-perfect.
- **A setting**: one of the presets - *Flat*, *Rock*, *Pop*, *Jazz*,
  *Classical*, *Electronic*, *Hip-hop*, *Acoustic*, *Vocal* and *Late
  night* (more bass and treble for listening quietly) - or one of your own.
  Choosing one is heard at once, after a moment's dip in the sound (a
  switch, rather than a click), and the bands move to it.
- **The bands**: drag one up or down; the change is heard as it moves.
  Moving a band of a preset or of one of your own makes it **Custom**
  (*From Rock · not saved*), until it is saved.
- **Save as…** keeps the bands as one of your own, under a name: up to ten,
  shared by every output. One of your own can be **renamed** or **deleted**;
  an output that uses a deleted one goes back to *Flat*. On the panel, type
  the name with a keyboard plugged into the player or from the phone's
  touchpad.
- **The note under the bands** says how far the music is lowered so that it
  does not clip, and that the volume gives it back - *Lowered by 8 dB so it
  does not clip; the volume gives it back up to 49%* - or that nothing is
  lowered when every band is at 0. The lowering is how far the bands rise
  together, and 3 dB more whenever a band is moved: even a cut makes a loud
  passage peak a little higher. Up to that volume a setting plays
  as loud as *Flat*; above it, a little quieter, up to the lowering at
  100 %, and the quick change says so. With *Volume* on *Fixed* there is no
  volume to give it back with: the music plays that much quieter, and the
  note says to turn the amplifier up to match.
- **Off is bit-perfect** only when nothing else uses the equaliser's stage:
  with *Balance* off centre, *Loudness* or *Crossfeed* on (Settings →
  Audio), or room correction, the page says *Off* and the note names what is
  in use.
- **DSD** plays untouched: while a DSD track plays natively, the equaliser
  stands aside, and it is back for the next PCM track.

Every source plays through it - Lyrion, Spotify, AirPlay, Bluetooth, Plexamp and Roon -
and the visualiser shows the music as it arrives, before the equaliser.

**Free bands (parametric)**. **Make parametric**, beside *Save as…*, turns
the setting in use into free bands with the same sound, as *Custom*; save it
to keep it. In your list such a setting is marked *Parametric*. Its page
draws the true response, from 20 Hz to 20 kHz, with one numbered point for
each band:

- **Drag a point** across for its frequency and up or down for its gain;
  the change is heard as it moves. The point moves once the finger has
  moved a little, so a tap only chooses its band.
- **The chosen band** - its number lit, in the row of bands under the
  graph - has its **type** (*Peak*, *Low shelf* or *High shelf*) and its
  **frequency**, **gain** and **width** on steppers, for exact values and
  the remote's D-pad: a semitone, 0.5 dB and a sixth of an octave a step.
  On a bar screen the type is one button that steps through the three. A
  new type, like taking a band out, is heard after a moment's dip in the
  sound.
- **+ Add band** places a peak at 0 dB in the widest gap; **Remove** takes
  the chosen one out. Up to 12 bands, each from 10 Hz to 20 kHz and −20 to
  +20 dB.
- **Channel**: *Both* edits the two sides together; *Left* or *Right* edits
  one, and the other side's curve shows dashed where it differs. A setting
  whose sides differ opens on *Left*. Editing under *Both* makes the two
  sides the same.

![Free bands, the left side chosen](images/panel-equaliser-parametric.webp)

On the phone the bands are rows under the curve; tap one to open its type
and steppers.

**Headphone profiles**. **+ Headphone profile**, at the foot of your list,
searches **OPRA**, Roon Labs' open database of headphone corrections (most
of them fitted by AutoEQ to published measurements): type the maker or the
model, pick one, **Add**. It joins your settings as a parametric one, marked
*Headphones*, with who made it, and the output then uses it; change it like
any other. The first search fetches OPRA's list over the internet (about
13 MB), kept on the player for a month. Use it on the output your headphones
are on - the headphone jack, or a USB DAC with a headphone output -
together with *Crossfeed* if you like.

#### Room correction

![Room correction](images/panel-room-correction.webp)

The player measures the room with a USB measurement microphone at your seat.
**In the bass**, below 250 Hz, it cuts the peaks the room adds - **only
cuts**: a dip stays as it is, since more power does not fill it - towards a
gentle rise below about 80 Hz (+3 dB), not flat. **Above the bass** it evens
out the room's broad bumps and dips, **by 3 dB at most, up or down**, towards
the speaker's own balance: the slope your speakers have in the room is kept,
and nothing above 14 kHz is touched. **Each output keeps its own**, as with
the equaliser, and so does how far it reaches: **Bass** or **Full range**.

**What it needs**: a miniDSP **UMIK-1**, plugged into one of the player's USB
ports, and its **90° calibration file** from miniDSP's page, which asks for
the serial on the microphone's label. Other microphones are not supported
yet.

**Measuring is done from the phone**, which you hold at the seat while you
move the microphone; the player's screen shows that it is measuring, with
nothing to press. On the player's screen, *Measure or check, from your
phone* (or *Measure again*) shows a code that opens this page on a phone.

1. *Settings → Audio → Room correction* lists what is needed: the
   microphone, its calibration and a quiet room - about 20 minutes, the
   check included. When the speakers have been checked before, it shows
   when, and what was set, and asks **Has anything changed since?**
   *Nothing has changed* measures with the speakers as they are, without
   checking them again (about 18 minutes); *Something has changed* - a
   speaker moved or turned, a cable, the amplifier or your seat - checks
   them first. The
   first time, **Choose the file** takes the 90° file (*miniDSP's page* is
   where to get it); a 0° file, or one that is not a calibration file, is
   refused with **Choose another file**. A file given before the full range
   was measured is asked for again: *Choose its file again*. **Measure**:
   what is playing stops, on every source, and nothing can play until the
   measurement ends.
2. Put the microphone where your head is, on a stand at ear height,
   pointing at the ceiling, and tap **Start**. Keep the room quiet
   throughout: the sweeps rise from a low rumble to a high whistle.
3. The player listens to the quiet room, then soft noise gets louder until
   the microphone hears about 60 dB, the level of a conversation, never
   above the output's *Maximum volume*. If it stops short, the phone says
   how loud it got: turn the amplifier up a little and tap **Try again**.
   From 45 dB, **Carry on anyway** measures at that level, with the room's
   noise weighing more in the result; under 45 dB, or less than 15 dB over
   the room's own noise, **Try again** only.
4. **The speaker check**, before any measuring (skipped when nothing has
   changed since the last one). At your head, a few short
   whistles from the left, the right and the left again tell how much
   further one speaker is than the other, whether one is wired the other
   way round, and how much louder one is. Then the phone asks you to move
   the microphone to the second position, about 40 cm to the left of your
   head and a little higher, and tap **Check here**: the whistles play
   again, and the left speaker must sound nearer there. The phone then
   lists what it found: left and right the right way round, wired the same
   way, the nearer speaker delayed so both reach your seat together, and
   the louder one turned down to match the other. Something wrong is said
   with what to do: a speaker with its + and − wires swapped (swap them at
   one speaker, amplifier off), left and right swapped (swap the two
   speaker cables, or the microphone went to the right), or a speaker more
   than 34 cm further than the other (move it, or **Measure anyway**).
   **Check again** runs the check again once it is put right, from your
   head. In a room too noisy for the whistles, nothing is delayed or
   matched, and the list says so.
5. **Measure** starts at your head again. Each speaker plays two sweeps on
   its own, about a minute a position; each sweep follows a short whistle
   from the left a second before it, so the player can add the two
   speakers up to get both together, without playing them.
   Then move the microphone where the phone shows - five positions: your
   head; about 40 cm to its left and a little higher; 40 cm to its right
   and a little lower; 30 cm in front; 30 cm above - step back and tap
   **Measure here**; three seconds later the sweeps play. The drawing shows
   one move at a time: from above, the stand across the floor along a ruler
   in 10 cm steps; then from the side, its height against a scale. The
   distances are a guide: placed by eye is enough. It never moves on without the tap. A sweep
   spoiled by a noise (a door, a voice) is measured again; the room's
   steady noise is no reason to, so where a sweep stands well over it, two
   that differ were disturbed, and elsewhere the sweeps are averaged
   instead. What stands too little over the noise is not corrected.
6. After the last sweep, *Working out the correction* lists what the
   player works out - the bass for both speakers, each speaker above the
   bass, how long the bass rings, the dips a cut cannot fill - and ticks
   each off as it is done; the player's screen says the same. The
   correction: the cuts in the bass, worked out from both speakers
   together - the bass of most music is the same in both, and what you hear
   is the two adding up - and the same on both speakers; above the
   bass, broad corrections for each speaker of its own. Your head counts
   as much as the other four positions together, and the bass is read in
   finer detail than above it, so a narrow peak is cut to its own width. A
   chart shows before (the average of the positions), the target and the
   expected after, for each speaker. A peak is cut,
   and a broad correction made, unless most positions would end further
   from the target; where the positions disagree, less is corrected.
   Under the corrections, **Dips left as they are** lists the dips the
   bass keeps, deepest three at most, each with what likely causes it and
   what may help: *the two speakers cancel* (each alone has no dip there),
   *a wall or the floor* about so far from one speaker (the player cannot
   tell which surface), or *only at some places* around your head.
   **Check it** measures the five positions again with the
   correction on, a tap at each again, showing each speaker as measuring
   does; at your head both also play together, to compare with the two
   added up - a sweep a noise spoiled is said and made again; when it has to
   play a little lower to leave room for what the correction raises, it
   takes more sweeps to make up for it. **Skip** keeps it as worked out,
   marked *Not checked*. After the check's last sweep, *Comparing before
   and after* ticks off its parts the same way. A correction above the bass that leaves the
   positions, as you placed them again, further from the target is taken
   out, and the result says so; your head counts as much as the other four
   positions together. If a position still ends further from the target
   than before, the result says which. **Ringing in the bass** shows, for the speaker
   shown, what is left of a note 0.2 s later in the four bands where the
   room rang most at your head, before and after - expected when the check
   was skipped.
7. **Keep it** switches room correction on, at the full range, and keeps
   the speaker check as the speakers' alignment, switched on; **Discard**
   leaves the output as it was. **Cancel**, at any step, leaves it as it was
   too, and so does ten minutes without a tap. A room already near the
   target, in the bass and above it, with both speakers the same distance
   away, has nothing to correct, and room correction stays off.

**Checking the speakers on their own.** On the phone's page, **Speakers**
has its own switch and **Check the speakers**: about two minutes - the
microphone at your head, the level, then step 4's check, at your head and
40 cm to its left. **Keep** plays the delay and the level from then on,
with room correction on or off, and leaves room correction as it was
measured; **Check again** or **Discard**. If a speaker moved enough since
the room was measured that the cuts in the bass can miss - the two speakers
add up differently there - the check says room correction no longer fits
exactly: **Keep**, **Keep and measure** (straight on to step 5, without
checking again) or **Discard**. Kept, room correction's card says so, and
**Measure again** is lit, until the room is measured again.

**On the phone the page is three steps** on one line, each marked done,
next or to do again, the next one lit - even before anything is measured:
**Playing now** first, saying what is heard, with **Hear it without**; then
**1 Speakers** (the alignment's switch, its rows, **Check the speakers**),
**2 Room** (room correction's switch, how far it reaches, its corrections,
**Measure the room** or **Measure again**) and **3 Checked** (the chart, the
ringing and the dips). When a later speaker check leaves the correction
behind, step 2 turns amber with **Measure again** at its top.

**Earlier**, under the steps, keeps every measurement and every speaker
check, newest first: when, how close it came, any position further from the
target. A measurement opens in place with its chart, drawn from its own
check, and **Go back to this one**: its correction plays at once, the one it
replaces moving into *Earlier*, nothing lost. The speakers' alignment it was
measured with comes back with it; if that differs from today's, you choose -
its own, if the speakers are back where they stood, or today's, and room
correction then says it no longer fits exactly until the room is measured
again. A backup carries *Earlier*, so a restore brings it back; a factory
reset clears it with the rest.

On its page:

- **On or off.** Off, the correction is taken out; with the equaliser and
  the speakers' alignment also off, the sound is untouched, bit-perfect. With the equaliser off,
  switching it on or off reopens the output, so what is playing stops.
- **Reaches**: **Bass** (up to 250 Hz) or **Full range** (15 Hz to 20 kHz),
  a tap heard at once, so the two compare by the choice itself. A
  measurement made before the full range could be measured reaches the bass
  only: *Full range* asks for **Measure again for the full range**. *Full
  range* is marked **Limited testing**: so far it has been tried in one
  room. Problem reports help.
- **Speakers**, on the phone's page: when they were checked, a ticked row
  for the wiring, how much further one is and how much later the nearer
  plays, and how much the louder is turned down; its own switch, heard at
  once with room correction on or off. On the player's screen the switch
  sits beside room correction's, with the delay and the cut under its
  name; a correction the speakers have moved away from is said in the last
  measurement's card, and *Measure again* is lit.
- **Hear it without** (*A/B*): no room correction and no alignment, to
  compare, heard at once, and amber while set. It stays where you put it, after a restart
  too, until switched back.
- **Measured** says when, at how many positions and how far.
- **The level stays the same** across the three: the broad corrections may
  raise by up to 3 dB, so the player lowers the music that much before them,
  and the volume gives it back - except near the top of the volume and with
  *Fixed* volume, where the music plays up to 3 dB quieter with room
  correction on, *Bass* and *Without* alike.
- **The chart**, for the left and the right speaker, in two parts: the bass,
  and above it on a closer scale (±5 dB) - side by side on the panel and the
  bars, one under the other on the phone. Before, the target (dotted: the
  bass rise joined to the speaker's own slope) and after - measured, or
  dashed and *expected* when the check was skipped. The **Each position**
  switch under it adds each position's own curve; it starts off. The shading
  is what the correction cuts and raises; where the measured after strays
  from it, that is the room and the microphone's place, not the correction.
  With *Bass* chosen, above 250 Hz is left alone. **Left** and **Right** each
  show that speaker alone, in the bass too. The cuts in the bass are worked
  out for the two together, the same on both, so on its own a speaker can
  sit well off the target there, as the line under the chart says; above
  the bass each speaker is corrected on its own.
- **The corrections**, on the panel's page: in the bass, narrow cuts; above
  it, broad, up or down. A long list scrolls, and fades at the foot of its
  card while there is more below.
- **Measure again** replaces the measurement once the new one is kept.
- **DSD** plays untouched: room correction stands aside while a DSD track
  plays natively, and is back for the next PCM track.
- A player in a group measures once it has left the group.

### Display — *Screen and idle*

| Setting | What it does |
| --- | --- |
| Personalise | Asks again, on your phone, how you listen, whether the phone's touchpad works the screen, and what the screen shows - the questions after first-time setup - starting from what the player has now. The player's screen shows a code to the page. |
| Attached screen | The display in use, by its name (a TV by the name it gives). **Change** picks the screen's model from the list, by maker; it sets the layout, Standard or Bar, and which visualiser skins are offered. A screen not in the list is shown as *Other screen* with its size. A DSI screen the Pi finds by itself - the Raspberry Pi Touch Display and those built to answer as one - is shown as *Raspberry Pi Touch Display or compatible* until its model is picked. Another DSI model needs a line in the Pi's boot settings, which choosing it writes: the player restarts and asks *Keep this screen?*, and goes back by itself if the screen stays dark. A four-lane DSI model is listed only on a Pi 5 or a Compute Module (the JDI 7" on a Compute Module only): a Pi 4's display connector carries two lanes. |
| Screen port | Which port the screen is on: *DSI*, the Pi's own display connector, when a DSI screen is connected or was left black by choosing an HDMI port here, and the HDMI ports. A DSI screen is the screen unless an HDMI port is chosen here, which leaves the DSI screen black. The tile and its list show what is plugged into each port - the screen, another device by its name (a sound bar or receiver), *sound* when the sound goes to that port; a port with nothing connected is greyed. A change that alters the picture restarts the player and asks *Keep this screen?*. The port chosen stays the screen, even with a touch panel on the other port, and a TV chosen stays the screen while it is off: its picture comes when it is switched on. Choosing a port again brings back the screen kept there, with its model and rotation. A screen moved to the other HDMI port is moved there at the next start, once; if it is not kept, the player stays as it went back until a screen or port is chosen. **A TV can be the screen**: it runs at 1920 x 1080 (or the largest 16:9 size below it that it offers), and since it has no touch, *Keep this screen?* is answered on the phone page, as for any screen not in the list. A listed touch screen is answered on itself, and on the phone page too when the player cannot tell that its touch works. A touch panel left on the other port is switched off. A port that is not the screen shows black. If the TV crops the edges of the picture, set its picture size to *Just Scan* or *Original*. When the TV's port also carries the sound, display standby only blacks the picture, so the music goes on. On a board with one HDMI port, the row only says what is on it. |
| Progress bar | How the progress bar looks for music from the Lyrion library, on the screen and on phones: **Solid shape** or **Separate bars** show how loud the song is from start to end; **Plain bar** does not. Shown while the Lyrion client is on. |
| Text size | How large the writing on the player's screen is: 90 % to 130 %, 100 % as it comes. The screen changes at once; Home's tiles grow with larger text. Pictures, buttons and the layout keep their size, so long titles are cut short sooner at large sizes. A phone keeps its own size. |
| Theme | How the player looks: Deep Teal, as it comes, or one of five others - Bauhaus and Sage (light), Velvet, Ink and Gauge (dark). A theme changes the colours, the corners and the typeface of figures and labels; nothing moves or changes size. It applies at once, on the player's screen and on every phone showing this player; each player has its own. The idle screen keeps its own look, white over its picture, as do the visualiser's skins and the boot screen. |
| Screen rotation | For a screen mounted the other way up. |
| Screen brightness | How bright the screen's backlight is, 10 % to 100 % (100 % unless changed); applies at once. Only on a screen whose backlight the player can set: a DSI screen. |
| Headless | Turns the player's screen off; settings that only affect the screen are hidden while it is on, the screen in use, its ports and its rotation included. |
| Display standby: Scheduled standby, Standby times | With *Scheduled standby* on, the screen goes off during the standby times whenever nothing is playing (on a DSI screen, its backlight). Up to six times, each a start and an end - picked from a grid of hours and quarters - on the chosen days; one may run past midnight, counting for the day it starts. |
| Display standby: Back to standby after | A screen woken during a standby time goes dark again after this long with no touch and nothing playing (2 minutes unless changed; up to 30). |
| Home Assistant dashboard: Dashboard address | The address of the room's Home Assistant dashboard. Home Assistant has to allow it to be shown and let the player in - see [A Home Assistant dashboard](#a-home-assistant-dashboard). Empty, nothing of the dashboard shows. |
| Home Assistant dashboard: Dashboard button | The button that puts it up: in the bar's pull-down controls, beside the visualiser on Now Playing, and on the phone page. On unless changed, once an address is set. |
| Home Assistant dashboard: Dashboard instead of the idle screen, Dashboard times | At the times set - the same grid as the standby times - the dashboard comes up where the idle screen would. Off unless changed. |
| Home Assistant dashboard: Pages from Home Assistant | Lets Home Assistant put a page of its own on the screen for a while - see [A page from Home Assistant](#a-page-from-home-assistant). Off unless changed; turned off, a page showing goes. |
| Touchpad: Phone touchpad, Pointer speed, Pointer style | The phone's touchpad (section 8). |
| Volume: Show volume when changed elsewhere | A phone's volume change opens the drawer; the panel's own changes do not. |
| Volume: Volume drawer auto-hide | How long the drawer stays when a change from elsewhere opened it. |
| Photo service and location: Pixabay API key, Location | Shared by both screens below. The key is for online wallpapers (Pixabay, free). The location is for the weather and for the wallpapers' seasons and holidays; until one is set, the country comes from the time zone. |
| Home screen: Home screen list, Items in the strip | With the Lyrion client on: what the row under Home's cards shows, and how many. |
| Home screen: Clock on the waiting screen | With the Lyrion client off: the time, date and name in the top left. |
| Home screen: Background and the rows after it | With the Lyrion client off: the waiting screen's own picture, set apart from the idle screen's, with the same rows as below (no artist pictures). |
| Idle screen | On or off. Off (the default on a new player), the panel stays on what it shows and the rows below are hidden. |
| Idle screen: Screen, Timeout | The built-in clock-and-weather screen, or an external page; and after how long, with nothing playing and nobody touching the panel. |
| Idle screen: Background | **Gexis wallpapers**, the player's own pictures; artist pictures from the library, which show the player's own while the Lyrion client is off; online wallpapers (Pixabay); pictures on the device (a camera's JPEG over 300 megapixels, or another picture over 50, is passed over); or black. |
| Idle screen: Wallpaper topics | With online wallpapers. *Space* (galaxies, nebulae, astronomy) and *Calm* search Pixabay's selected photos; the others are Pixabay's own categories. Choosing several mixes them. On a bar, panoramas are mixed in with the other photos. |
| Idle screen: Wallpaper styles, Follow the time of day | With Gexis wallpapers: the chosen styles (Calm, Colourful, Psychedelic), and the hour's pictures (dawn, day, dusk, night). |
| Idle screen: Seasons, Holidays | *Seasons*, with Gexis wallpapers: the season's pictures join the styles, by hemisphere. *Holidays*, with Gexis wallpapers or online wallpapers: on New Year, and on Christmas and Easter where they are public holidays, only those days' pictures show; Easter follows the Western or Orthodox date by country. |
| Idle screen: Background brightness, Change the picture every | How dark the picture is behind the text, and how often it changes. |
| Idle screen: Clock, Clock format, Weather, Forecast, Weather icons | What the idle screen shows over the picture; forecasts come from Open-Meteo. *Weather icons* draws them in one of seven styles: Solid, Duotone, Neon, Modern (frosted glass), Futuristic (a heads-up display), Photographic (the real Sun and Moon, from NASA photographs) and Atmospheric. |
| Idle screen: Weather icon motion | *Animated* or *Static*. Animated icons use about half of one of the Pi's four processor cores while the idle screen is up; Static uses almost none. |
| Visualiser: Timeout, Stop when nothing is playing | When the visualiser takes the screen while music plays, and when it gives it back. |
| Visualiser: Skin type, Rotate skin per track, Skins in rotation, Skin | Which skins it uses. With *Rotate skin per track* on, each time the visualiser opens and at every track it shows a skin of the type at random, every one once before any comes back. *Skins in rotation* narrows that to the skins ticked: they are listed by type, with *All* and *None* for each, and tapping a name previews it; with none ticked, every skin of the type takes its turn, and with *Skin type* on *All*, only the ticked ones do. Off, it keeps the *Skin* chosen: tap a skin to preview it, then *Use this skin*. |
| Visualiser tweaks | How smoothly the needles move, how far they follow the volume, how high they read (*Gain*), and whether turntables and tapes turn (off, they turn at the slowest the visualiser allows, close to still). Only what the chosen *Skin type* draws is listed: the needles' rows for skins with meters, the turntables' and tapes' animation for those (and Fanart, mostly turntables), and the record speed for turntables. *All* lists everything. |

### Enrichment — *Lyrics and artist info*

| Setting | What it does |
| --- | --- |
| Enrichment | Looks up what a source does not send: lyrics, biographies, covers, artist pictures. |
| Lyrics | Fetches lyrics, synchronised where available. |
| Look up missing artwork | Finds a cover for sources that send none (Bluetooth, radio). |
| ListenBrainz token | For the artist page's *Popular* list where your Plex library has none; a free token. |
| fanart.tv key, TheAudioDB key | Optional keys for artist pictures and album covers. |
| Confidence threshold | How sure the match must be (recommended 90 %). Below it, nothing is shown rather than something wrong. |
| Lyrion Client: Find portraits and covers | Looks up every album artist's portrait and every album's cover - in your Plex library first while *Information from Plex* is on, then on fanart.tv and TheAudioDB - keeps Lyrion's where none is found, and shows what the last run found. |

### Plugins — *What is installed beyond the player itself*

Optional parts, each with its own switch: the **visualiser skins** for this
screen's size, **AirPlay** (in the player already, nothing to download;
on for a new player, off on one updated from an earlier release; marked
*Limited testing*),
**Roon** (Roon Bridge, downloaded from Roon Labs) and the **Lyrion Server**, among
others; **Plexamp** and the **Beszel** monitoring agent and hub come from the
plugin catalogue. A plugin that needs software from its maker
downloads it when switched on. Setup offers the same plugins, Plexamp
included, and the first start shows each download arriving.
Each plugin's switch says its version (for example *Version 0.4.7*); the
software it downloads is named, with its own version, on the line below once
it is installed.
While Beszel is on, its heading in **System**, above the hub address, token
and key, says whether the agent has reached its hub: **Connected** in green,
**Connecting** in orange for its first minute, **Not connected** in red after
that. A Hub public key that is not one is refused when it is saved.

**Add plugins**, the page's first row, lists every plugin that can be added:
the player's own optional ones not added yet, and plugins by other authors
from the Gexis Player plugin catalogue, grouped as their settings are, with
the number of updates waiting. The page itself lists what is added to this
player, each plugin tagged with where it came from: *Gexis Player*,
*Catalogue* or *Uploaded*. One of the player's own is added with *Add* (and
its software downloads, if it has some). One by another author shows what it
does, who wrote it, its licence and its source; each version was checked and
read before it was listed, but none is part of Gexis Player: *Add* first says
so, and lists anything it asks for beyond what every plugin may do (the TV's
HDMI-CEC connection, the GPIO pins, USB devices). It downloads in its tile,
the player restarts once to finish, and it arrives switched off. A newer
version shows *Update to …* on its row; nothing updates by itself, and a
version that asks for more asks first. On a phone or computer, *Upload a
plugin*, at the end, installs one from a file, one file at a time; a file the
player will not take (damaged on the way, say) is refused with the reason. If the catalogue withdraws a
plugin, its row says why and it keeps running; if it blocks one, found to do
harm, the plugin is switched off at once and its switch stays off. *Remove*,
on the row of a plugin that is switched off, takes it off the player and back
to *Add plugins*; its settings and sign-in stay, for when it is added again,
unless *Keep its settings and sign-in* is turned off. A plugin whose settings
this version of the player cannot use shows *Needs attention* in place of its
switch: it runs without them until it is removed or replaced by a version that
fixes them. After a restore, plugins
from the catalogue are installed from it again, unless it has withdrawn them
since; an uploaded one needs uploading again. The player reads the catalogue
from GitHub once a day and when *Add plugins* opens, and more often while a
plugin waits to be installed again.

### System — *The player, its network, updates and maintenance*

Everything about the player itself, under seven headings.

**This player**

| Setting | What it does |
| --- | --- |
| Device name | One name for everything: the network address (*name*.local), the Lyrion player, the Spotify and AirPlay device and the Bluetooth name. A name is one line of text. |
| Time zone | Taken from the network; set it by hand only when that is wrong. |

**Network**

| Setting | What it does |
| --- | --- |
| Wi-Fi | The networks in range and the ones the player knows. The connected network shows its speed; tap it to see its signal (dBm and %), speed, band and channel, and the player's address, updated every few seconds. A closed lock marks a secured network that needs its password; an open lock, one whose password the player already has. Under the connected network's details, its address can be set by hand the same way as the cable's, and kept the same way. |
| Cable | Shown while a network cable is plugged in: *Connected · 1000 Mb/s · address*. Tap it to see the address, gateway and DNS, and to set the address by hand (*Manual*: the address with its prefix, the gateway, one or two DNS servers) or back to *Automatic*. After *Save*, open the player at its new address and tap *Keep* within 60 seconds; otherwise the old address comes back by itself. While the cable is in, the Wi-Fi is off and its networks stay saved; unplug the cable and the Wi-Fi connects again by itself. |

**Updates**

| Setting | What it does |
| --- | --- |
| Software update | What is installed, what is waiting, and *Check for updates* / *Update* (section 11). |
| Change logs | What changed in the last 10 releases. |
| Updates | *Automatic* installs a waiting release at night, never while playing. |
| Update channel | *Testing* gets each release first, *Stable* once it has been tried. Recommended: Stable. |

**Backup and reset**

| Setting | What it does |
| --- | --- |
| Back up now | Saves the settings, the library's pictures, the paired devices and the device's configuration into the Backups share. |
| Restore | Puts a backup from the Backups share back and restarts the device. On a phone or computer, *Download* beside a backup saves it there, and *Add a backup* puts one from there in the list (checked first; it is not restored until you choose it). A backup that is empty or damaged says so on its line and offers only *Forget*. A freshly flashed card can restore one during setup instead, straight from the phone: setup asks for this player's output (with its volume type) and screen, and its *Check it over* lets you change the name too. |
| Reset to factory settings | Puts the player back as on a freshly flashed card, then restarts into setup. Everything goes: every setting and the name, the settings and idle page chosen when the card was flashed, the Wi-Fi networks, paired devices and sign-ins, the skins and plugins, the Lyrion Server's library, the screen's browser data, and the backups kept on the player (the Backups share stays, empty). The music folder, its playlists and the Pictures share stay. Download a backup first under *Restore*. To confirm, hold *Hold to reset and restart* for 3 seconds, until its bar fills; letting go earlier cancels. The screen and every phone then say the player is resetting; a phone also says how to reach setup. The installed version stays. |

**Help**

| Setting | What it does |
| --- | --- |
| Problem report | On a phone or computer, three steps. What happened: in your own words, and how often. Preparing: the player gathers its logs, versions, hardware and settings, ticking each line of a checklist as it goes - including what it took out: addresses, names, networks, shares, keys, USB devices' serial numbers and what you play. Send: *On GitHub* opens the report there filled in with what happened and the log's last errors (needs a GitHub account; the full file can be dragged onto it too), or *By e-mail* downloads the file to send to the address shown. Nothing leaves the player until you send it; read the file first. The prepared report stays on the player for an hour. On the screen it says where to open it instead. |
| Hardware feedback | On a phone or computer, three steps. The screen: a test pattern on the player's screen, with four circles to tap on a touch screen, which measures where the touches land, and two questions. The sound: a short test tone at 44.1, 96 and 192 kHz played at the current volume (not while a source holds the sound card, even paused: stop it first), and three questions. *Did the music sound right?* must be answered: GitHub needs it. Anything else: your own notes, if any, and what the player adds for you, to read before it goes. Without a screen, or with Headless on, it starts at the sound and has two steps. Then the same Send step as the problem report: *On GitHub* opens the feedback there, filled in with what the player reads of them (never a serial number or anything about you) - *Create* on GitHub sends it - or *By e-mail* downloads it as a text file to send to the address shown. The player keeps the last one: the row shows when it was made, with *Send again* and *Start over*, until the sound card or screen changes. It helps others see what works before buying. A week after a sound card or screen that is not Tested is first used, a line at the top of System offers it once; × puts it away for good. |
| Debug logs | Keeps the logs across restarts, for tracking down a problem. |
| API explorer | For building apps and home automation: shows the player's API at its address followed by `/api`, where every route is described and can be tried against this player - restart and reset included. Off by default. |

**About**

| Setting | What it does |
| --- | --- |
| Legal, Credits | The licences, and everyone whose work is in the player. |

**Power**

| Setting | What it does |
| --- | --- |
| Reboot | Restarts the device; playback stops. |

## 11. Updates

When a new release is waiting, **Settings → System → Software update** shows
it with its notes. A player several releases behind shows the notes of every
release it skips, newest first, each under its number and date. What it
shows is from the last check, which runs every night; **Update…** checks again
first, so it offers what the channel holds now, with its notes. **Update**
runs six steps, each ticked as it finishes:

1. download;
2. back up the settings;
3. stop playback;
4. install;
5. restart the player;
6. check that it answers.

The panel shows the steps full-screen and keeps them up, all ticked, until
you press **Done**.

The backup from step 2 is listed under *Restore* as *before an update*. The
player keeps the newest three of these and deletes older ones; a backup made
with *Back up now*, or copied into the Backups share, is never deleted.

*Check for updates* pressed while an update is being installed - the
automatic one at night included - shows that install's steps instead, with
*An update is being installed. Check for updates again once it has finished.*

On the player's own screen, *Update* (or *Continue*, when music is
playing) goes straight to the full-screen update view.

If something goes wrong during the install, the player puts the previous
release back by itself. If an update stops without finishing, the panel lets
go after about half a minute, and *Software update* shows what the updater
last reported. When the player starts again after a power cut during the
install, it finishes the install and restarts once more, or puts the
previous release back. An install found cut short later, by *Check for
updates* or the check at night, is finished once nothing is playing, and
the device restarts; while music plays, it waits.
