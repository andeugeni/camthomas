"""Walk the season from a flat 1500. Snapshot every Saturday.

Every club starts at 1500 before the first scored game. Games are applied in
order, and the chart keeps the rating after the games of each Saturday. A
Saturday rating includes that Saturday and everything earlier. Games played
after the latest Saturday are kept as one last point, so the list is not a
week behind the scoreboard.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pandas as pd

from src.ratings.elo import HOME_COURT, LEAGUE_ELO, apply_result, expected_score

ABBR = {
    "ATLANTA HAWKS": "ATL",
    "BOSTON CELTICS": "BOS",
    "BROOKLYN NETS": "BKN",
    "CHARLOTTE HORNETS": "CHA",
    "CHICAGO BULLS": "CHI",
    "CLEVELAND CAVALIERS": "CLE",
    "DALLAS MAVERICKS": "DAL",
    "DENVER NUGGETS": "DEN",
    "DETROIT PISTONS": "DET",
    "GOLDEN STATE WARRIORS": "GSW",
    "HOUSTON ROCKETS": "HOU",
    "INDIANA PACERS": "IND",
    "LOS ANGELES CLIPPERS": "LAC",
    "LOS ANGELES LAKERS": "LAL",
    "MEMPHIS GRIZZLIES": "MEM",
    "MIAMI HEAT": "MIA",
    "MILWAUKEE BUCKS": "MIL",
    "MINNESOTA TIMBERWOLVES": "MIN",
    "NEW ORLEANS PELICANS": "NOP",
    "NEW YORK KNICKS": "NYK",
    "OKLAHOMA CITY THUNDER": "OKC",
    "ORLANDO MAGIC": "ORL",
    "PHILADELPHIA 76ERS": "PHI",
    "PHOENIX SUNS": "PHX",
    "PORTLAND TRAIL BLAZERS": "POR",
    "SACRAMENTO KINGS": "SAC",
    "SAN ANTONIO SPURS": "SAS",
    "TORONTO RAPTORS": "TOR",
    "UTAH JAZZ": "UTA",
    "WASHINGTON WIZARDS": "WAS",
}


def club_abbr(team: str) -> str:
    return ABBR.get(team, team[:3])


def _as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return pd.to_datetime(value).date()


def _saturday_on_or_after(day: date) -> date:
    """Saturday of the week that contains `day`, or the next one if `day` is Sunday."""
    return day + timedelta(days=(5 - day.weekday()) % 7)


def _saturdays_through(first_game: date, last_game: date) -> list[date]:
    saturday = _saturday_on_or_after(first_game)
    found = []
    while saturday <= last_game:
        found.append(saturday)
        saturday += timedelta(days=7)
    return found


def build_history(games: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Saturday ratings, game log, and upcoming prices from a 1500 opening."""
    clubs = sorted(set(games["home"]).union(set(games["away"])))
    unknown = [team for team in clubs if team not in ABBR]
    if unknown:
        raise ValueError(f"Schedule clubs with no abbreviation: {unknown}")

    ordered = games.sort_values(["date", "home", "away"])
    played = []
    upcoming_rows = []
    for game in ordered.itertuples(index=False):
        played_on = _as_date(game.date)
        scored = pd.notna(game.home_pts) and pd.notna(game.away_pts)
        if scored:
            played.append((played_on, game))
        else:
            upcoming_rows.append(game)

    if not played:
        raise ValueError("No scored games to rate")

    ratings = {team: LEAGUE_ELO for team in clubs}
    record = {team: [0, 0, 0] for team in clubs}
    played_rows: list[dict] = []
    first_game = played[0][0]
    last_game = played[-1][0]

    def apply_one(played_on: date, game) -> None:
        home_before = ratings[game.home]
        away_before = ratings[game.away]
        home_pts = int(game.home_pts)
        away_pts = int(game.away_pts)
        ratings[game.home], ratings[game.away] = apply_result(
            home_before, away_before, home_pts, away_pts,
        )
        if home_pts > away_pts:
            record[game.home][0] += 1
            record[game.away][1] += 1
            home_result, away_result = "W", "L"
        elif away_pts > home_pts:
            record[game.away][0] += 1
            record[game.home][1] += 1
            home_result, away_result = "L", "W"
        else:
            record[game.home][2] += 1
            record[game.away][2] += 1
            home_result = away_result = "D"
        played_rows.append({
            "date": played_on.isoformat(),
            "team": game.home,
            "opponent": game.away,
            "home": True,
            "result": home_result,
            "points": home_pts,
            "opponent_points": away_pts,
            "elo_before": home_before,
            "elo_after": ratings[game.home],
        })
        played_rows.append({
            "date": played_on.isoformat(),
            "team": game.away,
            "opponent": game.home,
            "home": False,
            "result": away_result,
            "points": away_pts,
            "opponent_points": home_pts,
            "elo_before": away_before,
            "elo_after": ratings[game.away],
        })

    marks: list[tuple[date, str, bool]] = [(first_game, "Open", True)]
    for saturday in _saturdays_through(first_game, last_game):
        marks.append((saturday, f"{saturday.month}/{saturday.day}", False))
    if last_game.weekday() != 5:
        marks.append((last_game, f"{last_game.month}/{last_game.day}", False))

    snapshots = []
    cursor = 0
    for index, (mark_day, label, is_open) in enumerate(marks):
        if not is_open:
            while cursor < len(played) and played[cursor][0] <= mark_day:
                apply_one(*played[cursor])
                cursor += 1
        for team in clubs:
            wins, losses, draws = record[team]
            snapshots.append({
                "team": team,
                "date": mark_day.isoformat(),
                "point": index,
                "label": label,
                "elo": ratings[team],
                "wins": wins,
                "losses": losses,
                "draws": draws,
            })
    if cursor != len(played):
        raise RuntimeError("A scored game was left out of the Saturday walk")

    priced = []
    for game in upcoming_rows:
        if _as_date(game.date) < first_game:
            continue
        home_chance = expected_score(ratings[game.home] + HOME_COURT, ratings[game.away])
        priced.append({
            "date": _as_date(game.date).isoformat(),
            "home": game.home,
            "away": game.away,
            "home_win": home_chance,
            "away_win": 1.0 - home_chance,
        })

    daily = pd.DataFrame(snapshots)
    log = pd.DataFrame(played_rows)
    upcoming = pd.DataFrame(priced)
    return daily, log, upcoming
