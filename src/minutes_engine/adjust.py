"""Minutes-adjusted CAMTHOMAS.

Year 0 is the 2026–27 season. The CAMTHOMAS per-minute rate is kept, and
every horizon is rescaled by engine minutes / SPS minutes:

    me_y{k} = camthomas_fpts_y{k} * (engine_mpg / sps_mpg)

SPS minutes are proj_mpg_y1 from the completed-season projection file.
Engine minutes are the full-health roster allocation for the card season.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
FRONTEND_DATA = ROOT / "frontend" / "src" / "data"


def minutes_adjusted_frame(
    roster_season: int = 2027,
    projection_season: int | None = None,
) -> pd.DataFrame:
    """One row per player who has both a CAMTHOMAS path and an engine minute."""
    projection_season = projection_season if projection_season is not None else roster_season - 1
    minutes = pd.read_csv(PROCESSED / "minutes_engine" / f"player_minutes_{roster_season}.csv")
    camthomas = pd.read_csv(PROCESSED / f"camthomas_projections_{projection_season}.csv")
    sps = pd.read_csv(
        PROCESSED / f"projections_{projection_season}.csv",
        usecols=["player_id", "proj_mpg_y1", "fantasy_pts_y1"],
    )
    minutes["player_id"] = minutes["player_id"].astype(str)
    camthomas["player_id"] = camthomas["player_id"].astype(str)
    sps["player_id"] = sps["player_id"].astype(str)

    merged = minutes.merge(camthomas, on="player_id", how="inner", suffixes=("", "_cam"))
    merged = merged.merge(sps, on="player_id", how="left")
    sps_mpg = merged["proj_mpg_y1"].fillna(0.0)
    engine_mpg = merged["proj_mpg"].fillna(0.0)
    ratio = (engine_mpg / sps_mpg).where(sps_mpg > 0, 1.0)

    out = pd.DataFrame({
        "player_id": merged["player_id"],
        "player": merged["player"],
        "team": merged["team"],
        "sps_mpg": sps_mpg,
        "engine_mpg": engine_mpg,
        "minute_ratio": ratio,
        "sps_y0": merged["sps_fpts_y1"],
        "cam_y0": merged["camthomas_fpts_y1"],
    })
    for i in range(1, 6):
        out[f"me_y{i - 1}"] = merged[f"camthomas_fpts_y{i}"] * ratio
    out["me_minus_cam"] = out["me_y0"] - out["cam_y0"]
    return out.sort_values("me_y0", ascending=False).reset_index(drop=True)


def write_minutes_adjusted(roster_season: int = 2027) -> tuple[Path, Path]:
    frame = minutes_adjusted_frame(roster_season)
    out_dir = PROCESSED / "minutes_engine"
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"minutes_adjusted_{roster_season}.csv"
    frame.to_csv(csv_path, index=False)

    payload = {
        row.player_id: {
            "engine_mpg": round(float(row.engine_mpg), 2),
            "sps_mpg": round(float(row.sps_mpg), 2),
            "y": [round(float(getattr(row, f"me_y{k}")), 4) for k in range(5)],
        }
        for row in frame.itertuples(index=False)
    }
    FRONTEND_DATA.mkdir(parents=True, exist_ok=True)
    json_path = FRONTEND_DATA / "minutes_adjusted.json"
    json_path.write_text(json.dumps(payload))
    return csv_path, json_path


def summarize_year0(frame: pd.DataFrame) -> str:
    """Plain-text look at year-0 SPS, CAMTHOMAS, and ME-CAMTHOMAS."""
    both = frame[(frame["sps_y0"] > 0) & (frame["cam_y0"] > 0)].copy()
    both["cam_rank"] = both["cam_y0"].rank(ascending=False, method="min")
    both["me_rank"] = both["me_y0"].rank(ascending=False, method="min")
    both["rank_shift"] = both["cam_rank"] - both["me_rank"]
    lines = [
        f"joined players: {len(both)}",
        f"year 0 mean  SPS {both['sps_y0'].mean():.2f}  CAM {both['cam_y0'].mean():.2f}  ME {both['me_y0'].mean():.2f}",
        f"year 0 corr CAM vs ME {both['cam_y0'].corr(both['me_y0']):.3f}   SPS vs ME {both['sps_y0'].corr(both['me_y0']):.3f}",
        f"mean |ME − CAM| {both['me_minus_cam'].abs().mean():.2f}   median {both['me_minus_cam'].abs().median():.2f}",
        "largest ME gains vs CAM:",
    ]
    cols = ["player", "team", "sps_mpg", "engine_mpg", "cam_y0", "me_y0", "me_minus_cam", "rank_shift"]
    gainers = both.nlargest(8, "me_minus_cam")[cols]
    fallers = both.nsmallest(8, "me_minus_cam")[cols]
    lines.append(gainers.to_string(index=False))
    lines.append("largest ME cuts vs CAM:")
    lines.append(fallers.to_string(index=False))
    return "\n".join(lines)
