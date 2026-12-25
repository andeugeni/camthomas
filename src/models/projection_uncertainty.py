"""
Empirical projection uncertainty from backtest_aggregate.csv (fantasy pts/g RMSE).

Used for ±σ bands that widen by forecast horizon and vary by player age bucket.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
AGG_PATH = ROOT / "data" / "processed" / "backtest_aggregate.csv"

# UI model id -> backtest method name
METHOD_MAP = {
    "sps": "SPS",
    "camthomas": "camthomas-linear",
}

# Two-sided normal interval: ~90% coverage (±1.645σ)
Z_SIGMA = 1.645


def age_bucket(age: float) -> str:
    a = int(round(age))
    if a <= 23:
        return "<=23"
    if a <= 27:
        return "24-27"
    if a <= 31:
        return "28-31"
    if a <= 35:
        return "32-35"
    return "36+"


def load_rmse_table(path: Path = AGG_PATH) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing {path} — run backtest or ship aggregate CSV.")
    df = pd.read_csv(path)
    return df[df["method"].isin(METHOD_MAP.values())].copy()


def rmse_lookup(
    table: pd.DataFrame,
    method: str,
    horizon: int,
    age: float,
) -> float:
    bucket = age_bucket(age)
    row = table[
        (table["method"] == method)
        & (table["horizon"] == horizon)
        & (table["age_bucket"] == bucket)
    ]
    if not row.empty:
        return float(row.iloc[0]["rmse"])

    # Pool within horizon + method if bucket thin (e.g. 36+ at y5)
    pool = table[(table["method"] == method) & (table["horizon"] == horizon)]
    if not pool.empty:
        return float(pool["rmse"].mean())
    pool = table[table["method"] == method]
    return float(pool["rmse"].mean()) if not pool.empty else 5.0


def fantasy_pts_band(
    center: float,
    method_key: str,
    horizon: int,
    age: float,
    table: pd.DataFrame | None = None,
    z: float = Z_SIGMA,
) -> tuple[float, float, float]:
    """Return (lo, hi, sigma) for fantasy pts/g."""
    if center <= 0 or pd.isna(center):
        return (float("nan"), float("nan"), float("nan"))
    method = METHOD_MAP.get(method_key, "SPS")
    if table is None:
        table = load_rmse_table()
    sigma = rmse_lookup(table, method, horizon, age) * z
    return (center - sigma, center + sigma, sigma)


def export_uncertainty_json(out_path: Path) -> Path:
    table = load_rmse_table()
    methods: dict[str, dict[str, dict[str, float]]] = {}
    for method in METHOD_MAP.values():
        sub = table[table["method"] == method]
        horizons: dict[str, dict[str, float]] = {}
        for h in range(1, 6):
            hrows = sub[sub["horizon"] == h]
            horizons[str(h)] = {
                str(r.age_bucket): float(r.rmse)
                for r in hrows.itertuples()
            }
            if horizons[str(h)]:
                horizons[str(h)]["_pool"] = float(hrows["rmse"].mean())
        # reverse map to ui keys
        ui_key = next(k for k, v in METHOD_MAP.items() if v == method)
        methods[ui_key] = horizons

    payload = {
        "zSigma": Z_SIGMA,
        "description": "RMSE of per-game fantasy pts from historical backtest; band = center ± zSigma × RMSE (~90% interval)",
        "ageBuckets": ["<=23", "24-27", "28-31", "32-35", "36+"],
        "methods": methods,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(payload, f, indent=2)
    return out_path