"""Build the chess-style club list and the chart payload.

    python -m src.ratings --season 2027
    python -m src.ratings --season 2027 --refresh
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.ratings.elo import HOME_COURT, K, LEAGUE_ELO, apply_result, expected_score
from src.ratings.games import load_games
from src.ratings.walk import build_history, club_abbr

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed" / "team_elo"
FRONTEND = ROOT / "frontend" / "src" / "data" / "team_elo.json"


def _check() -> None:
    expected = expected_score(1500 + HOME_COURT, 1500)
    delta = K * (1.0 - expected)
    home, away = apply_result(1500, 1500, 110, 100)
    if abs((home - 1500) - delta) > 1e-9 or abs((1500 - away) - delta) > 1e-9:
        raise SystemExit("A result must move the two clubs by the same amount")
    tied_home, tied_away = apply_result(1500, 1500, 100, 100)
    if abs((tied_home + tied_away) - 3000) > 1e-9:
        raise SystemExit("A draw must conserve the two ratings")
    if tied_home >= 1500:
        raise SystemExit("A home draw between equals is below the home expectation")
    blowout, _blown_away = apply_result(1500, 1500, 140, 100)
    if abs(blowout - home) > 1e-9:
        raise SystemExit("Margin of victory moved the rating")


def write_payload(season: int, refresh: bool, delay: float) -> Path:
    _check()
    games = load_games(season, refresh=refresh, delay=delay)
    daily, log, upcoming = build_history(games)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    daily_path = PROCESSED / f"daily_elo_{season}.csv"
    log_path = PROCESSED / f"game_log_{season}.csv"
    daily.to_csv(daily_path, index=False)
    log.to_csv(log_path, index=False)

    points = (
        daily[["point", "label", "date"]]
        .drop_duplicates()
        .sort_values("point")
    )
    days = [
        {"point": int(row.point), "label": row.label, "date": row.date}
        for row in points.itertuples(index=False)
    ]
    teams = []
    for team, block in daily.groupby("team", sort=False):
        block = block.sort_values("point")
        club_log = log[log["team"] == team].sort_values(["date", "opponent"]) if not log.empty else log
        teams.append({
            "team": team,
            "abbr": club_abbr(str(team)),
            "elo": [round(float(value), 1) for value in block["elo"]],
            "wins": [int(value) for value in block["wins"]],
            "losses": [int(value) for value in block["losses"]],
            "draws": [int(value) for value in block["draws"]],
            "games": [
                {
                    "date": row.date,
                    "opponent": club_abbr(str(row.opponent)),
                    "home": bool(row.home),
                    "result": row.result,
                    "points": int(row.points),
                    "opponentPoints": int(row.opponent_points),
                    "before": round(float(row.elo_before), 1),
                    "after": round(float(row.elo_after), 1),
                    "delta": round(float(row.elo_after) - float(row.elo_before), 1),
                }
                for row in club_log.itertuples(index=False)
            ] if not club_log.empty else [],
        })
    teams.sort(key=lambda item: (-item["elo"][-1], -item["wins"][-1], item["abbr"]))
    slate = []
    if not upcoming.empty:
        for row in upcoming.sort_values(["date", "home"]).itertuples(index=False):
            slate.append({
                "date": row.date,
                "home": row.home,
                "away": row.away,
                "homeAbbr": club_abbr(str(row.home)),
                "awayAbbr": club_abbr(str(row.away)),
                "homeWin": round(float(row.home_win), 4),
            })
    counted = 0 if log.empty else int(len(log) // 2)
    through = None if log.empty else str(log["date"].max())
    payload = {
        "season": season,
        "epoch": str(daily.loc[daily["label"] == "Open", "date"].iloc[0]),
        "k": K,
        "homeCourt": HOME_COURT,
        "leagueElo": LEAGUE_ELO,
        "through": through,
        "games": counted,
        "days": days,
        "teams": teams,
        "upcoming": slate,
    }
    FRONTEND.parent.mkdir(parents=True, exist_ok=True)
    FRONTEND.write_text(json.dumps(payload))
    print(f"epoch {payload['epoch']}  counted games {counted}  upcoming {len(slate)}  saturdays {len(days) - 1}")
    print(f"wrote {daily_path}")
    print(f"wrote {log_path}")
    print(f"wrote {FRONTEND}")
    return FRONTEND


def main() -> None:
    parser = argparse.ArgumentParser(description="Chess-style NBA Elo from a fixed opening day")
    parser.add_argument("--season", type=int, default=2027)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--delay", type=float, default=3.0)
    args = parser.parse_args()
    write_payload(args.season, args.refresh, args.delay)


if __name__ == "__main__":
    main()
