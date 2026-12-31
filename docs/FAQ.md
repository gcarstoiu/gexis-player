# Gexis Player: questions and answers

For people who use the player day to day. It describes the player as of
the release it ships with. Setting names are written as they appear in Settings, with
their place: *Settings → Audio → Maximum volume* means the Audio page, row
*Maximum volume*. Settings opens on the screen and, in the same form, on any
phone or computer on the same network.

---

## Sound and playback

**The music stutters, and Settings will not load on the phone. What is wrong?**
Most likely the player's Wi-Fi connection is poor. On one player, a large
13.3″ screen setup (the panel, its power supply or its HDMI cable) jammed the
player's Wi-Fi: a fifth to a third of the network traffic was lost, which was
heard as stuttering and seen as Settings failing to load on the phone. With
that screen unplugged, or swapped for another, the network was clean again.
Try the player with the screen unplugged for a moment; if the stutter goes,
move the screen's cable and power supply away from the Pi, try another cable,
or connect the Pi to the router with a network cable, which avoids the
problem entirely.

**There is a hum that goes away when the screen's touch cable is unplugged.
What is it?**
Most likely a ground problem, not the player's software: the touch cable is
a second connection between the screen and the Pi, beside HDMI, and a small
current finds its way into the ground the DAC and amplifier share. A USB
isolator breaks that ground: a high-speed (480 Mb/s) one on the USB DAC's
cable removed it on a test player, where one on the touch cable did not. The
music keeps its full resolution through a high-speed isolator. The causes, how
to tell them apart and the other remedies are in the
[hardware guide](HARDWARE.md#hum-from-a-touch-screens-usb-cable). Never
remove an earth connection to cure a hum.

**Will a library scan by the Lyrion server interrupt the music?**
It should not. The Lyrion server runs at the lowest priority, and 40 minutes
of playback during a full scan of a large library had no gaps. The Pi
does get warm during a scan (close to the temperature where a Pi 4 starts
slowing itself down), so a heatsink or fan is recommended.

**There is a click at the start of some tracks. Why?**
It happens when the next track has a different sample rate from the last
(for example 44.1 kHz followed by 96 kHz). The DAC clicks when its clock
changes. It is the price of bit-perfect playback: each track is sent at its
own rate, without resampling. Tracks at the same rate play on without it.

**Is the sound bit-perfect?**
Through a DAC with its own volume control, yes, up to 24-bit / 192 kHz: the
volume is set in the DAC's own hardware, not by changing the samples. Three
exceptions: over HDMI the sound is not bit-perfect; with *Settings → Audio →
Volume* on *Software* it is not bit-perfect below 100 %; and Plexamp lowers its
volume inside its own software, so below 100 in the Plexamp app it is not
bit-perfect either. With the equaliser, room correction or the speakers'
alignment on - or *Balance* off centre, *Loudness* or *Crossfeed* on - the
sound is changed on purpose, so it is not bit-perfect; with all of them off,
it is as before.

**Is there an equaliser?**
Yes: *Settings → Audio → Equaliser*, and from the volume drawer, the bar's
tray or the button beside the phone's volume for a quick change. Ten bands from 31 Hz to
16 kHz, presets (*Flat*, *Rock*, *Pop*, *Jazz*, *Classical*, *Electronic*,
*Hip-hop*, *Acoustic*, *Vocal*, *Late night*) and up to ten of your own.
Each output (the DAC, HDMI, optical) keeps its own setting, and it is off
until switched on. Every source plays through it. A setting of your own can
also be **parametric**: up to 12 free bands - peaks and shelves at any
frequency, gain and width - set for both sides together or each on its own.

**Is there a balance control?**
Yes: *Settings → Audio → Balance*, up to 12 dB quieter on one side, kept for
each output. Turning it never makes the other side louder. Off centre, the
sound is no longer bit-perfect. Room correction already matches the two
speakers' level; balance is for a seat that is not in the middle. It adds
to room correction's match, which its sheet names, for example *the right
speaker down 1.5 dB*.

**Can it correct my headphones?**
Yes, from OPRA, Roon Labs' open database of headphone corrections (most of
them fitted by AutoEQ): in the equaliser, **+ Headphone profile**, search for
your model and add it. It becomes one of your settings, parametric, and can
be changed like any other. For a more speaker-like stereo picture on
headphones, *Settings → Audio → Crossfeed* (Light, Medium or Strong).

**Is there a loudness control?**
Yes: *Settings → Audio → Loudness* adds bass as the volume goes down, and
nothing at high volume. Ears hear less bass when music is quiet, and it gives
that back as the international standard for hearing (ISO 226) describes; the
treble needs next to nothing, so it is left alone. It follows the player's
volume, so it is not offered with *Volume* on *Fixed*. Where it starts and how
strong it is are set under it (*Loudness starts below*, *Loudness strength*):
play at the loudest you usually listen and use that volume as the start. Just
below the start it adds little, as ears ask for little there; the quieter the
music, the more. It also has one slider, from *Off* to 20 dB, in the volume
drawer, the bar's equaliser band and the phone's Loudness sheet. The *Late
night* preset is a fixed version of the same idea.

**Does the equaliser make the music quieter?**
Not at most volumes. A band that rises would clip a loud passage, so the
music is lowered first by as much as the bands rise together, and 3 dB more:
filters, cuts included, make the peaks of loud music a little taller than
the curve shows. The volume then gives the same amount back: a setting plays
as loud as *Flat* at the same volume, and going back to *Flat* changes
nothing but the bands. Only near the top of the volume is there not that
much left to give, so there the setting plays a little quieter than *Flat* -
up to the lowering at 100 %. The note under the bands says how much is
lowered and up to which volume it is given back (*Lowered by 8 dB so it does
not clip; the volume gives it back up to 49%*). Cutting only lowers by the
3 dB; with every band at 0 nothing is lowered. With
*Volume* on *Fixed* the player has no volume to give it back with: the music
plays that much quieter, and the amplifier is turned up to match.

**Does the equaliser change DSD?**
No. Native DSD plays untouched: the equaliser stands aside while a DSD track
plays, and is back for the next PCM one. Room correction does the same.

**Can the player correct my room?**
Yes: *Settings → Audio → Room correction*. With a measurement microphone at
your seat, the player first checks your speakers - left and right the right
way round, wired the same way - and delays the nearer one and turns down the
louder one so both reach you together and equally loud; then it plays sweeps
through them at five positions around your head. In the bass it cuts the peaks the room adds below 250 Hz,
towards a gentle rise below about 80 Hz - only cuts: a dip stays, since more
power does not fill it. Above the bass it evens out the room's broad bumps
and dips by 3 dB at most, up or down, and keeps the balance your speakers
have. *Bass* or *Full range* chooses how far it reaches, heard at once;
each output keeps its own, and *Hear it without* compares with none at all.
The speaker check also runs on its own, in about two minutes (*Check the
speakers*): the delay and the level it sets have their own switch and play
with room correction on or off. After a measurement, the result shows how
the bass's ringing changed and explains the dips it leaves.

**Can I go back to an earlier room measurement?**
Yes. On the phone, *Earlier* under the room page's three steps keeps every
measurement and speaker check; open one and **Go back to this one**. The one
playing is kept too, so you can come back to it.

**What does *Limited testing* beside Full range mean?**
Room correction above the bass has so far been tried in one room. It is
designed to change little - 3 dB at most, broad - and the check after a
measurement takes out any correction that leaves the positions further from
the target, and says if one still ends further, but it has
not yet met many rooms and speakers. *Bass* keeps the bass correction alone,
and a problem report (*Settings → System*) helps.

**Why is the music quieter at full volume with room correction on?**
Above the bass the correction may raise by up to 3 dB, so the player lowers
the music that much first, as the equaliser does for a boost, and the volume
gives it back - all of it, except near the top of the volume. With *Fixed*
volume it cannot: the music plays up to 3 dB quieter, and the amplifier is
turned up to match. The level is the same with *Bass*, *Full range* and
*Without*, so the three compare fairly.

**Which microphone does room correction take?**
The miniDSP UMIK-1, for now, with its 90° calibration file from miniDSP's
page (it asks for the serial on the microphone's label), chosen on the phone
when you first measure. Other microphones show as not supported yet.

**Can I measure the room from the player's screen?**
No: from the phone, which you hold at the seat while you move the
microphone. The screen shows that the room is being measured, and its *Measure
from your phone* shows a code that opens the page on a phone.

**Why is there no volume slider?**
*Settings → Audio → Volume* is set to *Fixed*. Fixed sends the full level all
the time, for an amplifier that sets the volume itself; the screen shows a
padlock instead of a slider, and mute still silences an output that has a
volume control of its own. To get the slider back, choose *Hardware* (the
sound card's own volume control) or *Software* (the player recalculates the
sound - not bit-perfect below 100 %). On an output with no volume control of
its own, such as HDMI, Hardware is greyed out and Software is used in its
place. Turn the amplifier down before switching to Fixed: in Fixed,
*Maximum volume* and Spotify's *Starting volume* no longer apply (both rows
are hidden), and every source plays at full level.

