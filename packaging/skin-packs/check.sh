#!/bin/bash
# ADR-0195 (Finding 131's check, for the engine that ships now): every skin
# of every pack drawn by Glass, headless, before the image is built:
#
#     packaging/skin-packs/check.sh [<deb dir> ...]
#
# Takes each gexis-skins-<W>x<H> from packaging/out, else the newest in the
# build cache ($GEXIS_DEB_CACHE), else the newest a release published
# (~/projects/gexis-release-out). Glass is its x64 release of the version
# gexis-glass packs for the player (packaging/glass/build.sh), with the same
# fonts; check-glass.py says what passes. Fails if any skin of any pack fails.
set -euo pipefail
cd "$(dirname "$0")/../.."
dirs=("$@")
[ ${#dirs[@]} -gt 0 ] || dirs=(packaging/out "${GEXIS_DEB_CACHE:-$HOME/.cache/gexis-player/debs}" "${HOME}/projects/gexis-release-out")
# The newest file of that name in the first directory that has one (the
# release output keeps one copy per release, so it is searched deep).
newest() {
	local d found
	for d in "${dirs[@]}"; do
		[ -d "$d" ] || continue
		found=$(find "$d" -name "$1" -printf '%T@ %p\n' 2>/dev/null | sort -rn | head -1 | cut -d' ' -f2- || true)
		[ -z "$found" ] || { echo "$found"; return; }
	done
}
# The version gexis-glass packs, and its x64 twin's sum (packaging/inputs.tsv).
GLASS_VERSION=$(grep -oP '^GLASS_VERSION=\K\S+' packaging/glass/build.sh)
PLUGIN_SHA256=$(grep -oP '^PLUGIN_SHA256=\K\S+' packaging/glass/build.sh)
X64_SHA256=f492a4479d5f99ad7f1685ba45f6f827921b201b9b29919ddd2fb188a3e47f74
RELEASE=https://github.com/foonerd/glass/releases/download/v$GLASS_VERSION
export GEXIS_BUILD_CACHE="${GEXIS_BUILD_CACHE:-$HOME/.cache/gexis-player/downloads}"
mkdir -p "$GEXIS_BUILD_CACHE"
. image/stage-gexis/fetch-cached.sh

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
fetch_cached "$RELEASE/glass-$GLASS_VERSION-x64.tar.gz" "$X64_SHA256" "$work/glass.tar.gz"
fetch_cached "$RELEASE/glass-$GLASS_VERSION.zip" "$PLUGIN_SHA256" "$work/plugin.zip"
mkdir -p "$work/glass" "$work/home"
tar -xzf "$work/glass.tar.gz" -C "$work/glass" --strip-components=1
# Python's zipfile, not bsdtar: GitHub's runner has no bsdtar.
python3 -I - "$work/plugin.zip" "$work/home" <<'EOF'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    z.extractall(sys.argv[2], [n for n in z.namelist() if n.split("/")[0] in ("fonts", "format-icons")])
EOF
unpack() { mkdir -p "$2" && (cd "$2" && ar x "$1" && tar xf data.tar.* && rm -f data.tar.* control.tar.* debian-binary); }

docker build -q -t gexis-skins-check -f packaging/skin-packs/check.Dockerfile packaging/skin-packs >/dev/null
status=0
for size in 1280x800 800x480 1280x400 1480x320 1920x1080; do
	deb=$(newest "gexis-skins-${size}_*.deb")
	if [ -z "$deb" ]; then echo "$size: no pack to check"; continue; fi
	unpack "$(realpath "$deb")" "$work/$size"
	echo "== $(basename "$deb")"
	docker run --rm -u "$(id -u):$(id -g)" -v "$PWD:/src:ro" \
		-v "$work/$size/opt/gexis-peppy/packs/$size:/pack:ro" -v "$work/glass:/glass:ro" -v "$work/home:/home-glass:ro" \
		gexis-skins-check python3 /src/packaging/skin-packs/check-glass.py /pack "$size" /glass/bin/x64/glass /home-glass \
		|| status=1
done
exit $status
