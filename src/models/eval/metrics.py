"""Point, rank, and dynasty-scored metrics for backtests."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.models.eval.constants import FUTURE_YEARS


def age_bucket_label(age: float) -> str:
    a = int(round(age)) if not np.isnan(age) else -1
    if a <= 23:
        return "<=23"
    if a <= 27:
        return "24-27"
    if a <= 31:
        return "28-31"
    if a <= 35:
        return "32-35"
    return "36+"


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 2:
        return float("nan")
    rx = pd.Series(x).rank(method="average").to_numpy()
    ry = pd.Series(y).rank(method="average").to_numpy()
    d = rx - ry
    n = len(x)
    return float(1.0 - 6.0 * np.sum(d ** 2) / (n * (n ** 2 - 1)))


def top_k_set(scores: pd.Series, k: int) -> set:
    return set(scores.nlargest(k).index)


def top_k_precision_recall(
    pred: pd.Series,
    actual: pd.Series,
    k: int = 100,
) -> tuple[float, float]:
    common = pred.index.intersection(actual.index)
    if len(common) < k:
        k = max(1, len(common) // 2)
    pred_c = pred.loc[common]
    act_c = actual.loc[common]
    pred_top = top_k_set(pred_c, k)
    act_top = top_k_set(act_c, k)
    if len(pred_top) == 0:
        return float("nan"), float("nan")
    prec = len(pred_top & act_top) / len(pred_top)
    rec = len(pred_top & act_top) / len(act_top) if act_top else float("nan")
    return float(prec), float(rec)


def discounted_value(row: pd.Series, gamma: float, pred_prefix: str = "pred_fpts") -> float:
    total = 0.0
    for h in range(1, FUTURE_YEARS + 1):
        col = f"{pred_prefix}_y{h}"
        v = row.get(col, np.nan)
        if pd.isna(v):
            continue
        total += (gamma ** (h - 1)) * float(v)
    return total


@dataclass
class HorizonMetrics:
    horizon: int
    n: int
    rmse: float
    mae: float
    bias: float
    spearman: float = float("nan")


@dataclass
class SnapshotRankMetrics:
    snapshot_year: int
    horizon: int
    top_k: int
    top_k_precision: float
    top_k_recall: float
    mean_rank_error_top_k: float
    spearman: float


@dataclass
class DynastyMetrics:
    snapshot_year: int
    gamma: float
    spearman: float
    top_k_precision: float
    top_k_recall: float
    young_spearman: float  # snapshot_age <= 25


@dataclass
class MetricsBundle:
    config_name: str
    split_name: str
    year_range: tuple[int, int]
    horizon_metrics: list[HorizonMetrics] = field(default_factory=list)
    rank_metrics: list[SnapshotRankMetrics] = field(default_factory=list)
    dynasty_metrics: list[DynastyMetrics] = field(default_factory=list)
    aggregate_by_bucket: pd.DataFrame | None = None


def compute_point_metrics(detail: pd.DataFrame) -> list[HorizonMetrics]:
    rows: list[HorizonMetrics] = []
    for h, grp in detail.groupby("horizon"):
        err = grp["error"].dropna()
        if len(err) < 5:
            continue
        pred = grp.loc[err.index, "pred"]
        act = grp.loc[err.index, "actual"]
        rows.append(
            HorizonMetrics(
                horizon=int(h),
                n=len(err),
                rmse=float(np.sqrt(np.mean(err ** 2))),
                mae=float(np.mean(np.abs(err))),
                bias=float(np.mean(err)),
                spearman=spearman(pred.to_numpy(), act.to_numpy()),
            )
        )
    return sorted(rows, key=lambda r: r.horizon)


def compute_rank_metrics(
    detail: pd.DataFrame,
    top_k: int = 100,
) -> list[SnapshotRankMetrics]:
    out: list[SnapshotRankMetrics] = []
    for (yr, h), grp in detail.groupby(["snapshot_year", "horizon"]):
        if h != 1:
            continue
        sub = grp.dropna(subset=["pred", "actual"])
        if len(sub) < top_k:
            continue
        pred_s = sub.set_index("player_id")["pred"]
        act_s = sub.set_index("player_id")["actual"]
        prec, rec = top_k_precision_recall(pred_s, act_s, top_k)

        act_ranks = act_s.rank(ascending=False, method="min")
        pred_ranks = pred_s.rank(ascending=False, method="min")
        act_top_ids = top_k_set(act_s, top_k)
        rank_errors = [abs(pred_ranks[i] - act_ranks[i]) for i in act_top_ids if i in pred_ranks.index]
        mre = float(np.mean(rank_errors)) if rank_errors else float("nan")

        out.append(
            SnapshotRankMetrics(
                snapshot_year=int(yr),
                horizon=int(h),
                top_k=top_k,
                top_k_precision=prec,
                top_k_recall=rec,
                mean_rank_error_top_k=mre,
                spearman=spearman(pred_s.to_numpy(), act_s.to_numpy()),
            )
        )
    return out


def compute_dynasty_metrics(
    wide: pd.DataFrame,
    gammas: list[float],
    top_k: int = 100,
    young_max_age: float = 25.0,
) -> list[DynastyMetrics]:
    """wide: one row per (player, snapshot_year) with pred_fpts_y1..y5 and actual_fpts_y1..y5."""
    results: list[DynastyMetrics] = []
    if wide.empty:
        return results

    for gamma in gammas:
        w = wide.copy()
        w["pred_dyn"] = w.apply(lambda r: discounted_value(r, gamma, "pred_fpts"), axis=1)
        w["actual_dyn"] = w.apply(
            lambda r: discounted_value(r, gamma, "actual_fpts"), axis=1
        )

        for yr, grp in w.groupby("snapshot_year"):
            sub = grp.dropna(subset=["pred_dyn", "actual_dyn"])
            if len(sub) < top_k:
                continue
            pred_s = sub.set_index("player_id")["pred_dyn"]
            act_s = sub.set_index("player_id")["actual_dyn"]
            prec, rec = top_k_precision_recall(pred_s, act_s, top_k)

            young = sub[sub["snapshot_age"] <= young_max_age]
            young_sp = float("nan")
            if len(young) >= 30:
                young_sp = spearman(young["pred_dyn"].to_numpy(), young["actual_dyn"].to_numpy())

            results.append(
                DynastyMetrics(
                    snapshot_year=int(yr),
                    gamma=gamma,
                    spearman=spearman(pred_s.to_numpy(), act_s.to_numpy()),
                    top_k_precision=prec,
                    top_k_recall=rec,
                    young_spearman=young_sp,
                )
            )
    return results


def summarize_horizons(hm: list[HorizonMetrics]) -> dict[str, float]:
    if not hm:
        return {}
    n = sum(m.n for m in hm)
    rmse = float(np.sqrt(sum(m.rmse**2 * m.n for m in hm) / n)) if n else float("nan")
    mae = float(sum(m.mae * m.n for m in hm) / n) if n else float("nan")
    bias = float(sum(m.bias * m.n for m in hm) / n) if n else float("nan")
    y1 = next((m for m in hm if m.horizon == 1), None)
    return {
        "n_total": float(n),
        "rmse_weighted": rmse,
        "mae_weighted": mae,
        "bias_weighted": bias,
        "y1_rmse": y1.rmse if y1 else float("nan"),
        "y1_spearman": y1.spearman if y1 else float("nan"),
    }


def summarize_ranks(rm: list[SnapshotRankMetrics]) -> dict[str, float]:
    if not rm:
        return {}
    return {
        "y1_top100_precision_mean": float(np.nanmean([r.top_k_precision for r in rm])),
        "y1_top100_recall_mean": float(np.nanmean([r.top_k_recall for r in rm])),
        "y1_mean_rank_error_top100_mean": float(np.nanmean([r.mean_rank_error_top_k for r in rm])),
        "y1_spearman_mean": float(np.nanmean([r.spearman for r in rm])),
    }


def summarize_dynasty(dm: list[DynastyMetrics], gamma: float) -> dict[str, float]:
    sub = [d for d in dm if abs(d.gamma - gamma) < 1e-9]
    if not sub:
        return {}
    return {
        f"dynasty_gamma_{gamma}_spearman_mean": float(np.nanmean([d.spearman for d in sub])),
        f"dynasty_gamma_{gamma}_top100_precision_mean": float(np.nanmean([d.top_k_precision for d in sub])),
        f"dynasty_gamma_{gamma}_young_spearman_mean": float(np.nanmean([d.young_spearman for d in sub])),
    }


def metrics_bundle_to_frame(bundles: list[MetricsBundle]) -> pd.DataFrame:
    rows = []
    for b in bundles:
        row = {
            "config_name": b.config_name,
            "split_name": b.split_name,
            "year_start": b.year_range[0],
            "year_end": b.year_range[1],
        }
        row.update(summarize_horizons(b.horizon_metrics))
        row.update(summarize_ranks(b.rank_metrics))
        for gamma in sorted({d.gamma for d in b.dynasty_metrics}):
            row.update(summarize_dynasty(b.dynasty_metrics, gamma))
        rows.append(row)
    return pd.DataFrame(rows)