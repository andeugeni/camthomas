#!/usr/bin/env python3
"""
Append a weekly snapshot to frontend/src/data/redraft_board_history.json
for wow_proj_rank on the redraft board API.

Run after publishing player_cards (same eligibility rules as the TS builder):
    python scripts/snapshot_redraft_board.py
    python scripts/snapshot_redraft_board.py --model camthomas
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CARDS = ROOT / "frontend" / "src" / "data" / "player_cards.json"
HISTORY = ROOT / "frontend" / "src" / "data" / "redraft_board_history.json"
MARKET_SEASON = 2026
MIN_GAMES = 20


def rank_series(series: pd.Series) -> pd.Series:
    return series.rank(ascending=False, method="min").astype(int)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=("camthomas", "sps"), default="camthomas")
    args = parser.parse_args()

    if not CARDS.exists():
        raise SystemExit(f"Missing {CARDS}")

    with open(CARDS, encoding="utf-8") as f:
        cards = pd.DataFrame(json.load(f))

    pool = cards[cards["g"].fillna(0) >= MIN_GAMES].copy()
    market_col = f"actual_fpts_{MARKET_SEASON}"
    if market_col not in pool.columns:
        raise SystemExit(f"Column {market_col} not in player cards")

    pool["_market"] = pool[market_col].fillna(0)
    if args.model == "camthomas" and "camthomas_y1" in pool.columns:
        pool["_proj"] = pool["camthomas_y1"].fillna(pool.get("proj_y1", 0))
    else:
        pool["_proj"] = pool["proj_y1"].fillna(0)

    pool["market_rank"] = rank_series(pool["_market"])
    pool["proj_rank"] = rank_series(pool["_proj"])

    as_of = date.today().isoformat()
    snap = {
        "as_of": as_of,
        "model": args.model,
        "players": {
            str(row["player_id"]): {
                "market_rank": int(row["market_rank"]),
                "proj_rank": int(row["proj_rank"]),
            }
            for _, row in pool.iterrows()
        },
    }

    data = {"snapshots": []}
    if HISTORY.exists():
        data = json.loads(HISTORY.read_text(encoding="utf-8"))

    snapshots = data.setdefault("snapshots", [])
    if snapshots and snapshots[-1].get("as_of") == as_of:
        snapshots[-1] = snap
    else:
        snapshots.append(snap)
    if len(snapshots) > 52:
        data["snapshots"] = snapshots[-52:]

    HISTORY.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote snapshot as_of={as_of} players={len(snap['players'])} → {HISTORY}")


if __name__ == "__main__":
    main()