"""
Actual season vs projection season.

The card snapshot (box score, header, actuals) can be a season still in
progress. SPS, CARMELO, and comps use the latest totals file whose max
games played is at least 70. Otherwise step back one year, so a finished
season is picked up on its own without a hardcoded year.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"

# Card snapshot. 2027 = the 2026–27 season, including while it is in progress.
ACTUAL_YEAR_DEFAULT = 2027
COMPLETE_SEASON_MIN_GAMES = 70


def max_games_played(path: Path) -> float | None:
    """Largest `g` in a player totals file, or None if the column is missing."""
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or "g" not in reader.fieldnames:
            return None
        best: float | None = None
        for row in reader:
            raw = (row.get("g") or "").strip()
            if not raw:
                continue
            try:
                games = float(raw)
            except ValueError:
                continue
            if best is None or games > best:
                best = games
        return best


def projection_season(
    actual_year: int = ACTUAL_YEAR_DEFAULT,
    raw_dir: Path | None = None,
    min_games: int = COMPLETE_SEASON_MIN_GAMES,
) -> int:
    """
    Last completed season at or before `actual_year`.

    A season is complete when player_totals_{year}.csv has max games played
    of at least `min_games`. Otherwise step back one year and try again.
    """
    raw_dir = raw_dir or RAW_DIR
    year = int(actual_year)
    while year >= 1979:
        path = raw_dir / f"player_totals_{year}.csv"
        if path.exists():
            max_g = max_games_played(path)
            if max_g is not None and max_g >= min_games:
                return year
        year -= 1
    raise FileNotFoundError(
        f"No season at or before {actual_year} has max GP >= {min_games} in {raw_dir}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Print the projection season end-year")
    parser.add_argument(
        "actual_year",
        nargs="?",
        type=int,
        default=ACTUAL_YEAR_DEFAULT,
        help="Card snapshot end-year (default: 2027)",
    )
    parser.add_argument("--raw-dir", type=Path, default=None)
    args = parser.parse_args()
    print(projection_season(args.actual_year, args.raw_dir))


if __name__ == "__main__":
    main()