**With Fixed, Bluetooth goes silent when the phone's slider is at 0.**
That is the phone: with the slider at the bottom it sends silence. Anywhere
above 0, Bluetooth plays at full level in Fixed, as every source does; set
the loudness on the amplifier.

**What happens when I change the volume type while music plays?**
Playback stops and the sources reconnect on the new type at once - Hardware,
Software or Fixed alike - so the level never jumps to full in the middle of a
track. Start the music again when ready; the source that comes back starts no
louder than its *Starting volume*. Leaving *Fixed*, the volume goes back to
where it was before *Fixed* was chosen (or to the *Starting volume*, on a
player that started in *Fixed*) rather than staying at full.

**What happens when I change the output while music plays?**
The same as for the volume type: playback stops, the sources reconnect on the
new output, and the screen says so. Start the music again when ready; the
source starts afresh on the new output, no louder than its *Starting volume*.

**Does the music come back loud after a power cut?**
No. With *Volume* on *Software* (HDMI, for instance), the player sets the
volume it was left at before any source can start playing, so a source that
picks up where it was after a power cut starts at that level, not at full.

**Can the player be stopped from ever playing too loud?**
Yes: *Settings → Audio → Maximum volume*. Set it to 80 and the player is never
louder than the slider at 80, from any source. 100 % on the screen, in
Lyrion and on a phone then all mean that level, so no control shows a number
louder than what comes out. It does not apply with *Volume* set to
*Fixed*: then the player always sends the full level, and the amplifier is
what limits the volume.

**Spotify started much louder than the music before it. Can that be avoided?**
*Settings → Sources → Spotify Connect → Starting volume* (default 60 %) is the
loudest Spotify starts at when it takes over, whatever the Spotify app was
last set to; with Spotify Soloist on, the same setting is under *Settings →
Sources → Spotify Soloist*. Spotify starts at the level that was playing:
lower than the setting, it stays there; higher, it comes down to the setting.
The phone's slider moves to it, and for the first three seconds nothing the
phone sends changes the sound - Spotify sends the phone's own level a moment
after it connects. If the phone still shows another level after them, its
slider is moved once more; a change made on the phone in those seconds is
undone. AirPlay, which cannot move the iPhone's slider, starts at the
iPhone's own level instead, no louder than the setting. (Spotify's loudness normalisation is off on the player,
so at full volume it is as loud as Lyrion.) Like *Maximum volume*, it does
not apply with *Volume* set to *Fixed*.

**The bottom of the volume slider is very quiet, or the middle is too loud.**
*Settings → Audio → Volume curve* sets how the slider's travel maps to
loudness. *Cubic*, the default, puts half travel at −15.5 dB, the way most
volume controls behave. *Linear (dB)* spreads the decibels evenly, which
makes the lower half much quieter.

**Plexamp at the same number is quieter than Spotify or Lyrion. Why?**
Plexamp keeps its own volume. The Plexamp app's slider changes Plexamp's
level inside its own software; the screen's slider changes the DAC. The two
numbers are separate, and Plexamp's level comes on top of the DAC's.

**The volume panel opens on the screen by itself. Why?**
Someone changed the volume from a phone or app, and the screen shows it.
*Settings → Display → Show volume when changed elsewhere* switches this off,
and *Volume drawer auto-hide* sets how long it stays up. Changes made on the
screen itself never open it.

**Can Spotify and Bluetooth play at the same time?**
No. One source plays at a time, never mixed. Starting music from another app
takes the player over: the previous source is stopped first, a short
transition screen shows who is taking over, and the new one plays. Nothing
needs to be disconnected first.

**Can the transition screen be shortened or turned off?**
Yes: *Settings → Handoff → Show transition screen*, and *Transition screen
length* (1 to 5 seconds) for how long it stays up. A takeover still in
progress when the time runs out keeps it up until it finishes.

**When Spotify stopped, the player went back to Lyrion on its own. Why?**
*Settings → Handoff → Reclaim Lyrion when a session ends* is on. When Spotify,
Bluetooth or Plexamp stops, Lyrion then takes the player back. A phone that
locks can end a Spotify session, so with this on, the player can switch to
Lyrion without warning. It is off by default. Lyrion switched off in its app,
or a change of output or volume type, does not bring it back.

**When Lyrion gets the player back, does it start playing again?**
That is *Settings → Handoff → Restore transport on return*: *Play only if
playing* (the default) resumes only if Lyrion was playing when it was taken
over; *Always pause* and *Always play* do what they say.

## Several rooms

**Can several Gexis players play the same music together?**
Yes: join them into a group, from the phone's list of players (**Join**),
the panel's volume drawer (**Add players**) or a bar's tray (**Group**). The
music started on any player of the group plays on all of them, in sync. See
the manual, section 6.

**Which sources play in a group?**
Every one: Lyrion, Spotify, Bluetooth, Plexamp, internet radio, and what
plugins add. A plugin has nothing to do for it.

**Why does a group play a moment late?**
To play together, every player of a group holds the music for about a
second before it plays it, so a pause or a skip is heard that much later.
The player that leads waits too, so all the rooms are heard at once. A player
playing alone does not wait.

**Is the sound in a group bit-perfect?**
While the group plays Lyrion with every player on the same Lyrion server,
Lyrion's own sync plays it, as bit-perfect as each player is alone, native
DSD included. For every other source the player that leads sends its music to
the others losslessly (FLAC, 32 bits) and each plays it through its own
chain - its own equaliser and volume, as alone. To stay in time with the
others, a player now and then adds or drops a single sample.

**Does Lyrion's own sync still work?**
Yes. Gexis players synced in a Lyrion app are grouped on the players too, and
unsynced there they leave the group; a group made on the players is synced in
Lyrion while it plays Lyrion. Players on different Lyrion servers cannot be
synced by Lyrion: such a group plays Lyrion as it plays every other source,
not gapless between tracks.

**What happens when the player that leads is switched off?**
The others fall silent and stay grouped (*Grouped · silent*). Start music on
one of them and it leads. Undo the group, or Leave it, to play alone.

**Does each player keep its own volume and equaliser?**
Yes. The group's **All** slider moves every player the same share of its way
up or down: a louder room stays louder, and all of them reach the top and the
bottom together. Each player's own row sets that one. A player on
Fixed volume is not moved. Each keeps its own equaliser setting.

**Why does a player in the list say *Update to join*?**
It runs a release from before groups; update it (*Settings → System →
Software update*) and it can be joined.

**Why does a player in the list say *Can't group from here*?**
The player whose list it is cannot reach that one on the network, while
another player can, so it is listed through that one: you can open it,
but not group the two. A mesh Wi-Fi can pass the players' announcements
between two access points but not their traffic; restarting those access
points, updating their firmware or joining both players to the same one
may bring them back.

**Can I name a group, or keep several?**
No. A group is made by joining players and lasts until it is undone, across
restarts.

**What does a group need from the network?**
The players on one home network, as for the phone's list of players. The
music goes from the player that leads to each of the others: a network cable
or a good Wi-Fi link to each player.

---

## Screen and touch

**The screen goes black for a moment every so often.**
Check the HDMI cable. On a 13.3″ screen, short blackouts every minute or so
were caused by the cable, even though the same cable had worked on a smaller
screen. A new cable stopped them. The player itself showed no fault at the
time, which is typical of a cable problem.

**After choosing a screen, tapping Keep does nothing.**
Check that the touch cable (the USB lead from the screen to the Pi) is
plugged in firmly; on one player a loose touch cable was the cause. If the
phone page shows *Keep this screen?* too, answer it there. If Keep
is not tapped within two minutes, the player goes back to the screen it had
before, so nothing is lost.

**What is "Keep this screen?"**
Whenever a screen change alters the picture (a new screen, another model
chosen with *Change* on *Settings → Display → Attached screen*, or *Screen rotation*), the
player restarts on it and asks *Keep this screen?* (*Keep this rotation?*
after a rotation change). A TV, or a screen not in the list, is answered
on the phone page. A listed touch screen shows Keep on itself; when the
player cannot tell that its touch works, the phone page offers Keep as well.
Without an answer
within two minutes of the question appearing, it goes back to how it was, so a
screen that shows nothing cannot lock anyone out. A screen mounted upside down is set with *Screen
rotation*, 180°.

**I attached a different screen. Does it need setting up?**
Usually not. A screen the player recognises is used straight away at start,
and asks *Keep this screen?*. Any other screen is asked about, and the list
of screens opens on its size. The layout follows the screen: *Standard* for
ordinary screens, *Bar* for wide strip screens (such as the tested 1280 × 400 and 1480 × 320),
which are turned to landscape. On the very first start, setup's own screens
are already laid out for the attached screen; setup's Screen step then
confirms it. The same screen moved to the other HDMI port is moved there at
the next start, once: if it is not kept, the player stays on the setting it
went back to until a screen or port is chosen in *Settings → Display*.

