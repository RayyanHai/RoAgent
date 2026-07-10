"""Client for Roblox's public web APIs (no auth required).

Endpoints used:
  - apis.roblox.com/explore-api  -> front-page chart sorts and their games
  - games.roblox.com/v1/games    -> per-universe details (visits, favorites, created, genre)
  - games.roblox.com/v1/games/votes -> up/down votes
  - apis.roblox.com/game-passes  -> gamepass listings and prices
"""

from __future__ import annotations

import time
import uuid
from typing import Any

import httpx

BASE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) RoAgent/0.1 market-research",
    "Accept": "application/json",
}


class RobloxClient:
    def __init__(self) -> None:
        self._http = httpx.Client(headers=BASE_HEADERS, timeout=20.0, follow_redirects=True)
        self._session_id = str(uuid.uuid4())

    def close(self) -> None:
        self._http.close()

    def _get(self, url: str, params: dict[str, Any] | None = None, retries: int = 3) -> dict:
        for attempt in range(retries):
            try:
                resp = self._http.get(url, params=params)
                if resp.status_code == 429:
                    wait = 2 ** (attempt + 1)
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                return resp.json()
            except (httpx.TransportError, httpx.HTTPStatusError):
                if attempt == retries - 1:
                    raise
                time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"unreachable: {url}")

    # ---- Charts / front page ----

    def get_sort_games(self, sort_id: str, country: str = "us", limit: int = 50) -> list[dict]:
        """Games in one front-page sort (top-trending, up-and-coming, ...).

        Returns raw entries with universeId, name, playerCount, votes, isSponsored.
        """
        data = self._get(
            "https://apis.roblox.com/explore-api/v1/get-sort-content",
            params={
                "sessionId": self._session_id,
                "sortId": sort_id,
                "device": "computer",
                "country": country,
            },
        )
        games = data.get("games") or []
        # Sponsored slots are ads, not organic traction — exclude them.
        return [g for g in games if not g.get("isSponsored")][:limit]

    # ---- Game enrichment (batchable; API 400s on large distinct-ID batches) ----

    def get_game_details(self, universe_ids: list[int]) -> dict[int, dict]:
        return self._batch_lookup("https://games.roblox.com/v1/games", universe_ids)

    def get_votes(self, universe_ids: list[int]) -> dict[int, dict]:
        return self._batch_lookup("https://games.roblox.com/v1/games/votes", universe_ids)

    def _batch_lookup(self, url: str, universe_ids: list[int], size: int = 50) -> dict[int, dict]:
        out: dict[int, dict] = {}
        for chunk in _chunks(universe_ids, size):
            try:
                data = self._get(url, params={"universeIds": ",".join(map(str, chunk))})
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 400 and len(chunk) > 1:
                    # a bad ID or over-limit batch: bisect until it resolves
                    mid = len(chunk) // 2
                    out.update(self._batch_lookup(url, chunk[:mid], size))
                    out.update(self._batch_lookup(url, chunk[mid:], size))
                    continue
                if e.response.status_code == 400:
                    continue  # single bad ID — skip it
                raise
            for g in data.get("data", []):
                out[g["id"]] = g
        return out

    # ---- Monetization signals ----

    def get_gamepasses(self, universe_id: int, limit: int = 50) -> list[dict]:
        try:
            data = self._get(
                f"https://apis.roblox.com/game-passes/v1/universes/{universe_id}/game-passes",
                params={"limit": limit},
            )
        except httpx.HTTPStatusError:
            return []
        return data.get("gamePasses", [])

    def get_gamepass_price(self, gamepass_id: int) -> int | None:
        """Price in Robux, or None if not for sale / lookup failed."""
        try:
            data = self._get(
                f"https://apis.roblox.com/game-passes/v1/game-passes/{gamepass_id}/product-info"
            )
        except httpx.HTTPStatusError:
            return None
        return data.get("PriceInRobux")


def _chunks(items: list, size: int):
    for i in range(0, len(items), size):
        yield items[i : i + size]
