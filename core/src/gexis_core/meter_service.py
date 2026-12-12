# SPDX-License-Identifier: GPL-3.0-or-later
"""The visualisation service as a process (ADR-0011, Phase 5 criterion 1).

Its own systemd unit rather than part of `gexis-core`: it polls at 30 Hz for
as long as audio plays, and the state daemon's job is to stay responsive to
events, not to share a hot loop with it.

Three transports, one reader:

- **WebSocket** `/meter` — for remote clients; the panel's UI does not read
  it.
- **PeppyMeter HTTP** — `PUT {left,right,mono}` to a PeppyMeter web server,
  which is the only push shape upstream accepts (`vumeterhandler.py`).
  Configured off by default; it exists so an unmodified PeppyMeter elsewhere
  can be fed without touching this service.

**Its source is the tap's ring since ADR-0195** (`meters.RingSource`):
evotap, Glass's tap, measures in-line and publishes there; peppyalsa's pipes
and the passthrough pipes the old engines read are gone with them.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from pathlib import Path

import aiohttp
from aiohttp import web

from gexis_core.config import Config
from gexis_core.meters import (
    FifoPassthrough,
    FifoSource,
    Levels,
    RingSource,
    attenuate,
    read_attenuation,
    read_gain,
    read_needle_follow,
    NEEDLE_VOLUME_TRACKING,
)

logger = logging.getLogger("gexis_core.meter_service")


class _Watched:
    """A one-number file the core writes, re-read only when it changes: the
    loop below runs 30 times a second. A missing file reads `default`."""

    def __init__(self, path: Path | None, read, default: float = 0.0) -> None:
        self._path = path
        self._read = read
        self._default = default
        self._seen: tuple[int, int] | None = None
        self._value = default

    def value(self) -> float:
        if self._path is None:
            return self._default
        try:
            stat = os.stat(self._path)
        except OSError:
            self._seen = None
            return self._default
        key = (stat.st_mtime_ns, stat.st_size)
        if key != self._seen:
            self._seen = key
            self._value = self._read(self._path)
        return self._value


class MeterServer:
    def __init__(self, source: FifoSource | RingSource, *, passthrough: FifoPassthrough | None = None,
                 http_target: str = "", interval: float = 1 / 30,
                 attenuation_path: Path | None = None,
                 gain_path: Path | None = None,
                 follow_path: Path | None = None) -> None:
        self._source = source
        self._passthrough = passthrough
        self._http_target = http_target
        self._interval = interval
        #: ADR-0057. The dB the device is cutting right now, left by the
        #: daemon. Re-read only when the file changes: it is written on every
        #: hardware level change, and this loop runs 30 times a second.
        self._attenuation = _Watched(attenuation_path, read_attenuation)
        #: ADR-0146. The Gain row's dB, left by the core the same way.
        self._gain = _Watched(gain_path, read_gain)
        #: ADR-0146 amended: how much of the cut the needles follow.
        self._follow = _Watched(follow_path, read_needle_follow, NEEDLE_VOLUME_TRACKING)
        self._clients: set[web.WebSocketResponse] = set()
        self._session: aiohttp.ClientSession | None = None
        #: ADR-0196: set while anyone is there to send to.
        self._listening = asyncio.Event()

    def make_app(self) -> web.Application:
        app = web.Application()
        app.router.add_get("/meter", self._handle)
        return app

    async def _handle(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self._clients.add(ws)
        self._listening.set()
        logger.info("meter: client connected (%d total)", len(self._clients))
        try:
            async for _ in ws:
                pass  # publish-only, like /state (ADR-0028)
        finally:
            self._clients.discard(ws)
        return ws

    def wanted(self) -> bool:
        """Whether anyone takes the levels: a client, PeppyMeter, the pipes."""
        return bool(self._clients) or bool(self._http_target) or self._passthrough is not None

    async def publish(self, levels: Levels) -> None:
        if self._passthrough is not None:
            self._passthrough.publish(levels)
        if self._clients:
            payload = json.dumps(levels.to_json())
            for ws in list(self._clients):
                try:
                    await ws.send_str(payload)
                except (ConnectionResetError, RuntimeError):
                    self._clients.discard(ws)
        if self._http_target and self._session is not None:
            try:
                await self._session.put(
                    self._http_target,
                    json={"left": levels.left, "right": levels.right, "mono": levels.mono},
                    timeout=aiohttp.ClientTimeout(total=self._interval),
                )
            except (aiohttp.ClientError, asyncio.TimeoutError):
                pass  # a display that is not listening must not slow the loop

    def attenuation(self) -> float:
        """How much the device is attenuating, in dB."""
        return self._attenuation.value()

    def gain(self) -> float:
        """The Gain row, in dB."""
        return self._gain.value()

    async def run_loop(self) -> None:
        self._session = aiohttp.ClientSession() if self._http_target else None
        try:
            while True:
                # **ADR-0196: read only for someone.** Idle, nobody listens
                # (the panel does not), and 30 reads a second cost 2 % of a
                # core for nothing (Finding 168).
                if not self.wanted():
                    self._listening.clear()
                    await self._listening.wait()
                await self.publish(attenuate(self._source.read(), self.attenuation(), self.gain(),
                                             needle_tracking=self._follow.value()))
                await asyncio.sleep(self._interval)
        finally:
            if self._session is not None:
                await self._session.close()


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    config = Config.load()
    source = RingSource(bands=config.spectrum_bands)
    server = MeterServer(
        source,
        http_target=config.meter_http_target,
        interval=1 / config.meter_frame_rate,
        attenuation_path=Path(config.attenuation_path),
        gain_path=Path(config.meter_gain_path),
        follow_path=Path(config.meter_follow_path),
    )
    runner = web.AppRunner(server.make_app())
    await runner.setup()
    await web.TCPSite(runner, config.state_host, config.meter_port).start()
    logger.info("meter: listening on ws://%s:%d/meter", config.state_host, config.meter_port)
    try:
        await server.run_loop()
    finally:
        source.close()
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