**My sound goes to a receiver over HDMI. What if the receiver is off?**
When the HDMI port the sound goes to has nothing connected any more, the
player plays through the headphone jack until the receiver is back, then
returns to HDMI by itself. While the jack stands in it uses its own volume,
never *Fixed*, so headphones are never at full level. *Settings → Audio →
Output* says when this is happening. The same holds for a USB DAC or optical
adapter that is switched off, unplugged or not found when the player starts:
another output plays until it is back, on its own volume, starting no louder
than the *Starting volume*.

**Does the player play DSD?**
Yes. DSD files from Lyrion play natively, unconverted, on a DAC that takes
DSD itself (some USB DACs; tested with an SMSL), with *Settings → Audio →
Volume* on *Fixed*, so the amplifier sets the level. In every other case
(other volume types, DAC HATs, HDMI) they are converted to PCM and play as
usual. The visualiser stays still while DSD plays.

**Does the player play SACD images (ISO files)?**
Not as they are: the Lyrion server does not read ISO files, and none of its
add-ons does. Converted to DSF files on a computer (with a tool such as
`sacd_extract`), they play as any other DSD file, as above.

**Does the player let a USB DAC go to standby?**
Lyrion's player lets the DAC go a second after the music stops, and the
equaliser and room correction let it go when the stream ends, so a DAC that
goes to standby without a signal does so then. The player does not switch
the DAC off itself.

**Does the player play 5.1 and 7.1 files?**
Yes, as stereo. Through Lyrion, a FLAC, WAV, AIFF, DSD or AAC file with more
than two channels is folded down to two: the centre and the surrounds are
mixed into left and right, the low-frequency (LFE) channel is left out, and
the result is turned down so that nothing can clip - so such a file plays
quieter than a stereo one. A multichannel DSD file is converted to PCM for
this, even where DSD otherwise plays natively; Opus is folded by its own
decoder. Ogg Vorbis and ALAC files with more than two channels are not
folded and may not play. Surround playback, all channels to an AV receiver,
is on the Roadmap as an idea, not yet planned.

**Which screens work?**
HDMI screens, and DSI screens on the Pi's own display connector. Tested on
the hardware: a 10.1″ 1280 × 800 (the reference screen), a 13.3″ at 1920 ×
1080, the 1280 × 400 and 1480 × 320 bars, two HMTECH monitors (7″ and
10.1″, no touch), a Hosyond 7″ DSI touch screen and a Waveshare 10.1″
DSI-TOUCH-A.
Others under *Change* on *Settings → Display → Attached screen* are listed but untested;
those tested, or reported working by owners, are marked *Tested*, and a
problem an owner reported shows as a line under the model. DPI screens are not supported. The screen can be on
either of the Pi's HDMI ports; a bar screen moved from one port to the other
is set up again at the next start and asks *Keep this screen?*. With
something connected to both ports (a screen on one, a sound bar on the
other), *Settings → Display → Screen port* shows what is on each and lets
you choose which is the screen.

**Does a DSI screen work?**
Yes. The Raspberry Pi Touch Display and the many panels built to answer as
one (800 × 480, 4.3″ to 8″) are found by the Pi itself: the player
recognises one as *Raspberry Pi Touch Display or compatible*, and *Change*
on *Settings → Display → Attached screen* names it after its maker's model
if you pick that. Other DSI screens in the list need a line in the Pi's
boot settings, which the player writes when you choose the model: the
player restarts and asks *Keep this screen?*, and if the screen stays dark
it goes back by itself. A four-lane DSI model needs a Pi 5 or a Compute
Module, whose display connectors carry four lanes; a Pi 4's carries two, so
on a Pi 4 the list leaves those models out. The JDI 7" works only on a
Compute Module, as Raspberry Pi's notes for it say, so a Pi 5 leaves it out
too. With a DSI screen connected it is the screen, and
both HDMI ports are free for a receiver, a sound bar or a TV; *Screen port*
can still make an HDMI port the screen. On a DSI screen, *Screen brightness*
sets its backlight, and display standby turns the backlight off.

**Can a TV be the screen?**
Yes: connect it to either HDMI port and choose that port under *Settings →
Display → Screen port*. The player restarts on the TV at 1920 x 1080, taken from the sizes the TV
offers (a 4K TV scales it to full screen). Turned off and on again, the TV
may come back small for a few seconds before the player sets it back to
1920 x 1080. A TV that is off when the player starts stays the screen: its
picture comes when it is switched on. A TV has no touch, so *Keep this
screen?* appears on the phone page - answer it there, or the player goes back
to the screen before. A touch panel left on the other port is switched off;
choose its port again to go back to it. If the edges of the picture are cut
off, set the TV's picture size to *Just Scan* or *Original*: TVs crop HDMI
pictures otherwise.

**Can I make the text on the screen bigger?**
Yes: *Settings → Display → Text size*, from 90 % to 130 %. The writing on the
player's screen changes at once and Home's tiles grow with it; pictures,
buttons and the layout stay as they are. A phone's page keeps its own size.

**Can the player run without a screen?**
Yes. *Settings → Display → Headless* turns the screen off, and every setting
that only affects the screen is hidden while it is on, including which
screen, its ports and its rotation. Everything else,
including all sources and Settings on the phone, keeps working.

**How do I type into a text field on the screen?**
With the phone: tap the field with the remote's trackpad, or move to it with
the D-pad and press OK, and the phone's own keyboard comes up; what is typed
appears on the screen. Every text setting can also be filled in directly from Settings
on the phone.

**How do I get back from Now Playing to where I was?**
Tap the Minimise button in Now Playing's top-left corner. It returns to the
screen Now Playing was opened from; with the Lyrion client off, to Radio.
Home stays where it is, for the start of the library.

---

**Can the player look different?**
Yes: *Settings → Display → Theme* offers six looks - Deep Teal, as it comes,
Bauhaus and Sage (light), and Velvet, Ink and Gauge (dark). A theme changes
the colours, the corners and the typeface of figures and labels; nothing
moves or changes size. It applies at once, on the player's screen and on
every phone showing that player, and each player has its own. The idle
screen keeps its own look, white over its picture, so that it reads on any
photograph; so do the visualiser's skins and the boot screen. The themes are part of the player: a plugin cannot add one.

## Idle screen and visualiser

**I have more than one player. Do I need a tab for each?**
No. On the phone page, tap the player's name at the top. It lists every
player on the network with what it is playing and through which source;
choosing one opens its remote in the same tab. A player is listed once it runs this release
or later and is on the same network.

**Can the screen turn off, at night or on demand?**
Yes. *Standby* on the phone's remote darkens it until a touch, music
starting or *Standby* again wakes it; the player keeps playing meanwhile.
*Settings → Display → Display standby → Scheduled standby* does it at the
*Standby times* you set - several,
each with its own days. Woken during one, the screen goes dark again after
*Back to standby after* (2 minutes unless changed) if nobody uses it.

**After a tap, the screen takes a few seconds to come back from standby.**
That is the screen, not the player. The player turns the picture back on
within a fraction of a second of the tap, but some screens then need a few
seconds to find the signal again before they show anything; the 11.9″ bar
takes about three. One tap is enough - more taps during the wait do not
make it faster. Screens that wake almost at once do so with the same player.

**Can the panel show my Home Assistant dashboard?**
Yes: set its address in *Settings → Display → Home Assistant dashboard*. It
comes up from the dashboard button (the bar's pull-down controls, beside the
visualiser on Now Playing, and the phone page), from Home Assistant itself
through the player's API, or in place of the idle screen at the times you
set. Everything on it works by touch, the music plays on, and the tab on the
right edge takes it away, as does another source taking over. Home Assistant
has to allow it to be shown inside another page and let the player in; the player changes nothing there - see
the manual's *A Home Assistant dashboard*.

**The panel says the dashboard can't be shown.**
It says why. *Does not allow its pages to be shown inside another page*: in
Home Assistant 2026.10 or later, turn off *Send X-Frame-Options* under
*Settings → System → Network → HTTP server → More options*, *Save and
restart*, and keep that page open until Home Assistant is back - otherwise it
rolls the change back after five minutes. A login page inside the dashboard
instead means Home Assistant does not trust the player yet: add the player's
address to *trusted networks*, or sign in once: tap a field with the phone
remote's trackpad and type on the phone's keyboard, or use a USB keyboard
plugged into the player. Home Assistant then keeps the player signed
in.

**Can Home Assistant show its cameras on the player's screen?**
Yes, for a while, when *Pages from Home Assistant* is on in *Settings →
Display*: Home Assistant's action *Show a page on the screen* puts any of its
pages over whatever the screen shows, the music playing on, until a touch,
a remote's key, its time or Home Assistant takes it down; then the screen
is as it was. Home Assistant can also keep one page loaded and hidden
(*Keep a page loaded*), so that it shows at once when the doorbell rings.
Live video is heavy for a Pi 4: show few cameras, in their small streams.
It needs what the dashboard needs in Home Assistant - see the
manual's *A page from Home Assistant*.

