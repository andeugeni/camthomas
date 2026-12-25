"""Regular-season schedule from Basketball Reference month pages.

A row with no score is still on the schedule. The rating walk decides which
dates count.
"""

from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"

MONTHS = (
    "october",
    "november",
    "december",
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
)

ALIASES = {
    "LA CLIPPERS": "LOS ANGELES CLIPPERS",
}


def canon_team(name: str) -> str:
    text = " ".join(name.split()).upper()
    return ALIASES.get(text, text)


def games_path(season: int, raw_dir: Path | None = None) -> Path:
    return (raw_dir or RAW_DIR) / f"games_{season}.csv"


def _parse_month(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table", id="schedule")
    if table is None:
        return []
    body = table.find("tbody")
    if body is None:
        return []
    rows = []
    for tr in body.find_all("tr"):
        if "thead" in (tr.get("class") or []):
            continue
        date_cell = tr.find("th", {"data-stat": "date_game"})
        away_cell = tr.find("td", {"data-stat": "visitor_team_name"})
        home_cell = tr.find("td", {"data-stat": "home_team_name"})
        away_pts = tr.find("td", {"data-stat": "visitor_pts"})
        home_pts = tr.find("td", {"data-stat": "home_pts"})
        if date_cell is None or away_cell is None or home_cell is None:
            continue
        away_name = away_cell.get_text(strip=True)
        home_name = home_cell.get_text(strip=True)
        if not away_name or not home_name:
            continue
        played = datetime.strptime(date_cell.get_text(strip=True), "%a, %b %d, %Y").date()
        away_text = "" if away_pts is None else away_pts.get_text(strip=True)
        home_text = "" if home_pts is None else home_pts.get_text(strip=True)
        scored = bool(away_text and home_text)
        rows.append({
            "date": played.isoformat(),
            "away": canon_team(away_name),
            "home": canon_team(home_name),
            "away_pts": int(away_text) if scored else pd.NA,
            "home_pts": int(home_text) if scored else pd.NA,
        })
    return rows


def fetch_games(season: int, delay: float = 3.0) -> pd.DataFrame:
    """Download the regular-season schedule. `season` is the end year."""
    found: list[dict] = []
    session = requests.Session()
    session.headers["User-Agent"] = "camthomas-elo/1.0 (local research)"
    asked = 0
    for month in MONTHS:
        if asked:
            time.sleep(delay)
        url = f"https://www.basketball-reference.com/leagues/NBA_{season}_games-{month}.html"
        response = session.get(url, timeout=45)
        asked += 1
        if response.status_code == 404:
            continue
        response.raise_for_status()
        found.extend(_parse_month(response.text))
    if not found:
        raise RuntimeError(f"No schedule rows found for {season}")
    return (
        pd.DataFrame(found)
        .drop_duplicates()
        .sort_values(["date", "home", "away"])
        .reset_index(drop=True)
    )


def load_games(season: int, refresh: bool = False, delay: float = 3.0) -> pd.DataFrame:
    path = games_path(season)
    if path.exists() and not refresh:
        frame = pd.read_csv(path)
    else:
        frame = fetch_games(season, delay=delay)
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(path, index=False)
    frame["date"] = pd.to_datetime(frame["date"]).dt.date
    return frame.sort_values(["date", "home", "away"]).reset_index(drop=True)
