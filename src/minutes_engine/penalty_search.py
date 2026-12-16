"""Search rotation-penalty settings on top-100 minutes, 1990–2026.

Each season's top 100 is the prior year's fantasy points per game, at least
20 games, leaving out that season's rookies. The score is minutes per game
played against the allocation. Settings are chosen on 1990–2015 and checked
on 2016–2026.

    python -m src.minutes_engine.penalty_search
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

from src.data.build_player_cards import _fantasy_pts_per_game
from src.minutes_engine.allocate import OUT_DIR, RAW_DIR, RotationConfig, allocate_roster
from src.minutes_engine.backtest import _draft_table, build_preseason_rows

FIRST = 1990
LAST = 2026
HOLDOUT = 2016

CURVES = {
    "mild": (0.97, 0.94, 0.85, 0.70),
    "current": (0.94, 0.88, 0.72, 0.55),
    "steep": (0.90, 0.80, 0.60, 0.40),
}
OPPORTUNITY = (0.0, 0.25, 0.50, 1.0)
BLENDS = {
    "ws": {"ws": 1.0},
    "ws48": {"ws_per48": 1.0},
    "bpm": {"bpm": 1.0},
    "ws_bpm": {"ws": 1.0, "bpm": 1.0},
    "box": {"ws": 1.0, "ws_per48": 1.0, "bpm": 1.0, "vorp": 1.0},
}


def _configs() -> list[tuple[str, RotationConfig]]:
    out = [("equal", RotationConfig(equal_scale=True))]
    for curve, keeps in CURVES.items():
        for opp in OPPORTUNITY:
            for blend, weights in BLENDS.items():
                name = f"{curve}|opp={opp:.2f}|{blend}"
                out.append((
                    name,
                    RotationConfig(
                        keep_2=keeps[0],
                        keep_3=keeps[1],
                        keep_4=keeps[2],
                        keep_rest=keeps[3],
                        opportunity=opp,
                        weights=dict(weights),
                    ),
                ))
    return out


def _top100(target: int, draft: pd.DataFrame) -> set[str]:
    path = RAW_DIR / f"player_totals_{target - 1}.csv"
    if not path.exists():
        return set()
    prior = pd.read_csv(path)
    prior["player_id"] = prior["player_id"].astype(str)
    prior["fpts"] = _fantasy_pts_per_game(prior)
    prior = prior.merge(draft[["player_id", "draft_year"]], on="player_id", how="left")
    prior = prior[(prior["g"] >= 20) & (prior["draft_year"].fillna(0).astype(int) != target - 1)]
    return set(prior.nlargest(100, "fpts")["player_id"])


def _seasons() -> list[dict]:
    draft = _draft_table()
    draft["player_id"] = draft["player_id"].astype(str)
    seasons = []
    for target in range(FIRST, LAST + 1):
        frame = build_preseason_rows(target)
        if frame.empty:
            continue
        top = _top100(target, draft)
        by_team: dict[str, list[dict]] = defaultdict(list)
        for record in frame.to_dict("records"):
            team = str(record.get("team") or "")
            if team in {"TOT", "2TM", "3TM", ""} or team == "nan":
                continue
            record["base_floor"] = float(record.get("floor") or 0.0)
            by_team[team].append(record)
        seasons.append({"year": target, "teams": by_team, "top": top})
        print(f"prepared {target}  teams {len(by_team)}  top {len(top)}", flush=True)
    return seasons


def _errors(seasons: list[dict], config: RotationConfig) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    pred = []
    actual = []
    years = []
    claim = []
    for season in seasons:
        for players in season["teams"].values():
            allocate_roster(players, config)
            for player in players:
                if player["player_id"] not in season["top"]:
                    continue
                if float(player["g"]) < 20:
                    continue
                pred.append(float(player["alloc"]))
                actual.append(float(player["actual_mpg"]))
                claim.append(float(player["mpg_claim"]))
                years.append(season["year"])
    return np.array(pred), np.array(actual), np.array(years), np.array(claim)


def _pack(name: str, pred, actual, years, claim) -> dict:
    def block(mask):
        if mask.sum() < 3:
            return {"n": int(mask.sum()), "mae": np.nan, "corr": np.nan, "claim_mae": np.nan}
        err = np.abs(pred[mask] - actual[mask])
        return {
            "n": int(mask.sum()),
            "mae": float(err.mean()),
            "corr": float(pd.Series(pred[mask]).corr(pd.Series(actual[mask]), method="spearman")),
            "claim_mae": float(np.abs(claim[mask] - actual[mask]).mean()),
        }

    full = block(np.ones(len(years), dtype=bool))
    train = block(years < HOLDOUT)
    hold = block(years >= HOLDOUT)
    return {
        "setting": name,
        "n": full["n"],
        "mae": full["mae"],
        "corr": full["corr"],
        "claim_mae": full["claim_mae"],
        "train_mae": train["mae"],
        "train_n": train["n"],
        "holdout_mae": hold["mae"],
        "holdout_corr": hold["corr"],
        "holdout_claim_mae": hold["claim_mae"],
        "holdout_n": hold["n"],
    }


def main() -> None:
    seasons = _seasons()
    rows = []
    configs = _configs()
    for i, (name, config) in enumerate(configs, start=1):
        pred, actual, years, claim = _errors(seasons, config)
        rows.append(_pack(name, pred, actual, years, claim))
        print(f"{i}/{len(configs)} {name}  holdout MAE {rows[-1]['holdout_mae']:.3f}", flush=True)
    table = pd.DataFrame(rows).sort_values(["holdout_mae", "mae"]).reset_index(drop=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / "penalty_search_1990_2026.csv"
    table.to_csv(path, index=False)
    print(table.head(12).round(3).to_string(index=False))
    print("wrote", path)


if __name__ == "__main__":
    main()
