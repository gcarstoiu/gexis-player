# SPDX-License-Identifier: GPL-3.0-or-later
"""**Headphone profiles from OPRA** (ADR-0197 G6).

OPRA - Roon Labs' *Open Profiles for Revealing Audio* - lists headphones
with parametric corrections fitted to their measurements, most of them
AutoEQ's. Its data is CC BY-SA 4.0, which the player's GPL-3.0 can use (one
way); open-source players fetch `database_v1.jsonl` from its mirror (its
`docs/CONSUMING.md`), about 13 MB. The player fetches it when someone first
searches, keeps a compact copy for a month, and searches that copy. Nothing
of it ships in the player's packages.

A profile added becomes one of the owner's settings, parametric (the
equaliser's `add_profile`). OPRA asks a browser of its database to show its
logo, what it is and a link, and each profile to credit its maker, more
prominently: the sheet does both, from `ATTRIBUTION` and each result's
`author`.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Callable

import aiohttp

from gexis_core import equaliser as eq

logger = logging.getLogger("gexis_core.headphones")

#: OPRA's mirror for open-source and non-commercial players (Cloudflare,
#: at most 5 minutes behind its repository); its guide gives it as http, and
#: it answers over https too (2026-12-13).
URL = "https://opra.roonlabs.net/database_v1.jsonl"
LINK = "https://github.com/opra-project/OPRA"
ATTRIBUTION = {
    "name": "OPRA",
    "about": "Open Profiles for Revealing Audio, Roon Labs' open database of headphone corrections",
    "licence": "CC BY-SA 4.0",
    "link": LINK,
}
CACHE = Path("/var/cache/gexis-core/opra.json")
#: A month: profiles are added, rarely changed.
FRESH_S = 30 * 86400
FETCH_TIMEOUT_S = 90
RESULTS = 30

KINDS = {"over_the_ear": "Over-ear", "on_ear": "On-ear", "in_ear": "In-ear", "earbuds": "Earbuds"}
#: OPRA's band types the stage takes; a profile with any other (five have a
#: low-pass) is left out, as is one past the free bands' limits.
TYPES = {"peak_dip": "peak", "low_shelf": "low_shelf", "high_shelf": "high_shelf"}


class HeadphonesError(Exception):
    """The list could not be had; the message is for the person."""


def parse(lines) -> list[dict]:
    """**OPRA's JSONL, kept compact**: one entry per correction the stage can
    play - its id, the headphone's maker and name, its kind, the
    correction's author and details, and its bands as `[type, Hz, dB, Q]`."""
    vendors: dict[str, str] = {}
    products: dict[str, dict] = {}
    eqs: list[tuple[str, dict]] = []
    for line in lines:
        if isinstance(line, bytes):
            line = line.decode("utf-8", "replace")
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
            kind, ident, data = item["type"], item["id"], item["data"]
        except (ValueError, KeyError, TypeError):
            continue
        if kind == "vendor":
            vendors[ident] = str(data.get("name") or ident)
        elif kind == "product":
            products[ident] = data
        elif kind == "eq":
            eqs.append((ident, data))
    out = []
    for ident, data in eqs:
        product = products.get(data.get("product_id")) or {}
        bands = _bands(data)
        if bands is None or not product:
            continue
        vendor = vendors.get(product.get("vendor_id"), "")
        name = " ".join(f"{vendor} {product.get('name', '')}".split())
        out.append({"id": ident, "name": name, "kind": KINDS.get(product.get("subtype"), "Headphones"),
                    "author": str(data.get("author") or ""), "details": str(data.get("details") or ""),
                    "bands": bands})
    out.sort(key=lambda p: (p["name"].casefold(), p["author"].casefold(), p["details"].casefold()))
    return out


def _bands(data: dict) -> list | None:
    if data.get("type") != "parametric_eq":
        return None
    raw = (data.get("parameters") or {}).get("bands") or []
    if not raw or len(raw) > eq.P_MAX:
        return None
    bands = []
    for b in raw:
        kind = TYPES.get(b.get("type"))
        if kind is None:
            return None
        try:
            band = eq.band_from({"type": kind, "freq": b.get("frequency"), "gain": b.get("gain_db", 0.0),
                                 "q": b.get("q", eq.SHELF_Q)})
        except eq.EqualiserError:
            return None
        bands.append([band.type, band.freq, band.gain, band.q])
    return bands


