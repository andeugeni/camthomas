#!/usr/bin/env python3
"""Compare SPS y1 sources for one player (UI vs processed CSVs)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.models.projections import FANTASY_WEIGHTS as DK  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
FRONTEND_JSON = ROOT / "frontend" / "src" / "data" / "player_cards.json"


def _recompute_y1(row: pd.Series) -> float:
    total = 0.0
    for stat, w in DK.items():
        col = f"{stat}_pg_y1"
        if col in row.index:
            total += float(row.get(col, 0) or 0) * w
    return total


def _row(path: Path, player_id: str) -> pd.Series | None:
    if not path.exists():
        return None
    df = pd.read_csv(path)
    sub = df[df["player_id"] == player_id]
    return sub.iloc[0] if len(sub) else None


def main() -> None:
    p = argparse.ArgumentParser(description="Verify projection y1 consistency")
    p.add_argument("player_id", nargs="?", default="jokicni01")
    p.add_argument("--base-year", type=int, default=2027)
    args = p.parse_args()
    pid = args.player_id
    by = args.base_year

    print(f"Player: {pid}  snapshot base_year={by}\n")

    card = None
    if FRONTEND_JSON.exists():
        cards = json.loads(FRONTEND_JSON.read_text())
        card = next((c for c in cards if c.get("player_id") == pid), None)
    if card:
        print("UI player_cards.json:")
        print(f"  proj_fpts_y1 (chart SPS):  {card.get('proj_fpts_y1')}")
        print(f"  fantasy_pts_y1 (merged):   {card.get('fantasy_pts_y1')}")
        print(f"  prior_proj_y1 (legacy):    {card.get('prior_proj_y1')}")
        print(f"  actual_fpts_{by - 1}:      {card.get(f'actual_fpts_{by - 1}')}")
        print(f"  actual_fpts_{by}:          {card.get(f'actual_fpts_{by}')}")
        print(f"  camthomas_y1:                {card.get('camthomas_y1')}")
        print()

    for yr in (by - 1, by):
        path = PROCESSED / f"projections_{yr}.csv"
        row = _row(path, pid)
        if row is None:
            print(f"projections_{yr}.csv: missing")
            continue
        headline = float(row.get("fantasy_pts_y1", float("nan")))
        recomputed = _recompute_y1(row)
        print(f"projections_{yr}.csv:")
        print(f"  fantasy_pts_y1 column: {headline:.4f}")
        print(f"  sum(stat_pg_y1 * DK):  {recomputed:.4f}")
        if abs(headline - recomputed) > 0.05:
            print("  ** mismatch — re-run: python -m src.models.projections", yr)
        if f"fantasy_pts_{by - 1}" in row.index:
            print(f"  fantasy_pts_{by - 1} (actual in file): {row.get(f'fantasy_pts_{by - 1}')}")
        print()


if __name__ == "__main__":
    main()