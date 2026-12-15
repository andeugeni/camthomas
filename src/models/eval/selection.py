"""Config search, constraints vs SPS baseline, and v2 candidate selection."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

from src.models.eval.config import ProjectionConfig, SearchGrid, YearSplits, load_search_grid, load_splits
from src.models.eval.datasets import EvalDataBundle
from src.models.eval.metrics import metrics_bundle_to_frame, summarize_horizons, summarize_ranks
from src.models.eval.progress import ProgressTracker, count_snapshot_years, estimate_search_steps
from src.models.eval.runner import run_backtest

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3]
EVAL_DIR = ROOT / "data" / "eval"


from dataclasses import dataclass


@dataclass
class SelectionConstraints:
    max_y1_rmse_vs_sps: float = 0.15
    require_validate_and_train_improve_rank: bool = False
    min_y1_top100_precision_gain_validate: float = 0.0


def score_for_selection(summary_row: pd.Series) -> float:
    """
    Higher is better. Rank-first with RMSE guard implicit via filter step.
    """
    prec = summary_row.get("y1_top100_precision_mean", float("nan"))
    spearman = summary_row.get("y1_spearman_mean", float("nan"))
    dynasty = summary_row.get("dynasty_gamma_0.97_spearman_mean", float("nan"))
    rmse = summary_row.get("y1_rmse", float("nan"))

    parts = []
    for v, w in [(prec, 40.0), (spearman, 30.0), (dynasty, 20.0)]:
        if pd.notna(v):
            parts.append(w * float(v))
    if pd.notna(rmse):
        parts.append(-2.0 * float(rmse))
    return sum(parts) if parts else float("-inf")


def compare_to_sps(
    candidate_y1_rmse: float,
    sps_y1_rmse: float,
    max_delta: float,
) -> bool:
    if pd.isna(candidate_y1_rmse) or pd.isna(sps_y1_rmse):
        return False
    return candidate_y1_rmse <= sps_y1_rmse + max_delta


def run_search(
    grid: SearchGrid,
    splits: YearSplits,
    bundle: EvalDataBundle | None = None,
    top_k: int = 100,
    out_dir: Path | None = None,
    heartbeat_sec: float = 60.0,
    summary_sec: float = 300.0,
) -> pd.DataFrame:
    out_dir = out_dir or EVAL_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle = bundle or EvalDataBundle()

    configs = grid.expand()
    log.info("Search grid expanded to %d configs", len(configs))

    all_bundles = []
    split_ranges = {
        "train": splits.train,
        "validate": splits.validate,
        "test": splits.test,
    }

    total_steps = estimate_search_steps(len(configs), split_ranges, bundle.proj)
    tracker = ProgressTracker(
        label="eval-search",
        total_steps=total_steps,
        progress_path=out_dir / "run_progress.json",
        heartbeat_sec=heartbeat_sec,
        summary_sec=summary_sec,
    )
    tracker.start()

    try:
        sps_summaries: dict[str, float] = {}
        for split_name, (lo, hi) in split_ranges.items():
            tracker.set_task(f"SPS baseline / {split_name} ({lo}-{hi})")
            _, _, m = run_backtest(
                ProjectionConfig(name="sps-baseline", layer_mode="sps-only"),
                bundle,
                lo,
                hi,
                split_name=split_name,
                progress=tracker,
            )
            sps_summaries[split_name] = summarize_horizons(m.horizon_metrics).get(
                "y1_rmse", float("nan")
            )

        for ci, cfg in enumerate(configs, start=1):
            for split_name, (lo, hi) in split_ranges.items():
                tracker.set_task(
                    f"config {ci}/{len(configs)}: {cfg.name} on {split_name} ({lo}-{hi})"
                )
                log.info("Config %s on %s (%d-%d)", cfg.name, split_name, lo, hi)
                _, _, mb = run_backtest(
                    cfg,
                    bundle,
                    lo,
                    hi,
                    split_name=split_name,
                    top_k=top_k,
                    progress=tracker,
                )
                all_bundles.append(mb)
    except Exception as exc:
        tracker.fail(str(exc))
        raise
    else:
        tracker.stop("completed")

    summary_df = metrics_bundle_to_frame(all_bundles)
    summary_df["sps_y1_rmse_split"] = summary_df["split_name"].map(sps_summaries)
    summary_df["passes_rmse_guard"] = summary_df.apply(
        lambda r: compare_to_sps(r.get("y1_rmse"), r.get("sps_y1_rmse_split"), 0.15),
        axis=1,
    )
    summary_df["selection_score"] = summary_df.apply(score_for_selection, axis=1)

    path = out_dir / "search_summary.csv"
    summary_df.to_csv(path, index=False)
    log.info("Wrote %s", path)
    return summary_df


def pick_v2_candidate(
    summary_df: pd.DataFrame,
    split_for_pick: str = "validate",
) -> tuple[pd.Series | None, pd.DataFrame]:
    """Choose best config on validate split among those passing RMSE guard."""
    sub = summary_df[
        (summary_df["split_name"] == split_for_pick)
        & (summary_df["config_name"] != "sps-baseline")
        & (summary_df["passes_rmse_guard"])
    ].copy()
    if sub.empty:
        return None, sub
    sub = sub.sort_values("selection_score", ascending=False)
    return sub.iloc[0], sub


def export_v2_config(
    winner_row: pd.Series,
    grid_base: dict,
    configs: list[ProjectionConfig],
    out_path: Path,
) -> ProjectionConfig:
    name = winner_row["config_name"]
    cfg = next((c for c in configs if c.name == name), None)
    if cfg is None:
        raise ValueError(f"Config {name} not found in expanded grid")
    payload = {
        "version": "v2-candidate",
        "selected_from_split": winner_row.get("split_name"),
        "selection_score": float(winner_row.get("selection_score", float("nan"))),
        "metrics_snapshot": winner_row.to_dict(),
        "config": cfg.to_dict(),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2))
    log.info("Wrote v2 candidate -> %s", out_path)
    return cfg


def run_full_suite(
    config_path: Path,
    splits_path: Path,
    grid_path: Path | None,
    start_year: int | None,
    end_year: int | None,
    out_dir: Path,
    mode: str,
    heartbeat_sec: float = 60.0,
    summary_sec: float = 300.0,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    if mode == "backtest":
        from src.models.eval.config import load_config

        bundle = EvalDataBundle()
        cfg = load_config(config_path)
        lo = start_year if start_year is not None else 1990
        hi = end_year if end_year is not None else 2024
        n_years = count_snapshot_years(bundle.proj, lo, hi) or max(1, hi - lo + 1)
        tracker = ProgressTracker(
            label=f"eval-backtest:{cfg.name}",
            total_steps=n_years,
            progress_path=out_dir / "run_progress.json",
            heartbeat_sec=heartbeat_sec,
            summary_sec=summary_sec,
        )
        tracker.start()
        try:
            tracker.set_task(f"backtest {lo}-{hi}")
            detail, dynasty, mb = run_backtest(
                cfg, bundle, lo, hi, split_name="full", progress=tracker, progress_step_on_complete=False
            )
        except Exception as exc:
            tracker.fail(str(exc))
            raise
        else:
            tracker.stop("completed")
        detail.to_csv(out_dir / f"detail_{cfg.name}.csv", index=False)
        dynasty.to_csv(out_dir / f"dynasty_wide_{cfg.name}.csv", index=False)
        frame = metrics_bundle_to_frame([mb])
        frame.to_csv(out_dir / f"metrics_{cfg.name}.csv", index=False)
        if mb.aggregate_by_bucket is not None:
            mb.aggregate_by_bucket.to_csv(out_dir / f"buckets_{cfg.name}.csv", index=False)
        return

    if mode == "search":
        if grid_path is None:
            raise ValueError("--grid required for search mode")
        grid = load_search_grid(grid_path)
        splits = load_splits(splits_path)
        summary = run_search(
            grid,
            splits,
            bundle=None,
            out_dir=out_dir,
            heartbeat_sec=heartbeat_sec,
            summary_sec=summary_sec,
        )
        configs = grid.expand()
        winner, ranked = pick_v2_candidate(summary)
        if winner is not None:
            export_v2_config(
                winner,
                grid.base,
                configs,
                out_dir / "projection_v2_candidate.json",
            )
            ranked.head(20).to_csv(out_dir / "search_leaderboard_validate.csv", index=False)
        return

    if mode == "compare-v1":
        from src.models.eval.config import load_config

        bundle = EvalDataBundle()
        splits = load_splits(splits_path)
        v1 = load_config(config_path)
        ranges = splits.ranges()
        total_steps = len(ranges) * 2
        tracker = ProgressTracker(
            label="eval-compare-v1",
            total_steps=total_steps,
            progress_path=out_dir / "run_progress.json",
            heartbeat_sec=heartbeat_sec,
            summary_sec=summary_sec,
        )
        tracker.start()
        rows = []
        try:
            for split_name, (lo, hi) in ranges.items():
                for cfg in [
                    ProjectionConfig(name="sps-baseline", layer_mode="sps-only"),
                    v1,
                ]:
                    tracker.set_task(f"{cfg.name} / {split_name} ({lo}-{hi})")
                    _, _, mb = run_backtest(
                        cfg, bundle, lo, hi, split_name=split_name, progress=tracker
                    )
                    rows.append(mb)
        except Exception as exc:
            tracker.fail(str(exc))
            raise
        else:
            tracker.stop("completed")
        frame = metrics_bundle_to_frame(rows)
        frame.to_csv(out_dir / "compare_v1_report.csv", index=False)
        return

    raise ValueError(f"Unknown mode: {mode}")