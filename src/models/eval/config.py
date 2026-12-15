"""Projection / adjustment configuration (v1 production + v2 search space)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any, Literal

from src.models.eval.constants import (
    AGE_WINDOW_DEFAULT,
    COMP_LOOKBACK_DEFAULT,
    FUTURE_YEARS,
    MIN_G_DEFAULT,
    MIN_SIM_DEFAULT,
)

SimilarityFamily = Literal["camthomas-global", "f538-pool"]
Weighting = Literal["linear", "squared"]
LayerMode = Literal["sps-only", "full"]


@dataclass
class ProjectionConfig:
    """
    Single eval / production candidate.

    layer_mode:
      sps-only — baseline only (no comp adjustment)
      full     — SPS + similarity adjustment per other fields
  """

    name: str = "v1-production"
    layer_mode: LayerMode = "full"
    similarity: SimilarityFamily = "camthomas-global"
    weighting: Weighting = "squared"
    min_similarity: float = MIN_SIM_DEFAULT
    age_window: int = AGE_WINDOW_DEFAULT
    comp_lookback: int = COMP_LOOKBACK_DEFAULT
  # Minimum games for a comp's actual at horizon i to contribute delta
    comp_min_games: int = 0
  # Per-horizon multiplier on applied adjustment (index 0 = y1)
    horizon_lambdas: list[float] = field(
        default_factory=lambda: [1.0] * FUTURE_YEARS
    )
  # Cap |applied delta| per horizon (None = no cap)
    max_delta_per_horizon: list[float | None] = field(
        default_factory=lambda: [None] * FUTURE_YEARS
    )
  # Eligible pool: min games in actual season at evaluated horizon
    eval_min_games: int = MIN_G_DEFAULT
  # Dynasty discounted-rank metric (gamma not tuned — fixed reporting values)
    dynasty_gammas: list[float] = field(default_factory=lambda: [0.95, 0.97])

    def __post_init__(self) -> None:
        if len(self.horizon_lambdas) != FUTURE_YEARS:
            raise ValueError(f"horizon_lambdas must have length {FUTURE_YEARS}")
        if len(self.max_delta_per_horizon) != FUTURE_YEARS:
            raise ValueError(f"max_delta_per_horizon must have length {FUTURE_YEARS}")

    def lambda_for(self, horizon: int) -> float:
        return float(self.horizon_lambdas[horizon - 1])

    def max_delta_for(self, horizon: int) -> float | None:
        return self.max_delta_per_horizon[horizon - 1]

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "layer_mode": self.layer_mode,
            "similarity": self.similarity,
            "weighting": self.weighting,
            "min_similarity": self.min_similarity,
            "age_window": self.age_window,
            "comp_lookback": self.comp_lookback,
            "comp_min_games": self.comp_min_games,
            "horizon_lambdas": list(self.horizon_lambdas),
            "max_delta_per_horizon": list(self.max_delta_per_horizon),
            "eval_min_games": self.eval_min_games,
            "dynasty_gammas": list(self.dynasty_gammas),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProjectionConfig:
        known = {f.name for f in fields(cls)}
        kwargs = {k: v for k, v in data.items() if k in known}
        return cls(**kwargs)


def load_config(path: str | Path) -> ProjectionConfig:
    data = json.loads(Path(path).read_text())
    return ProjectionConfig.from_dict(data)


@dataclass
class YearSplits:
    """Walk-forward splits for config selection (inclusive years)."""

    train: tuple[int, int]
    validate: tuple[int, int]
    test: tuple[int, int]
    description: str = ""

    def ranges(self) -> dict[str, tuple[int, int]]:
        return {"train": self.train, "validate": self.validate, "test": self.test}


def load_splits(path: str | Path) -> YearSplits:
    data = json.loads(Path(path).read_text())
    return YearSplits(
        train=(int(data["train"][0]), int(data["train"][1])),
        validate=(int(data["validate"][0]), int(data["validate"][1])),
        test=(int(data["test"][0]), int(data["test"][1])),
        description=data.get("description", ""),
    )


@dataclass
class SearchGrid:
    """Cartesian grid over config knobs (names auto-generated)."""

    base: dict[str, Any]
    grid: dict[str, list[Any]]
    constraints: dict[str, Any] = field(default_factory=dict)

    def expand(self) -> list[ProjectionConfig]:
        keys = list(self.grid.keys())
        if not keys:
            return [ProjectionConfig.from_dict({**self.base, "name": self.base.get("name", "base")})]

        combos: list[dict[str, Any]] = [{}]
        for key in keys:
            next_combos: list[dict[str, Any]] = []
            for partial in combos:
                for val in self.grid[key]:
                    row = {**partial, key: val}
                    next_combos.append(row)
            combos = next_combos

        configs: list[ProjectionConfig] = []
        for partial in combos:
            merged = {**self.base, **partial}
            slug_parts = [str(partial[k]) for k in keys]
            merged.setdefault("name", "_".join(slug_parts))
            cfg = ProjectionConfig.from_dict(merged)
            if self._passes_constraints(cfg):
                configs.append(cfg)
        return configs

    def _passes_constraints(self, cfg: ProjectionConfig) -> bool:
        c = self.constraints
        if cfg.layer_mode == "sps-only":
            return True
        if c.get("require_nonincreasing_lambdas"):
            lam = cfg.horizon_lambdas
            if any(lam[i] < lam[i + 1] for i in range(len(lam) - 1)):
                return False
        if c.get("max_lambda_spread") is not None:
            spread = max(cfg.horizon_lambdas) - min(cfg.horizon_lambdas)
            if spread > float(c["max_lambda_spread"]):
                return False
        return True


def load_search_grid(path: str | Path) -> SearchGrid:
    data = json.loads(Path(path).read_text())
    return SearchGrid(
        base=data.get("base", {}),
        grid=data.get("grid", {}),
        constraints=data.get("constraints", {}),
    )


def geometric_lambdas(rate: float, horizons: int = FUTURE_YEARS) -> list[float]:
    """λ_i = rate^(i-1) for i = 1..horizons."""
    return [float(rate ** i) for i in range(horizons)]