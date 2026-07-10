"""Snapshot store + trend velocity.

Every scan is persisted to SQLite. On subsequent runs we diff against
history to compute what's *rising* (CCU growth, rank climbs, new entrants,
keyword momentum) rather than just what's big.
"""

from __future__ import annotations

import re
import sqlite3
import time
from collections import Counter
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    run_ts      INTEGER NOT NULL,
    universe_id INTEGER NOT NULL,
    name        TEXT NOT NULL,
    sort_id     TEXT NOT NULL,
    rank        INTEGER NOT NULL,
    ccu         INTEGER NOT NULL,
    visits      INTEGER,
    favorites   INTEGER,
    upvotes     INTEGER,
    downvotes   INTEGER,
    created     TEXT,
    genre       TEXT
);
CREATE INDEX IF NOT EXISTS idx_snap_universe ON snapshots (universe_id, run_ts);
CREATE INDEX IF NOT EXISTS idx_snap_run ON snapshots (run_ts);
"""

# tokens that carry no trend signal in game titles
STOPWORDS = {
    "the", "a", "an", "of", "and", "to", "in", "for", "with", "on", "at", "is",
    "roblox", "game", "games", "new", "update", "obby", "simulator", "tycoon",
    "x2", "2x", "upd", "code", "codes", "free", "beta", "alpha", "event",
}
GENERIC_MECHANIC_WORDS = {"simulator", "tycoon", "obby"}  # tracked separately


class SnapshotStore:
    def __init__(self, db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def save_run(self, run_ts: int, rows: list[dict]) -> None:
        self.conn.executemany(
            """INSERT INTO snapshots
               (run_ts, universe_id, name, sort_id, rank, ccu, visits,
                favorites, upvotes, downvotes, created, genre)
               VALUES (:run_ts, :universe_id, :name, :sort_id, :rank, :ccu,
                       :visits, :favorites, :upvotes, :downvotes, :created, :genre)""",
            [{**r, "run_ts": run_ts} for r in rows],
        )
        self.conn.commit()

    def previous_run_ts(self, before: int) -> int | None:
        row = self.conn.execute(
            "SELECT MAX(run_ts) FROM snapshots WHERE run_ts < ?", (before,)
        ).fetchone()
        return row[0]

    def compute_velocity(self, run_ts: int) -> dict:
        """Diff the given run against the previous one (if any)."""
        prev_ts = self.previous_run_ts(run_ts)
        if prev_ts is None:
            return {"has_history": False}

        cur = self._run_map(run_ts)
        prev = self._run_map(prev_ts)

        risers, new_entrants = [], []
        for uid, row in cur.items():
            if uid in prev:
                p = prev[uid]
                ccu_delta = row["ccu"] - p["ccu"]
                pct = (ccu_delta / p["ccu"] * 100) if p["ccu"] else 0.0
                visits_delta = (row["visits"] or 0) - (p["visits"] or 0)
                if ccu_delta > 0:
                    risers.append({
                        "universe_id": uid,
                        "name": row["name"],
                        "ccu": row["ccu"],
                        "ccu_delta": ccu_delta,
                        "ccu_pct": round(pct, 1),
                        "visits_delta": visits_delta,
                    })
            else:
                new_entrants.append({
                    "universe_id": uid, "name": row["name"], "ccu": row["ccu"],
                })

        risers.sort(key=lambda r: r["ccu_pct"], reverse=True)
        hours_apart = round((run_ts - prev_ts) / 3600, 1)
        return {
            "has_history": True,
            "hours_since_previous_scan": hours_apart,
            "risers": risers[:20],
            "new_chart_entrants": new_entrants[:20],
        }

    def _run_map(self, run_ts: int) -> dict[int, dict]:
        cur = self.conn.execute(
            """SELECT universe_id, name, MAX(ccu), MAX(visits)
               FROM snapshots WHERE run_ts = ? GROUP BY universe_id""",
            (run_ts,),
        )
        return {
            uid: {"name": name, "ccu": ccu, "visits": visits}
            for uid, name, ccu, visits in cur.fetchall()
        }


def keyword_momentum(games: list[dict]) -> list[tuple[str, int]]:
    """Most common meaningful tokens across scanned game titles.

    Surfaces meme/theme waves ('brainrot', 'grow', 'steal', anime names...)
    that appear across many charting games at once.
    """
    counter: Counter[str] = Counter()
    for g in games:
        for tok in _tokenize(g["name"]):
            counter[tok] += 1
    return [(w, c) for w, c in counter.most_common(30) if c >= 2]


def _tokenize(name: str) -> set[str]:
    # strip emoji/brackets/punctuation, lowercase, split
    cleaned = re.sub(r"[\[\](){}!|:~_\-—•.,'\"/\\+*]", " ", name.lower())
    cleaned = re.sub(r"[^\x00-\x7f]", " ", cleaned)  # drop emoji & non-ascii
    toks = {t for t in cleaned.split() if len(t) >= 3 and not t.isdigit()}
    return toks - STOPWORDS


def now_ts() -> int:
    return int(time.time())
