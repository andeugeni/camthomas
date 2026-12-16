"""Top-100 fantasy accuracy of SPS, CAMTHOMAS, and the tuned minutes engine.

Target seasons 1990–2015 and 2016–2026. The forecast is formed at the end of
the prior season. Rookies are left out. A player counts if he played at
least 20 games in the target season.

    python -m src.minutes_engine.fantasy_horizons
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from src.data.build_player_cards import _fantasy_pts_per_game
from src.minutes_engine.allocate import RAW_DIR, RotationConfig, allocate_roster
from src.minutes_engine.backtest import _draft_table, build_preseason_rows
from src.models.eval.adjustment import adjust_snapshot_year
from src.models.eval.config import ProjectionConfig
from src.models.eval.datasets import EvalDataBundle, actual_fpts_per_game, sps_fpts_per_game

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

PRODUCTION = ProjectionConfig(
    name="production",
    layer_mode="full",
    similarity="camthomas-global",
    weighting="squared",
    min_similarity=45.0,
    age_window=1,
    comp_lookback=2,
    comp_min_games=20,
    horizon_lambdas=[1.0, 0.92, 0.84, 0.76, 0.68],
    eval_min_games=20,
)
OPTIMAL = RotationConfig()


def _top100(season: int, draft: pd.DataFrame) -> set[str]:
    path = RAW_DIR / f"player_totals_{season}.csv"
    if not path.exists():
        return set()
    prior = pd.read_csv(path)
    prior["player_id"] = prior["player_id"].astype(str)
    prior["fpts"] = _fantasy_pts_per_game(prior)
    prior = prior.merge(draft[["player_id", "draft_year"]], on="player_id", how="left")
    prior = prior[(prior["g"] >= 20) & (prior["draft_year"].fillna(0).astype(int) != season)]
    return set(prior.nlargest(100, "fpts")["player_id"])


def _minutes(target: int) -> pd.DataFrame:
    frame = build_preseason_rows(target)
    rows = []
    for team, block in frame.groupby("team", sort=False):
        if str(team) in {"TOT", "2TM", "3TM", "nan", ""}:
            continue
        players = block.to_dict("records")
        allocate_roster(players, OPTIMAL)
        for player in players:
            rows.append({
                "player_id": player["player_id"],
                "engine_mpg": float(player["alloc"]),
            })
    return pd.DataFrame(rows)


def _metrics(frame: pd.DataFrame) -> pd.DataFrame:
    out = []
    for name, col in (("SPS", "sps"), ("CAMTHOMAS", "cam"), ("Minutes engine", "me")):
        err = frame[col] - frame["actual"]
        out.append({
            "model": name,
            "n": len(frame),
            "mae": float(err.abs().mean()),
            "rmse": float(np.sqrt((err ** 2).mean())),
            "bias": float(err.mean()),
            "corr": float(frame[col].corr(frame["actual"], method="spearman")),
        })
    return pd.DataFrame(out)


def main() -> None:
    bundle = EvalDataBundle(comp_min_games_for_delta_table=20)
    draft = _draft_table()
    draft["player_id"] = draft["player_id"].astype(str)
    pieces = []
    for snapshot in range(1989, 2026):
        target = snapshot + 1
        snap = bundle.proj[bundle.proj["snapshot_year"] == snapshot].copy()
        act = bundle.actual[bundle.actual["snapshot_year"] == snapshot].copy()
        if snap.empty or act.empty:
            print(f"skip {target}", flush=True)
            continue
        snap["sps_fpts_y1"] = sps_fpts_per_game(snap, 1)
        snap["sps_mpg"] = snap["mpg_y1"]
        snap = adjust_snapshot_year(
            snapshot, snap, bundle.hist_deltas, bundle.feat_df, bundle.global_vecs, PRODUCTION
        )
        act["actual"] = actual_fpts_per_game(act, 1)
        act["g"] = pd.to_numeric(act["g_y1"], errors="coerce")
        minutes = _minutes(target)
        merged = snap[["player_id", "player", "sps_fpts_y1", "sps_mpg", "pred_fpts_y1"]].merge(
            act[["player_id", "actual", "g"]], on="player_id", how="inner"
        )
        merged = merged.merge(minutes, on="player_id", how="inner")
        top = _top100(snapshot, draft)
        merged = merged[merged["player_id"].isin(top) & (merged["g"] >= 20)].copy()
        ratio = (merged["engine_mpg"] / merged["sps_mpg"]).where(merged["sps_mpg"] > 0, 1.0)
        merged["sps"] = merged["sps_fpts_y1"]
        merged["cam"] = merged["pred_fpts_y1"]
        merged["me"] = merged["cam"] * ratio
        merged["target"] = target
        pieces.append(merged)
        print(f"{target} n={len(merged)}", flush=True)

    all_rows = pd.concat(pieces, ignore_index=True)
    blocks = [
        ("1990–2015", all_rows[all_rows["target"] < 2016]),
        ("2016–2026", all_rows[all_rows["target"] >= 2016]),
        ("1990–2026", all_rows),
    ]
    for label, block in blocks:
        print(f"\n{label}")
        print(_metrics(block).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
