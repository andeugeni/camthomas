"""Expected minutes cut for returning players.

A returning player's forecast starts at his recent minutes. It falls by
8 times the probability of an 8-minute drop. That probability depends on
his age and on whether a credible player arrived at his position. The
minutes he is expected to give up move to that arrival, and a team over
240 minutes is brought back by cutting newcomers before anyone who
returned.

The probability is fit on target seasons 1990–2015. The score is the
2016–2026 prior-year top 100, players with at least 20 games. The recent-
minutes claim on that sample misses by 2.29 minutes.

    python -m src.minutes_engine.expected_cut
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from src.minutes_engine.allocate import CAP, TEAM_MINUTES
from src.minutes_engine.backtest import _draft_table, build_preseason_rows
from src.minutes_engine.penalty_search import FIRST, HOLDOUT, LAST, OUT_DIR, _top100

DROP = 8.0
ARRIVAL_CLAIM = 12.0
AGE_CENTER = 27.0


def _credible_arrival(player: dict) -> bool:
    if player["same_team"]:
        return False
    claim = float(player["mpg_claim"])
    pick = player.get("draft_pick")
    rookie = player.get("claim_source") == "draft" and pick is not None and pick <= 30
    return claim >= ARRIVAL_CLAIM or rookie


def mark_arrivals(players: list[dict]) -> None:
    """Flag returning players who share a position with a new credible body."""
    arrivals: dict[str, list[dict]] = {}
    for player in players:
        player["arrival"] = False
        player["arrival_claim"] = 0.0
        if _credible_arrival(player):
            arrivals.setdefault(player["pos"], []).append(player)
    for player in players:
        if not player["same_team"]:
            continue
        group = arrivals.get(player["pos"], [])
        if not group:
            continue
        player["arrival"] = True
        player["arrival_claim"] = max(float(p["mpg_claim"]) for p in group)


def _features(players: list[dict]) -> np.ndarray:
    return np.array(
        [[float(p["age"]) - AGE_CENTER, 1.0 if p["arrival"] else 0.0] for p in players],
        dtype=float,
    )


def apply_expected_cuts(players: list[dict], model: LogisticRegression) -> None:
    """Recent minutes, minus 8 times the drop probability, for returners.

    The freed minutes go to the highest-claim arrival at that position,
    up to the 36-minute cap. Newcomers keep their own claim apart from
    that gift. If the team is still over 240, newcomers are cut first,
    lowest claim first. Returning players are reduced only when they
    alone are over 240.
    """
    mark_arrivals(players)
    returning = [p for p in players if p["same_team"]]
    if returning:
        prob = model.predict_proba(_features(returning))[:, 1]
    else:
        prob = np.array([])
    for player, p_drop in zip(returning, prob):
        player["drop_p"] = float(p_drop)
        player["expected_mpg"] = max(0.0, float(player["mpg_claim"]) - DROP * player["drop_p"])
    for player in players:
        if player["same_team"]:
            continue
        player["drop_p"] = 0.0
        player["expected_mpg"] = float(player["mpg_claim"])
        player["alloc"] = player["expected_mpg"]
    for player in returning:
        player["alloc"] = player["expected_mpg"]

    by_pos: dict[str, list[dict]] = {}
    for player in players:
        by_pos.setdefault(player["pos"], []).append(player)
    for group in by_pos.values():
        freed = sum(
            float(p["mpg_claim"]) - float(p["expected_mpg"])
            for p in group
            if p["same_team"]
        )
        heirs = [p for p in group if _credible_arrival(p)]
        if freed <= 1e-8 or not heirs:
            continue
        heir = max(heirs, key=lambda p: float(p["mpg_claim"]))
        gift = min(freed, max(0.0, CAP - float(heir["alloc"])))
        heir["alloc"] = float(heir["alloc"]) + gift
        heir["inherited"] = gift

    overflow = sum(float(p["alloc"]) for p in players) - TEAM_MINUTES
    if overflow <= 1e-8:
        return
    victims = sorted(
        (p for p in players if not p["same_team"] and p["alloc"] > 0),
        key=lambda p: float(p["mpg_claim"]),
    )
    for player in victims:
        take = min(float(player["alloc"]), overflow)
        player["alloc"] = float(player["alloc"]) - take
        overflow -= take
        if overflow <= 1e-8:
            return
    pool = [p for p in players if p["same_team"] and p["alloc"] > 0]
    total = sum(float(p["alloc"]) for p in pool)
    if total <= 1e-8:
        return
    factor = max(0.0, total - overflow) / total
    for player in pool:
        player["alloc"] = float(player["alloc"]) * factor


def _season_rows(target: int) -> list[dict]:
    frame = build_preseason_rows(target)
    rows = []
    for team, block in frame.groupby("team", sort=False):
        if str(team) in {"TOT", "2TM", "3TM", "nan", ""}:
            continue
        players = block.to_dict("records")
        mark_arrivals(players)
        rows.extend(players)
    return rows


def _fit(rows: list[dict]) -> LogisticRegression:
    train = [
        p for p in rows
        if p["same_team"] and float(p["g"]) >= 20 and float(p["mpg_claim"]) > 0
    ]
    x = _features(train)
    y = np.array(
        [float(p["actual_mpg"]) <= float(p["mpg_claim"]) - DROP for p in train],
        dtype=int,
    )
    model = LogisticRegression(penalty=None, solver="lbfgs", max_iter=500)
    model.fit(x, y)
    return model


def _metrics(frame: pd.DataFrame, col: str) -> dict:
    err = frame[col] - frame["actual_mpg"]
    return {
        "n": int(len(frame)),
        "mae": float(err.abs().mean()),
        "bias": float(err.mean()),
    }


def main() -> None:
    draft = _draft_table()
    draft["player_id"] = draft["player_id"].astype(str)
    train_rows: list[dict] = []
    test_rows: list[dict] = []
    for target in range(FIRST, LAST + 1):
        rows = _season_rows(target)
        top = _top100(target, draft)
        print(f"prepared {target}  rows {len(rows)}", flush=True)
        if target < HOLDOUT:
            train_rows.extend(rows)
            continue
        model_ready = rows  # marked; model fit after the loop
        for player in rows:
            player["target"] = target
            player["top100"] = player["player_id"] in top
        test_rows.extend(rows)

    model = _fit(train_rows)
    intercept, age_coef, arrival_coef = model.intercept_[0], *model.coef_[0]
    print(
        f"\nP(drop of {DROP:.0f}+)  intercept {intercept:.3f}  "
        f"age {age_coef:.3f}  same-position arrival {arrival_coef:.3f}"
    )

    # Apply on the training rows only to report the in-sample drop rate.
    train_ret = [p for p in train_rows if p["same_team"] and float(p["g"]) >= 20]
    train_p = model.predict_proba(_features(train_ret))[:, 1]
    train_y = np.array(
        [float(p["actual_mpg"]) <= float(p["mpg_claim"]) - DROP for p in train_ret]
    )
    print(
        f"train returners n={len(train_ret)}  drop rate {train_y.mean():.3f}  "
        f"mean predicted {train_p.mean():.3f}"
    )

    scored = []
    by_target: dict[int, list[dict]] = {}
    for player in test_rows:
        by_target.setdefault(player["target"], []).append(player)
    for target, rows in by_target.items():
        by_team: dict[str, list[dict]] = {}
        for player in rows:
            by_team.setdefault(player["team"], []).append(player)
        for players in by_team.values():
            apply_expected_cuts(players, model)
            for player in players:
                if not (player["top100"] and float(player["g"]) >= 20):
                    continue
                scored.append({
                    "target": target,
                    "player_id": player["player_id"],
                    "player": player["player"],
                    "team": player["team"],
                    "pos": player["pos"],
                    "age": player["age"],
                    "same_team": player["same_team"],
                    "arrival": player["arrival"],
                    "drop_p": player["drop_p"],
                    "actual_mpg": player["actual_mpg"],
                    "claim": player["mpg_claim"],
                    "expected": player["expected_mpg"],
                    "reconciled": player["alloc"],
                })

    out = pd.DataFrame(scored)
    print(f"\n2016–2026 top 100, g>=20  n={len(out)}")
    for label, col in (
        ("No calculation", "claim"),
        ("Expected cut", "expected"),
        ("Expected cut, reconciled", "reconciled"),
    ):
        block = _metrics(out, col)
        print(f"  {label:28} MAE {block['mae']:.3f}  bias {block['bias']:+.3f}")

    arrived = out[out["arrival"]]
    older = out[out["age"] >= 32]
    print("\nwhere the cut can fire")
    for label, block in (("same-position arrival", arrived), ("age 32 or older", older)):
        if len(block) < 3:
            continue
        print(
            f"  {label:28} n={len(block):4}  "
            f"claim { _metrics(block, 'claim')['mae']:.3f}  "
            f"expected {_metrics(block, 'expected')['mae']:.3f}  "
            f"reconciled {_metrics(block, 'reconciled')['mae']:.3f}  "
            f"mean p {block['drop_p'].mean():.3f}"
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / "expected_cut_2016_2026.csv"
    out.to_csv(path, index=False)
    print("wrote", path)


if __name__ == "__main__":
    main()
