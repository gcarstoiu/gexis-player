# ADR-0107: every package is built here - arm64 Debian trixie, the device's
# own architecture and Python (3.13), under qemu on the build machine.
# The libraries from libavformat-dev on are Debian's Build-Depends for squeezelite
# (ADR-0145), less PulseAudio and PortAudio, whose variants we do not build.
# numpy, DejaVu Sans and rsvg-convert draw the skin packs' badge pictures (ADR-0195 C22, C23).
FROM arm64v8/debian:trixie
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      python3 python3-venv python3-pip python3-pil python3-numpy fonts-dejavu-core librsvg2-bin dpkg-dev fakeroot ca-certificates apt-utils gnupg \
      curl libarchive-tools unzip git \
      build-essential automake autoconf libtool pkg-config libasound2-dev libfftw3-dev \
      libavformat-dev libfaad-dev libflac-dev liblirc-dev libmad0-dev libmpg123-dev \
      libopus-dev libopusfile-dev libsoxr-dev libssl-dev libvorbis-dev \
 && rm -rf /var/lib/apt/lists/*
