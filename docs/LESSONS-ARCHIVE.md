# Lessons - the full record

Every lesson as first written, verbatim, moved here on 2026-10-12 when
`docs/LESSONS.md` was condensed to its rules. Read a case here when its
one-line rule is not enough. New lessons are written in full here and as a
rule in `docs/LESSONS.md`.

# Lessons

Not findings (those state a measured result about the product) and not
ADRs (those record a decision). This is about how verification itself has
failed on this project — a recurring shape worth naming so it gets
recognised faster next time, rather than rediscovered as a surprise.

## The check ran against the wrong reality

Sixteen instances so far, same shape each time: the check ran against
something that *resembled* the thing being tested, closely enough that
the difference was invisible in the result. Not a broken check — a check
answering a different question than the one asked, confidently.

**1. `-e` vs `-L` on a chroot-built symlink** (Phase 2a). A build-time
assertion tested a symlink pointing at an absolute path
(`/etc/systemd/system/...`) that only resolves once the target filesystem
is the real root — i.e. after boot, not inside the build chroot. `-e`
follows the link and resolved it against the *build host's* filesystem,
where the path doesn't exist, and reported a correct symlink as missing.
`-L` (does the link itself exist, without following it) was the question
that was actually answerable at build time.

**2. One control run treated as decisive** (Findings 003/004). A single
clean control run was read as proof the meter plugin caused a defect.
`snd-aloop`'s own intermittent failure rate (roughly 30% per run) meant a
clean control was more likely than not by chance alone — the run answered
"did this one attempt fail," not "does this path have a defect." Fixed by
requiring 20 runs and a reported distribution before any verdict, now a
standing rule for tier 3.

