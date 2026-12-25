"""
export_frontend.py
------------------
Write frontend/src/data/player_cards.json and similarities.json from processed backend artifacts.

    python -m src.data.export_frontend
    python -m src.data.export_frontend --base-year 2027
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
FRONTEND_DATA = ROOT / "frontend" / "src" / "data"
NBA_IDS = ROOT / "data" / "raw" / "nba_api_ids.csv"


def _merge_camthomas(cards: pd.DataFrame, projection_year: int) -> pd.DataFrame:
    """File y1 is product year 0 (the season after `projection_year`)."""
    path = PROCESSED / f"camthomas_projections_{projection_year}.csv"
    cards = cards.drop(
        columns=[c for c in cards.columns if str(c).startswith("camthomas_y")],
        errors="ignore",
    )
    if not path.exists():
        return cards
    carm = pd.read_csv(path)
    carm["player_id"] = carm["player_id"].astype(str)
    cards["player_id"] = cards["player_id"].astype(str)
    keep = ["player_id"] + [f"camthomas_fpts_y{i}" for i in range(1, 6) if f"camthomas_fpts_y{i}" in carm.columns]
    carm = carm[keep].rename(columns={f"camthomas_fpts_y{i}": f"camthomas_y{i}" for i in range(1, 6)})
    return cards.merge(carm, on="player_id", how="left")


def _alias_proj_y(cards: pd.DataFrame) -> pd.DataFrame:
    """Sidebar sorts on proj_y*."""
    for i in range(1, 6):
        src = f"proj_fpts_y{i}"
        if src in cards.columns:
            cards[f"proj_y{i}"] = cards[src]
        elif f"fantasy_pts_y{i}" in cards.columns:
            cards[f"proj_y{i}"] = cards[f"fantasy_pts_y{i}"]
    return cards


def _attach_nba_person_ids(records: list[dict]) -> None:
    if not NBA_IDS.exists():
        return
    ids = pd.read_csv(NBA_IDS)
    if "DISPLAY_FIRST_LAST" not in ids.columns:
        return
    id_map = dict(zip(ids["DISPLAY_FIRST_LAST"], ids["PERSON_ID"]))
    for row in records:
        name = row.get("player")
        pid = id_map.get(name)
        row["nba_person_id"] = int(pid) if pid is not None and str(pid) != "nan" else None


def export_uncertainty_assets() -> None:
    from src.models.projection_uncertainty import export_uncertainty_json

    export_uncertainty_json(FRONTEND_DATA / "projection_uncertainty.json")


def export(base_year: int, projection_year: int | None = None) -> Path:
    from src.data.seasons import projection_season

    if projection_year is None:
        projection_year = projection_season(base_year)

    cards_path = PROCESSED / f"player_cards_{base_year}.csv"
    if not cards_path.exists():
        raise FileNotFoundError(f"Missing {cards_path} — run: make process BASE_YEAR={base_year}")

    df = pd.read_csv(cards_path)
    df["player_id"] = df["player_id"].astype(str)
    if "height_in" not in df.columns and "ht_inches" in df.columns:
        df["height_in"] = df["ht_inches"]
    if "weight_lbs" not in df.columns and "wt" in df.columns:
        df["weight_lbs"] = df["wt"]
    if "tm" not in df.columns and "team" in df.columns:
        df["tm"] = df["team"]
    if "season" not in df.columns:
        df["season"] = base_year
    df = _merge_camthomas(df, projection_year)
    df = _alias_proj_y(df)

    FRONTEND_DATA.mkdir(parents=True, exist_ok=True)
    out_json = FRONTEND_DATA / "player_cards.json"
    records = json.loads(df.to_json(orient="records"))
    _attach_nba_person_ids(records)
    with open(out_json, "w") as f:
        json.dump(records, f, indent=2)

    sim_src = PROCESSED / "similarities.json"
    sim_dst = FRONTEND_DATA / "similarities.json"
    if sim_src.exists():
        shutil.copy2(sim_src, sim_dst)

    export_uncertainty_assets()

    jokic = next((r for r in records if r.get("player_id") == "jokicni01"), None)
    if jokic:
        print(
            "Jokić check: age=%s g=%s actual_fpts_%d=%s proj_fpts_y1=%s camthomas_y1=%s"
            % (
                jokic.get("age"),
                jokic.get("g"),
                base_year,
                jokic.get(f"actual_fpts_{base_year}"),
                jokic.get("proj_fpts_y1"),
                jokic.get("camthomas_y1"),
            )
        )
    print(f"Wrote {len(records)} players -> {out_json}")
    if sim_src.exists():
        print(f"Copied similarities -> {sim_dst}")
    return out_json


def main() -> None:
    parser = argparse.ArgumentParser(description="Export processed data for Next.js frontend")
    parser.add_argument("--base-year", type=int, default=2027)
    parser.add_argument(
        "--projection-year",
        type=int,
        default=None,
        help="Completed season whose CARMELO file supplies year 0. Default: detect.",
    )
    args = parser.parse_args()
    export(args.base_year, args.projection_year)


if __name__ == "__main__":
    main()