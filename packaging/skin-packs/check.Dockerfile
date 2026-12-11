# ADR-0195: the skin packs drawn by Glass, headless (check-glass.py): its
# release (x64 or armv8) needs SDL2 and nothing else; the check is plain Python.
FROM debian:trixie-slim
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
	libsdl2-2.0-0 python3 >/dev/null && rm -rf /var/lib/apt/lists/*
ENV SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
