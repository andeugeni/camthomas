"""Write full-health minutes for one season's rosters.

    python -m src.minutes_engine --season 2027
"""

from __future__ import annotations

import argparse

from src.minutes_engine.adjust import minutes_adjusted_frame, summarize_year0, write_minutes_adjusted
from src.minutes_engine.allocate import TEAM_MINUTES, write_minutes
from src.minutes_engine.rotations_xlsx import write_rotations_workbook


def main() -> None:
    parser = argparse.ArgumentParser(description="Full-health 240-minute roster allocation")
    parser.add_argument("--season", type=int, default=2027, help="Roster season end-year")
    args = parser.parse_args()

    player_path, team_path = write_minutes(args.season)
    import pandas as pd

    teams = pd.read_csv(team_path)
    players = pd.read_csv(player_path)
    off = (teams["minutes_accounted"] - TEAM_MINUTES).abs()
    print(f"players {len(players)}  teams {len(teams)}")
    print(f"wrote {player_path}")
    print(f"wrote {team_path}")
    print(f"max |accounted - 240| = {off.max():.6f}")
    if (off > 1e-4).any():
        raise SystemExit("A team does not account for 240 minutes.")

    csv_path, json_path = write_minutes_adjusted(args.season)
    print(f"wrote {csv_path}")
    print(f"wrote {json_path}")
    print(summarize_year0(minutes_adjusted_frame(args.season)))
    print(f"wrote {write_rotations_workbook(args.season)}")


if __name__ == "__main__":
    main()
