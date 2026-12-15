"""
CAMTHOMAS modeling + backtesting suite.

Configurable walk-forward evaluation across SPS baseline, similarity engines,
and CARMELO-style adjustment (v2 knobs: shrinkage, comp eligibility, caps).
"""

from src.models.eval.config import ProjectionConfig, load_config, load_search_grid, load_splits

__all__ = [
    "ProjectionConfig",
    "load_config",
    "load_search_grid",
    "load_splits",
]