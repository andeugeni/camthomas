"""Shared constants aligned with production models."""

from __future__ import annotations

FUTURE_YEARS = 5
MIN_G_DEFAULT = 20
AGE_WINDOW_DEFAULT = 1
MIN_SIM_DEFAULT = 45.0
COMP_LOOKBACK_DEFAULT = 4

FANTASY_WEIGHTS: dict[str, float] = {
    "x2p": 1.5,
    "x3p": 2.25,
    "ft": 0.75,
    "trb": 1.25,
    "ast": 1.5,
    "stl": 2.0,
    "blk": 2.0,
    "tov": -1.0,
}

SPS_STATS = ["x2p", "x3p", "ft", "trb", "ast", "stl", "blk", "tov"]

FEATURE_WEIGHTS: dict[str, float] = {
    "pos_numeric": 3.0,
    "height_in": 3.5,
    "weight_lb": 1.0,
    "log_draft_pick": 2.5,
    "career_mp": 1.5,
    "mpg": 3.5,
    "mp": 6.0,
    "usg_pct": 5.0,
    "ts_pct": 5.0,
    "ft_pct": 2.5,
    "ft_freq": 1.5,
    "x3p_freq_adj": 2.5,
    "ast_pct": 4.0,
    "tov_pct": 1.5,
    "trb_pct": 4.0,
    "blk_pct": 2.0,
    "stl_pct": 2.5,
    "dbpm": 2.0,
    "bpm": 5.0,
}

FEAT_COLS = list(FEATURE_WEIGHTS.keys())
WEIGHT_TOTAL = sum(FEATURE_WEIGHTS.values())
WEIGHT_PROPS = [FEATURE_WEIGHTS[c] / WEIGHT_TOTAL for c in FEAT_COLS]
WEIGHT_ARR = [FEATURE_WEIGHTS[c] for c in FEAT_COLS]

AGE_BUCKETS = [
    ("<=23", 0, 23),
    ("24-27", 24, 27),
    ("28-31", 28, 31),
    ("32-35", 32, 35),
    ("36+", 36, 99),
]

BUCKET_ORDER = ["<=23", "24-27", "28-31", "32-35", "36+"]