**3. `git check-ignore` against a stale local clone** (provisioning
helper security review). Testing whether a `.gitignore` rule worked by
cloning from this machine's own local repository copy, whose `main`
branch ref predated the fix — the clone silently reproduced the *old*
state and the check reported the rule as broken (a false negative, this
time — the failure mode isn't always a false positive). The question was
about the remote's current state; the clone answered a question about a
stale local ref instead. Testing against the actual GitHub remote gave
the right answer immediately.

**4. `journalctl | grep oom-kill` to test "was it memory?"** (2026-09-13,
build-environment session). Image builds were dying at
`docker cp … | tar -xf -`, diagnosed as memory pressure. Re-checking that
diagnosis, the journal was searched for `oom-kill`, `Killed process`,
`earlyoom` and `systemd-oomd` across the whole persistent boot — nothing.
The diagnosis was retracted to George as "not supported by evidence."

It was right the first time. The kill came from the **supervising process**
(Claude Code's background-task memory guard), which leaves no kernel trace,
so the journal search answered "did the *kernel* OOM-killer fire" and was
read as answering "was this memory pressure." Reproducing the build made it
say so in one line: *"stopped because the system is running low on memory"*,
at exactly the step originally named.

Two aggravations worth recording. The absence of evidence was treated as
evidence of absence — an empty grep was reported as a disproof rather than
as "this particular killer did not fire." And **`HANDOFF.md` already
recorded the same failure**: the 2026-09-06 entry notes two build attempts
"killed by `C3PO`'s own low-memory condition." The project's own history
contradicted the retraction and was not consulted.

**5. Build-time assertions that could only ever check the build**
(Finding 022, 2026-09-14). `04-ui` installed the kiosk unit and asserted its
symlinks existed. They did — the assertions were correct and passed. The panel
still showed a console on the first flashed image, for two reasons that both
live *after* the build: our own `firstrun.sh` reaches `raspi-config
do_boot_behaviour B1`, which reset `default.target` away from the one the
stage had written; and `getty@tty1` held the VT the unit asked for, so
`labwc` exited 0 with an empty journal.

Same file and same stage as case 1, which is the point: "does the artefact I
just built look right" is not "will it do the right thing on a booted
device," and a stage can only ever ask the first question. **The assertions
now include what must be true of the *running* system** — the `Conflicts=`
line must be present, `default.target` must not be written — expressed as
checks the build *can* make about a property it cannot observe.

**6. A live test run with the contended resource free** (boot splash,
2026-09-20). The plan was to hold the boot screen across the gap between
plymouth releasing the GPU and labwc drawing, by writing the image into
`/dev/fb0`. Before building it, the write was tested on the device and George
confirmed the image reached the panel — so the approach was authorised on
evidence.

The test stopped `gexis-kiosk` first, so **nothing held DRM master**. That is
the one condition under which fbdev *is* the scanout. At boot plymouth holds
DRM master, and a write to `/dev/fb0` then lands in a buffer nobody is
scanning out. The resulting "paint before the quit as well as after" removed
zero of the three flashes it was written to remove, and George had to report
that before anyone looked again.

The check answered *"does writing the framebuffer work on an idle device"*.
The question was *"does it work on a booting one"*. An idle device was a
plausible substitute and the difference was invisible in the result.

**7. Measuring an interval from the wrong end of it** (same session). The
black gap after plymouth was reported to George as 3.9s, then 2.1s, bracketed
from labwc's `Initializing DRM backend` to `swaybg` drawing — on the reasoning
that the screen must go black the moment labwc takes the GPU. It does not.
labwc holds the device for ~1.6s doing EGL and output setup **while the
previous image is still on the panel**, and only blanks it at
`Attaching empty buffer to output for modeset`, 0.15s before `swaybg` draws.

The number was wrong by about 8x, in the direction that made the problem look
structural and unfixable, and an optimisation (the page-cache warm-up) was
justified partly by shortening a window that was not black. **The event that
bounds an interval has to be observed, not inferred from what ought to cause
it** — the log line naming the blank existed the whole time and was never
grepped for, because the grep was written from the hypothesis.

**8. A comment in this repository standing in for the device** (same
session). `06-splash/02-run-chroot.sh` asserted "Raspberry Pi OS ships
`update_initramfs=no`". The device reads `yes`, and its md5 is byte-identical
to the conffile `initramfs-tools` shipped, so it had never been edited.
The comment was read as fact, presented to George as *device drift*, and he
approved "restoring" a value that was never lost — so the change introduced
drift rather than removing it. It was reverted when the conffile checksum was
finally compared, which is one command
(`dpkg-query -W -f='${Conffiles}' initramfs-tools`).

Two things generalise. **A claim in our own documentation is not evidence
about the device**, however confidently it is written and however recently.
And **asking George to approve an action on a premise he cannot check makes
him a rubber stamp**: the premise has to be verified before the question is
put, not after he says yes.

**9. A build check that the substitution happened, not that it did
anything** (2026-09-21, Phase 9 subphase 9e's gate). `02-renderers/01-run.sh`
set BlueZ's adapter name with `sed -i 's/^#Name = BlueZ$/Name = gexis/'` on
`/etc/bluetooth/main.conf`, then asserted `grep -q "^Name = gexis$"` on the
result. The assertion passed on every build for months. **The setting does
nothing.** BlueZ's `hostname` plugin overrides it, and the vendor file says
so *two lines above the line being edited*: "The plugin 'hostname' is loaded
by default and overides the Name set here so consider modifying
/etc/machine-info with variable PRETTY_HOSTNAME=<NewName> instead."

It went unnoticed because **the hostname was `gexis` too**, so the adapter
reported the right string for the wrong reason. It surfaced the first time
the two could differ: renaming the device to `SofaPi` wrote `Name = SofaPi`
into main.conf, and the adapter still reported `sofapi` — the sanitised
hostname. Setting `PRETTY_HOSTNAME=SofaPi` and restarting bluetoothd gave
`Name: SofaPi`.

**A check on the file you wrote is a check on your own sed.** It confirms
the edit landed and says nothing about whether the program reads that
setting, and there is no amount of care in writing the assertion that
changes this — only checking the *effect* does. The replacement asserts a
value in the file the software actually reads, which is weaker than
observing the adapter but is what a build can see.

**Two identical names hid it.** Where a mechanism and its fallback produce
the same string, the check cannot tell which one answered. Worth making them
differ deliberately when the fallback is plausible — which is what the gate
"rename, restart, confirm all four" did, by accident of being a rename.

**10. `systemctl is-active` standing in for "the panel works"** (2026-09-21,
same subphase). A script was deployed to the device with `rsync -a`, which
copied the repository's `644` over the `755` the image installs with
`install -D -m 755`. labwc could no longer execute it, so **Chromium never
started** - and `systemctl is-active gexis-kiosk` still answered `active`,
because the unit is labwc and labwc was fine. The panel sat on a background
with no UI on it, and the deploy had been reported as good.

The check was not wrong about anything it claimed. `gexis-kiosk` *was*
active. It simply is not the question: the unit is the compositor, and the
browser inside it is a child that can be absent without the unit noticing.

**The check that works is the one that asks the far end.** After a kiosk
restart, `journalctl -u gexis-core | grep 'GET /assets/index-'` shows the
panel fetching the bundle it was given - which cannot be true unless
Chromium started, loaded, and reached the daemon. It is also how the
content-hashed filename confirms *which* build is on screen.

**And the deploy itself had a trap worth removing rather than remembering.**
Eight scripts were stored `644` in the repository and installed `755` by the
build, so every hand-deploy of one silently stripped its executable bit.
They are executable in git now, which makes `rsync -a` correct by
construction.

**11. Every server-side check passing while the screen was frozen**
(2026-09-21, Phase 9 subphase 9f). George: *"the countdown is not counting
down and pressing reject does nothing."* The daemon's log said otherwise -
`POST /bluetooth/pairing/reject` returned 200, the agent answered BlueZ
`org.bluez.Error.Rejected`, and `/state` read `pairing: null`. A second
WebSocket client, driven from a script, received all three transitions in
order. Every check available on the device said the feature worked.

**It did work. Nothing was re-rendering.** An `$effect` I had added the same
hour did `touches += 1`, which *reads* `touches` to increment it - so the
effect depended on what it wrote, re-triggered itself, and Svelte raised
`effect_update_depth_exceeded`, which stops updating that whole tree. The
frame drew once on mount and then froze: a countdown that never moved and
buttons whose answers landed perfectly and changed nothing on screen.

**The panel is a client, and a client's own console is the only place some
failures exist.** Checking the daemon proves the daemon. Here the two
disagreed and the daemon was right, which is the most misleading way for
them to disagree - every instinct says believe the instrument that is
answering. The kiosk's Chromium console is not in the journal, so there was
nothing to find without the debug port.

Also worth keeping: **it only fired when a pairing request arrived**, so it
survived its own deploy, the panel-load check, and every earlier test. A
reactive cycle reachable from one rare state is invisible until that state
happens - and the state that triggered it was the one being demonstrated.

**12. A summary line read as the rule** (2026-09-21, Phase 9 subphase 9g's
provider research). Finding 043 ruled out Unsplash *and* Pexels as sources
for the idle screen's wallpapers, on one line from each provider's
guidelines - Unsplash's *"You cannot replicate the core user experience of
Unsplash (unofficial clients, wallpaper applications, etc.)"* and Pexels'
*"You may not copy or replicate core functionality of Pexels (including
making Pexels content available as a wallpaper app)"*. Both quotes are
accurate. Both were quoted in the recommendation. **Both providers permit
this use**, and each says so on a page written to answer this exact
question.

Unsplash's *Guideline: Replicating Unsplash* gives the test - does the
application *"offer more value than simply the Unsplash integration"* - and
its approved example is **Trello showing Unsplash images as board
backgrounds**. Pexels' *Can I use the API as a wallpaper app?* says a
platform that serves a different purpose is *"absolutely welcome"* to
include a background feature, and names backgrounds and screensavers served
automatically as an accepted case with its own attribution rule.

George caught it in one line: *"Are you sure unsplash is not viable? Please
do a thorough check."*

**The search answered "is the word forbidden" and was read as answering "is
this forbidden".** A guidelines page lists rules; the article behind a rule
says what it covers, and a rule with a named exception is not a rule you can
apply from its title. The tell was there in the source that *was* read: the
API Terms name *"setting an Image as background wallpaper"* as an event to
be tracked, which is a strange thing to specify about something banned.

**It is also the first case here that cost a recommendation rather than a
measurement.** The check was research, the substitute was a summary for the
rule, and the output was a confident "ruled out by their own terms" - which
reads exactly like a finished answer.

**13. Looking for a design file instead of looking for the design**
(2026-09-21, Phase 9 subphase 9g). The idle screen was built against
`design/screens.md` §9 - eight lines of prose - after checking
`design/source/` and finding `Now Playing.dc.html` and `Settings.dc.html`
and concluding the drop did not draw this screen. `design/README.md` agreed
in so many words: *"Not in this package's first slice at all: the idle
screen…"*

**The drop draws it in full.** Background, scrim, clock, date line, a
weather bar across the bottom, three icon sets, every colour and every
size - in `Now Playing.dc.html`, lines 1093-1210. And `screens.md` says so
in its **first paragraph**, two pages above the section that was read:
*"the rest are described here so the shape is known, and are all in
`source/Now Playing.dc.html` except Settings."*

So the screen shipped with a layout nobody designed: the weather inside the
drifting clock block rather than pinned across the bottom, no date line at
all, a dark scrim plate under the type where the design **rejects a plate in
a comment and says why** (at `brightness(0.62)` a white field is ~2.6:1, so
legibility comes from a 4px contour on the glyphs instead), invented type
sizes where the design gives 104px / 36px / 26px / 21px, and grey monochrome
icons where the design has a spinning sun, a drifting cloud and falling rain
in three palettes. George, seeing it: *"Design was not followed."*

**The check asked "is there a file named after this screen".** The question
was "does the design draw this screen". A directory listing answered the
first confidently, and a README sentence about the *first slice* confirmed
what the listing seemed to show - while the file that contained the answer
was the one already open for every other screen.

**This is case 12's shape, one day later**: a summary read in place of the
source. Twice now the summary was accurate and the conclusion drawn from it
was wrong, so the rule is not "read more carefully" - it is **when a summary
implies something is absent, go and look at the source that would hold it.**

**14. Asking what the API returns instead of what the server knows**
(2026-09-21, Phase 9 subphase 9h). The home strip needs "most played
artists" and "recently played artists". Finding 044 established that LMS
had neither: `songinfo`'s whole field list has no last-played, `titles`
carries no play count under any of 33 tag letters, `sort:playcount` on
albums is not ordered by plays (its second album had 251 where its first
had 201), and no statistics plugin is installed. Every one of those
measurements is correct. The finding recommended building a play log on the
device, which George would have paid for in code and in a feature that
starts empty.

**The server has both, and its own interface shows them.** George:
*"have a proper look at lms as I am seeing both popular artists and
recently played built in the interface, so you should also be able to see
them."* They are not fields and not tags: they are **sorts** — `sort:popular`
and `sort:recentlyplayed` through `browselibrary` — over
`tracks_persistent`, a table the flat commands never hand over. Two calls,
no plugin, and both verified on his server within minutes of being told to
look again.

**The check asked "what does this API expose" and was read as answering
"what does this server hold".** Those differ whenever data is reachable
through one door and not another, which is most of the time in an interface
this old. The tell was available and ignored: **the product's own UI was
doing the thing I had just declared impossible.** Nothing about a screen
George can see should ever be concluded from an API probe alone.

**15. Reading the log instead of looking at the screen** (2026-09-22, Phase
9 subphase 9h). The visualiser's selection was declared verified on this
evidence: *"rotation off plus 'Spectrum' moved the screen to
`103G5_Marschal Spectrum` without a restart"*. That sentence is a quotation
from the driver's log. The driver prints `peppy: skin -> <name>` when it
**decides**, and the decision was right — but the spectrum engine had never
been built on this device, so a spectrum-only skin honoured
`meter.visible = False` and drew **nothing at all**. The screen was black
while the log was correct.

Two other things travelled in the same sentence. The engine's own random
mode overwrote the chosen skin at startup, so the first frame drew someone
else's skin — invisible in a log that only reports our own decisions. And
the spectrum engine's config was root-owned while the unit runs as `pi`, so
the write that selects a section raised `PermissionError` *after* the
display existed, leaving a black pygame window with no loop behind it,
owning every touch. George found all three in one tap: *"tapping on the
button in now playing displays a black screen that I cannot exit by
tapping."*

**The substitute was the process's own account of itself.** A log line is a
statement of intent by the code under test; on a screen, only pixels are
evidence. There was no capture tool on the device and the gap was noted out
loud — *"I can't visually confirm"* — and then the work was reported as
verified anyway. `grim` takes a screenshot of that panel in one command and
Claude can read the PNG. **When the deliverable is something drawn, the
verification is an image.**

`grim` was installed by hand on the device to close this out
(`apt-get install grim`, 14.8 kB) and is **not in the image**, so a reflash
removes it and the next session has to install it again. Whether it belongs
in the build is George's call; the argument for it is this page.

**16. A probe that ran the same code in a context where the bug is
invisible** (2026-09-22, Phase 9 subphase 9i). ADR-0052 §4 replaces the
`amixer` subprocess with libasound through `ctypes`. The approach was
proved first in a standalone probe on the device - it opened the mixer,
read the ranges and wrote values, and reported the timings this record is
built on. The same code inside the daemon **took it down with SIGSEGV, five
times in fifteen seconds**.

`ctypes` assumes a return type of `int` for any function it has not been
told about, which truncates a 64-bit pointer to 32. `snd_mixer_find_selem`
returns a pointer. Whether the truncation matters depends on where the
allocator happened to put the element that run - the probe's fitted, the
daemon's did not. **The probe did not test the code; it tested one draw
from a distribution**, and the draw that mattered was the one on the other
side of the deploy.

The tell was available: the probe never declared a single `restype` or
`argtypes`, which is the first thing to check in any ctypes binding.
**A probe that cannot fail for the reason the real thing will is not a
rehearsal of it.** Signatures are declared now, and the mixer handle is
pinned to one thread, which was the second thing the probe could not have
shown.

**Cheapest correction available:** when a server's own interface shows a
thing, find the call *it* makes before concluding the data is absent — here,
one request to `material-skin browsemodes` listed `myMusicTopArtists` and
`myMusicRecentlyPlayedArtists` with their exact parameters.

**17. A client that logged nothing when it matched nothing** (2026-09-23,
Phase 9 subphase 9i). `bluealsa_volume.py` was written to follow the A2DP
PCM's `Volume` property over D-Bus. It filtered on `Mode == "sink"` — the
right word for the wrong end. `bluealsa -p a2dp-sink` makes *this device*
the sink, so the transport is `A2DP-sink`, but a PCM's `Mode` is the
direction from the **client's** side, and a client reads this one: its Mode
is `"source"`. The filter matched nothing, ever.

**What made it cost a whole test round with George** is not the filter, it
is that the module logged only on success and on failure of the *bus
connection*. A total mismatch produced exactly the same output as a phone
not being connected: none. He reported *"the volume bar moves on the phone
but nothing happens on the panel"*, and the daemon's log for the whole
session had not one line from the module responsible.

**A component that can do nothing must say so.** It now logs what it is
watching and how many objects it found on startup, and logs every object it
declines with the properties it declined it on. The next failure of the
same kind is one `journalctl` away instead of a round trip through somebody
else's evening.

**18. The same `amixer` grep, a second time** (2026-09-23). Finding 045 §6
records `grep -oE "Playback [0-9]+"` matching `Limits: Playback 0 - 240`
and reporting the control's *floor* as its value. Verifying ADR-0054's
curve on the device, the same one-liner was written again and reported
**silence at every slider position**, on a device whose DAC was tracking
perfectly. It was caught because the result was absurd rather than merely
wrong — which is luck, not method.

**Reading a mixer with a regular expression is a known trap in this
repository and there is a correct parser in `volume.py`.** The probe
scripts should use it; where a shell one-liner is unavoidable, anchor it to
`Front Left:` rather than to the word `Playback`.

**19. The tests never ran the daemon's own wiring** (2026-09-23). A
settings row was removed from the registry and its entry in `__main__`'s
`defaults` dictionary was left behind. `Settings.__init__` **already checks
exactly this** and raises `not in the registry: [...]` - but nothing in the
suite constructs it with the daemon's real dictionaries, so the check only
ever ran on the device. 894 tests passed and `gexis-core` would not start.

**A validation that only runs in production is a deployment step, not a
test.** `test_registry_wiring.py` now reads the two dictionaries out of the
source with `ast` and checks them against the registry, and it asserts it
found the call at all - otherwise it would pass by finding nothing.

**20. Removing a thing leaves references that only production checks**
(2026-09-23, twice in one afternoon). A settings row was deleted and its
entry in `__main__`'s `defaults` stayed; then `boot_volume_steps` was
deleted from `Config` and stayed in the shipped `core.toml`. Both have a
correct, deliberate validation — `Settings.__init__` raises `not in the
registry`, `Config.load` raises `unknown config key(s)` — and **both
validations only ever ran on the device.** The suite was green each time
and the daemon would not start.

The second one also hit systemd's restart rate limit, so the service ended
`failed` and needed `reset-failed` rather than another `restart` — a
deployment that is *wrong* looks different from one that is merely broken.

**A declaration and the thing it declares are two files, and nothing was
comparing them.** `test_registry_wiring.py` now reads the daemon's
`defaults`/`wired`/`options` keys out of the source with `ast` and the
shipped `core.toml` against `Config`'s fields. Both assert they found
something first, so they cannot pass by looking at nothing.

**21. "No answer" folded into an answer** (2026-09-23). Choosing an output
has to know whether the card can accept PCM, and asking means *opening* it.
A card a renderer is still holding answers nothing — and `needs_plug`
returned `False` for that nothing, which reads as "needs no conversion".

**It wrote a working config into a broken one, twice, and the second time
after I had already fixed the caching.** The first version cached the
false answer, so one busy moment decided the card for ever. The second
stopped caching it and still *returned* it, so the startup reconciliation
rewrote HDMI's config with no conversion layer — the exact failure George
had reported ten minutes earlier.

**A value that means "I could not tell" must not be the same value as "I
checked, and no".** It is now `None`, and a config that cannot be computed
is not written at all. The switch also stops the renderers *before* it
writes, so the question is answerable when it is asked.

**22. The arithmetic was right and the cause was wrong** (2026-09-23).
Teletronix's needle pins are at (317, 350) and (963, 350); its dial
picture is 672×302 at the origin. Both pins are outside it. That is true,
it was measured from the engine's own source, and I excluded the skin for
it.

**The picture was the wrong file.** `bgr.filename` named the *spectrum's*
blank panel — the same filename `spectrum.txt` uses — instead of the dial
artwork, which is 1280×800 and holds both pins comfortably. The
measurement described the symptom exactly and pointed at the skin's
geometry, which was never wrong.

I also excluded a second skin on a model alone, and it renders correctly:
the capture it rested on was taken with nothing playing, so it was a held
last frame, not a rendering. Six models of "which skins are broken" were
built in two days; the one that held was "is this file also a spectrum
background", which is a question about *what a value names*, not about
where it points.

**A quantity being out of range tells you where to look, not what is
wrong.** Before excluding something on a number, ask what would have to be
true for the number to be right — and check that a capture is of a live
screen, not a frozen one.

**23. The repository's own record was the wrong answer** (2026-09-23).
George asked me to go back to an earlier investigation and redo the
spectrum fix from what it found. I did, and ADR-0015 said `steps` was
*"bar count — 15, 20, 25 or 30"*. It is not: `spectrum.py` sets
`step = bar area height / steps`, the height of one vertical segment of a
bar. The bar count is the global `size`.

**It shipped, and it looked right.** The number was then clamped to what
the artwork holds, so nothing overflowed and the screen was correct. What
it cost was invisible on the screen: ten of the twenty-two skins drew
fewer bars than they had room for — `s.1` twelve where twenty fit — which
is the exact loss of resolution the instruction was about. It was found an
hour later, while measuring something else.

**Searching this repository first is the rule here, and it is right.** But
the rule guards against contradicting a decision already taken, not
against a measurement being wrong. A record of *what a value means in
someone else's code* is a reading, not a decision, and a reading can be
checked against the code in a minute. Take a decision from the record;
take a fact about a dependency from the dependency.

**24. Fixed once, in one of the two places that had to agree**
(2026-09-23). Finding 051: PeppySpectrum reads `4 x size` bytes and the
relay wrote 30 bands, so the frames were taken across record boundaries and
every bar showed a different band each refresh. I made the relay follow the
number the engine declares, measured it, and it was right.

**It was right for one skin.** The engine reads that number once, when it is
constructed; a skin change re-points everything else and leaves it. The
relay re-reads the file. So from the second skin onwards they disagreed
again, and the same scramble came back - reported an hour later as *"still
seeing some flashing at the lower part of the frequency"*.

The device's own log had said so at the time: `drawing 20` from the driver
and `declares 20` from the relay, while the engine drawing them had been on
19 since startup. I had read both lines as confirmation.

**When two processes have to agree on a number, ask how each one learns it,
not just what each one holds.** The fix was to stop the number changing at
all - one count for the whole corpus, since the spread was a single bar.

**25. Three faults, one symptom, and each fix made the next one visible**
(2026-09-23). "The spectrum is flashing" was, in order: frames read at the
wrong length because the driver had changed the bar count (Finding 051); the
same thing again from the second skin onwards, because the engine reads that
count once and the relay re-reads it (case 24); and finally the pipe having
no frame boundaries at all, because peppyalsa writes the thirty bands as
thirty separate writes (Finding 052).

**Each fix was correct and each was measured.** None of them was the whole
answer, and after each one I reported the symptom as fixed. The third was
underneath the other two the entire time and could not have been seen while
they were there.

**A measurement that shows the fault is gone shows that *a* fault is gone.**
When a symptom survives a fix that demonstrably worked, the honest reading
is that there was more than one cause, not that the fix failed - and the
next question is what the fix just made visible.

**26. The check I ran to confirm a detail found the feature broken**
(2026-09-23). I told George how the meters behave in fixed output and
flagged one link as read from the code rather than watched. He said *"Check
it to make sure."* Fixed output did not work at all: the DAC never moved and
the daemon exited 1 three seconds later, on a call to an object deleted
earlier the same day (Finding 053).

**The orphaned line sat on the one path that only fixed output takes.**
Entering the mode writes the mixer *around* `write_hardware`, so the monitor
saw an external change, and the next line called the deleted thing. The
action that makes the mode work is the action that killed the process.

**Say which parts of an explanation are measured, and then measure those
too when asked.** Flagging the gap was right; it was not a substitute for
closing it, and the gap turned out not to be a detail.

**27. The percentage went to zero because the panel got slower**
(2026-09-24). Giving the artist grid's scroller an opaque background took it
from 31.58 % of frames dropped to **0.00 %** — at 13.9 fps, half the 27.7 it
had. The compositor stopped asking for frames it could not deliver, and a
frame never asked for is never dropped.

**The metric's denominator is the compositor's own appetite.** Any change
that makes the panel ask for less improves it, and three variants in a row
did exactly that before the frame rate beside them was read.

**Report the rate, not only the share.** `panel-frames.py` has printed both
since Finding 034; it is a number being *read* that stops this one.

**28. CSS cannot fake a downscale, and the screenshot said so**
(2026-09-24). A blur can be replaced by a small picture stretched large, so
I wrote `width: 12px; transform: scale(133)` and measured the frames coming
back. The look was wrong: Chromium rasterises a scaled element at its final
size from the full-resolution source, so the small intermediate never
exists. The background read "ROD STEWART / ANOTHER COUNTRY" at 12 px.

**The frame numbers were real and meant nothing.** The variant was cheap
because it dropped `filter`, not because it downscaled anything, so it
measured a fix that did not exist. The real one needs a genuinely small
bitmap — the artwork URL carries its own size.

**Photograph a change that is supposed to look the same.** The cost was
measured eight ways before anyone looked at it.

**29. A selector that matched nothing measured the page three times**
(2026-09-24). Three variants in Finding 059 used `[aria-hidden='true'] .bg`
to promote the panel's background to its own layer. `.bg` *is* the element
carrying `aria-hidden`, so the descendant combinator matched nothing, all
three measured the page unchanged, and "layer promotion does nothing" went
into a finding and into a report to George — with an explanation of *why* a
cached layer could not help, reasoned from an artefact. It can: the one line
takes the artist grid from 27.8 fps to 52.9, and is pixel-identical.

**CSS fails silently and so does a probe built on it.** A rule that selects
nothing is not an error; it is a control run under another name, and it
looks exactly like a negative result.

**A guard caught it, a re-read would not have.** The probe for the next idea
checked the change had applied before measuring, printed `applied: None` and
refused to produce a number. Every suppression variant now proves it matched
something first.

**30. The frame counter under-counted exactly the change being tested**
(2026-09-24). `--disable-lcd-text` moves every scroll to the compositor.
`PipelineReporter` then said the artist grid had fallen from 25.6 fps to
11.7, and George was told the cure was worse than the disease. It is the
compositor's own bookkeeping and produces fewer reporters for a scroll it
drives; the display was drawing **58 frames a second**.

**The instrument was biased against the treatment.** Not noise — a metric
whose accuracy depends on the very thing the experiment changes.

**Two counters, and they have to agree somewhere.** `DrawToScheduleOverlay`
matches `PipelineReporter` to within a frame while the scroll is on the main
thread, which is what earns it the right to disagree when it is not.

**31. Three fixes for the symptom, because I never asked what the row was**
(2026-09-24). A swiped queue row slid back into place before vanishing.
I cleared the swiped state sooner; George saw it again. I cleared it on the
queue's arrival instead; he saw it again. I suppressed the transition for a
frame — and that third attempt read and wrote the same state in one
`$effect`, which made the effect its own trigger and **left the panel not
answering at all**.

**The row was keyed by its position in the queue, so it was never
destroyed.** Remove the track at 7 and the old 8 becomes 7: every key still
exists, Svelte keeps every node and hands each one a different track. The
row I was animating was the *next* track wearing the last one's state.

**Two failures of the same fix are a fact about the diagnosis.** Each
attempt was a smaller intervention than the one before, which felt like
converging and was the opposite: I was adding machinery to a component whose
model was wrong.

**And the third made it worse than the bug.** An effect that clears state
must not also be woken by it.

**32. The probe waited behind the work it was timing** (2026-09-24).
After ADR-0065 made the artist grid draw a screenful first, the harness
reported its first row at 854 ms - and a 467-track playlist at 858, and a
three-row screen at 116. Two long lists landing on the same number was the
tell: `Runtime.evaluate` runs on the main thread, which is precisely what is
busy while a list is being built, so every poll queued behind the chunks and
reported the queue as part of the render. The page's own `MutationObserver`
said **264 ms**.

**A poll is a request for the resource under test.** It was fine while the
panel built everything in one go and idled afterwards; it stopped being fine
when the thing being measured became continuous work on that same thread.

**Measure from inside, or measure something that is not the subject.** The
same lesson as case 30, in a different instrument: there, the frame counter
under-counted the change being tested; here, the clock ran through it.

**33. The fix scheduled itself before the paint it was waiting for**
(2026-09-24). ADR-0065 drew a screenful and then filled in the rest, and
George still waited: *"Rapping artists still gives me a 1 to 2 seconds
wait."* The rows existed at 155 ms and the first frame a person could see
arrived at 584. Each chunk was scheduled in `requestAnimationFrame`, which
runs **before** the paint of that frame - so the next chunk joined the same
frame, and the frame never went out.

**Halving the first chunk moved it by 60 ms**, which is what proved the size
was not the problem. A fix that barely responds to its own main parameter is
not the fix.

**And it explained a symptom I had filed as unrelated.** George also
reported the home cards had lost their animation, *"except for Radio"*.
Nothing was lost: the home screen leaves the DOM at 150 ms and the panel
keeps showing its last frame until the next one is painted. Radio's skeleton
is a handful of nodes and paints at once, so only Radio looked alive.

**`requestAnimationFrame` is "before the next frame", not "after the last
one".** To yield to the screen: `requestAnimationFrame`, then
`setTimeout(…, 0)`.

**34. The count was reset by the wrong thing** (2026-09-24). ADR-0065
built a list a screenful at a time, and the count reset when the list's
*length* changed. Reopening the same screen does not change its length - so
the count kept whatever it had grown to, and the second visit built all 917
cards in one go, exactly what the first visit had avoided. George: *"it felt
like it worked after the first two but then on second it went back to being
slower."*

**A cache keyed on the data is not keyed on the showing of it.** The length
answers "is this a different list", which is not the question; the question
is "is this a different time I am looking at one".

**It only appears on the second visit**, so a measurement that opens a
screen once cannot see it. The probe now opens the same screen four times.

**35. The probe thought the grid was an artist page** (2026-09-25). A
scroll-position check reported the place was lost. It was not: the harness
called an artist page `.artist__disc`, which is also the class on **every
card in the grid**, so `has(ARTIST_PAGE)` was true while still on the grid.
The probe "opened an artist", pressed Back from the top level, went to the
home screen, and found no grid to read.

**`go_artist_page` had believed the same thing for days**, returning at once
whenever the grid was up - so any scene that went through it measured the
grid. Finding 066's first artist-page survey is visibly the grid's contents,
which is what made it worth chasing.

**A class shared by a container and its items is not a screen.** The page's
own element is `.artist__disc--big`.

**36. I explained the residual instead of chasing it** (2026-09-25).
Holding the artist page's discography in place took a 373px shove down to a
14px settle up, and the 14 reproduced exactly on every artist - biographies
from 119 to 407px, Popular from nothing to five tracks. I wrote that down as
*"a property of the layout rather than of the content"* and stopped.

George: *"Are you sure the change is in the panel? Seeing pretty much the
same behaviour."* The change was in the panel. What he was seeing was not
the 14px at all: the biography's clamp was gated on a flag `fitAbout` only
sets *after* measuring, so a biography rendered at its full natural height -
1,500px and more - for a frame or four, flinging the discography down the
column and back. My own traces showed it, as single samples at 997, 1453 and
1957, and I had called them a transient and moved on.

**A residual that reproduces exactly is a clue.** Noise varies; 14px every
time was the shape of a structure being wrong - a gap reserved *after* a
region has to shrink as the region fills, and the two are measured a frame
apart. Holding the region itself takes it to zero.

**And a sample I cannot explain is not a transient.** Naming it one is how I
stopped looking at the only evidence of the real defect.

**37. A box never reports a scroll height smaller than itself**
(2026-09-25). The artist page holds space for a biography that has not
arrived, and should give it up when the biography turns out to be two lines
long. The test was `scrollHeight >= clientHeight`, which is **always true**:
`scrollHeight` is the content's height *or the box's*, whichever is larger.
Every artist reported that its text filled the space, and every artist held
it - including one whose entire biography was a single sentence in a 400px
box, photographed by George.

**The question was about the text and the measurement was about the box.**
The paragraphs' own heights answer it.

**It reported success, which is why it took a photograph to find.** A test
that cannot return false is not a test, and this one had already been
deployed and measured as working.

**38. The panel was still running the bundle from before the deploy**
(2026-09-25). ADR-0078's threshold was probed on the device and reported
**shown** for a handoff that should have been too short to announce - the
change appearing not to work. `ui/dist` had been rsynced to `/opt/gexis-ui`
and `gexis-core` restarted, but **restarting the daemon does not reload the
page**: Chromium was still running the JavaScript it had loaded before the
deploy, so the probe measured the old behaviour faithfully.

**A restart of the thing that serves the panel is not a restart of the
panel.** One `Page.navigate` to the same URL and all five cases came out as
designed.

This is case 36 from the other side. There, the change *was* in the panel and
I explained away the residual; here, the residual was real and the change was
not in the panel. Both are answered by the same question, which is now the
first step of the probe rather than an afterthought: **is the code I am
measuring the code I deployed?**

**39. The renderer was switched off and stayed the active one** (2026-09-25).
ADR-0077's hardware pass checked the unit, the radio, the availability and the
arbitration refusal, and every one of them passed. It did not check what the
panel said afterwards, and the panel said Spotify was still playing - artwork,
title and a progress bar - for a renderer whose process had been stopped.

**The cause was the gate itself.** Cancelling the adapter's watch is how a
source that is off stops watching, and it is also how the `inactive` event
that releases the device stops arriving. **Nobody was left to report the
release.**

**The state payload was happy to carry a contradiction**: `available: false`
and `active: "spotify"` at the same time. Nothing asserted that a renderer
which is unavailable cannot be the active one, so nothing caught it - it took
building the screen that had to render that state to see it.

**What to add to a pass that switches something off: ask what the thing now
says about itself**, not only whether it stopped.

**40. The query was folded, and nobody had asked the catalogue** (2026-09-25).
George reported that few album covers were found and offered a diagnosis -
the album names carry modifiers. He was right, and acting on it alone would
have fixed the smaller half and closed the question. The modifiers are
**11.1 %** of his albums. What was costing **31.2 %** sat next to it: the
album went to MusicBrainz as a *quoted phrase* built from the folded title,
and `releasegroup:"57th & 9th"` scores 100 where `"57th 9th"` returns nothing
at all.

**It was invisible because nobody had asked MusicBrainz what it does with a
phrase.** The reasoning about modifiers was sound, the code change followed
from it, the unit tests passed against a fake that answered on whatever
string it was given - and the fake could not have caught it, because the fake
was not MusicBrainz. It took one throwaway request to the real service.

**A user's diagnosis is a report of a symptom plus a hypothesis.** The
symptom is evidence; the hypothesis is a lead, and confirming it is not the
same as exhausting it. Ask the external thing what it actually does before
concluding the story is the one you were handed.

**41. The throwaway plugin was never in the state a real one starts in**
(2026-09-25). ADR-0088's mechanism was verified end to end on the device with a
temporary service plugin and six legs, all of which passed: the switch agreed
with the unit, the fields hid and appeared, a token containing a space and a
quote reached the process intact, an unrelated row caused no restart, an
unchanged value caused no restart, and a value changed while off started nothing.

Then the real plugin was installed and switched on **before anything had been
typed into it** — which is what anyone would do, because the fields only appear
once it is on. The agent refused to start without a key, correctly, and the unit
sat in `failed`. The restart was `systemctl try-restart`, which touches a unit
that is *active*. **The token was typed, the file was written, and nothing read
it** until a reboot.

**The probe never entered that state.** The temporary plugin's unit was a shell
script that always started, and in the one run where the real agent did fail, it
had been brought up by hand with `systemctl start` before the values were
written — so the mechanism was measured against a *running* unit every single
time. Six legs, none of them the state a real plugin is in on the day it is
first switched on.

**A test double that cannot fail cannot exercise the failure path.** When the
thing under test is "what happens after X", check the states X actually reaches —
including the one where X refuses to run because it is not configured yet, which
for anything needing a credential is its **first** state, not an edge case.

**42. The probe changed the device and left it changed** (2026-09-26). A probe
for the idle screen navigated the panel to `?idle_seconds=8`, because waiting
out the real five-minute timeout in a test is not practical. It never navigated
back. **George found it, not the probe and not me**: he deactivated LMS and the
idle screen appeared almost at once, and asked *"did you leave any
instrumentation on?"*

**Everything observed on that panel afterwards was of a modified device** — his
observations and mine both — and nothing in the process would have noticed. The
override lives in the URL, so it survives reloads, is invisible on screen, and
does not appear in any log.

**The same session had already done this twice in smaller ways**: an
instrumented core deployed over the installed one, and a temporary `beszel`
manifest left in `/usr/share/gexis/plugins`. Those were both cleaned up because
they were *files* and the cleanup was a `rm`. This one was state, and state has
no obvious leftovers to sweep.

**A probe that changes the system owns putting it back**, in the same script
that changed it, not in a later step that can be forgotten — and the check
afterwards is *"what is this device's configuration now"*, not *"did I remember
to undo it"*. Memory is the thing that failed.

**43. "No warnings in the journal" while warnings were switched off**
(2026-09-27). The Peppy driver was swept through all 90 animated skins and the
journal read clean. **18 turntables were drawing no record at all**: they name
it `cdart.png,<theme>.png`, the motion layer tried that as one file name, and
its `logger.warning` went nowhere - upstream's `use.logging = False` is
`logging.disable(CRITICAL)`, which silences every logger in the process, ours
included. It was found by looking at screenshots of the skins, after George
asked why the corpus did not show them.

**A quiet log is evidence only if something can be heard in it.** Before
counting "no warnings" as a result, make one warning happen on purpose and see
it arrive - here, a skin naming a file that does not exist.

**44. One lookup fixed, the same cause left one step earlier** (2026-09-28).
A Spotify takeover from a plugin renderer raised `KeyError`. The plugin's
release was a SIGKILL of the unit it drives; its adapter is bound to that unit
and went down with it, and the core forgot the plugin mid-acquisition.
Claude fixed the line in the traceback - the acquisition's last step - and
tested exactly that. The same cause hit an earlier lookup, the ladder's poll
of whether the unit had let go, whenever the disconnect beat the poll. There
the acquisition died **before its volume step**. Spotify skipped its starting
cap, and George's first press on the phone took the DAC to full scale.

**Fix the cause, not the line.** When a traceback shows a state the code did
not expect ("this renderer is gone"), find every place that state can reach,
not the one that happened to crash. And a step that exists for safety must not
sit behind steps that can fail: the volume step now runs whatever the release
did.

**45. The check was removed in the same change that needed it** (2026-09-28).
A stage was deleted from the image build, and its section of `verify-image.sh`
with it, since there was nothing left to check. The next image passed every
check - and still carried everything that stage had installed. The build is
warm: `stage-gexis` keeps its rootfs from the previous build, and a stage that
no longer runs removes nothing. Only a look inside the image found it.

**Removing something is a change to check like any other.** When a feature
leaves, the check that it is present becomes a check that it is absent, not no
check at all. And a warm build carries forward whatever a deleted stage left:
clear `stage-gexis`'s work directory so it starts again from stage 2.

**46. Every trial ran on a card that had already been given a country**
(2026-09-29, Phase 13 step 4). The setup network was measured (Finding 099),
built, and run on gexis five times with George - joined, left, refused a
wrong password, came back - and worked every time. On the first blank card it
never came up: *"device is not available"*. Raspberry Pi OS starts every radio
blocked and ships NetworkManager with Wi-Fi off until a Wi-Fi country is set;
`make provision` sets one along with the Wi-Fi, so gexis's radio had been
unblocked since the day it was first flashed.

**The substitute was the device itself**: a configured player standing in for
a new one, with a trial file to make it behave as if it needed setup. The
trial reproduced the behaviour and not the starting state, and the one thing
a new device lacks - a country - was the thing that mattered. ADR-0104 even
named it under *Not in this record*, as the unknown step 4 would answer; the
record was right to name it, and five green runs made it easy to read as
settled.

**A mode entered by a switch is not the state it pretends to be.** When the
subject is "what a new device does", only a new device answers; the switch
answers "what this code does on a configured one". This is case 41's shape -
a test double that never visits the real subject's first state - on the
hardware side.

**47. "Polite stop freed the device (0.1s)" was the check failing to look**
(2026-09-30, Phase 13a). The first uploaded renderer was tested against
Spotify for two days. Every release it gave logged *"polite stop freed the
device (0.1s)"*, the best line the ladder writes, and Spotify then found the
card busy. The core asks whether the unit's processes hold the card by reading
`system.slice/<unit>/cgroup.procs`. A template's instance lives in
`system.slice/system-<template>.slice/<unit>/`, so the file was not there, and
the fallback asked about the unit's MainPID. For an uploaded plugin, that is
its launcher script, which never opens the card. The answer was always "free".

**A check that cannot find its subject answered the question anyway**, and
its answer was the one that ends the escalation. The receiver's adapter had
been written around the kill that never came (Finding 096), so the symptoms
arrived one layer up and looked like the adapter's bugs: two of them were
fixed first, correctly, and neither was the cause. Case 17's corollary again:
a probe that cannot say *"I found nothing to look at"* is indistinguishable
from one that found nothing held. And a fast "success" deserves the same
suspicion as a failure when the thing released is known to hold on for 2 s.


**48. The release's completeness check counted from the list it was checking**
(2026-09-30, Phase 13c). The first local release was built from image 833 and
reported *"tested set of 1010 OS packages"*, every one fetched and every count
equal. It left out alsa-lib - the one package the pin, ADR-0021 and a whole
decision exist to protect. alsa-lib is held (`apt-mark hold`), dpkg writes that
as `Status: hold ok installed`, and the script took only `install ok
installed`. Its check compared the release against the same filtered list, so
the two agreed. Found only because a clean container was then asked to
install the release on its own, and apt said the pinned version *"is not
installable"*.

**A completeness check has to count from the source on its own terms**, not
from the output of the step it checks. The fix counts every record dpkg calls
installed, whatever its selection, and names the pinned package outright.
Case 17 again: a check that cannot see what it was built to exclude.

**49. The release was published in a layout its own updater could not read**
(2026-09-30 to 10-01, Phase 13c).
- **What went wrong.** Release 856 was built from commit 11ef485. The parts
  layout and the updater that reads it came 45 minutes later, in b784e93.
  856 was then published in the parts layout.
- **What it looked like.** A device on 852 found 856 and failed at once: its
  updater read the channel the old way and asked GitHub for
  `ours-fb5139447456-debian`, which got 404.
- **The second mistake.** The fix copied "856's updater" onto the device,
  checked byte for byte against 856's package. It failed the same way. The
  copy was faithful; the package was simply older than the format. The check
  answered *is this the file the release ships?* when the question was *can
  this file read how the release is published?*
- **Who it reached.** Only test devices. Nothing is public yet.

**A format change has to arrive through a release its old reader can still
read, and a release is published only in a format its own updater reads.**
The next release is built from the code that has the parts updater. The
channel file should say which updater it needs, so a device that is too old
reports *needs a newer updater* instead of a 404.

**50. Our own release tags renamed the build** (2026-10-01, Phase 13c).
- **What went wrong.** `gh release create` makes a git tag on GitHub for
  every part, every release page and `channels`. Once fetched, `git describe
  --tags` took the nearest of them.
- **What it looked like.** The image after 856 was about to call itself
  `channels-46-g71f1e11`, and its packages would have been versioned from
  `ours-…` tags, which sort nowhere near `0.2.1+git…`.
- **How it was caught.** By reading `git describe` before the build, not by
  the build.

**Name the tags a version may come from** (`--match 'v[0-9]*'`), wherever a
version is described.

**51. The revert restored a file the running script was no longer reading**
(2026-10-01, Phase 13c).
- **What went wrong.** A one-line edit was made to `publish.sh` while a
  2½-hour publish was running it. The edit rewrote the file in place, which
  is the file bash had open. `git checkout` then "reverted" it by writing a
  new file under the same name, while bash kept reading the edited one.
- **What it looked like.** `git diff` was clean, so it looked safe. The
  upload loop had already been read whole, so it ran to the end, every part
  complete. Then bash read past the loop from the old position in the longer
  file: `line 147: syntax error near unexpected token '('`. That left no
  release page and no channel move.
- **Who it reached.** Nothing was lost: the parts were complete and the next
  release used them.

**Never change a script that is running.** Stage the change in a copy and
swap it in after the run ends. *The file on disk is right* is not
*the file the process reads is right*.

**52. A merge's version came from the commit it merged** (2026-10-02,
Phase 13b).
- **What went wrong.** `v0.6.0` was tagged on a merge whose tree equals its
  second parent's. `packaging/build.sh` versions a package from
  `git log -1 -- <its inputs>`, and git's history simplification drops a
  merge that changes nothing against one parent. For the player, whose
  input is `.`, the commit found was the untagged one below the merge.
- **What it looked like.** Every check was green. The image was named
  `v0.6.0` (that comes from `git describe` of HEAD) and passed all 97
  `verify-image.sh` checks. Inside it, `gexis-player` was
  `0.5.0+git21.a64768a`.
- **How it was caught.** By reading the release build's own line,
  `gexis-player 0.5.0+git21`, before publishing. `publish.sh` would have
  refused it as "not a release number", but only after the image had been
  handed over.

**The whole tree's commit is HEAD.** For `.`, `version_for` uses HEAD. An
image's name and its player's version are two answers to one question;
compare them.

**53. One version, two packages** (2026-10-03, Phase 13e).
- **What went wrong.** `gexis-lyrion-server` took its version from Lyrion's
  alone (9.1.1-2), though it also carries files of ours. Ours changed between
  0.8.0 and 0.8.1; the version did not.
- **What it looked like.** Every check passed: the build, 105 image checks,
  the release build (it uploaded the new file beside the old one under the
  same name, in a new part), the upload comparison. On George's player the
  install downloaded 0.8.1's copy, the rollback preparation downloaded 0.8.0's
  over it - apt keys its cache by name and version - and the install, from
  downloaded files only, stopped: "Unable to fetch some archives".
- **How it was caught.** By the device, which went back to 0.8.0 as it should.

**A package's version names its content.** A component with upstream's
version also takes the commit of our files in it, and the release build now
stops on a name and version already published with different bytes.

**54. Installed is not running** (2026-10-03, the first preview).
- **What went wrong.** A preview of the core was installed on George's player
  with `apt-get install ./gexis-core_*.deb` and reported to him as on the
  player. The core's package does not restart the core - restarts are the
  updater's (`packaging/core/build.sh`) - so the old core went on running.
- **What it looked like.** Everything said yes: apt's "Setting up gexis-core
  (0.8.4+git1...)", `dpkg-query` showing the new version, `systemctl
  is-active` saying active, and the Lyrion switch's note reading "Open
  http://..." - which the new code also says once Lyrion is set up, so the
  old code's answer looked like the new code's.
- **How it was caught.** A second preview's change (Lyrion's update check
  turned off) did not happen; the core's start time, 10:17:16, was before
  either install.

**A preview is running only when the running process is younger than the
install, and doing something only the new code does.** Restart what the
package does not, then check for behaviour the old code cannot produce - not
a state both share.

**55. A preview removed the release** (2026-10-03, the first previews).
- **What went wrong.** Previews installed single packages - `gexis-core`,
  then `gexis-ui` and the Lyrion server - with `apt-get install ./x.deb`.
  `gexis-player` depends on the exact version of each of the player's
  packages, so apt resolved the first one by removing it. With no
  `gexis-player`, the updater has no release: a skin pack would not install
  ("no release installed to take the pack from"), the update to 0.8.5 would
  have stopped before starting, and 110 system packages became candidates
  for an autoremove.
- **What it looked like.** Each install reported success. The check read
  apt's "Setting up" lines; the "Remove: gexis-player" line was in the same
  output and was filtered out.
- **How it was caught.** By George, five previews later, from a Retry that
  could not work.

**A preview installs the whole set of one commit, `gexis-player` with it,
and reads everything apt says it will remove - a removal is never a side
effect to filter.**

**56. A test that cleared the cable** (2026-10-04, the 13.3" panel).
- **What went wrong.** The 13.3" blanked for a moment every minute or so.
  The player showed nothing (no hotplug, no underrun, no restart, no
  undervoltage), so the link was suspected, and the panel was dropped to
  1080p at 24 Hz - half the data rate - to test it. It still blanked, and I
  told George the cable was cleared and the panel's HDMI input was left. A
  new cable stopped it.
- **What it looked like.** A clean halving test with a clear result. But it
  tested one thing a cable can fail at, the data rate; a loose or damaged
  connector drops the signal at any rate. The cable having worked on the
  10.1" was, likewise, evidence only about the rate.
- **How it was caught.** By George, who changed the cable anyway.

**A test clears only the mechanism it varied. Before ruling a part out,
name every way it could fail and which of them the test touched.** (The
earlier "50 Hz is easier on the link" was wrong outright: at 1920 x 1080 it
is the same 148.5 MHz - caught before it was run.)

**57. A swipe that only a script could do** (2026-10-04, the bars' tray).
- **What went wrong.** A swipe up to close the tray was built and checked by
  dispatching `PointerEvent`s from the page: it closed. On the bar a finger's
  swipe did nothing, and the tray closed 2-3 s later on its own timer. The
  tray left touch to the browser, which took the drag as a pan and sent
  `pointercancel`; a synthetic event is never cancelled.
- **What it looked like.** A passing check, with the state read back.
- **How it was caught.** By George, on the panel.

**A gesture is checked with the input a finger produces** - CDP
`Input.dispatchTouchEvent` with touch emulation on (`touchswipe.py` in that
session's scratchpad: 2.86 s without the fix, at once with it) - and the
check is run once without the fix, to see it fail.

**58. Frames counted, positions not** (2026-10-04, the queue on the bar).
- **What went wrong.** George saw the queue's letters jumble during a fast
  scroll. It was measured on the real panel: a steady scripted scroll of 4,
  12 and 30 px a frame ran at 55-57 fps, and the report blamed the panel's
  slow pixels. The real cause was a runaway: scroll anchoring paid back
  every row the windowed list dropped, so a fling accelerated to the end of
  the queue in 0.3 s.
- **What it looked like.** Good frame rates, a plausible physical cause, and
  a video that matched it.
- **How it was caught.** By George, who tried other lists and found only
  the queue did it.

**A check of movement logs where things went, every frame, not only how
often a frame came - and drives it as a person does (a touch fling, not a
scripted step), since a fixed step never let the list run.**

**59. The test panel was not the only panel** (2026-10-05, ADR-0121).
- **What went wrong.** The phone's touchpad was tested against a headless
  Chromium on gexis, opened on loopback so the core took it for a panel.
  The kiosk is a panel by the same rule, so every scripted move and tap also
  landed on the real screen - albums opened, Settings opened, typing sent -
  while the results were read from the headless page alone. The volume read
  100 % afterwards, and whether a tap did that cannot be told: it was not
  read before.
- **And the script's own taps.** Twice a result looked like a broken tap
  (an album opened, not Settings). Both were the script: a 2 px nudge to
  wake the pointer, and short corrections, were quick and small enough to be
  taps - which is what the touchpad is built to call them.
- **How it was caught.** By the trace of where the panel's clicks landed,
  and by asking which pages receive the relay.

**A test that drives a relay reads, before it starts, who else the relay
reaches - and records any state the stray input could change (volume,
playback, the screen) before and after.**

**60. A write that could not fail** (2026-10-07, ADR-0124 on `guestpi`).
- **What went wrong.** Software volume addressed its control as
  `Gexis Volume`; to the simple-mixer calls the core uses it is `Gexis` (the
  word *Volume* is its kind). Every write missed it - and the write path
  falls back to `amixer` and ignores its exit - so the software stage stayed
  at 0 dB while the card's own control was parked at 0 dB as planned. A phone
  played at full level for about two minutes.
- **What it looked like.** The log said *"software volume at -33.50 dB ...
  its own control parked at 0 dB"*: the intended value, reported as done.
- **How it was caught.** By reading the control itself (`amixer contents`)
  after the log said all was well.
- **And the "silent" test that was not.** Checking the chain at 0 %, a
  Lyrion track was played - and the player took Lyrion's own volume, 100 %,
  at the takeover, as it is built to. Six seconds at full level. The 0 % held
  only until the source changed.

**A level is believed when it is read back, never when it was written; and
a quiet test sets the volume of every source it starts, not only the
player's.**

**61. A refusal tested against code that accepts** (2026-10-08, Beszel on
`guestpi`).
- **What went wrong.** The install of a new check - a Hub public key that is
  not an SSH key is refused - was gated on nothing playing, and was skipped:
  something played. The test that followed, in the same command, was not
  gated: it wrote a deliberately wrong key, which the old code, still
  running, accepted. George had entered a working key seven minutes earlier;
  the agent was connected to the hub. The write replaced it and the agent
  failed at every start.
- **What it looked like.** `HTTP 200` for a value that should have been
  refused - read as "the check is not live yet", after the damage.
- **How it was caught.** By the agent's own log: connected at 07:52:14,
  stopped at 07:58:58, failing on the test text since.

**A test that writes runs only after the change it tests is confirmed
installed, in its own command - never in the same one as a gated install -
and never writes over a real setting: it uses a row nothing reads, or puts
the value back.**

**62. Old and new, identical to the decimal** (2026-10-08, peppyalsa on
`guestpi`, Finding 117).
- **What went wrong.** A side-by-side test of two builds of a library pointed
  each run at its own copy with `pcm_scope_type.!peppyalsa { lib … }`. The
  system's `conf.d/output.conf`, read later through alsa-lib's hooks, put its
  own path back, so both runs loaded the installed library.
- **What it looked like.** A clean result: every bar's mean, movement and
  zero count equal between old and new. That could have been read as "the
  patch changes nothing on the device", or as the model being wrong.
- **How it was caught.** It was too equal. A real change cannot match to the
  decimal, and the PC harness had already shown a large one.

**A comparison of two builds proves which build ran, per run, before
comparing anything: the process's memory map, a version string, a symbol
only one has. "No difference" is a result only after that.**

**63. A repair that passed its tests, twice wrong on the device**
(2026-10-09, the updater on ShelvesPi after its power cuts).
- **What went wrong.** The fix for an install cut short - `dpkg --configure
  -a`, then reinstall what is still broken - was written from one symptom
  (apt's "dpkg was interrupted") and tested against fakes that answered the
  way that symptom suggested. On the device the reinstall failed: the
  half-installed pack's exact version was in no repository. Removed and
  fetched fresh, the pack was still "Unable to locate": the same power cut had
  left every package list the updater had saved at 0 bytes, and apt's "Hit"
  kept them.
- **What it looked like.** 54 tests passing, then 55, each fake doing what the
  previous reading of the problem said.
- **How it was caught.** By running the new updater once against the real
  broken card before releasing it, instead of after.

**A power cut does not break one thing.** A recovery for it is proven on the
damaged device itself, run to the end - here, the pack installed - before
it is released; a fake built from the first symptom only proves the first
symptom.

**64. A dry run that skipped the check it was meant to test** (2026-10-10,
setup's restart on the bar player after a factory reset).
- **What went wrong.** Setup did not restart after a restore, and the
  updater's shutdown block was the suspect: a skin pack was installing at
  that moment. To rule it out, a block was held on the device and `systemctl
  reboot --dry-run` was run as root; it passed, and the block was set aside.
  The real call does what the dry run never reaches - it asks logind, which
  under systemd 257 refuses even root while a block is held ("Call to
  Reboot failed: Access denied"). The next test showed exactly that.
- **What it looked like.** "exit 0" from root, with the block listed beside
  it: a clean negative.
- **How it was caught.** The core began logging every refused restart with
  systemd's own words the same day; the next reset and restore printed the
  refusal, minute by minute, with the pack install in the lines above.

**A dry run is proof only of what it executes.** Before a dry run rules a
cause out, check that it reaches the step the cause would act on - here
logind's inhibitor check, which `--dry-run` returns before. When it cannot,
log the real call's answer and let the next real run say.

**65. A fake store hid a read-only database** (2026-10-08, a restore in
setup on 0.9.5, a new card).
- **What went wrong.** A restore applied setup's answers - the name, the
  time zone, the screen - after the backup's settings file had replaced the
  one the core held open. SQLite refused every write ("attempt to write a
  readonly database"), and the renamed player came up as *raspberrypi*.
- **What it looked like.** The restore's tests passed: they used a fake
  settings object with no SQLite under it, which took writes in any order.
- **How it was caught.** On the device, by the name it came up with.

**A fake answers the question it was written for, not the one the real
thing raises.** Where the order of writes against a file matters, the test
runs against the real store; the one added with the fix (593924e) fails on
the old order.

**66. The panel kept the old page** (2026-10-07 to 2026-10-09, `guestpi`).
- **What went wrong.** Previews installed `gexis-ui` on guestpi and
  restarted the core (lesson 54), but not the kiosk. The browser had loaded
  the page before the install and kept it, so the panel ran 7 October's code
  for two days, and the hardware-feedback test pattern built since never
  showed on it.
- **What it looked like.** The new version in `dpkg-query`, the new files on
  disk, a phone or computer opening the page fresh and showing the change.
- **How it was caught.** A phone asked for the test pattern and it never
  appeared on the panel.

**The panel is a page loaded once.** Since 2026-10-09 it reloads itself when
the installed build differs from the one it runs - it reads its own
`index.html` once a minute (ADR-0110 amended). A UI change is still checked
on the panel itself: a fresh browser elsewhere loads the new files, which is
exactly what the panel did not do.

**67. Test failures that were a full disk** (2026-10-07/08, again
2026-10-10).
- **What went wrong.** The test suite failed by the hundred - 135 failures
  on 2026-10-10 - with errors from inside the code under test. `/tmp` (16 GB
  of RAM) was full: each screenshot script had left its headless browser
  profile there.
- **What it looked like.** A regression: real tracebacks, from real modules,
  right after a change.
- **How it was caught.** `df -h /tmp`, after the failures did not match the
  change.

**When failures do not match the change, check the machine before the
code.** Screenshot scripts delete their browser profiles when they finish;
a full scratch disk is the first thing ruled out.

**68. A release checked where it could not fail** (2026-10-10, 0.9.8).
- **What went wrong.** 0.9.8 was rewritten before it was pushed (an
  artifact link in ADR-0133). A package's version is `<tag>+git<count>.<hash>`;
  the rewrite kept the counts and changed the hashes, so on the bar - which
  ran previews of the same commits - dpkg sorted the preview's `65.6709a60`
  above the release's `65.85d1002`. The update was a downgrade there and
  failed ("held broken packages").
- **What it looked like.** The update worked on sofapi: a player on release
  packages, which no preview had touched and which therefore could not show
  the fault.
- **How it was caught.** George updated the bar.

**A release is checked on the devices that ran its previews**, or a history
rewrite is followed by putting those devices back on release packages
(`apt-get install --allow-downgrades`, dry run first) before anyone updates
them.

**69. A "restores afterwards" that did not** (2026-10-12, a high-rate test
through Lyrion on a player whose queue is George's).
- **What went wrong.** To play test files without touching the queue, the
  test used Lyrion's `playlist preview`, documented as setting the queue
  aside and restoring it on `cmd:stop`. On this server it replaced the queue:
  the one track in it became the last test file. The test files did not even
  play - the server could not resolve the `.local` name they were served
  under - so nothing was gained for the loss.
- **What it looked like.** Every command answered normally; the status after
  `cmd:stop` said "1 track", as before.
- **How it was caught.** Reading the queue's contents, not its count. The
  track was recovered from the enrichment database's lookups (album and
  length matched) and added back, stopped; its position (55.4 s) was lost.

**A mechanism that promises to restore is proved on a queue that does not
matter before it is used on one that does** - and before touching someone's
queue, write down what is in it (track ids), so it can be put back whatever
the mechanism does.

**70. A power cut simulated by an exception** (2026-10-13, George pulling
the bar's power during an update to 0.12.0; Finding 123).
- **What went wrong.** The updater writes a note before dpkg starts, so the
  boot after a power cut knows an install was running (the review of
  2026-10-12). After the real cut the note was an empty file: written beside
  and renamed, never synced, so the rename reached the card and the contents
  did not. The boot did nothing, and every check after called the device
  current.
- **What it looked like.** The tests passed: `cut_install` stops `install`
  with an exception at the moment dpkg would run and finds the note in
  place, with every field right.
- **How it was caught.** George's real power cut, then reading dpkg's state
  and the note's size on the device rather than the updater's own report,
  which said "current".

**A test that stops a process with an exception keeps every write it made;
a real power cut keeps only what was synced.** Crash safety is proved by a
real cut, or by a test that checks the sync itself (`os.fsync` of the file
and its folder), not by finding the file afterwards.

**71. A package named after a commit it did not contain** (2026-10-14,
George's photos of the outline on sofapi's TV, cut at the top and bottom).
- **What went wrong.** The outline's cut was corrected in the headless test
  (a list's edge cut it even where it hid nothing), committed, and packaged.
  But `packaging/ui/build.sh` packs `ui/dist` as it finds it, and `ui/dist`
  had been built before the correction. sofapi got `gexis-ui
  0.14.0+git28.7301754` - the commit with the correction - holding the code
  without it.
- **What it looked like.** The headless test passed (it runs the sources
  through Vite, not the package); the install was clean; `dpkg-query` named
  the right commit; a grep for the feature found it in the installed bundle,
  since the first version had it too.
- **How it was caught.** George's photos: outlines cut top and bottom, on
  tiles that had always been outlined whole. The installed bundle, read on
  the device, lacked the correction's condition.

**A version string says which commit a package was built at, not what it
was built from.** Check the change itself in what was installed - the
specific condition, not the feature's name - and make the build refuse
inputs older than their sources (`packaging/ui/build.sh` now does).

**72. A test the player itself undid** (2026-10-15, George's bar: the setup
network could not be joined; Finding 126).
- **What went wrong.** To tell hardware from software, test access points
  were raised by hand on the bar's Pi with its network cable in, so the Pi
  stayed reachable. The core's `CableFirst` (ADR-0123) disconnects every
  Wi-Fi connection but one named exactly `gexis-setup` within 5 s while the
  cable has a link; the test profiles had other names. R2D2 was used as a
  second receiver before it had been seen to pick up a network that works,
  and its scan list kept stale entries.
- **What it looked like.** Every test agreed: the access point "up", nobody
  seeing it, from two receivers, on two bands, under two regulatory domains.
  It read as a Pi that cannot transmit, and was reported as such.
- **How it was caught.** George: *"I have setup this specific RPI4 several
  times and it worked fine every time ... I suspect something is off there
  rather than with the device."* Reading what our own code does with wlan0
  turned up CableFirst; the trial renamed to `gexis-setup`, a display-off run
  and a channel-1 run then found the HDMI interference.

**Before reading a device's behaviour from a test, look for what of our own
software acts on the same thing during it, and prove the observer on a case
known to work.**

**94. A suite green on the machine it was written on** (2026-11-11, the
review of 1.16.1). The fix for a backup upload swapped for a link worked
through the one file opened, and linked it into the share by its descriptor
(`os.link("/proc/self/fd/N", final)`), so whatever stood under its name by
then was never linked. Its tests failed first and passed after; the branch's
full suite passed; it was merged with 53 others, the suite passing after
each merge. The combined branch's first push failed GitHub's *Core tests*
with `[Errno 18] Invalid cross-device link` in five upload tests: the
runners' temporary folders are an overlay, on which the descriptor's link
names the file on the layer beneath, another device. Found by reading the
push's checks (Lesson 90). The fix falls back, on that error, to linking by
name without following a link, and keeps the result only if it is the file
checked. **Rule:** code that leans on a filesystem's particulars (magic
links, link counts, renames across folders) is tested on each filesystem it
can meet, and a push's checks are read before the change is called done.

**95. A rule kept in a comment** (2026-11-11, the review of 1.16.1). A fix
sandboxed CamillaDSP's unit and moved its websocket to `127.0.0.2`; the core
moved with it. `packaging/camilladsp/build.sh` says above its version line
to raise the revision whenever the unit changes, *or apt keeps the old one*
(Lesson 53); the revision stayed `-1`. The helper's tests and the full suite
passed, and a review of the diff read the unit and the code, not the version
line. On an updated player the core would have spoken to `127.0.0.2` while
the old unit kept CamillaDSP on `127.0.0.1`: no sound with the equaliser on.
Found before installing the preview, by listing which package carried each
changed file and its version (go-librespot's unit too, harmlessly). **Rule:**
a rule that one change needs another lives in a test, not a comment:
`packaging/revisions.json` records each upstream-versioned package's
revision and a hash of its own files, and `test_package_revisions.py` fails
until a changed one's revision is raised.

**96. A block tested once, right after a start** (2026-11-14, Finding 148).
ADR-0142 denied the uploaded plugins port 5353 with `SocketBindDeny=`, and
the test on guestpi (2026-10-12) showed it working: the plugin's responder
could not answer and avahi took its name back. The test started the unit and
checked; nothing checked the block later in the unit's life. systemd 257
takes that block off every running unit at each `daemon-reload`, and the
core runs one at every start, after the plugins have started: an uploaded
test plugin's own responder ran on three players, answered for their names,
and avahi renamed them `-2`, for days. Found after George could not open
sofapi, by asking the kernel which programs were attached to each plugin's
unit: those started after the last reload had the block, the others not.
**Rule:** a guard is checked after the events of an ordinary day - a
reload, a restart of what it guards, a reconnection - not only right after
it is set up.

**101. An import that passed, a `main()` that never ran** (2026-12-04,
ADR-0193, sofapi). The starting volume at the app's level added a module,
`core/src/gexis_core/start_level.py`, imported into `__main__` as
`from gexis_core import start_level`. `__main__` already imported a
function of the same name from `volume` (the level after a change of
output), forty lines further down, so the module was replaced by the
function and `main()` raised *'function' object has no attribute
'AppLevels'* at its first use. The checks before the preview were
`import gexis_core.__main__` (it defines `main()`, never runs it), the full
core suite (3637 passed; the core's wiring tests read `main()`'s source,
none runs it) and GitHub's run. Installed on sofapi at George's word at
15:28; the core restarted five times in twenty seconds; rolled back to the
previous preview at 15:30 (down about a minute and a half, nothing
playing). pyflakes, run afterwards, names the redefinition at once.
**Rule:** a change to `__main__` is checked with pyflakes for redefined and
undefined names before a preview is built, and after an install the core is
watched past its restart (its restarts counted), not only its start time
read. A test now refuses a name imported twice into `__main__`.

**102. A count of warnings filtered by the journal's priority** (2026-12-07,
the update of shelvespi, guestpi and bedroompi to 1.20.0 through their
updaters). After the installs, the check a few minutes on counted the
core's warnings and errors since its start with `journalctl -u gexis-core
--since <start> -p warning`: none on all four players. A failed unit on
bedroompi (`systemd-backlight@backlight:10-0045`) led to its journal, and
there was the core's own `gexis_core.standby WARNING brightness: could not
set the backlight to 100%: [Errno 5] Input/output error`, four seconds
after the start. The core's unit has `StandardOutput=journal`; the journal
stores every line written to stdout at priority 6 (info), read back in the
line's JSON as `PRIORITY 6`, so `-p warning` leaves out every line the core
writes, whatever level its logger gave it. Counted again by the level in
the line, sofapi had one warning (the music share open again) and
bedroompi the backlight's. **Rule:** the core's warnings and errors are
counted by the level text in its lines (` WARNING `, ` ERROR `,
` CRITICAL `), with `aiohttp.access` left out; `-p` only for services that
log to syslog or journald with a priority.

## Common shape

Every case had a *plausible* substitute for the real target — the build
host's filesystem for the booted one, one run for the distribution, a
local ref for the remote, the kernel's OOM killer for any killer, an idle
device for a booting one, a comment for the machine it describes, a
summary line for the rule it summarises, a directory listing for the design
itself, a log line for the screen it describes, a lucky memory layout for
the one the daemon would get, a unit that always starts for one that refuses
to, a panel with the test's own timeout still set for the one the user has, a fake settings object for SQLite, a fresh browser for the panel's
loaded page, a device no preview had touched for the one that had —
and the check quietly accepted the substitute. None of these failed loudly. Each
produced an answer that looked like a normal result, not an error.

**And a corollary from case 41.** A probe built to exercise a mechanism will be
built to work, and a thing built to work does not visit the states the real
subject starts in. The substitute there was not a file or a host — it was a
*unit that always starts* standing in for one that refuses to.

**And a third corollary, from cases 17 and 18.** Silence is not evidence of
absence *unless the thing was built to break its silence* — a check that
cannot report "I found nothing to look at" is indistinguishable from one
that found nothing wrong. And a trap this page already records will be
walked into again: case 18 is case 6's own instrument, rewritten from
memory nine days later.

**What to check before trusting a verification result:** not just "does
this check look right," but "is the thing I just checked actually the
thing I care about, and could it be silently answering a related-but-
different question instead."

**Two corollaries, both from case 4.** A check that finds nothing has not
proved nothing happened — it has proved *that specific mechanism* left no
trace, which is a much smaller claim. And before overturning a previous
conclusion, search this repository for it: the answer was already written
down, and the retraction contradicted the project's own record.

**73. Tests that read the source while the code never ran** (2026-10-15,
found on the bar's card and sofapi while looking into Finding 126).
- **What went wrong.** Finding 125 #10 (2026-10-14) made the stand-in watcher
  (ADR-0141 D5) measure against what the last switch put in force, and ran
  its lookup - a settings read and a look at the cards - through
  `asyncio.to_thread`. The settings store's SQLite connection belongs to the
  thread that opened it: every 3 s, "outputs: cannot tell the output in
  force", a `ProgrammingError`, and the jack never stood in for a
  switched-off receiver. Shipped in 1.0.0 and 1.0.1.
- **What it looked like.** The fix's two tests passed: both read
  `__main__.py`'s source (that the watcher held the lock, compared with what
  a switch recorded, called `_switch_output`). Nothing executed the lookup.
- **How it was caught.** Reading a player's journal for something else: 200
  tracebacks in 10 minutes on sofapi. Once fixed, the working watcher brought
  out a second fault the dead one had hidden: a missing output reported every
  3 s.

**After changing code, run it once - on a device, or in a test that executes
the changed path - and read the log; a test of the source's shape is not a
run.**

**74. A test environment emptied by the system's clean-up** (2026-10-16,
before cutting 1.0.3).
- **What went wrong.** The core's test venv was made in the session's
  scratchpad, under `/tmp`. systemd-tmpfiles clears `/tmp` of files unused
  for 10 days (`q /tmp 1777 root root 10d`); its run of 2026-10-15 17:40
  took numpy, OpenCV and Pillow out of the venv, file by file.
- **What it looked like.** The suite still ran. Tests that need those
  packages skip themselves when they are missing (`importorskip`, "no Pillow
  here"), so the summary read 2,476 passed and 55 skipped instead of 2,485
  and 47; one test that imports numpy directly failed. A day earlier one
  unexplained failure, gone on the next run, was probably the same decay.
- **How it was caught.** The failure, before tagging 1.0.3. Its error named
  numpy; numpy was on the system but not in the venv, and the system's
  package log showed no change, which pointed at the venv itself.

**The test venv lives in `~/.local/share/gexis-venv`, never under `/tmp`;
and a skip count that moves is a failure to explain, not a detail.**

**Not the same failure mode as the criteria gaps** (`docs/DEVELOPMENT.md`
criterion 3's root-access amendment, the provisioning `.gitignore`
defect). Those were correct checks against the right target, of a
spec that didn't ask the right question. This page is about the check
itself measuring the wrong thing. Related, worth keeping distinct.

**75. A commit chained after the tests** (2026-10-18, on `next`, Phase 14
work). Wiring `_visualiser_running` into `__main__`, the suite and the commit
were sent as one shell command, the commit after the test run. The command
went on to the commit whatever the suite answered, and one test had failed:
its assertion compared source text with double quotes, which `ast.unparse`
prints as single quotes. The failing test was committed as 68c9ee85 and
pushed; the next look at the output found it, and fc18315c fixed the test.
Nothing reached a release, and CI on GitHub would have shown it red - but
the local check had been run and not read, which is the failure: a result
that exists is not a result that was looked at. **Rule:** run the tests,
read the result, then commit in a call of its own.

**76. A channel count that hid three silent pairs** (2026-10-19, Phase 15,
Finding 128). Testing whether Lyrion's UPnP/DLNA bridge could carry 5.1 to
MPD, each file was judged by what the HDMI port was opened at
(`/proc/asound/vc4hdmi1/pcm0p/sub0/hw_params`): 6 channels for 5.1, 8 for
7.1. The finding wrote "the bridge keeps the channels". George then listened
with spoken test files: only front left and right made a sound, while the
receiver showed 3/2.1 - it had received six channels. In its default mode
the bridge decodes with a Squeezelite-based decoder, keeps two channels, and
re-encodes six, four of them silent. The count was true and measured the
container, not the content. Listening also found what no count could: the
centre and LFE channels arrive swapped at the Pi's HDMI port. **Rule:** a
format, channel count or rate shows the stream's shape, not what is in it;
check the content - a capture, a signal per channel, or an ear - before
saying a channel arrives.

**77. A core that was active, and old** (2026-10-19, Phase 15 preview on
sofapi). The packages with the API's setting were installed with `apt` over
SSH, as every preview is, and the check that followed read `systemctl
is-active gexis-core`: *active*. But the setting was missing from
`/settings`. The core had started at 15:47:32 and its files were replaced at
15:52:16: a plain `apt install` of `gexis-core` does not restart it - the
updater does (`try-restart` of changed units), apt does not - so the old
code went on running from memory. "Active" was true of the old process. The
UI looked current because its files are read from disk on each request.
**Rule:** after installing a preview, restart what changed and compare the
service's start time with the install's before checking anything.

**78. A remedy expected, not measured** (2026-10-19, measuring ADR-0154's
Photographic set on sofapi). Finding 118 (2026-10-11) found the idle screen's
half a core came from its weather icons: paused by a CSS rule injected into
the running page, the browser fell to 4-6 %. George chose a setting from
that, *Weather icon motion*, and the finding recorded Static as "expected at
the paused figure above, 4-6 %, not yet measured with the setting itself".
It stayed that way. Measuring the new icon sets, Static came out at 45 %
(Photographic) and 58 % (Solid). The injected rule had paused every
animation on the page; the setting paused only the icons' - and the waiting
screen's rings, hidden under the idle screen, went on pulsing, which is all
the browser needs to draw every frame. A new bug of the same day (the moon's
phase rebuilding the SVG icons each second) added to it. With both fixed,
Static measured 4.4-7.9 % (Finding 129).
**Rule:** measure a remedy through the switch users will actually use, not
through the test that showed it would help; until then it is a hypothesis,
and the records say so.

**79. A way in that was never tried** (2026-10-21, ADR-0156, Phase 18).
Designing the Home Assistant dashboard, signing in had two answers: Home
Assistant's trusted networks, or signing in once on the panel "typing from the
phone, which already types into the panel". The second went into ADR-0156
decision 6, the manual, the FAQ, and the answer to George's "Any other way?" -
with a caveat about reboots, none about whether it worked at all. Framing and
trusted networks had been tested in a browser that morning (Finding 132); the
phone's typing had not. George tried it on sofapi: *"Keyboard is not popping
up in the login"*. The phone's touchpad and keyboard are `PanelPointer`'s:
they move a pointer drawn in the player's page, dispatch made-up events there
and insert text into its focused field. A frame from another site is a closed
box to that page - its fields cannot be focused, typed into or even tapped by
it. A finger on the glass reaches it; a USB keyboard does. Corrected the same
day: the fallback is a USB keyboard, and the documents say why the phone
cannot.
**Rule:** a path offered to the user - in a record, the manual or an answer -
is tried end to end first. Reasoning from a neighbouring case that works is a
hypothesis, and is said as one.


**80. A meter measured at rest** (2026-10-21, Finding 133). George asked for
a thorough comparison of Glass, foonerd's Rust replacement for PeppyMeter,
with our visualiser. To keep ShelvesPi's room quiet, Lyrion played at volume 5
while each engine drew the same skins; Glass was fed a test signal through its
own tap. The matrix ran an hour and the preliminary results went to George:
needle and spectrum skins about even, turntables and tapes two to five times
cheaper in Glass. On sofapi the screenshots showed our spectrum skins with no
bars at all, which led back: our needles follow half the volume's cut
(`meter_follow`, ADR-0146), 50 dB at volume 5, so the levels our driver
received were 3-4 on a scale of 100 - the needles stood near the bottom, and
the spectrum barely rose. ShelvesPi's screenshots had shown a meter on screen,
which looked like a meter working. Holding the meter's cut at 0 dB for the
test (the core rewrites it at the next volume change), our needle skin cost
13.7 % of a core instead of 4.1 %, the spectrum 19.4 % instead of 2.1 %, and
Glass came out ahead on every skin. The same evening the first copy of the
results was lost: `scp` with a brace list failed and the trial folder was
removed in the same step; the numbers survived only because a waiting job had
printed them.
**Rule:** before measuring what something costs, see it doing the work at the
conditions of the measurement - a still picture of the right screen is not
that. And copy results back and count them before the source is removed.

**81. Two readings the design predicted** (2026-10-22, Finding 135). On
sofapi (HDMI, Volume on Software) the visualiser's needles had no level at
Lyrion volume 5. Finding 116, which put the meter in front of the software
stage on HDMI on 2026-10-07, had read the meter service at −26 dB and seen
the needles "near 0", explained in the same sentence as the volume's cut the
meters are meant to follow (ADR-0057) - only the spectrum's bands were taken
as proof the music arrived. Feeding a −6 dBFS sine through a private copy of
the chain, silently, showed the meter reading 1.3 where it reads 9.0 alone:
ALSA's `type meter` reads the samples its slave holds, and a `softvol` slave
holds them already cut - so the cut was applied twice, once in the samples and
once by the meter service. A `copy` between them restored 9.0. Installed,
the meter still read zero: the core had rewritten `output.conf` at its start
and logged that the renderers "pick it up on their next open", and
squeezelite, running since the evening before, had not - restarted, the same
music read 10.6 / 13.3. Neither belief had been tested; each was what the
design predicted.
**Rule:** a result that matches the prediction still needs the case that
would tell the two stories apart - a signal the design says must arrive uncut,
a renderer that must have reloaded - before it is taken as the design working.

**82. A tap tried with one format** (2026-10-26, Finding 138). The
equaliser's chain put the meter over the ALSA loopback, and ADR-0162's C9 said
the visualiser would move on every output, HDMI included - reasoned from the
loopback taking any format, which was what made it attractive. The silent
measurement that preceded it (Finding 138) had played integer tones, and the
screens were checked with mocked data, where no meter runs. On sofapi George
found the visualiser still with the equaliser on. The core's log showed a
stream in FLOAT_LE: go-librespot asks for float first, then S32 and S16, and
under software volume the `softvol` stage had always refused float, so it had
always played S32 - the loopback took float. ALSA's meter feeds peppyalsa
through a 16-bit scope that converts integer formats only; for float its
enable fails and the meter skips it, without an error anywhere. A copy of the
meter on the loopback, fed each format silently, showed it at once: float
plays and the meter writes nothing.
**Rule:** when a chain under a tap changes what it accepts, set each
renderer's format order against it, and try the tap in each format a renderer
can pick - "it takes any format" is a change of what is negotiated, not only
a convenience.

**83. A fake that always answered** (2026-10-28, Phase 22). George, testing a
group of sofapi and the bar with a source cast to sofapi and then Bluetooth
taking over, heard no sound from the group. The bar's core log: at 12:42:54 "the
group's chain is now all", the client stopped; at 12:43:26 "now but-lyrion",
and the client never started again. The half-minute round (`_seen`) chooses
`but-lyrion` when every member reports the same Lyrion server; sofapi, busy
starting a 192 kHz stream, had missed that round, so it read as having no
Lyrion. The round then rewrote the chain - `_set_chain` stops the client
first, as the card is asked of it - and unlike every other path that rewrites
the chain, it did not listen again. The tests had every path but this one,
and their fake list of players (`FakePlayers.status_of`) answered for every
player in every round, where the real one answers only for those heard in the
last round; written against the bar's case, the test of a silent member
passed until the fake was made to miss an answer as the real list does.
**Rule:** let a fake fail the way the real thing does - miss an answer, come
late - and follow every path that stops something to where it starts again,
not only the paths the design names.

**84. A belief a lesson had already disproved** (2026-10-28, Phase 22). George
heard nothing over Bluetooth on sofapi - from one phone app, then from every
app - after a day of grouping and ungrouping it. The chain had been rewritten
correctly each time; ADR-0166's B2 restarted only the renderers that played or
held the device, the code saying an idle renderer "reads the new chain at its
next open, as ALSA reads the file then". It does not: a process keeps the
configuration libasound loaded first - case 81 had found exactly that with
Squeezelite on 2026-10-22, and `volume.py` frees the core's own copy for the
same reason (guestpi, 2026-10-07). bluealsa-aplay, started while sofapi was
grouped, opened `output` for every stream after the group ended, logged
"Opening ALSA playback PCM: name=output", and wrote into the group's loopback,
which nobody read; the DAC stayed closed. Before that was seen, the silence
was explained twice from the far end - a meter read after the volume's cut
compared at two different levels, then "the app sends silence" - and only a
per-second record of each stage (the raw meter, the Bluetooth PCM, the DAC's
state) and finally the device bluealsa-aplay held open (`pcmC8D0p`, the
Multiroom card) showed where the audio went. Restarted, it held the DAC and
played. Spotify Connect had read the new chain at its next open, which is what
made the belief look true. The silence that remained after the fix was the
app's own - recorded straight from BlueALSA, every sample zero - and it too
went back to us: a session an uploaded test renderer left open when it was
killed earlier had broken the app, silent even on the phone's speaker until
George signed in again.
**Rule:** before a design leans on how another program behaves, search the
lessons and the code for it; one program behaving as predicted does not make
the rule. And before blaming the other end, look at where our own process
writes - the device it holds open, not the name it logs.

**85. A group tested with every member alike** (2026-10-28, Phase 22). In
the evening, with sofapi leading the bar on Spotify, George heard the two
rooms apart, and in time once he switched sofapi's equaliser off. Snapcast
reported both clients connected, on the same stream, with no latency set on
either. Snapcast keeps its clients in time at the device each opens; on
sofapi that was the loopback in front of CamillaDSP, which then held each
sample for a chunk and its target level (1024 + 1024 frames at 44.1 kHz,
about 46 ms; the USB card's buffer read 1010-2001 frames), before the USB
adapter and the optical DAC. The bar, equaliser off, played straight to its
card. ADR-0166's D7 had left every client's latency to a measurement not yet
made, so each was 0, and the earlier test of the equaliser in a group had it
set alike on the members, where the delay is the same everywhere and
nothing is heard.
**Rule:** where a design keeps things in step, test it with the members
different in what lies after the point it keeps in step - one with the
equaliser, one without; one USB DAC, one on the board.

**86. A source that started always played** (2026-10-28, Phase 22). After
the evening's preview was installed, the bar's core was restarted while it
was a member of sofapi's group, nothing playing on either. Three seconds
later its log said "lms started here; this player leads the group", and the
group's record moved the lead to the bar. Lyrion's player came up as the
bar's active source at the core's start; `on_local_active` took the lead on
that edge, decision 4's "a source started on a member", and the check that
exempts Lyrion playing in the group's own sync needs the leader's state,
not yet known three seconds after a start. The multiroom tests' players
played by becoming active and nothing else, so active and playing were one
state there, and no test could have shown a source that came up silent.
**Rule:** let a fake's states be as many as the real one's - active is not
playing, connected is not ready - and test the edge between them.

**87. Players that were never started** (2026-10-31, Phase 22). In a group
led by the bar, George started Lyrion on sofapi three times and nothing
played. sofapi's log: Lyrion took the device, and 230-350 ms later "lms
stopped here - another player leads the group (C1)". Case 86's fix made a
member's source wait until it plays before it leads, but each change of the
member's state was looked at 50 ms later, and that look stopped any source
of its own while another player led - before Lyrion, active as its player
switches on, had played. With the two players synced in Lyrion, the stop
paused the sync on both. The logs of both players held no "plays here; this
player leads the group" since 1.9.1 was installed; AirPlay had been stopped
the same way the day before. The multiroom tests construct their players and
never call `start()`, which is where the store's changes are subscribed to,
so in the tests the look never ran after a source came up: the test written
for case 86 passed, and with the subscription wired in, it failed as sofapi
did.
**Rule:** build what a test drives the way the program starts it - every
subscription and watcher a start sets up - and see the new test fail without
the fix before trusting its pass.

**88. A screen measured at its pixels** (2026-10-31, Phase 24). George's
TV test found *Add to queue* under the mini player on an album with a long
title. Before asking him how the page should take one, the album page was
laid out with mocked data at three sizes, the 7" panel among them as a
1024 x 600 viewport at a device scale of 1 - its pixels. Measured so, even a
one-line title pushed the button under the strip, and the question said so:
on the 7" even with one line, on the 10" from about two. He chose to clamp
the title at two lines on those numbers. Measuring the change afterwards, a
1024 x 600 page showed the album page 1280 wide - the page is laid out at the
Standard width, and the kiosk gets there by scaling (`gexis-kiosk-start`,
`--force-device-scale-factor` from `GEXIS_SCREEN_SCALE`, 0.8 on the 7"), so
the 7"'s page is 1280 x 750. Measured there, the button went under from three
lines on the 7" and four on the 10"; only the TV's two lines had been right.
Two lines would have cut titles that fit on both panels, so the question was
asked again with these numbers, and George chose three.
**Rule:** lay a screen out at the page the kiosk gives it - its size divided
by `GEXIS_SCREEN_SCALE`, at that device scale - and measure before any number
goes into a question for George.

**89. A guard checked from the callers it knew** (2026-11-02, Phase 26).
ADR-0170 (2026-10-30) closed a hole: a plugin calling the core from
127.0.0.1 passed for the panel, so the panel was made to prove itself with a
token kept per boot in `/run/gexis/panel-token`. It was checked as built:
the kiosk's page sent the token with every request and every panel request
was answered; a loopback call without it was refused; `gexis-park.service`,
the one script outside the page that the ADR named, was given the token. It
shipped in 1.10.0 and 1.11.0. On 2026-11-02 George reported that a tap on
the visualiser no longer closed it; sofapi's log showed eight `POST /touch`
answered `403`. The visualiser's driver reports touches itself, from its
own window, and had never been given the token. Reading the code for other
callers found a second: the updater's stop before an install (`POST
/renderers/park?stop=all`), refused too and caught as an error, so updates
went on with playback running (not seen on a device). Both read the token
now, and `test_every_script_on_the_device_that_calls_the_panel_s_routes_sends_the_token`
derives the panel-only routes from `wsserver.py` and fails for any script
under `image/` or `core/updater/` that calls one without reading the token;
it failed on the old code.
**Rule:** when a route gains a guard, find its callers by searching for the
route across the repository - scripts, units, the updater - not only the
page that prompted it, and keep the list in a test.

**90. A branch's own checks never read** (2026-11-03, Phase 27). Building
releases on GitHub (ADR-0173) changed `packaging/release/reuse.py`: it read
an asset list and copies built on R2D2, and now reads published indexes.
`core/tests/test_release_reuse.py` still called it the old way. The branch
was pushed three times; each push ran two workflows, `Tests` and `Release
build`, and only the release build's runs were followed - its steps, its
timings, its artifact. `Tests` failed on the second and third pushes
(d350d10, 52b77c0) and nobody looked. The branch was merged into `next`, the
notes were written, and the failure surfaced only from a local run of the
core suite before tagging - which, done after the tag, would have meant a
release whose own tests failed on `main`'s required check. The tests were
rewritten for the new interface, with two more for what reads the published
parts, before the notes commit.
**Rule:** after a push, read every check GitHub ran on that commit
(`gh run list --commit <sha>`), not only the run being worked on; a branch
is merged only with all of them green.

**91. A watcher that called every failure "rebooting"** (2026-11-03, Phase
27). sofapi was updated to 1.12.1 through its own updater, a reboot
expected (its marker was set). A script on R2D2 started the install, then
asked every 20 s, in one SSH command, for the boot id, `gexis-player`'s
version and `systemctl is-active gexis-update-install.service`, and printed
"unreachable (rebooting?)" whenever that command failed. `systemctl
is-active` exits 3 for any state but *active*: once the install had run
and sofapi was back, every answer ended in 3, so the script went on
printing "unreachable" for 27 minutes, past a reboot that had taken about
three. George asked for a status; one direct look showed 1.12.1 installed,
the update done, dpkg clean.
**Rule:** a watcher separates "no answer" (SSH's own failure, exit 255)
from an answer it did not expect, prints what it got, and says so when a
state lasts longer than it should.

**92. A device free because nothing sounded** (2026-11-05, Phase 29, sofapi).
George was measuring the room with the second preview: at 12:16 he tapped
*Measure* again, which takes the device, raises the output to 100 % and
waits on *Place the microphone* for *Start* - silent. At 12:23 the third
preview went on: the install was gated, as every install is, on no card
playing (`/proc/asound/card*/pcm*p/sub*/status`), which it passed; the core
restarted; the run, still waiting, was ended without its putting back, and
the software volume came up at 0 dB - 100 % - rather than George's 44 %.
Found in the next look at the log (two *volume -> 100%* lines and no
*44%* after them), put back by hand, and the run made to keep the level from
before it in the store so a restart puts it back (`_room_volume_before`).
**Rule:** in use is anything a person has started and not finished, a
silent step included - a measurement waiting for a tap (`room.run` on the
core's `/state` or `GET /room-correction`), an update, a pairing; read the
core's state as well as the cards before an install or a restart.

**93. A restore passed on the line that logged it** (2026-11-05, Phase 29,
sofapi). After Lesson 92 a run kept the level from before it in the store
(`_room_volume_before`, as the percentage shown) and put it back at the next
start. Tested at 12:36 with a run cut short by a restart: the start-up logged
*a measurement was cut short; the volume back to 44%* and *volume -> 44%
(raw 287/360)*, `run` was none, and George was told the case passed. Nothing
read the level back afterwards. At 12:37 George started a run and cancelled
it: its putting back set *100%*, so it had saved 100 as the level before; at
16:45 his full run did the same, and the output stayed at 100 % until
Spotify's start limit took it to 60 % when he next played. Found reading the
log for his run's results. The likely cause, from the code: the percentage
shown is the active renderer's own number while one is active, and the run
saved that, not the DAC's level; the fix keeps the DAC's raw level and puts
it back through the volume bridge - confirmed on sofapi by reading the
DAC's level back: a run cancelled, a run cut short by a restart and the next
run each put back the level from before it (2026-11-05), and again on the
next preview. **Rule:** a fix that puts something back is checked by reading
it back from the device, and again after the next ordinary use of the same
path - here the next run's own saved level - not by the line that logs the
write.

**97. A stop not read before the unmute** (2026-11-18, Finding 154,
sofapi and shelvespi). To test the fix for a group's gaps without George by
the speakers, the group was muted (`POST /group/mute {muted: true}`, both
players read back at 0 % and muted) and a popular directory station played
on the leader for 16 minutes. The restore was one SSH command: `POST
/transport/stop`, three seconds, `POST /group/mute {muted: false}`. The
transport route takes `play`, `pause`, `next`, `previous`, `shuffle`,
`repeat` and `seek`; a live station stops on `pause` (ADR-0180). `stop`
answered 404, the unmute 200, and the state read afterwards showed the
radio still playing at 50 % and 60 %. Muted again 10-15 s later, then
stopped with `pause`, both cards read idle, and only then unmuted. **Rule:**
a step that silences is read back from the device - no card running, the
source stopped - before the step that makes sound possible again; never in
the same command.

**98. A DAC playing because its stream ran** (2026-11-23, Phase 37,
sofapi). Nothing played between research build 2's install (13:19) and
George's next try at 14:30, when he heard nothing. Read from sofapi, the
whole path looked right: the renderer writing into the loopback, CamillaDSP
running with its output peaking near -20 dBFS, the software volume at
-1 dB, nothing muted, the SMSL's USB stream *Running* with its feedback rate
moving (44105 Hz), and no error in the core's log. The DAC was still silent.
Unplugging its USB cable and plugging it in again brought the sound back, and
the core took the DAC up again by itself. During the tries, at 14:30:31 and
14:38:08, the kernel logged `xhci_hcd: ERROR Transfer event for disabled
endpoint`. sofapi has logged the same error on most days since 18 Nov,
about 170 times, mostly during room measurements, with no silence reported,
so it is a lead, not the cause. A USB isolator sits on that cable.
**Rule:** the Pi's state proves what it sends, not what the DAC plays. Sound
is confirmed by a listener or the microphone, and a check that reads only
the Pi says *sent*.

**99. A silent test moved a real control** (2026-12-02, Phase 38, sofapi).
The Spotify Soloist plugin's first run sent its sound to the spare loopback
on purpose, so nothing could be heard, and the activation was checked by
what reached that loopback: 16-bit, untouched. The core's log said more. It
handed Soloist 29/100 at the acquisition; Spotify's servers then set the
device to the level they had stored for it, 100, left there by an earlier
test; the plugin reported it, and the core put the DAC's own level at
360/360. Nothing played through the DAC, so nothing was heard; at a phone's
first play on a real output it would have been full volume. Found by
reading the core's volume lines after the activation, not by the capture.
**Rule:** a test whose sound goes somewhere silent still drives the
player's controls - level, mute, the active source - for real. Read them
before and after, and look for what moved them, not only at where the sound
went.

**100. A group checked only while it played on** (2026-12-02, Phase 38,
sofapi). George, trying the Spotify Soloist plugin on sofapi, heard a very
short stutter at every skip and every jump within a track, as if the
singing went back and forth. sofapi led a group of two. The cause was not
the plugin but the group, as released. A seek or a skip stops the group
loopback's playback side for a moment; the core ended its feeder at every
stop and started it again with the stream; snapserver's stream broke, and
each client played the gap a quarter of a second late, in the middle of
the new music. go-librespot had done it at every quick skip since the group
began (16 restarts on 29 November alone). ADR-0166's measurements covered
the delay from a command, an hour without a dropout, the players' sync, the
cost and the gap at a change of rate or of leader - never a skip or a seek. Found from the core's
log once George reported it, and shown with a silent replica of the chain
on the spare loopback, a frame counter as its signal (Finding 163).
**Rule:** a chain is checked through every way its stream can pause and
resume - a seek, a skip, a pause, a change of track - not only through a
play, and with a signal whose every frame can be traced.

**103. A gap in the research known and not told** (2026-12-31, Phase 42,
Finding 171). Phase 42's research (2026-12-13) read how loudness works in
CamillaDSP, RME, moOde and Volumio, and recorded that Volumio's FusionDSP
builds its own filters on ISO 226, the hearing curves. CamillaDSP's filter
was taken because it follows the volume by itself. Nobody compared it with
the curves, and neither the choice nor the missing comparison was put to
George: the decision he was given (ADR-0197 G5) was about headroom.
On 2026-12-16, listening on sofapi, he said he could not tell a difference
and asked whether the slider worked. The check read the filter on the
player, found it in the stage adding 2.9 dB of bass as designed, and
offered three ways to make it stronger; he took a slider to 20 dB. That the
filter leaves 100-500 Hz nearly alone, where most of what is missing lies,
was not looked at, so no strength could have fixed it. It came out only when
an article about the research was written, two weeks later, and George read
there what he should have been told before either decision.
**Rule:** when research is done for a decision, what George gets includes:
what the research says; what the proposal does beside it, in numbers; every
place where they differ, the proposal's own weak points included; what was
not checked; the other ways and what they cost. A limit found later is
reported when it is found. And a report that nothing is heard is first a
question to the design against the research, not only whether it runs.