**Can Home Assistant control the player?**
Yes, with the *Gexis Player* integration, installed in Home Assistant through
HACS from
[gexis-player-homeassistant](https://github.com/gcarstoiu/gexis-player-homeassistant).
Each player is found on the network and shows as a media player - what plays,
with its artwork, the transport, volume and the source playing - with the
equaliser's switch and setting, and, on a player with a screen, as switches
for the screen, the dashboard, the visualiser and the idle screen, buttons
for Home, Now Playing and Lyrics, a D-pad that moves around the screen, and
actions that put a page of Home Assistant's on the screen for a while.
A *Gexis Player* card for dashboards comes with it, laid out as the phone's
remote: what plays and its controls, a switch between the players, the
D-pad and the equaliser.
The player changes nothing in Home Assistant. The manual's *The player in
Home Assistant* has the steps.

**Can I use the screen without touching it?**
Yes: with the D-pad in Home Assistant, or a USB keyboard plugged into the
player - the arrows move a ring from control to control, Enter presses it and
Escape goes back. The manual's *Moving around with a D-pad or a keyboard* has
the details.

**When does the idle screen appear?**
Only with *Settings → Display → Idle screen* switched on - it is off on a new
player, and the panel then stays on what it shows. On, it appears after
*Timeout* (default 5 minutes) with nothing playing and nobody touching the
screen. It shows a clock, the
weather and a background picture. A touch, or music starting, brings the
player back.

**Where do the idle screen's pictures come from?**
*Settings → Display → Idle screen → Background* chooses: *Gexis wallpapers*,
the player's own public-domain photographs, built in (the default on a new
player); *Artist pictures* from the
library (while the Lyrion client is off they show the player's own instead);
*Wallpapers online* from Pixabay (it needs a free key, entered under
*Photo service and location*); *Wallpapers on device*, read from the player's Pictures share on the
network (a camera's JPEG over 300 megapixels, larger than any camera takes, or
another picture over 50 megapixels, is passed over); or *Black*. Pictures are placed by what they show, so faces, people
and animals stay in view. The
waiting screen (with the Lyrion client off) has its own *Background* under
*Home screen*, chosen apart from the idle screen's.

**How do the player's own wallpapers change through the day and the year?**
With *Gexis wallpapers*, each picture comes from one of the *Wallpaper
styles* you chose (Calm, Colourful, Psychedelic), from pictures for the
time of day (dawn, day, dusk, night) or from the season's, by hemisphere.
On New Year, and on Christmas and Easter where they are public holidays,
only those days' pictures show, with the online wallpapers too; *Holidays* turns
that off. The country comes
from the weather location, or from the time zone until a location is set,
and decides whether Easter follows the Western or the Orthodox date. Every
picture is public domain or CC0, and its author is shown in the corner.

Space photos come from Pixabay: choose *Space* among the *Wallpaper topics*
of *Wallpapers online*. It asks for galaxies, nebulae and astronomy photos,
not for the word *space*, which also matches empty rooms and the like.

**The online wallpapers keep repeating.**
They no longer repeat until every picture of the day has been shown, and
each day brings a new set. *Wallpaper topics* sets what is drawn from:
*Space* and *Calm* search Pixabay's selected photos and the rest are Pixabay's
own categories; choosing several mixes them. *Holidays* shows a holiday's
pictures in their place on its days. On a bar screen, Pixabay's few
panoramas are mixed in with its other photos, which are placed on the bar
by what they show.

**The weather is for the wrong place, or not shown.**
Set *Settings → Display → Photo service and location → Location* to a city or
place name.
*Forecast* chooses today only or three days; *Weather* turns it off. The
forecast comes from Open-Meteo and needs no key.

**Can the idle screen be used as a photo frame?**
Yes: switch *Clock* and *Weather* off under *Settings → Display → Idle
screen*, and only the pictures remain. *Change the picture every* sets the
pace, and *Background brightness* how bright they are.

**When does the visualiser appear?**
After *Settings → Display → Visualiser → Timeout* (default 10 minutes) of
music playing without a tap or a skip; *Stop when nothing is playing* gives
the screen back after silence. It can also be opened from Now Playing, or
toggled from the phone page.

**There is no visualiser, or no skins to choose from.**
The skins are a separate download: *Settings → Plugins → Visualiser → Visualiser
skins*. Each screen size gets its own set (from about 55 MB to about 675 MB);
switching it off removes them. While music plays, or for 10 minutes after a
phone connects over Spotify or Bluetooth, the set downloads at no more than
3 MB/s, so the music keeps its share of the network; otherwise at full
speed. Over HDMI audio output the visualiser moves only with
*Settings → Audio → Volume* on *Software*; on *Fixed* it does not.

**What do a spectrum's bars show?**
The music's loudness from 20 Hz on the left to 20 kHz on the right, spaced the
way pitch is heard, so the bass has several bars of its own. It is the same
at every sample rate. Each bar is the music's own level in its range, as an
audio analyser measures it: most recordings carry less in the treble than in
the middle, so the bars on the right are usually shorter, and a recording with
almost nothing up there leaves them nearly still.

**How do I pick one skin and keep it?**
Under *Settings → Display → Visualiser*, choose a *Skin type*, switch off
*Rotate skin per track*, and choose a *Skin*: tapping one previews it, and
nothing changes until *Use this skin*. On the phone, swiping left or right
moves to the next or previous skin.

**How do I choose which skins take turns?**
Leave *Rotate skin per track* on and open *Skins in rotation*: the skins are
listed by type, and a tick keeps one in the rotation, at once. *All* and
*None* tick or clear a whole type; tapping a name previews it. Every track
then brings one of the ticked skins at random. With none ticked, every skin
of the *Skin type* takes its turn; with *Skin type* on *All*, a type with
none ticked is left out. Ticks are kept when the *Skin type* changes.

**Do the needles and bars follow the volume?**
The needles do, with *Volume type* on *Software* or *Hardware*: they fall as
the volume comes down, by half of the drop, so they still move when listening
low. *Needles follow the volume* set to *Like a real amplifier* makes them
follow all of it, as an amplifier's meters do. On *Fixed* the player does not
change the level, so they show the recording. The bars always show the music
at its own level. *Gain* under *Settings → Display → Visualiser → Visualiser
tweaks* raises or lowers the needles, from −10 to +20 dB, for a quiet
recording or a low listening level.

**Some skins show a slideshow of the artist. Where do the photos come from?**
From the Lyrion server's Music & Artist Information plugin. They are the
*Fanart* skins; the photo changes every 20 seconds. An artist the plugin had
no photos for is asked about again after 30 days, since the plugin finds more
over time; an artist whose photos were found is not asked again.

---

## Phone and touchpad

**How do I open the player on a phone?**
In any browser on the same network, open `http://gexis.local:8090`, with the
player's own name in place of *gexis*. It can be saved as a bookmark or added
to the phone's home screen. There is no app to install. If the address
briefly answers as *gexis-2.local* instead, something on the network answered
for the player's name, usually a memory of its previous start; the player
takes its own name back within a few minutes, or within half an hour once
that has stopped, so keep using the address without the *-2*.

**What can the phone do?**
It is a remote: what is playing with its controls, the volume and the
equaliser, and for a player with a screen a touch area that drives the
screen, with Home, Lyrics, Back and Meters at its corners, and Standby, the
idle screen, Now Playing and the Home Assistant dashboard below it. Its
second page is internet radio - the favourites, and the directory to browse
and search - and its third is everything in Settings. Browsing the library
happens on the screen, or in the streaming app.

**How does the touchpad work?**
The touch area is a **trackpad**: one finger moves a pointer on the screen,
a tap presses, two fingers scroll - along a slider, they move it - and a
pinch zooms. What the pointer is over is outlined when it can be pressed.
The lines along the right and bottom edges scroll with one finger. Tapping a text field on the screen
brings up the phone's keyboard. The switch at the top of the area changes to
a **D-pad**: four arrows and OK, as buttons, with a teal ring on the screen
showing where you are. If the remote stops answering, it reconnects by
itself, within about a second of touching it again. *Settings → Display →
Phone touchpad* off leaves the D-pad alone.

**The pointer is too slow, or hard to see.**
*Settings → Display → Pointer speed* (150–400 %) and *Pointer style* (*Dot* or
*Arrow*).

**The touchpad or the phone page does nothing.**
The phone and the player must be on the same network. If the page loads but
is slow or drops out, see the Wi-Fi questions: a poor connection shows on the
phone first.

**Settings says "The player did not answer. Check the connection and try again."**
A change in *Settings* that gets no answer is given up rather than left
spinning: after 20 seconds, or 2 minutes for what is slow on purpose (joining
a Wi-Fi network, a Wi-Fi scan, network shares, making a backup, changing an
address, uploading or removing a plugin, starting a problem report), or 15
minutes for restoring a backup. Usually the phone went to sleep or lost the
network on the way. Check that it is on the same network as the player, then
try again; the change may have been made, so look before repeating it.

---

**Can my own app or home automation control the player?**
Yes. Everything the screen and the phone page do goes through the player's
HTTP API at `http://<player>.local:8090`, with the player's name in place of
`<player>`. Switch on *Settings → System → API explorer* and open
`/api` on that address: every route is described there and can be tried
against the player, so be careful with restart and reset. Routes marked
*stable* are the ones meant for integrations; *internal* ones are the
player's own and may change. Anyone on the home network can use the API, as
they can the settings: there is no login. A web page served from anywhere
else cannot use it from a browser: the player takes changes from a browser
only on its own pages, and a browser has to open it by its address, its
name or `<player>.local`. Apps, scripts and Home Assistant are not affected.

## Network and Wi-Fi

**How do I change the Wi-Fi network?**
*Settings → System → Wi-Fi* lists the networks in range. A secured network
needs its password the first time; saved networks join in one tap. The
player keeps every network it has joined: when the one it is on goes, it
joins another of them in range by itself. The time
zone is taken from the network; set it in *Settings → System → Time zone*
only if that comes out wrong.

**How good is the player's Wi-Fi connection?**
Open *Settings → System → Wi-Fi* and tap the connected network. It shows the
signal (in dBm and as a percentage), the speed the radio is using, the band
and channel, and the player's address, updated every few seconds. As a rough
guide, a signal above −67 dBm is good for music; below −75 dBm, stutter
becomes likely. A 5 GHz network is usually faster but reaches less far than
2.4 GHz.

**The player lost Wi-Fi while running.**
After two minutes without a network, the player opens its own setup network
and the screen shows how to join it, as at start (after 90 seconds there). It
keeps looking for its saved networks every five minutes and joins the first
one in range; or choose a network from the setup screen. A phone on
the setup network keeps the player there only while someone is using the
setup page (in the last ten minutes) or the phone has only just joined; a
phone that joined by itself and was left there does not. This counts
a network that gave the player no address as no network. A player on a
network cable leaves the setup network by itself once the cable has an
address again.

**What is the player's name, and can it be changed?**
*Settings → System → Device name* is one name for everything: the network
address (`name.local`), the Lyrion player, the Spotify Connect device, the
Bluetooth name and Plexamp. Changing it restarts the player, and Settings
says at which address it comes back.

---

**What happens with a cable and Wi-Fi at the same time?**
The cable wins. While a cable is plugged in, the Wi-Fi is off and its
networks stay saved; unplug the cable and the Wi-Fi connects again by itself
within about 10 seconds, at its own address. If the cable stays plugged in
but loses its address (the router no longer gives it one), the Wi-Fi
connects again after about 30 seconds. `gexis.local` (the player's name)
finds it either way.

**Can the player have a fixed address on the cable?**
Yes: *Settings → System → Cable* (shown while a cable is plugged in), then
*Manual*, with the address and its prefix (for example `192.168.1.20/24`), the
gateway and one or two DNS servers. After *Save*, open the player at the new
address and tap *Keep* within 60 seconds. If the new address does not work,
the old one comes back by itself, so a mistake cannot lock you out. On Wi-Fi,
the same choice is under the connected network's details in *Settings →
System → Wi-Fi*. A backup does not hold a fixed address: set it again after
restoring one.

## Setup and first boot

**How is a new player set up?**
On first start with no network, the player opens its own Wi-Fi, called
*gexis-setup*. The screen shows two QR codes: one to join that network, one
to open the setup page. The phone then walks through Wi-Fi, then asks
whether this is a new player or a backup to restore. A new player goes on to
a name, the clock, the output and its volume type, and the screen. Then, from
your home Wi-Fi, the same page asks how you listen (Lyrion, Plex or
streaming), whether the phone's touchpad works the screen, what the screen
shows while music plays, while it waits and at night, and installs what that
needs; *Do it later* leaves Spotify and Bluetooth on and nothing else, as
does leaving it until the player's next restart, and *Settings → Display → Personalise* asks it all
again. A backup asks only
for this player's output and screen and answers the rest, and the phone shows
what it restores - every setting, a line each, under its Settings section -
before the player restarts. Step by step, from flashing the
card: the [installation guide](INSTALL.md). Once the player is on your
network it shows what it is downloading and installing, each with its
progress (a skin pack's install says *Installing*: minutes, with nothing to
count), until it is
ready. *Use the player now* puts that screen away at any time: the downloads
go on, Settings shows how far they are, and music may be slow to start until
they finish. A download that does not finish brings the screen back, named,
with *Settings → Plugins* as the place to try it again.

**Why does my browser say the player's page is not secure?**
The page is plain HTTP, not HTTPS, as the pages of most devices on a home
network are: a certificate a browser trusts needs a public name, and the
player has a name only on your network. Chrome and Firefox increasingly warn
about every HTTP page; choose *Continue to site*. What you send stays on
your home network, between your phone and the player.

**What is the setup network's password, and why does the phone say it has no internet?**
On a new player it is `gexis-setup`, and the screen shows it too. A player
already set up opens the setup network when its Wi-Fi has been gone for two
minutes; then, with a screen, it uses a password of its own, shown on that
screen, and without one `gexis-setup`. There the page only asks for the Wi-Fi
network to join, and once its own network is back the player returns to it
within ten minutes. The phone's warning about no internet is expected: stay
connected, as the setup page is served by the player itself. The setup
network reaches the setup page and nothing else: the shares, Lyrion, Spotify,
AirPlay, groups and plugins answer only on the home network.

**My phone sees gexis-setup but cannot join it, or keeps dropping off it.**
The setup network uses 2.4 GHz Wi-Fi, which is where the trouble usually
comes from:
- **The player's own screen.** An HDMI screen's link can drown out one Wi-Fi
  channel right next to the player, while the others stay clear; it was
  measured with two screens, and a different cable did not help. The player
  puts its setup network on the channel its screen disturbs least.
- **Neighbouring networks and distance.** A channel crowded by nearby
  networks, or a phone several metres and a wall away, can fail even where
  the screen is not the cause.

So **if no phone has joined within two minutes, the player moves its setup
network to the next channel**, and again every two minutes until one does.
The screen shows the channel and counts down to the next; keep the phone
trying, and it finds the network again on the new channel by itself. It also
helps to:
- stand near the player while joining;
- turn off mobile data on the phone.

If it still will not join, plug a network cable into the player: setup then
runs over your home network instead, at the address the screen shows.

**The setup page disappeared halfway through.**
The player has one radio, so it either hosts its setup network or joins the
home Wi-Fi, never both. When setup finishes and the player moves over, the
phone loses the page. Put the phone back on the home Wi-Fi and open the
address the last setup screen showed. If a Wi-Fi password was wrong, setup
comes back with the reason and keeps everything else that was entered.

**Setup says it found no Wi-Fi, or no audio output.**
It says so when it finds none. For Wi-Fi, move closer to the router, or set
the player up over a network cable. For audio, check the DAC is seated
firmly; a board that is not found by itself can be chosen later in
*Settings → Audio → Sound card board*.

---

## Library and Lyrion

**Does the player need a Lyrion server?**
For browsing and playing your own music files, yes. It can use a Lyrion
server elsewhere on the network, or run one itself. Spotify, Bluetooth,
Plexamp and internet radio work without one.

**How do I run the Lyrion server on the player itself?**
Switch on *Lyrion Server* on the Plugins page (under *Library*); its rows
are in *Settings → Library*. It needs internet the first time, as it is downloaded,
and takes about 3 minutes to set up. Its own pages (Material Skin) are then
at `http://gexis.local:9000`, with the player's name in place of *gexis*. The
player never switches to it by itself: choose it in *Settings → Sources →
Lyrion Client → Server*.

**Where can the player's Lyrion server find music?**
Wherever you choose, and nowhere until you do: the player's own Music folder
(shared on the network), folders on USB drives, and network shares (SMB or
NFS). Each is a switch or a list under *Settings → Library → Lyrion Server*,
and first use asks on *Where is your music?*, with nothing chosen
beforehand. Under *Network shares*, a scan lists the servers on the network
by their names, once each (under *Add share*), and then their shares - not
the ones already added, which have a tile of their own - with a login where
needed. Shares and their folders are ticked, as USB folders are: an SMB
share opens into its folders, as deep as you like, so Lyrion can read just
some of them; an NFS export is ticked whole. A share that does
not announce itself can be added with *Add by address*, and one added by
mistake is taken away with its *Forget*. The Music folder's row shows how
much room is free on the player.

**Can Lyrion read only some folders of a USB drive?**
Yes. With *USB drives* on, open *USB folders*: each drive plugged in is
listed. Tick a drive to add all of it, or open it and tick folders inside,
at any depth and on several levels; the path above the list goes back up,
and *Add* adds everything ticked at once. A folder inside one already
ticked shows ticked too. A drive plugged in for the first time is not added by itself: it waits
under *USB folders* as *Not added yet* until its folders are chosen.

**Why does Lyrion rescan everything when I take a folder away?**
That is how Lyrion answers a folder taken out of its list: it clears the
library and scans every folder again, which for a large library takes
hours. So switching off the Music folder or USB drives, removing a USB
folder, narrowing a whole drive to some of its folders, or forgetting a
share all start a full rescan; their notes say so. Adding a folder scans
only that folder.

**Why does the player's own Lyrion server take a few minutes before it reads my music?**
After its download, Lyrion starts, fetches its add-ons (Material Skin among
them) and restarts once to load them: about three minutes on a Pi 4 before
it begins reading. Getting ready on the phone, the player's waiting screen
and the *Library* row in *Settings → Library* say which step it is on, then
how far it has read.

**Which apps control the player's Lyrion server?**
*Settings → Library → More for your library* links to three, on a phone:
Squeezer (Android, Google Play), Lyrion (Android, F-Droid) and LyrPlay
(iPhone, App Store), and to the server's own page, where everything else
about the library is set.

**Do CUE sheets work?**
Yes. An album kept as one file with a `.cue` sheet beside it, or with the
sheet inside the file (FLAC), shows and plays as separate tracks.

**Can the player scrobble to Last.fm or ListenBrainz?**
What the Lyrion server plays, yes, through Lyrion's own AudioScrobbler. On
the server's page, turn it on under *Settings → Plugins*, add the account
in its settings, then choose that account in the player's own settings
there. Lyrion's radio streams are left out unless included there. The
player's own Radio, Spotify, AirPlay, Bluetooth and the other sources are
not scrobbled by the player; Last.fm can follow Spotify by itself once the
two accounts are linked in Last.fm's settings.

**The panel says "Lyrion is reading your music" instead of showing my library.**
That is a new player's first read: Lyrion shows a library only once it has
read it all, so until then the panel keeps the waiting screen and says which
of Lyrion's five steps it is on - its download, start, add-ons, the read with
how far it has got, ready. Spotify, Bluetooth and the other sources play meanwhile. Later
scans keep the library you have on screen while they run.

**How long does the first scan take?**
On a 4 GB Pi over Wi-Fi, a library of tens of thousands of files took a
couple of hours, and a rescan with nothing changed under half an hour. The first scan
starts by itself when a folder is added.

**The server's row says the scan stopped for lack of memory.**
The server may use the player's memory less 1 GB. A library too big for it
is not scanned in full, and the row says how many files fit. On a 4 GB Pi,
setting Lyrion's own *Database Memory Config* to *Normal* (on Lyrion's
Performance page) roughly doubles how many files fit. A player with 1 GB is
not offered the server.

**Copying music to the player's Music folder stopped working.**
The card is probably nearly full. Below 4 GB free, the Music share takes no
new files, so the player's own services - Lyrion's library, Spotify,
Plexamp, the screen - never run out of room; the Music folder's row says so.
It takes files again once more than 4.5 GB is free: delete something from
the Music folder, or keep the music on a USB drive or a network share.

**A USB disk or NAS was off for a while. Is the library lost?**
No. A NAS that is off when the player starts no longer makes the server wipe
its library, and the folders of an unplugged USB drive stay in the server's
list for 7 days.

**What does Remove do for the Lyrion server?**
It deletes the server's library, its settings (the USB folders chosen
among them), its add-ons and its network shares with their logins. The Music folder and its playlists stay. Switching
it on again downloads it and starts a new library.

