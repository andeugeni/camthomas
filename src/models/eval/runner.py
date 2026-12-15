"""Walk-forward backtest runner for a single ProjectionConfig."""

from __future__ import annotations

import logging
import numpy as np
import pandas as pd

from src.models.eval.adjustment import adjust_snapshot_year
from src.models.eval.config import ProjectionConfig
from src.models.eval.constants import FUTURE_YEARS
from src.models.eval.datasets import (
    EvalDataBundle,
    actual_fpts_per_game,
    sps_fpts_per_game,
)
from src.models.eval.metrics import (
    MetricsBundle,
    age_bucket_label,
    compute_dynasty_metrics,
    compute_point_metrics,
    compute_rank_metrics,
)
from src.models.eval.progress import ProgressTracker

log = logging.getLogger(__name__)


def _year_in_range(year: int, lo: int, hi: int) -> bool:
    return lo <= year <= hi


def run_backtest(
    config: ProjectionConfig,
    bundle: EvalDataBundle,
    start_year: int,
    end_year: int,
    split_name: str = "custom",
    top_k: int = 100,
    progress: ProgressTracker | None = None,
    progress_step_on_complete: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame, MetricsBundle]:
    """
    Returns (detail_long, dynasty_wide, metrics_bundle).

    detail_long columns include snapshot_year, horizon, player_id, pred, actual, error, age_bucket.
    dynasty_wide: one row per (snapshot_year, player_id) with pred/actual y1-y5 for discounted metrics.
    """
    proj, actual = bundle.proj, bundle.actual
    detail_rows: list[dict] = []
    dynasty_rows: list[dict] = []

    year_list = [y for y in range(start_year, end_year + 1) if not proj[proj["snapshot_year"] == y].empty]
    n_years = len(year_list) or max(1, end_year - start_year + 1)

    for yi, test_year in enumerate(year_list, start=1):
        if progress is not None:
            progress.set_task(
                f"{config.name}/{split_name} snapshot {test_year} ({yi}/{n_years})"
            )
        snap = proj[proj["snapshot_year"] == test_year].copy().reset_index(drop=True)
        act = actual[actual["snapshot_year"] == test_year].copy()
        if snap.empty:
            continue

        for i in range(1, FUTURE_YEARS + 1):
            snap[f"sps_fpts_y{i}"] = sps_fpts_per_game(snap, i)

        act_fpts: dict[int, dict] = {}
        act_g: dict[int, dict] = {}
        for i in range(1, FUTURE_YEARS + 1):
            act[f"actual_fpts_y{i}"] = actual_fpts_per_game(act, i)
            act_fpts[i] = act.set_index("player_id")[f"actual_fpts_y{i}"].to_dict()
            g_col = f"g_y{i}"
            act_g[i] = act.set_index("player_id")[g_col].to_dict() if g_col in act.columns else {}

        snap = adjust_snapshot_year(
            test_year,
            snap,
            bundle.hist_deltas,
            bundle.feat_df,
            bundle.global_vecs,
            config,
        )

        for _, snap_row in snap.iterrows():
            pid = snap_row["player_id"]
            snap_age = float(snap_row.get("snapshot_age", np.nan))
            age_bkt = age_bucket_label(snap_age)

            dyn: dict = {
                "player_id": pid,
                "player": snap_row.get("player", ""),
                "snapshot_year": test_year,
                "snapshot_age": snap_age,
            }
            for i in range(1, FUTURE_YEARS + 1):
                dyn[f"pred_fpts_y{i}"] = snap_row.get(f"pred_fpts_y{i}", np.nan)
                dyn[f"actual_fpts_y{i}"] = act_fpts[i].get(pid, np.nan)
            dynasty_rows.append(dyn)

            for i in range(1, FUTURE_YEARS + 1):
                actual_val = act_fpts[i].get(pid, np.nan)
                g_val = act_g[i].get(pid, 0)
                if np.isnan(actual_val) or g_val < config.eval_min_games:
                    continue

                pred = float(snap_row.get(f"pred_fpts_y{i}", np.nan))
                detail_rows.append({
                    "config_name": config.name,
                    "player_id": pid,
                    "player": snap_row.get("player", ""),
                    "snapshot_year": test_year,
                    "snapshot_age": snap_age,
                    "age_bucket": age_bkt,
                    "horizon": i,
                    "pred": pred,
                    "actual": actual_val,
                    "error": pred - actual_val if not np.isnan(pred) else np.nan,
                    "sps_pred": float(snap_row.get(f"sps_fpts_y{i}", np.nan)),
                })

        log.info(
            "[%s] snapshot %d (%d/%d) — %d detail rows total",
            config.name,
            test_year,
            yi,
            n_years,
            len(detail_rows),
        )
        if progress is not None and not progress_step_on_complete:
            progress.advance(f"finished snapshot {test_year}", steps=1)

    if progress is not None and progress_step_on_complete:
        progress.advance(f"finished {config.name}/{split_name}", steps=1)

    detail = pd.DataFrame(detail_rows)
    dynasty_wide = pd.DataFrame(dynasty_rows)

    hm = compute_point_metrics(detail) if not detail.empty else []
    rm = compute_rank_metrics(detail, top_k=top_k) if not detail.empty else []
    dm = (
        compute_dynasty_metrics(dynasty_wide, config.dynasty_gammas, top_k=top_k)
        if not dynasty_wide.empty
        else []
    )

    bucket_agg = None
    if not detail.empty:
        bucket_agg = (
            detail.groupby(["horizon", "age_bucket"])
            .agg(
                n=("error", "count"),
                rmse=("error", lambda s: float(np.sqrt(np.mean(s**2)))),
                mae=("error", lambda s: float(np.mean(np.abs(s)))),
                bias=("error", "mean"),
            )
            .reset_index()
        )

    bundle_metrics = MetricsBundle(
        config_name=config.name,
        split_name=split_name,
        year_range=(start_year, end_year),
        horizon_metrics=hm,
        rank_metrics=rm,
        dynasty_metrics=dm,
        aggregate_by_bucket=bucket_agg,
    )
    return detail, dynasty_wide, bundle_metrics


def run_baseline_reference(
    bundle: EvalDataBundle,
    start_year: int,
    end_year: int,
) -> tuple[pd.DataFrame, MetricsBundle]:
    """SPS-only reference using same runner."""
    from src.models.eval.config import ProjectionConfig

    cfg = ProjectionConfig(name="sps-baseline", layer_mode="sps-only")
    detail, _, metrics = run_backtest(cfg, bundle, start_year, end_year, split_name="reference")
    return detail, metrics