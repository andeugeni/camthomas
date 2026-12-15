"""Load historical tables, features, and SPS comp deltas."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from src.models.eval.constants import (
    FEAT_COLS,
    FANTASY_WEIGHTS,
    FUTURE_YEARS,
    SPS_STATS,
    WEIGHT_ARR,
)

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3]
PROCESSED_DIR = ROOT / "data" / "processed"
RAW_DIR = ROOT / "data" / "raw"


def _encode_pos(pos_str) -> float:
    _map = {
        "PG": 1.0, "SG": 2.0, "SF": 3.0, "PF": 4.0, "C": 5.0,
        "G": 1.5, "G-F": 2.5, "F-G": 2.5, "F": 3.5, "F-C": 4.5, "C-F": 4.5,
    }
    if pd.isna(pos_str) or str(pos_str).strip() == "":
        return 3.0
    return float(np.mean([_map.get(p.strip(), 3.0) for p in str(pos_str).split("-")]))


def _log_draft_pick(pick) -> float:
    if pd.isna(pick) or pick == 0:
        return np.log(90)
    return np.log(max(float(pick), 1.0))


def load_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    proj_path = PROCESSED_DIR / "historical_sps_projections.csv"
    actual_path = PROCESSED_DIR / "historical_actuals.csv"
    if not proj_path.exists() or not actual_path.exists():
        raise RuntimeError(
            "Missing historical tables — run: python -m src.data.pipeline "
            "(or `make historical`)"
        )
    proj = pd.read_csv(proj_path)
    actual = pd.read_csv(actual_path)
    proj["player_id"] = proj["player_id"].astype(str).str.strip()
    actual["player_id"] = actual["player_id"].astype(str).str.strip()
    return proj, actual


def load_feature_matrix() -> pd.DataFrame:
    frames = []
    for p in sorted(RAW_DIR.glob("player_totals_*.csv")):
        year = int(p.stem.split("_")[-1])
        df = pd.read_csv(p)
        df["season"] = year
        frames.append(df)
    if not frames:
        raise RuntimeError(f"No player_totals_*.csv in {RAW_DIR}")

    totals = pd.concat(frames, ignore_index=True)
    totals["age"] = pd.to_numeric(totals["age"], errors="coerce")
    totals["season"] = pd.to_numeric(totals["season"], errors="coerce").astype(int)
    totals["player_id"] = totals["player_id"].astype(str).str.strip()

    g = totals["g"].replace(0, np.nan)
    totals["mpg"] = totals["mp"] / g
    totals["career_mp"] = totals.groupby("player_id")["mp"].cumsum()

    if "x3pa" in totals.columns and "fga" in totals.columns:
        lg = totals.groupby("season")[["x3pa", "fga"]].sum()
        lg["lg_x3p_freq"] = lg["x3pa"] / lg["fga"].replace(0, np.nan)
        totals = totals.join(lg["lg_x3p_freq"], on="season")
        totals["x3p_freq"] = totals["x3pa"] / totals["fga"].replace(0, np.nan)
        totals["x3p_freq_adj"] = totals["x3p_freq"] - totals["lg_x3p_freq"]
    else:
        totals["x3p_freq_adj"] = 0.0

    totals["ft_freq"] = (
        totals["fta"] / totals["fga"].replace(0, np.nan)
        if "fta" in totals.columns and "fga" in totals.columns
        else 0.0
    )

    adv_frames = []
    for p in sorted(RAW_DIR.glob("player_advanced_*.csv")):
        year = int(p.stem.split("_")[-1])
        df = pd.read_csv(p)
        df["season"] = year
        adv_frames.append(df)
    if adv_frames:
        adv = pd.concat(adv_frames, ignore_index=True)
        adv["player_id"] = adv["player_id"].astype(str).str.strip()
        adv_cols = ["player_id", "season"] + [
            c for c in [
                "bpm", "dbpm", "ts_pct", "usg_pct", "ast_pct",
                "tov_pct", "trb_pct", "blk_pct", "stl_pct", "ft_pct",
            ]
            if c in adv.columns
        ]
        totals = totals.merge(
            adv[adv_cols].drop_duplicates(["player_id", "season"]),
            on=["player_id", "season"],
            how="left",
        )

    bio_path = RAW_DIR / "player_bio.csv"
    if bio_path.exists():
        bio = pd.read_csv(bio_path)
        bio["player_id"] = bio["player_id"].astype(str).str.strip()
        bio_cols = ["player_id"] + [c for c in ["height_in", "weight_lb", "pos"] if c in bio.columns]
        totals = totals.merge(bio[bio_cols].drop_duplicates("player_id"), on="player_id", how="left")

    for name in ["draft_positions.csv", "player_draft.csv"]:
        dp = RAW_DIR / name
        if dp.exists():
            draft = pd.read_csv(dp)
            draft["player_id"] = draft["player_id"].astype(str).str.strip()
            totals = totals.merge(
                draft[["player_id", "draft_pick"]].drop_duplicates("player_id"),
                on="player_id",
                how="left",
            )
            break

    totals["pos_numeric"] = totals["pos"].apply(_encode_pos) if "pos" in totals.columns else 3.0
    totals["log_draft_pick"] = (
        totals["draft_pick"].apply(_log_draft_pick) if "draft_pick" in totals.columns else np.log(90)
    )

    for col in FEAT_COLS:
        if col not in totals.columns:
            totals[col] = 0.0

    return totals.fillna(0.0)


def build_global_vectors(feat_df: pd.DataFrame) -> tuple[np.ndarray, pd.DataFrame]:
    feat_df = feat_df.sort_values(["player_id", "season"]).reset_index(drop=True)
    raw = feat_df[FEAT_COLS].to_numpy(dtype=float)
    scaler = StandardScaler()
    scaled = scaler.fit_transform(raw)
    return scaled * np.array(WEIGHT_ARR, dtype=float), feat_df


def sps_fpts_per_game(df: pd.DataFrame, horizon: int) -> pd.Series:
    mpg_col = f"mpg_y{horizon}"
    mpg = df[mpg_col].fillna(0) if mpg_col in df.columns else pd.Series(0.0, index=df.index)
    fpts = pd.Series(0.0, index=df.index)
    for stat, w in FANTASY_WEIGHTS.items():
        col = f"{stat}_y{horizon}"
        if col in df.columns:
            fpts += df[col].fillna(0) / 36.0 * mpg * w
    return fpts


def actual_fpts_per_game(df: pd.DataFrame, horizon: int) -> pd.Series:
    g_col = f"g_y{horizon}"
    g = df[g_col].replace(0, np.nan) if g_col in df.columns else pd.Series(np.nan, index=df.index)
    fpts = pd.Series(0.0, index=df.index)
    for stat, w in FANTASY_WEIGHTS.items():
        col = f"{stat}_y{horizon}"
        if col in df.columns:
            fpts += df[col].fillna(0) * w
    return fpts / g


def compute_all_deltas(
    proj: pd.DataFrame,
    actual: pd.DataFrame,
    comp_min_games: int = 0,
) -> pd.DataFrame:
    """
    Baseline-relative fantasy deltas per snapshot and horizon.

    If comp_min_games > 0, delta_y{i} is NaN when the comp played fewer games
    in that forward season.
    """
    merge_keys = ["player_id", "snapshot_year"]
    proj_cols = merge_keys + ["player", "snapshot_age"] + (
        [f"{s}_y{i}" for s in SPS_STATS for i in range(1, FUTURE_YEARS + 1)]
        + [f"mpg_y{i}" for i in range(1, FUTURE_YEARS + 1)]
    )
    actual_cols = merge_keys + (
        [f"{s}_y{i}" for s in SPS_STATS for i in range(1, FUTURE_YEARS + 1)]
        + [f"g_y{i}" for i in range(1, FUTURE_YEARS + 1)]
    )

    merged = proj[[c for c in proj_cols if c in proj.columns]].merge(
        actual[[c for c in actual_cols if c in actual.columns]],
        on=merge_keys,
        suffixes=("_proj", "_actual"),
        how="inner",
    )

    for i in range(1, FUTURE_YEARS + 1):
        mpg_col = f"mpg_y{i}_proj" if f"mpg_y{i}_proj" in merged.columns else f"mpg_y{i}"
        mpg_proj = merged[mpg_col].fillna(0)

        sps_fpts = pd.Series(0.0, index=merged.index)
        for stat, w in FANTASY_WEIGHTS.items():
            col = f"{stat}_y{i}_proj" if f"{stat}_y{i}_proj" in merged.columns else f"{stat}_y{i}"
            if col in merged.columns:
                sps_fpts += merged[col].fillna(0) / 36.0 * mpg_proj * w

        g_col = f"g_y{i}_actual" if f"g_y{i}_actual" in merged.columns else f"g_y{i}"
        g = merged[g_col] if g_col in merged.columns else pd.Series(np.nan, index=merged.index)
        g_num = pd.to_numeric(g, errors="coerce")

        actual_fpts = pd.Series(0.0, index=merged.index)
        for stat, w in FANTASY_WEIGHTS.items():
            col = f"{stat}_y{i}_actual" if f"{stat}_y{i}_actual" in merged.columns else f"{stat}_y{i}"
            if col in merged.columns:
                actual_fpts += merged[col].fillna(0) * w
        actual_fpts_pg = actual_fpts / g_num.replace(0, np.nan)

        delta = actual_fpts_pg - sps_fpts
        if comp_min_games > 0:
            delta = delta.where(g_num >= comp_min_games)

        merged[f"sps_fpts_y{i}"] = sps_fpts
        merged[f"actual_fpts_y{i}"] = actual_fpts_pg
        merged[f"delta_y{i}"] = delta
        merged[f"g_y{i}"] = g_num

    keep = (
        ["player_id", "player", "snapshot_year", "snapshot_age"]
        + [f"delta_y{i}" for i in range(1, FUTURE_YEARS + 1)]
        + [f"sps_fpts_y{i}" for i in range(1, FUTURE_YEARS + 1)]
        + [f"g_y{i}" for i in range(1, FUTURE_YEARS + 1)]
    )
    return merged[[c for c in keep if c in merged.columns]].reset_index(drop=True)


class EvalDataBundle:
    """Cached inputs for repeated config runs."""

    def __init__(self, comp_min_games_for_delta_table: int = 0) -> None:
        log.info("Loading projection / actual tables...")
        self.proj, self.actual = load_tables()
        log.info("Loading feature matrix...")
        self.feat_df = load_feature_matrix()
        log.info("Building global similarity vectors...")
        self.global_vecs, self.feat_df = build_global_vectors(self.feat_df)
        log.info("Pre-computing historical SPS deltas...")
        self.hist_deltas = compute_all_deltas(
            self.proj, self.actual, comp_min_games=comp_min_games_for_delta_table
        )