**How do I see Lyrion's own menus and apps on the screen?**
Choose *Extended* in *Settings → Sources → Lyrion Client → Navigation*. The
home screen then has My Music with every library view, Favourites, and Apps,
including what Lyrion's apps add. It is off by default.

**How do I add a song to a playlist, or to Lyrion's favourites?**
Tap its row, then **More** (**⋯**): *Add to playlist*, *Add to Lyrion's
favourites*, the artist, the album and the song's details. Every track,
album, artist and playlist row has it, beside **Play**, **Play next** and
**Add**.

---

## Internet radio

**Where do the stations come from?**
From radio-browser.info, a public directory of internet radio kept by its
community: about 50,000 stations, free to use, with no account and no key.
Each station is checked at least once a day, and the player lists only those
whose last check passed. The directory runs on one server, which has been
down at times; then the favourites still play, and the lists seen in the
last day are still shown, with a line saying the directory cannot be
reached.

**What leaves the player when I use the radio?**
The directory sees the player's address and what is browsed and searched.
Each play is counted with it: that is how *Popular here* is ranked, and the
directory keeps the address for a day to count each station once a day. A
station added by its address is not counted. Each station's own server sees
the address of the player that plays it. Logos come through the player,
which fetches and keeps them itself, so a phone or the panel never contacts a
station's site. There is no account, and nothing else is sent.