def matches(profiles: list[dict], text: str, limit: int = RESULTS) -> tuple[list[dict], int]:
    """Every word of `text` starting a word of the maker and name, ignoring
    case (*hd 6* finds the HD 600 and HD 650, not the HD 560); names that
    start with the first word first. The matches (without their bands) and
    how many there were."""
    words = text.casefold().split()
    if not words:
        return [], 0

    def found_in(p: dict) -> bool:
        parts = p["name"].casefold().split()
        return all(any(part.startswith(w) for part in parts) for w in words)
    found = [p for p in profiles if found_in(p)]
    first = words[0]
    found.sort(key=lambda p: not p["name"].casefold().startswith(first))
    return [{k: v for k, v in p.items() if k != "bands"} | {"band_count": len(p["bands"])}
            for p in found[:limit]], len(found)


class Catalogue:
    """OPRA's headphones, fetched when first asked for and kept a month."""

    def __init__(self, *, user_agent: str, cache: Path = CACHE, url: str = URL,
                 session_factory: Callable[[], aiohttp.ClientSession] | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        self._user_agent = user_agent
        self._cache = cache
        self._url = url
        self._session_factory = session_factory
        self._clock = clock
        self._profiles: list[dict] | None = None
        self._by_id: dict[str, dict] = {}
        self._lock = asyncio.Lock()

    async def search(self, text: str) -> dict:
        profiles = await self._ready()
        results, count = matches(profiles, text)
        return {"results": results, "count": count, "attribution": ATTRIBUTION}

    async def profile(self, ident: str) -> dict:
        await self._ready()
        found = self._by_id.get(ident)
        if found is None:
            raise HeadphonesError("That profile is not in the list any more.")
        return found

    async def _ready(self) -> list[dict]:
        async with self._lock:
            if self._profiles is not None:
                return self._profiles
            kept = self._read()
            if kept is None:
                kept = await self._fetch()
            self._profiles = kept
            self._by_id = {p["id"]: p for p in kept}
            return kept

    def _read(self) -> list[dict] | None:
        try:
            kept = json.loads(self._cache.read_text())
        except (OSError, ValueError):
            return None
        at = kept.get("at") if isinstance(kept, dict) else None
        if not isinstance(at, (int, float)) or not 0 <= self._clock() - at < FRESH_S:
            return None
        data = kept.get("profiles")
        return data if isinstance(data, list) else None

    async def _fetch(self) -> list[dict]:
        logger.info("headphones: fetching OPRA's list")
        session = (self._session_factory() if self._session_factory
                   else aiohttp.ClientSession(headers={"User-Agent": self._user_agent}))
        try:
            async with session.get(self._url, timeout=aiohttp.ClientTimeout(total=FETCH_TIMEOUT_S)) as response:
                if response.status != 200:
                    raise HeadphonesError("The list of headphones could not be fetched. Try again later.")
                lines = []
                async for line in response.content:
                    lines.append(line)
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
            logger.warning("headphones: OPRA's list could not be fetched: %s", exc)
            stale = self._read_stale()
            if stale is not None:
                return stale
            raise HeadphonesError("The list of headphones could not be fetched. "
                                  "Check the player is online.") from exc
        finally:
            await session.close()
        profiles = await asyncio.get_running_loop().run_in_executor(None, parse, lines)
        logger.info("headphones: %d profiles from OPRA", len(profiles))
        try:
            self._cache.parent.mkdir(parents=True, exist_ok=True)
            temporary = self._cache.with_suffix(".tmp")
            temporary.write_text(json.dumps({"at": self._clock(), "profiles": profiles}))
            temporary.replace(self._cache)
        except OSError as exc:
            logger.warning("headphones: cannot keep OPRA's list: %s", exc)
        return profiles

    def _read_stale(self) -> list[dict] | None:
        """An old copy rather than none, when OPRA cannot be reached."""
        try:
            data = json.loads(self._cache.read_text()).get("profiles")
        except (OSError, ValueError, AttributeError):
            return None
        return data if isinstance(data, list) else None
