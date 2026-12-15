"""Similarity engines (camthomas-global, FiveThirtyEight pool-relative)."""

from __future__ import annotations

import numpy as np

from src.models.eval.constants import WEIGHT_PROPS


def pool_median_k(vectors: np.ndarray, sample_n: int = 400, seed: int = 42) -> float:
    n = len(vectors)
    if n < 2:
        return 1.0
    rng = np.random.default_rng(seed)
    idx = rng.choice(n, size=min(n, sample_n), replace=False)
    sample = vectors[idx]
    pw = sample[:, None, :] - sample[None, :, :]
    pw_dists = np.sqrt(np.sum(pw ** 2, axis=2))
    k = float(np.median(pw_dists[pw_dists > 0]))
    return k if k > 0 else 1.0


def camthomas_similarities(
    curr_vec: np.ndarray,
    comp_vecs: np.ndarray,
    comp_ages: np.ndarray,
    curr_age: float,
    age_window: int,
    min_similarity: float,
    k: float | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    age_mask = np.abs(comp_ages - curr_age) <= age_window
    if age_mask.sum() == 0:
        return np.array([]), age_mask

    pool = comp_vecs[age_mask]
    dists = np.sqrt(np.sum((curr_vec[None, :] - pool) ** 2, axis=1))
    if k is None:
        k = pool_median_k(pool)
    sims = 100.0 * np.exp(-dists / k)
    sims[sims < min_similarity] = 0.0
    return sims, age_mask


def f538_similarities(
    curr_raw: np.ndarray,
    comp_raws: np.ndarray,
    comp_ages: np.ndarray,
    curr_age: float,
    age_window: int,
) -> tuple[np.ndarray, np.ndarray]:
    age_mask = np.abs(comp_ages - curr_age) <= age_window
    if age_mask.sum() == 0:
        return np.array([]), age_mask

    pool_raw = comp_raws[age_mask]
    combined = np.vstack([pool_raw, curr_raw[None, :]])
    mu = combined.mean(axis=0)
    std = combined.std(axis=0)
    std[std == 0] = 1.0

    z_pool = (pool_raw - mu) / std
    z_curr = (curr_raw - mu) / std
    weight_props = np.array(WEIGHT_PROPS, dtype=float)

    diff_sq = (z_curr[None, :] - z_pool) ** 2
    deviance = np.sqrt(np.sum(weight_props[None, :] * diff_sq, axis=1))
    sims = 100.0 * (1.25 - deviance) / 1.25
    sims[sims <= 0] = 0.0
    return sims, age_mask