**A station does not play, or stops. Why?**
It may be down, or have moved since the directory last checked it. When a
stream drops, the player tries again by itself, three times (*Reconnecting ·
try 2 of 3*), then stops and says *The station is not answering*; Play tries
again. Some stations play only in their own country, or only in their own
app. A station the directory does not have can be added by its address from
the phone: *Radio → Add by address*. It is kept only if it plays.

**Are the favourites kept?**
Yes. They are the player's own, kept with its settings, so a backup carries
them - up to 200, in your order. Each keeps the station's address, so the
favourites play while the directory cannot be reached. They are separate from
Lyrion's favourites. A station in *Lyrion's radio* joins them with its
heart, where Lyrion gives the station's address.

**Does internet radio need Lyrion?**
No. With the Lyrion client off, the waiting screen's **Radio** button opens
it. With Lyrion on, Lyrion's own radio is inside Radio as *Lyrion's radio*.
*Settings → Sources → Internet radio* switches it off.

---

## Streaming sources

**The player does not appear in Spotify.**
Check *Settings → Sources → Spotify Connect → Enabled*. The player appears
under its device name. The phone and the player must be on the same network.

**Spotify connects, then skips every track without sound.**
This comes from Spotify, not Gexis, and Gexis cannot change it. Spotify has
started refusing, account by account, the key that independent Spotify
Connect receivers need to play each track. go-librespot, which Gexis uses,
is one of them, and every player built on one is affected the same way; no
update to the player can bring the key back. New accounts, new members of a
family plan and accounts not used on such a receiver for a while are the
most likely to be refused; accounts in regular use have mostly kept working,
though some were refused later. Spotify has not said whether, or when, this
will reach every account.

To test an account, play an album, then a few tracks from a playlist. If
they skip, play the same tracks in the Spotify app: if they play there,
Spotify is refusing the account on the player. Each account in a household
can differ, and one that passes today may not later. Meanwhile, play from
the Spotify app to the player over AirPlay or Bluetooth (Bluetooth is not
lossless). Other sources are not affected.

Spotify's own receiver for players like this one, **Spotify Soloist**, can
be added as a plugin: Settings → Plugins → Add plugins. It needs Spotify
Premium and a key of your own, generated on Spotify's developer site (the
plugin's *Spotify key* row links to it), and plays lossless where your
account has it. While it is on, it is the player's Spotify: the player's own
receiver is off, and comes back when the plugin is switched off. Whether
Spotify lets an account it refuses on the player's own receiver play through
Soloist is not known yet.

**How do I pair a phone over Bluetooth?**
While the player is discoverable, pair from the phone's Bluetooth settings.
By default a six-digit code appears on the screen to confirm (*Settings →
Sources → Bluetooth → Pairing*), and the player is always discoverable
(*Discoverable* also offers *3 min after boot* and *Off*). A device with no
screen or keypad shows no code: the panel asks for it by name the first time
it plays.

**A Bluetooth device will not pair again after being forgotten.**
Forget it on both sides: in *Settings → Sources → Bluetooth → Trusted
devices* on the player, and forget the player in the phone's Bluetooth
settings, then pair again. The same after re-flashing the player's card: the
new card has new pairing keys, and a phone still holding the old ones may say
it *can't communicate* with the player until it forgets it and pairs again.

**Bluetooth plays, but the screen says "Not provided".**
The phone is sending no track details. In the one case seen, the phone was
in battery-saving mode, which can hold back what it sends; once that was off,
the details came through. Not every app sends track details over Bluetooth.

**The player does not appear in the AirPlay list.**
Check its switch in *Settings → Plugins*: a new player has it on, a player
updated from an earlier release has it off until it is switched on.
The Apple device and the player must be on the same network; the player is
listed under its device name.

**What does *Limited testing* beside AirPlay mean?**
AirPlay has not yet been played to from an iPhone, iPad or Mac on the test
players: it is built and announced, and what it shows and does is as
designed rather than as seen. A problem report (*Settings → System*) helps.

**Can I pause or skip from the player while AirPlay plays?**
Not yet: AirPlay is controlled from the Apple device. The player shows what
it plays - title, artist, album, cover and progress - and its volume.

**Does AirPlay play in high resolution?**
No. AirPlay sends 44.1 or 48 kHz, and the player plays it as it arrives.

