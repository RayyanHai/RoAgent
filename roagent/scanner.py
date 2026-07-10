"""Orchestrates one full market scan: charts -> enrichment -> velocity -> payload."""

from __future__ import annotations

import sys
from datetime import datetime, timezone

from roagent import config, revenue, trends
from roagent.roblox import RobloxClient
from roagent.trends import SnapshotStore


def _log(msg: str) -> None:
    print(f"  [scan] {msg}", file=sys.stderr)


def run_scan(games_per_sort: int | None = None) -> dict:
    """Scan the Roblox charts and return the full structured payload."""
    per_sort = games_per_sort or config.GAMES_PER_SORT
    client = RobloxClient()
    store = SnapshotStore(config.DB_PATH)
    run_ts = trends.now_ts()

    try:
        # 1. Pull the front-page sorts
        by_universe: dict[int, dict] = {}
        for sort_id in config.SORTS:
            _log(f"fetching sort '{sort_id}'")
            for rank, g in enumerate(client.get_sort_games(sort_id, limit=per_sort), 1):
                uid = g["universeId"]
                entry = by_universe.setdefault(uid, {
                    "universe_id": uid,
                    "name": g.get("name", ""),
                    "ccu": g.get("playerCount", 0),
                    "upvotes": g.get("totalUpVotes"),
                    "downvotes": g.get("totalDownVotes"),
                    "sorts": {},
                })
                entry["sorts"][sort_id] = rank

        universe_ids = list(by_universe)
        _log(f"{len(universe_ids)} unique games across {len(config.SORTS)} sorts")

        # 2. Batch-enrich with game details
        _log("enriching with game details (visits, favorites, age, genre)")
        details = client.get_game_details(universe_ids)
        for uid, entry in by_universe.items():
            d = details.get(uid, {})
            entry["visits"] = d.get("visits")
            entry["favorites"] = d.get("favoritedCount")
            entry["created"] = d.get("created")
            entry["genre"] = d.get("genre_l1") or d.get("genre")
            entry["max_players"] = d.get("maxPlayers")
            creator = d.get("creator") or {}
            entry["creator"] = creator.get("name")
            entry["creator_type"] = creator.get("type")

        # 3. Deep monetization enrichment for the top-CCU games
        top_games = sorted(by_universe.values(), key=lambda e: e["ccu"], reverse=True)
        deep = top_games[: config.DEEP_ENRICH_TOP_N]
        _log(f"gamepass deep-dive on top {len(deep)} games by CCU")
        for entry in deep:
            passes = client.get_gamepasses(entry["universe_id"])
            for_sale = [p for p in passes if p.get("isForSale")]
            prices = []
            for p in for_sale[: config.GAMEPASS_PRICE_LOOKUPS_PER_GAME]:
                price = client.get_gamepass_price(p["id"])
                if price:
                    prices.append(price)
            entry["gamepass_count"] = len(for_sale)
            entry["gamepass_prices_robux"] = sorted(prices)

        # 4. Revenue bands for every game
        for entry in by_universe.values():
            prices = entry.get("gamepass_prices_robux") or []
            avg_price = sum(prices) / len(prices) if prices else None
            tier = revenue.classify_monetization(entry.get("gamepass_count", 0), avg_price)
            entry["revenue_estimate"] = revenue.estimate_monthly_revenue_usd(entry["ccu"], tier)

        # 5. Persist snapshot + compute velocity vs previous run
        rows = []
        for entry in by_universe.values():
            for sort_id, rank in entry["sorts"].items():
                rows.append({
                    "universe_id": entry["universe_id"],
                    "name": entry["name"],
                    "sort_id": sort_id,
                    "rank": rank,
                    "ccu": entry["ccu"],
                    "visits": entry.get("visits"),
                    "favorites": entry.get("favorites"),
                    "upvotes": entry.get("upvotes"),
                    "downvotes": entry.get("downvotes"),
                    "created": entry.get("created"),
                    "genre": entry.get("genre"),
                })
        store.save_run(run_ts, rows)
        velocity = store.compute_velocity(run_ts)
        _log("velocity: " + ("computed vs previous scan" if velocity["has_history"]
                             else "first run — deltas start next scan"))

        # 6. Keyword momentum across titles
        keywords = trends.keyword_momentum(list(by_universe.values()))

        return {
            "scanned_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "sorts_scanned": config.SORTS,
            "assumptions": {
                "ccu_to_dau_multiplier": [config.CCU_TO_DAU_LOW, config.CCU_TO_DAU_HIGH],
                "arpdau_usd_bands": config.ARPDAU_USD,
                "note": "revenue figures are heuristic developer take-home bands, not reported numbers",
            },
            "games": sorted(by_universe.values(), key=lambda e: e["ccu"], reverse=True),
            "velocity": velocity,
            "title_keyword_momentum": keywords,
        }
    finally:
        store.close()
        client.close()
