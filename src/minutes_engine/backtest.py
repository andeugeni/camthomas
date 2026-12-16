"""Predict 2026 minutes from 2023–2025, on each 2026 team roster.

The roster is the team stored on player_totals_2026.csv. That file has one
team per player and no combined multi-team row, so a traded player may be
only the stint that was kept. It is the closest opening-roster list in the
local files. The minutes claim does not use 2026 playing time: weights are
6 / 3 / 1 on 2025, 2024, and 2023. Players with no prior minutes get a small
draft prior so a rookie on the opening roster is not invisible.

    python -m src.minutes_engine.backtest
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.minutes_engine.allocate import (
    POS_TO_GROUP,
    _claim_for_player,
    _load_totals,
    _pos_code,
    allocate_roster,
    minutes_floor,
    stat_blends,
)

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "processed" / "minutes_engine"

TARGET = 2026
HISTORY = (2025, 2024, 2023)


def _draft_table() -> pd.DataFrame:
    path = RAW_DIR / "draft_positions.csv"
    if not path.exists():
        return pd.DataFrame(columns=["player_id", "draft_year", "draft_pick"])
    df = pd.read_csv(path)
    df["player_id"] = df["player_id"].astype(str)
    return df.sort_values("draft_year").drop_duplicates("player_id", keep="last")


def _newcomer_claim(pick: float | None, drafted_for_season: bool) -> float:
    """Minutes prior when 2023–2025 have no games. Draft class for 2026 is 2025."""
    if not drafted_for_season or pick is None or (isinstance(pick, float) and np.isnan(pick)):
        return 8.0
    pick = int(pick)
    if pick <= 5:
        return 26.0
    if pick <= 14:
        return 20.0
    if pick <= 30:
        return 14.0
    return 8.0


def build_preseason_rows(target: int = TARGET) -> pd.DataFrame:
    roster = _load_totals(target)
    if roster is None:
        raise FileNotFoundError(f"No totals for {target}")
    history = []
    for year in (target - 1, target - 2, target - 3):
        frame = _load_totals(year)
        history.append(None if frame is None else frame.set_index("player_id"))
    prior_team = history[0]
    draft = _draft_table().set_index("player_id")

    rows = []
    for _, row in roster.iterrows():
        pid = str(row["player_id"])
        seasons = []
        for frame in history:
            if frame is not None and pid in frame.index:
                prior = frame.loc[pid]
                if isinstance(prior, pd.DataFrame):
                    prior = prior.iloc[0]
                seasons.append(prior)
            else:
                seasons.append(None)
        age = float(row["age"]) if pd.notna(row.get("age")) else 28.0
        claim, n_seasons = _claim_for_player(seasons, age)
        source = "history"
        draft_year = None
        draft_pick = None
        if pid in draft.index:
            drow = draft.loc[pid]
            draft_year = int(drow["draft_year"])
            draft_pick = int(drow["draft_pick"])
        if n_seasons == 0:
            claim = _newcomer_claim(draft_pick, draft_year == target - 1)
            source = "draft" if draft_year == target - 1 else "newcomer"
        floor = minutes_floor(seasons, draft_year, draft_pick, target, claim)
        claim = max(claim, floor)
        pos = _pos_code(row.get("pos"))
        prev_tm = None
        if prior_team is not None and pid in prior_team.index:
            prev = prior_team.loc[pid]
            if isinstance(prev, pd.DataFrame):
                prev = prev.iloc[0]
            prev_tm = prev["tm"] if pd.notna(prev.get("tm")) else None
        rows.append({
            "player_id": pid,
            "player": row["player"],
            "team": row["tm"],
            "prior_team": prev_tm,
            "same_team": prev_tm == row["tm"] if prev_tm is not None else False,
            "pos": pos,
            "group": POS_TO_GROUP.get(pos, "W"),
            "age": age,
            "g": float(row["g"]) if pd.notna(row["g"]) else 0.0,
            "mp": float(row["mp"]) if pd.notna(row["mp"]) else 0.0,
            "actual_mpg": float(row["mpg"]) if pd.notna(row["mpg"]) else 0.0,
            "mpg_claim": claim,
            "floor": floor,
            "blends": stat_blends(seasons),
            "claim_source": source,
            "seasons_in_claim": n_seasons,
            "draft_pick": draft_pick,
        })
    return pd.DataFrame(rows)


def predict(target: int = TARGET) -> pd.DataFrame:
    claims = build_preseason_rows(target)
    out_rows = []
    for team, block in claims.groupby("team", sort=True):
        players = block.to_dict("records")
        team_games = max((p["g"] for p in players), default=1.0) or 1.0
        allocate_roster(players)
        for p in players:
            p["team_games"] = team_games
            p["actual_mpg_team"] = p["mp"] / team_games
            p["pred_mpg"] = p["alloc"]
            p["err_alloc"] = p["pred_mpg"] - p["actual_mpg"]
            p["err_claim"] = p["mpg_claim"] - p["actual_mpg"]
            out_rows.append(p)
    return pd.DataFrame(out_rows)


def _metrics(df: pd.DataFrame, pred: str, actual: str = "actual_mpg") -> dict:
    err = df[pred] - df[actual]
    if len(df) < 3:
        return {"n": len(df), "mae": np.nan, "rmse": np.nan, "corr": np.nan}
    return {
        "n": int(len(df)),
        "mae": float(err.abs().mean()),
        "rmse": float(np.sqrt((err ** 2).mean())),
        "corr": float(df[pred].corr(df[actual])),
    }


def summarize(df: pd.DataFrame) -> str:
    played = df[df["g"] >= 20]
    healthy = df[df["g"] >= 60]
    lines = [
        f"players on 2026 team lists: {len(df)}",
        f"same team as 2025: {int(df['same_team'].sum())}   "
        f"changed team or new: {int((~df['same_team']).sum())}",
        f"claim from history: {(df['claim_source']=='history').sum()}   "
        f"draft: {(df['claim_source']=='draft').sum()}   "
        f"other newcomer: {(df['claim_source']=='newcomer').sum()}",
        "",
        "Appearance mpg (minutes per game played) is the full-health target.",
        f"g>=20  claim MAE {_metrics(played, 'mpg_claim')['mae']:.2f}   "
        f"allocated MAE {_metrics(played, 'pred_mpg')['mae']:.2f}   "
        f"corr claim {_metrics(played, 'mpg_claim')['corr']:.3f}   "
        f"corr allocated {_metrics(played, 'pred_mpg')['corr']:.3f}",
        f"g>=60  claim MAE {_metrics(healthy, 'mpg_claim')['mae']:.2f}   "
        f"allocated MAE {_metrics(healthy, 'pred_mpg')['mae']:.2f}   "
        f"corr claim {_metrics(healthy, 'mpg_claim')['corr']:.3f}   "
        f"corr allocated {_metrics(healthy, 'pred_mpg')['corr']:.3f}",
    ]
    stayers = healthy[healthy["same_team"]]
    movers = healthy[~healthy["same_team"]]
    lines.append(
        f"g>=60 stayers  allocated MAE {_metrics(stayers, 'pred_mpg')['mae']:.2f}  n={len(stayers)}"
    )
    lines.append(
        f"g>=60 new team allocated MAE {_metrics(movers, 'pred_mpg')['mae']:.2f}  n={len(movers)}"
    )
    hist = healthy[healthy["claim_source"] == "history"]
    lines.append(
        f"g>=60 with 2023–25 history  claim MAE {_metrics(hist, 'mpg_claim')['mae']:.2f}   "
        f"allocated MAE {_metrics(hist, 'pred_mpg')['mae']:.2f}  n={len(hist)}"
    )
    lines.append("")
    lines.append("Largest misses among players with 60+ games (allocated − actual mpg):")
    show = healthy.assign(abs_err=lambda d: d["err_alloc"].abs()).nlargest(8, "abs_err")
    lines.append(
        show[["player", "team", "g", "actual_mpg", "mpg_claim", "pred_mpg", "err_alloc", "same_team"]]
        .to_string(index=False)
    )
    return "\n".join(lines)


def main() -> None:
    df = predict(TARGET)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / "backtest_2026_minutes.csv"
    keep = [
        "player_id", "player", "team", "prior_team", "same_team", "pos", "age",
        "g", "actual_mpg", "actual_mpg_team", "mpg_claim", "pred_mpg",
        "err_claim", "err_alloc", "claim_source", "seasons_in_claim",
    ]
    df[keep].sort_values(["team", "pred_mpg"], ascending=[True, False]).to_csv(path, index=False)
    print(summarize(df))
    print(f"\nwrote {path}")


if __name__ == "__main__":
    main()