**Can Roon play to the player?**
Yes. Switch on **Roon** in *Settings → Plugins*: the player becomes a Roon
device, playing at the rate Roon sends (manual, section 5). It downloads Roon
Bridge from Roon Labs, so it needs the internet once.

Without the plugin, Roon plays to it over AirPlay: the player is in Roon's
list of AirPlay devices under its device name. Switch on *Compatibility mode*
in Roon's settings for it (*Device Setup → Advanced Settings*): Roon then
sends classic AirPlay at once. Without it, Roon first tries AirPlay 2 in a
form the player cannot take, and falls back to classic AirPlay after a
moment. Either way it plays at 44.1 kHz, 16 bits.

**Roon plays, but the player shows only "Roon". Why?**
Now Playing and the controls come from Roon's extension: in Roon, under
*Settings → Extensions*, enable *Gexis Player* with the player's name. The
player finds its zone the first time Roon plays to it after that, and remembers
it.

**Roon lists two "Loopback PCM" outputs for the player. Which one?**
The top one. The other belongs to the same sound card but leads nowhere.

**Another group already plays. How do I join it?**
From a player in no group, open *Gexis players* (or *Add players* on the
panel, the tray's *Group* on a bar): another group shows as one, with *Join
this group*. That group's leader adds this player, which stops its own music
and catches up in a moment. A player in a group of its own leaves it, or
undoes it, first.

**How do I play AirPlay in several rooms?**
Either group the players here (*Several rooms*) and choose one of them in the
AirPlay list - the whole group plays - or, for players not grouped, choose
several of them in the AirPlay list together.

**How do I connect Plexamp?**
Add *Plexamp* under *Settings → Plugins → Add plugins*, or choose it while
making the player yours after setup: it comes from the plugin catalogue, and
downloads Plexamp itself from Plex. Then, in its *Claim token* row under
*Settings → Sources*, paste a token from
plex.tv/claim; the row then shows *Claimed*. *Claim again* moves the player
to another Plex account, and registers it there as a new player. A token
lasts only a few minutes, so paste it soon after making it. If the row says
*The claim did not work* or *Plex signed this player out*, get a new token and
paste it again; a claim that fails leaves the player as it was.

---

## Pictures, lyrics and artist information

**Album art is missing for Bluetooth or Spotify tracks.**
With *Settings → Enrichment → Look up missing artwork* on, the player looks
the cover up when the source sends none. The match has to be at least as
sure as *Confidence threshold* (recommended 90 %); below it the player shows
nothing rather than a wrong cover. Since 0.9.2, covers are found more often,
including for tracks by several artists.
With Plexamp claimed and *Information from Plex* on (*Settings → Sources*,
under Plexamp), the player looks in your Plex library first, then on the
internet.

**Where do lyrics come from, and why are some not synced?**
From LRCLIB, switched on with *Settings → Enrichment → Lyrics*. Where LRCLIB
has none, or only plain ones, and Plexamp is claimed with *Information from
Plex* on, the player shows your Plex library's, timed when it has them; the
credit under the lyrics says whose they are. Your Plex server hands out only
about five lyrics every ten minutes, so the player asks it only while the lyrics are on
screen, and a track skipped within its first seconds is not asked about.
Timed lyrics come first: while your Plex server may still have timed ones,
the player waits up to 10 seconds before showing plain lyrics. Plain lyrics
are shown without timing. Some tracks have none.
The Lyrics button on Now Playing, or the Lyrics corner of the phone's
remote, shows them.

**Where do artist pictures and biographies come from?**
With Plexamp claimed and *Information from Plex* on (*Settings → Sources*,
under Plexamp), from your Plex library first: the biography, the picture,
similar artists and the artist page's *Popular* tracks. Otherwise, and for
artists your Plex library does not have: biographies from Wikipedia; album
and artist details from MusicBrainz; artist pictures from fanart.tv with a
key of your own (*fanart.tv key*), then TheAudioDB; without a fanart.tv key,
from the Lyrion server's Music & Artist Information plugin, or initials
where it is not installed; *Popular* tracks from ListenBrainz, with a token
of your own.

**How do I fill in portraits and covers for the whole library?**
*Settings → Enrichment → Lyrion Client → Find portraits and covers* checks
every album artist and album in your Plex library first (with Plexamp claimed
and *Information from Plex* on), then on fanart.tv and TheAudioDB, keeping
Lyrion's picture where none has one. With *Information from Plex* off, the
lists show what fanart.tv and TheAudioDB found, without another run. It runs in the background without stopping
the music, and shows what its last run found. Without a TheAudioDB key of
your own it uses a shared key and can take noticeably longer.

**Does artist and lyrics information fill the card?**
No. The player stores what it looks up (lyrics, biographies, album and
artist details) so it need not ask again, but this store never takes more
than a tenth of the card, nor so much that less than 2 GB of the card is
left free. Past either, it deletes what was used longest ago - never what
belongs to the track playing - and gives the space back. It looks when it
starts and then every hour.

**The artist page's Popular list is empty.**
It needs a free ListenBrainz user token, in *Settings → Enrichment →
ListenBrainz token*.

---

## Plugins

**What is *Add plugins*?**
The first row of *Settings → Plugins*: every plugin that can be added - the
player's own optional ones not added yet, and plugins by other authors from
the Gexis Player plugin catalogue, a list kept on GitHub. Before a version is
listed, its download is checked against what was read, the player's own
checks accept it, and a person reads its source. Listed means checked, not
made or vouched for: a plugin from there is not part of Gexis Player, and
adding one first says that it runs at your own risk and responsibility. It
runs in the same sandbox as any plugin the player did not ship. On the
Plugins page, each plugin's tag says where it came from.

**How do I add or update a plugin?**
*Add* in its tile, on the screen or a phone. One of the player's own is
switched on, and downloads its software if it has some. One from the
catalogue downloads there, the player restarts once to finish (once for
several added together, and a Remove or an upload meanwhile waits for the
download to finish), and it arrives switched off: switch it on on the
Plugins page. A newer version shows *Update
to …* on the plugin's row. Plugins never update by themselves.

**Add plugins shows nothing from other authors.**
Only plugins that suit this player's release are shown, and the catalogue
lists them as their authors send them in. When the catalogue cannot be read
(no internet), the page says so and shows the last list it read.

**What does *Asks to* mean on a plugin?**
A plugin runs in a sandbox: no devices beyond what it needs to play. One that
needs more says so - the TV's HDMI-CEC connection, the GPIO pins, USB devices
- and the player grants exactly that once you agree, when it is added. A
later version that asks for more asks again.

**What do *Withdrawn* and *Blocked* mean?**
The catalogue can take a plugin back. *Withdrawn*: it is no longer offered;
where it is installed it keeps running, and its row says why. *Blocked*, for
a plugin found to do harm: it is also switched off at once on every player
that has it, and its switch stays off. Either way, *Remove* on its row
deletes it.

**What does *Remove* keep?**
*Remove*, on a switched-off plugin's row, takes it off the player and back to
*Add plugins*: what it downloaded, or its package, is deleted. Its settings
and sign-in stay, so that adding it again starts where it left off, unless
*Keep its settings and sign-in* is turned off in the dialog.

**What does the catalogue learn about the player?**
Nothing but the request: the player reads the list from GitHub once a day
and when *Add plugins* opens, so GitHub sees its address, as it does for
the update check. A plugin downloads from its author's release on GitHub.

**Are plugins from the catalogue in a backup?**
Their settings and data are, not what they download or cache (Plexamp's own
software and its cache are fetched again). After a restore they are installed from the
catalogue again - the version they had if it is still offered, else the
newest - unless the catalogue has withdrawn them since. A plugin uploaded
from a file needs uploading again.

**How do I get my own plugin listed?**
*Writing a plugin* ([WRITING-A-PLUGIN.md](WRITING-A-PLUGIN.md)), section 8:
a pull request on the catalogue's repository, where each version is checked
and read before it is listed.

---

## Updates and maintenance

**How are updates installed?**
*Settings → System → Software update* shows a waiting release and its notes,
from the last check (every night); *Update…* checks again before offering it,
so a newer release published since is the one offered. Installing stops the music (it asks first), restarts the player and checks
it; the device itself restarts only if the system needs it, and the update
says so before starting. If the new release fails its check - also after the
device restarts - the player goes back to the release it had; after a power
cut during the install, it finishes the install or goes back when it starts
again. An install found cut short by a later check is finished once nothing
is playing, and the device restarts. The updater keeps only the downloads of what is installed, so old
releases do not fill the card. While it
installs, no phone or app can start playing on it. *Settings → System → Change logs* lists what
changed in the last 10 releases.

**The player is several releases behind. Does it install each one in turn?**
No: it goes straight to the newest release on its channel, in one update. What
the releases in between changed comes with it: settings they renamed or
retired are carried over in order, and if any of them needed a full restart,
the device restarts. Before it installs, the update shows the notes of every
release it skips, newest first, each under its number and date; afterwards
*Settings → System → Change logs* has the last 10 and points to the full list
on GitHub. In
the rare case that the newest release needs a newer updater than the device
has, the update says so, and the card is re-flashed with a current image
(after a backup).

**Can updates install by themselves?**
Set *Settings → System → Updates* to *Automatic*. A waiting release is then
installed between 3 and 4 at night, never while music plays, and one that
failed is not retried.

**What are Stable and Testing?**
*Settings → System → Update channel*. Testing gets each release first and may
have problems; Stable gets it once it has been tried. Going back to Stable
does not downgrade: the player stays where it is until Stable passes it.

**Do Plexamp and the Lyrion server update?**
Yes. The Lyrion server updates with the player: a new version comes as part
of the player update that brings it. Plexamp comes from the plugin catalogue,
which offers its new versions under *Add plugins*.

**How do I find the player's shares from a computer or phone?**
The player shares its Pictures and Backups folders (and Music, with the
Lyrion Server on). They appear under the player's name: in Finder's
sidebar and Windows' network view, and in file managers that browse the
local network, which show it in capitals. Or open
`smb://<player>.local` directly. The shares are on the home network only,
never on the player's setup network.

**How do I back up the player before re-flashing the card?**
*Settings → System → Back up now* writes the settings, the library's
pictures, the paired devices and the player's configuration into the
player's Backups share on the network. Copy the backup off the player before
flashing: on a phone or computer, *Settings → System → Restore* has *Download*
beside each backup, or copy it from the share. After flashing, setup offers *Restore a backup* right after the
Wi-Fi: choose the file on the phone, choose the output (with its volume type) and the screen this
player has, check what the backup brings, and the player restarts with
everything back. Sources and plugins come back on or off as they were when the
backup was made. The name can be changed in that review (*Check it over*),
so one player's backup can start another. With a new
name, the review offers *A second player*: on, the first player keeps its
Beszel connection (the hub's address and keys too), Plexamp's claim, Spotify
sign-in and Bluetooth pairings, so the two never share them. A backup from an older version works. A
backup can also be restored later: in *Settings → System → Restore* on a
phone or computer, *Add a backup* puts it in the list (or copy it into the
Backups share), then choose it there. A name ending `.tgz.gz`, as some
browsers save a download, works too. Network share passwords are not kept
in backups, so enter them again.

**Do the backups fill the card?**
Each update makes a backup before it installs. *Settings → System → Restore*
marks those *before an update*, and the player keeps only the newest three of
them. Backups made with *Back up now*, copied into the Backups share, or left
by an update of an earlier release are never deleted by the player; remove
those that are no longer needed with *Forget* beside them under *Restore*. A backup carries the
artist and lyrics information the player has stored, and room correction's
earlier measurements, so it can be larger than the settings alone suggest.

**How do I start the player over, without re-flashing the card?**
*Settings → System → Reset to factory settings*, on the screen or a phone.
Hold the button for 3 seconds, until its bar fills; the screen and the phone
say the player is resetting, and the phone says how to reach setup. The
player restarts, clears everything and comes up in setup, as on a freshly
flashed card. It
removes every setting and the name, the settings and idle page chosen when
the card was flashed, the saved Wi-Fi networks, paired devices
and sign-ins, the skins, the plugins, the Lyrion Server's library, the
screen's browser data, and the backups kept on the player (the Backups share
itself stays, empty), so download a backup first (*Restore →
Download* on a phone or computer). The music folder, its playlists and the
Pictures share stay, and the Lyrion Server scans the music again. The
installed version stays, so there is nothing to download again except the
skins and plugins setup chooses.

**What are Debug logs for?**
*Settings → System → Debug logs* keeps the player's logs across restarts (up
to 100 MB) to help track down a problem. It is on by default on the Testing
channel; switching it off deletes the logs kept.

