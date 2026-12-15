"""Apply configurable CAMTHOMAS adjustment for one snapshot year."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.models.eval.config import ProjectionConfig
from src.models.eval.constants import FEAT_COLS, FUTURE_YEARS
from src.models.eval.similarity import camthomas_similarities, f538_similarities, pool_median_k


def _weighted_delta(
    sps_val: float,
    deltas: np.ndarray,
    sims: np.ndarray,
    weighting: str,
    lambda_h: float,
    max_delta: float | None,
) -> float:
    if len(sims) == 0 or np.isnan(sps_val):
        return sps_val
    w = sims ** 2 if weighting == "squared" else sims
    total_w = w.sum()
    if total_w == 0:
        return sps_val
    raw_adj = float(np.sum(w * deltas) / total_w)
    raw_adj *= lambda_h
    if max_delta is not None:
        raw_adj = float(np.clip(raw_adj, -max_delta, max_delta))
    return sps_val + raw_adj


def adjust_snapshot_year(
    test_year: int,
    snap_df: pd.DataFrame,
    hist_deltas: pd.DataFrame,
    feat_df: pd.DataFrame,
    global_vecs: np.ndarray,
    config: ProjectionConfig,
) -> pd.DataFrame:
    """
    Add columns pred_fpts_y{1..5} for the given config (SPS-only or full stack).
    """
    out = snap_df.copy().reset_index(drop=True)
    for i in range(1, FUTURE_YEARS + 1):
        out[f"pred_fpts_y{i}"] = out.get(f"sps_fpts_y{i}", np.nan)

    if config.layer_mode == "sps-only":
        return out

    eligible_year = test_year - config.comp_lookback
    hist_sub = hist_deltas[hist_deltas["snapshot_year"] <= eligible_year].copy()
    delta_cols = [f"delta_y{i}" for i in range(1, FUTURE_YEARS + 1) if f"delta_y{i}" in hist_sub.columns]
    g_cols = [f"g_y{i}" for i in range(1, FUTURE_YEARS + 1) if f"g_y{i}" in hist_sub.columns]
    hist_cols = ["player_id", "snapshot_year"] + delta_cols + g_cols
    if hist_sub.empty or not delta_cols:
        return out

    comp_feat = feat_df[feat_df["season"] <= eligible_year].merge(
        hist_sub[[c for c in hist_cols if c in hist_sub.columns]],
        left_on=["player_id", "season"],
        right_on=["player_id", "snapshot_year"],
        how="inner",
    )
    if comp_feat.empty:
        return out

    comp_global = global_vecs[comp_feat.index.to_numpy()]
    comp_raw = comp_feat[FEAT_COLS].to_numpy(dtype=float)
    comp_ages = comp_feat["age"].fillna(0).to_numpy(dtype=float)
    comp_pids = comp_feat["player_id"].to_numpy()

    delta_arrays = {
        i: comp_feat[f"delta_y{i}"].to_numpy(dtype=float)
        for i in range(1, FUTURE_YEARS + 1)
        if f"delta_y{i}" in comp_feat.columns
    }

    global_k = pool_median_k(comp_global)

    curr_feat = (
        feat_df[
            feat_df["season"].between(test_year - 3, test_year - 1)
            & feat_df["player_id"].isin(out["player_id"])
        ]
        .sort_values("season")
        .drop_duplicates("player_id", keep="last")
        .copy()
    )
    curr_feat["age_in_test"] = curr_feat["age"] + (test_year - curr_feat["season"])

    curr_global_lk: dict[str, np.ndarray] = {}
    curr_raw_lk: dict[str, np.ndarray] = {}
    curr_age_lk: dict[str, float] = {}
    for row_idx, row in curr_feat.iterrows():
        pid = row["player_id"]
        curr_global_lk[pid] = global_vecs[row_idx]
        curr_raw_lk[pid] = row[FEAT_COLS].to_numpy(dtype=float)
        curr_age_lk[pid] = float(row["age_in_test"])

    pred_cols = {i: [] for i in range(1, FUTURE_YEARS + 1)}

    for _, snap_row in out.iterrows():
        pid = snap_row["player_id"]
        curr_age = curr_age_lk.get(pid, float(snap_row.get("snapshot_age", 28)))
        sps_vals = {
            i: float(snap_row.get(f"sps_fpts_y{i}", np.nan)) for i in range(1, FUTURE_YEARS + 1)
        }
        not_self = comp_pids != pid

        if pid in curr_global_lk:
            if config.similarity == "camthomas-global":
                sims, amask = camthomas_similarities(
                    curr_global_lk[pid],
                    comp_global[not_self],
                    comp_ages[not_self],
                    curr_age,
                    config.age_window,
                    config.min_similarity,
                    k=global_k,
                )
            else:
                sims, amask = f538_similarities(
                    curr_raw_lk[pid],
                    comp_raw[not_self],
                    comp_ages[not_self],
                    curr_age,
                    config.age_window,
                )
                sims = np.where(sims < config.min_similarity, 0.0, sims)
        else:
            sims, amask = np.array([]), np.zeros(not_self.sum(), dtype=bool)

        for i in range(1, FUTURE_YEARS + 1):
            sps_val = sps_vals[i]
            if i not in delta_arrays or len(sims) == 0:
                pred_cols[i].append(sps_val)
                continue
            d_all = delta_arrays[i][not_self]
            if not amask.any() or len(sims) == 0:
                pred_cols[i].append(sps_val)
                continue
            d_sub = d_all[amask]
            sim_sub = sims
            if len(d_sub) != len(sim_sub):
                pred_cols[i].append(sps_val)
                continue
            valid = (sim_sub > 0) & ~np.isnan(d_sub)
            if config.comp_min_games > 0 and f"g_y{i}" in comp_feat.columns:
                g_all = comp_feat.iloc[np.where(not_self)[0]][f"g_y{i}"].to_numpy(dtype=float)
                g_sub = g_all[amask]
                if len(g_sub) == len(valid):
                    valid = valid & (g_sub >= config.comp_min_games)
            if valid.sum() == 0:
                pred_cols[i].append(sps_val)
            else:
                pred_cols[i].append(
                    _weighted_delta(
                        sps_val,
                        d_sub[valid],
                        sim_sub[valid],
                        config.weighting,
                        config.lambda_for(i),
                        config.max_delta_for(i),
                    )
                )

    for i in range(1, FUTURE_YEARS + 1):
        out[f"pred_fpts_y{i}"] = pred_cols[i]

    return out