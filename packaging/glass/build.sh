#!/bin/sh
# ADR-0195: gexis-glass - foonerd's Glass, the visualiser's display, and its
# tap, evotap, as he releases them, pinned. Runs inside gexis-deb-builder
# with the repository at /src and the output in /out.
#
# Three downloads, each held to its sha256 (and in packaging/inputs.tsv):
# the release's armv8 archive (the display `glass`, the tap `libevotap.so`,
# `evotap-dump`), the release's plugin zip, for the two folders the display
# finds under its home (`fonts`, `format-icons`), and the licence texts at
# the release's commit. Every sum was checked against the release's
# SHA256SUMS, whose Ed25519 signature verified with foonerd's key
# (keys/release-signing.pub at that commit), when the pin was taken.
#
# Not shipped: `glass-serve` (remote screens), `evovpeg`/`evovprobe` (the
# film decoder, a static FFmpeg: no source here plays a video file, C3),
# the Volumio plugin and its manager.
set -eu

GLASS_VERSION=0.11.80
GLASS_COMMIT=1fdb76dac28423babafb5dadbb769924f3718516
ARCHIVE_SHA256=fadcff52f88ebe5b0e2845d405c8fcc3c57ab87048a3f2e137ecd19b3cd2efbd
PLUGIN_SHA256=d6e6cf176e58d16b7e9bb0cb4fab84a1c2313d8efa3d4a85e6f80e5801016b02
LICENCE_SHA256=56cd4fa4a3fa022acbf29453ce8f8b45dbb7ec95c99aaa37ba2330ae703b8f8d
BANK_LICENCE_SHA256=c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4
BANK_NOTICE_SHA256=fc633c34d76a95a88d595648faf8e10dfd3b589823870f1dc1a64dfe590d7985
# evotap's own number, as the library says it (`evotap_version`).
EVOTAP_VERSION=0.1.2
RELEASE=https://github.com/foonerd/glass/releases/download/v$GLASS_VERSION
RAW=https://raw.githubusercontent.com/foonerd/glass/$GLASS_COMMIT

VERSION_ARG="$1"   # the repository's version: unused, Glass has its own
# The revision is ours: raised whenever what we pack around Glass changes.
VERSION="${GLASS_VERSION}-2"
STAGE=/tmp/stage/gexis-glass
OPT="$STAGE/opt/gexis-glass"
DOC="$STAGE/usr/share/doc/gexis-glass"
WORK=/tmp/work-glass

. /src/image/stage-gexis/fetch-cached.sh

rm -rf "$STAGE" "$WORK"
mkdir -p "$WORK"
fetch_cached "$RELEASE/glass-$GLASS_VERSION-armv8.tar.gz" "$ARCHIVE_SHA256" "$WORK/glass.tar.gz"
fetch_cached "$RELEASE/glass-$GLASS_VERSION.zip" "$PLUGIN_SHA256" "$WORK/plugin.zip"
fetch_cached "$RAW/LICENSE" "$LICENCE_SHA256" "$WORK/LICENSE"
fetch_cached "$RAW/crates/bank/LICENSE" "$BANK_LICENCE_SHA256" "$WORK/bank-LICENSE"
fetch_cached "$RAW/crates/bank/NOTICE" "$BANK_NOTICE_SHA256" "$WORK/bank-NOTICE"

tar -xzf "$WORK/glass.tar.gz" -C "$WORK" --no-same-owner
ROOT="$WORK/glass-$GLASS_VERSION-armv8"
install -d -m 755 "$OPT/bin" "$OPT/lib" "$OPT/home/fonts" "$OPT/home/format-icons" "$DOC"
install -m 755 "$ROOT/bin/armv8/glass" "$ROOT/bin/armv8/evotap-dump" "$OPT/bin/"
install -m 644 "$ROOT/lib/armv8/libevotap.so" "$OPT/lib/"

mkdir -p "$WORK/plugin"
bsdtar -xf "$WORK/plugin.zip" -C "$WORK/plugin" fonts format-icons
install -m 644 "$WORK"/plugin/fonts/*.ttf "$OPT/home/fonts/"
# The broadcast and disc icons only (`playinfo.type.mode = icon`): the
# rest name streaming services the player does not offer.
install -m 644 "$WORK"/plugin/format-icons/cd.svg "$WORK"/plugin/format-icons/dab*.svg \
	"$WORK"/plugin/format-icons/fm*.svg "$WORK"/plugin/format-icons/radio.svg "$OPT/home/format-icons/"

install -m 644 "$WORK/LICENSE" "$DOC/LICENSE"
install -m 644 "$WORK/bank-LICENSE" "$DOC/LICENSE.bank"
install -m 644 "$WORK/bank-NOTICE" "$DOC/NOTICE.bank"
printf '%s\n' \
	"Glass $GLASS_VERSION (evotap $EVOTAP_VERSION) by foonerd, as released:" \
	"  https://github.com/foonerd/glass/releases/tag/v$GLASS_VERSION (commit $GLASS_COMMIT)" \
	"  glass-$GLASS_VERSION-armv8.tar.gz  sha256 $ARCHIVE_SHA256" \
	"  glass-$GLASS_VERSION.zip (fonts, format-icons)  sha256 $PLUGIN_SHA256" \
	"Glass and evotap: MIT (LICENSE). Its spectrum analyser, bank: Apache-2.0" \
	"(LICENSE.bank, NOTICE.bank). The fonts: PeppyFont and DSEG7, as Glass ships them." \
	> "$DOC/README"
chmod 644 "$DOC/README"
find "$STAGE" -type d -exec chmod 755 {} +

for required in "$OPT/bin/glass" "$OPT/lib/libevotap.so" "$OPT/home/fonts/DSEG7Classic-Italic.ttf"; do
	[ -s "$required" ] || { echo "ERROR: ${required#$STAGE} missing or empty" >&2; exit 1; }
done
# The library is the evotap the pin names.
grep -aq "$EVOTAP_VERSION" "$OPT/lib/libevotap.so" \
	|| { echo "ERROR: libevotap.so does not say $EVOTAP_VERSION" >&2; exit 1; }

mkdir -p "$STAGE/DEBIAN"
cat > "$STAGE/DEBIAN/control" <<CTL
Package: gexis-glass
Version: $VERSION
Architecture: arm64
Maintainer: Gexis Player <noreply@github.com>
Depends: libc6, libgcc-s1, libsdl2-2.0-0, libasound2t64 | libasound2
Section: sound
Priority: optional
Homepage: https://github.com/foonerd/glass
Description: Glass, the visualiser's display, and its audio tap evotap
 foonerd's Glass $GLASS_VERSION as released (ADR-0195): the display that
 draws the PeppyMeter skins, and evotap $EVOTAP_VERSION, the ALSA filter
 the output chains pass the music through and measure it with. Pinned:
 glass-$GLASS_VERSION-armv8.tar.gz (sha256 $ARCHIVE_SHA256).
CTL
chmod 644 "$STAGE/DEBIAN/control"
mkdir -p /out
dpkg-deb --root-owner-group -Zxz --build "$STAGE" "/out/gexis-glass_${VERSION}_arm64.deb" >/dev/null
echo "/out/gexis-glass_${VERSION}_arm64.deb"