**Where did Beszel and Plexamp go?**
Since 1.13.0 Plexamp, and Beszel's agent and hub, come from the plugin
catalogue, under *Add plugins*, where their new versions are offered instead
of coming with each release. A player that had one switched on gets it back by itself after the
update, with its sign-in, connection and history; it needs the network once
for that.

**Is Beszel reaching its hub?**
Its heading in *Settings → System*, above the hub address, token and key,
says so while it is on: **Connected** in
green, **Connecting** in orange for its first minute, then **Not connected**
in red. Not connected usually means the hub address, token or Hub public key
does not match the hub's *Add System* dialog. A Hub public key that is not one
is refused when it is saved, and an agent that cannot start at all says
*Beszel could not start. Check its settings.*

**My sound card or screen is not marked Tested. Can I help?**
Yes: open *Settings → System → Hardware feedback* on a phone or computer. It
takes three short steps. First the screen: a test pattern on the player's
screen shows whether all of it is visible, and four circles to tap measure
where the touches land. Then the sound: a short test tone at 44.1, 96 and
192 kHz, and a few questions about how it plays. Last, room for your own
notes, beside what the player adds for you. On a player without a screen,
or one set to Headless, it starts at the sound. The feedback is then
sent on GitHub (a GitHub account is needed), filled in with what the player
reads of the hardware itself - never a serial number or anything about you -
and it is public, so the next owner can see what works. A week after a sound
card or screen that is not Tested is first used, the System page offers this
once in a line at its top; its × puts it away for good. The last step
offers the same two ways as the problem report: *On GitHub* opens the feedback
there, and *Create* on GitHub sends it; *By e-mail* downloads it as a text file. The
player keeps it: the *Hardware feedback* row then shows *Send again* and
*Start over*, until the sound card or screen is changed, when it is
forgotten. Once feedback that it works is accepted, the next release marks that card or screen *Tested* in the player
and in the project's hardware list; a reported problem shows as a line under it.

**Something is wrong. How do I report it?**
Open *Settings → System → Problem report* on a phone or computer on the same
network. Say what happened and how often, then *Next*: the player prepares
one file with its logs, versions, hardware and settings, ticking off each step
as it goes; this takes up to a minute. Before the file is written, the player
takes out addresses, network and device names, shares, accounts, keys, USB
devices' serial numbers, the weather location and the names of what you
play, each replaced by a token such as `ip-3`. Then choose how to send it: *On GitHub* opens a report already
filled in with what happened and the log's last errors (the file itself can be
dragged onto it too - a link cannot attach it), or *By e-mail* downloads the
file to send to george.carstoiu@gexis.net. Read the file before sharing it.
If the problem goes away at a restart, switch on *Debug logs* first, so the
logs from before the restart are kept.

---

## Hardware

**What hardware does the player need?**
A Raspberry Pi 4 Model B (4 GB tested; 2 GB untested), a 32 GB card is
recommended, a DAC (the HiFiBerry DAC2 HD and IQaudIO Pi-DAC PRO are tested), and optionally
an HDMI touch screen. Power from the official 5 V 3 A supply, and a heatsink
or fan, especially with the Lyrion server. The minimum and recommended
hardware, with what each rests on, are in the
[hardware requirements](HARDWARE.md).

**The player restarts by itself, or the screen keeps going dark and coming back. Why?**
Almost always the power supply. A Raspberry Pi 4 needs a steady 5.1 V at up
to 3 A; a phone charger, or a long or thin cable, sags when the player is
busy - starting up, installing, or a touch screen lighting up - and the Pi
resets. A screen that takes its power from the Pi's USB port adds its draw
to the Pi's own. One player showed it both ways: on a phone charger it
restarted over and over within seconds of starting; on a better supply it
stopped restarting, but still dipped several times in a few minutes while
its bar screen, powered from the Pi, was in use. Use the official 5.1 V / 3 A
supply, and give a screen its own supply where it has a port for one. A
problem report (*Settings → System → Problem report*) carries the Pi's own
record under *Throttling*: `0x0` means the power has been fine since the
last start. A power cut during an install or update is repaired by the
player itself the next time it installs anything.

**Which DACs work?**
In *Settings → Audio → Output*, *Tested* beside an output means it was
played and measured on the project's hardware (the HiFiBerry DAC2 HD and the
IQaudIO Pi-DAC PRO) or owners reported it working; a problem an owner
reported shows as a line under it, and the rest carry no mark. A
class-compliant USB DAC is found by itself and shown by its maker, with a line under it saying what it reports it can
take - its USB generation, its highest rate and sample size, and native DSD
(tried with an SMSL; most USB DACs have no volume
control of their own, so their volume is Software or Fixed). A USB-to-optical
adapter works the same way: a Realtek *USB SPDIF Adapter* into a DAC's optical
input is *Tested*, its volume *Fixed* to start with (the DAC sets the level).
A track at a rate the card lacks - 88.2 or 176.4 kHz on that adapter - is
converted to its highest rate, 192 kHz; not yet tried: a sound bar on optical. A board that is not found by itself can be
chosen in *Settings → Audio → Sound card board*. The screen's HDMI audio
can be chosen too; it is not bit-perfect, its volume is set in software
(or fixed), and the visualiser moves with it only while the volume is in
software.
