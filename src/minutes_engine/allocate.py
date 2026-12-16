"""Roster-level full-health minutes.

Claims are a games-weighted blend of minutes per game played, so a short
injured sample does not erase a rotation role and a missed month does not
shrink a starter to season-minutes divided by 82. Each team is then seated
inside a 240-minute budget:

  guards (PG + SG)  96
  wings  (SF + PF)  96
  bigs   (C)        48

Point guard and shooting guard share 96, and the split follows the roster.
A team can play 55 at the point and 41 at the two, and those 7 extra point
minutes are two point guards on the floor. Small forward and power forward
share 96 the same way. When one group is thin and the neighbor had real
minutes trimmed, the hole slides next door: a guard vacancy can be played
by a wing, a wing vacancy by a guard or a big, and a center vacancy by a
forward. The slide is larger when the short group has fewer real bodies.
Nobody plays over 36. Anything still left over stays unnamed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "processed" / "minutes_engine"

TEAM_MINUTES = 240.0
CAP = 36.0
MIN_ROLE = 8.0
FULL_SAMPLE_GAMES = 40.0
RECENCY = (6.0, 3.0, 1.0)

# Five slots of 48, paired so neighbors share a budget.
GROUP_BUDGET = {"G": 96.0, "W": 96.0, "B": 48.0}
# How many minutes a thin group may borrow from the neighbor, by how many
# players there already have a real claim. A full rotation only leans a little.
FLEX_BY_BODIES = {0: None, 1: 18.0, 2: 12.0, 3: 12.0}
FLEX_WHEN_STOCKED = 6.0
# The position on the giving side that actually borders the hole.
BORDER_POS = {("G", "W"): "SG", ("W", "G"): "SF", ("W", "B"): "PF", ("B", "W"): "C"}
POS_TO_GROUP = {
    "PG": "G",
    "SG": "G",
    "SF": "W",
    "PF": "W",
    "C": "B",
}
POS_LABELS = {
    "POINT GUARD": "PG",
    "SHOOTING GUARD": "SG",
    "SMALL FORWARD": "SF",
    "POWER FORWARD": "PF",
    "CENTER": "C",
    "PG": "PG",
    "SG": "SG",
    "SF": "SF",
    "PF": "PF",
    "C": "C",
}


def _pos_code(raw) -> str:
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return "SF"
    text = str(raw).strip().upper()
    if text in POS_LABELS:
        return POS_LABELS[text]
    first = text.split("|")[0].split("-")[0].strip()
    return POS_LABELS.get(first, "SF")


def _age_adjust(mpg: float, age: float) -> float:
    """Same shape as the SPS minutes nudge, applied to the healthy claim."""
    if age < 28 and mpg < 30:
        return min(mpg * (1 + (28 - age) * 0.02), CAP)
    if age > 28:
        return max(mpg * (1 + (28 - age) * 0.01), 0.0)
    return mpg


def _load_totals(season: int) -> pd.DataFrame | None:
    path = RAW_DIR / f"player_totals_{season}.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    if "mpg" not in df.columns:
        df["mpg"] = df["mp"] / df["g"].replace(0, pd.NA)
    return df


def _load_draft() -> dict[str, tuple[int, int]]:
    """player_id -> (draft_year, draft_pick)."""
    path = RAW_DIR / "draft_positions.csv"
    if not path.exists():
        return {}
    df = pd.read_csv(path)
    df = df.dropna(subset=["player_id", "draft_pick", "draft_year"])
    df = df.sort_values("draft_year").drop_duplicates("player_id", keep="last")
    return {
        str(r.player_id): (int(r.draft_year), int(r.draft_pick))
        for r in df.itertuples(index=False)
    }


def minutes_floor(
    season_rows: list,
    draft_year: int | None,
    draft_pick: int | None,
    roster_season: int,
    claim: float,
) -> float:
    """Minutes kept until the rest of the group is gone.

    A player is protected when his latest 40-game season was 28 minutes or
    more, or when he is a rookie on this roster. Lottery picks keep a larger
    floor than second-round picks. If several protected players still overflow
    the group, they are scaled together instead of one of them going to zero.
    """
    impact = 0.0
    for row in season_rows:
        if row is None:
            continue
        games = float(row["g"]) if pd.notna(row["g"]) else 0.0
        mpg = float(row["mpg"]) if pd.notna(row["mpg"]) else 0.0
        if games < 40 or mpg <= 0:
            continue
        if mpg >= 28:
            impact = min(claim, 30.0) if claim > 0 else 28.0
        break

    rookie = 0.0
    if draft_year == roster_season - 1 and draft_pick is not None:
        if draft_pick <= 5:
            rookie = min(max(claim, 24.0), 28.0)
        elif draft_pick <= 14:
            rookie = min(max(claim, 18.0), 24.0)
        elif draft_pick <= 30:
            rookie = min(max(claim, 10.0), 14.0)

    return min(max(impact, rookie), CAP)


def _claim_for_player(seasons: list[pd.Series | None], age: float) -> tuple[float, int]:
    """Games-weighted recency blend of appearance mpg, then the age nudge."""
    num = 0.0
    den = 0.0
    used = 0
    for recency, row in zip(RECENCY, seasons):
        if row is None:
            continue
        games = float(row["g"]) if pd.notna(row["g"]) else 0.0
        mpg = float(row["mpg"]) if pd.notna(row["mpg"]) else 0.0
        if games <= 0 or mpg <= 0:
            continue
        weight = recency * min(games, FULL_SAMPLE_GAMES) / FULL_SAMPLE_GAMES
        num += weight * mpg
        den += weight
        used += 1
    if den <= 0:
        return 0.0, 0
    return _age_adjust(num / den, age), used


PRIORITY_STATS = ("ws", "ws_per48", "bpm", "vorp")
_ADV_CACHE: dict[int, pd.DataFrame] = {}


@dataclass
class RotationConfig:
    """How an overflowing group keeps minutes.

    keep_2 / keep_3 / keep_4 are the share of a protected floor the 2nd, 3rd,
    and 4th options keep. The lead keeps all of his. opportunity is added to
    the within-group priority for each year under opportunity_age, so a young
    player can jump a veteran whose blended stat line is only a little better.
    weights pick the advanced-stat blend. Set equal_scale to shrink everyone
    by the same factor instead.
    """

    keep_2: float = 0.90
    keep_3: float = 0.80
    keep_4: float = 0.60
    keep_rest: float = 0.40
    opportunity: float = 0.0
    opportunity_age: float = 25.0
    weights: dict[str, float] = field(default_factory=lambda: {"ws": 1.0})
    equal_scale: bool = False

    def keep(self, order: int) -> float:
        if order <= 1:
            return 1.0
        if order == 2:
            return self.keep_2
        if order == 3:
            return self.keep_3
        if order == 4:
            return self.keep_4
        return self.keep_rest


DEFAULT_ROTATION = RotationConfig()


def _advanced(season: int) -> pd.DataFrame:
    if season not in _ADV_CACHE:
        path = RAW_DIR / f"player_advanced_{season}.csv"
        if not path.exists():
            _ADV_CACHE[season] = pd.DataFrame(columns=["player_id", *PRIORITY_STATS]).set_index("player_id")
        else:
            frame = pd.read_csv(path, usecols=["player_id", *PRIORITY_STATS])
            frame["player_id"] = frame["player_id"].astype(str)
            _ADV_CACHE[season] = frame.drop_duplicates("player_id").set_index("player_id")
    return _ADV_CACHE[season]


def stat_blends(seasons: list) -> dict[str, float]:
    """Games-weighted recency blend of the priority stats. Missing seasons are skipped."""
    num = {stat: 0.0 for stat in PRIORITY_STATS}
    den = 0.0
    for recency, row in zip(RECENCY, seasons):
        if row is None or "season" not in getattr(row, "index", []) or pd.isna(row["season"]):
            continue
        games = float(row["g"]) if pd.notna(row["g"]) else 0.0
        if games <= 0:
            continue
        table = _advanced(int(row["season"]))
        pid = str(row["player_id"]) if "player_id" in row.index else str(row.name)
        if pid not in table.index:
            continue
        weight = recency * min(games, FULL_SAMPLE_GAMES) / FULL_SAMPLE_GAMES
        den += weight
        for stat in PRIORITY_STATS:
            value = table.at[pid, stat]
            num[stat] += weight * (float(value) if pd.notna(value) else 0.0)
    if den <= 0:
        return {stat: 0.0 for stat in PRIORITY_STATS}
    return {stat: num[stat] / den for stat in PRIORITY_STATS}


def win_share_score(seasons: list) -> float:
    """Games-weighted recency blend of win shares. Higher plays ahead."""
    return stat_blends(seasons)["ws"]


def build_claims(season: int) -> pd.DataFrame:
    """One row per player on the `season` roster, with a healthy mpg claim."""
    current = _load_totals(season)
    if current is None or current.empty:
        raise FileNotFoundError(f"No totals for season {season}")

    history = []
    for year in (season - 1, season - 2):
        frame = _load_totals(year)
        history.append(None if frame is None else frame.set_index("player_id"))

    draft = _load_draft()
    rows = []
    for _, row in current.iterrows():
        pid = str(row["player_id"])
        prior = []
        for frame in history:
            if frame is not None and pid in frame.index:
                prior_row = frame.loc[pid]
                if isinstance(prior_row, pd.DataFrame):
                    prior_row = prior_row.iloc[0]
                prior.append(prior_row)
            else:
                prior.append(None)
        age = float(row["age"]) if pd.notna(row.get("age")) else 28.0
        season_rows = [row, *prior]
        claim, n_seasons = _claim_for_player(season_rows, age)
        drafted = draft.get(pid)
        draft_year, draft_pick = drafted if drafted else (None, None)
        if n_seasons == 0 and draft_year == season - 1:
            claim = max(claim, minutes_floor([row, *prior], draft_year, draft_pick, season, claim))
        floor = minutes_floor([row, *prior], draft_year, draft_pick, season, claim)
        claim = max(claim, floor)
        pos = _pos_code(row.get("pos"))
        rows.append({
            "player_id": pid,
            "player": row["player"],
            "team": row["tm"] if pd.notna(row.get("tm")) else "TOT",
            "pos": pos,
            "group": POS_TO_GROUP.get(pos, "W"),
            "age": age,
            "g": float(row["g"]) if pd.notna(row["g"]) else 0.0,
            "gs": float(row["gs"]) if "gs" in row.index and pd.notna(row["gs"]) else 0.0,
            "mpg_observed": float(row["mpg"]) if pd.notna(row["mpg"]) else 0.0,
            "mpg_claim": claim,
            "floor": floor,
            "blends": stat_blends(season_rows),
            "seasons_in_claim": n_seasons,
            "draft_pick": draft_pick,
        })
    return pd.DataFrame(rows)


def _group_sum(players: list[dict], group: str) -> float:
    return sum(p["alloc"] for p in players if p["group"] == group)


def _team_sum(players: list[dict]) -> float:
    return sum(p["alloc"] for p in players)


def _above_floor(player: dict) -> float:
    return player["alloc"] - float(player.get("floor") or 0.0)


def _cut_to_budget(players: list[dict], config: RotationConfig | None = None) -> None:
    """Bring every position group down to its budget.

    Unprotected minutes go first. Rookies and previous high-minute players
    keep their floor until the rest of the group is gone. If those floors
    still overflow the group, rotation order takes the cut. The win-share
    leader keeps his minutes. The second option keeps 90 percent, the third
    80, the fourth 60. A youth bump can be added on top, but the 1990–2026
    top-100 test preferred it off. Spare minutes go back up the order.
    """
    while True:
        over = []
        for group, budget in GROUP_BUDGET.items():
            gap = _group_sum(players, group) - budget
            if gap > 1e-8:
                over.append((gap, group))
        if not over:
            return
        over.sort(reverse=True)
        gap, group = over[0]
        pool = [p for p in players if p["group"] == group and _above_floor(p) > 1e-8]
        if pool:
            pool.sort(key=lambda p: (
                1 if float(p.get("floor") or 0) > 0 else 0,
                p["mpg_claim"],
                -p["age"],
                p["draft_pick"] is None,
                -(p["draft_pick"] or 0),
            ))
            victim = pool[0]
            victim["alloc"] -= min(_above_floor(victim), gap)
            continue

        group_players = [p for p in players if p["group"] == group and p["alloc"] > 1e-8]
        if not group_players:
            return
        budget = GROUP_BUDGET[group]
        if sum(p["alloc"] for p in group_players) <= budget + 1e-8:
            return
        _apply_rotation_penalty(group_players, budget, config or DEFAULT_ROTATION)


def _priority(player: dict, config: RotationConfig, center: dict[str, float], scale: dict[str, float]) -> float:
    blends = player.get("blends") or {}
    score = 0.0
    used = 0.0
    for stat, weight in config.weights.items():
        if weight == 0:
            continue
        spread = scale.get(stat) or 0.0
        if spread <= 1e-9:
            z = 0.0
        else:
            z = (float(blends.get(stat) or 0.0) - center.get(stat, 0.0)) / spread
        score += weight * z
        used += weight
    if used > 0:
        score /= used
    score += config.opportunity * max(0.0, config.opportunity_age - float(player["age"]))
    return score


def _apply_rotation_penalty(group_players: list[dict], budget: float, config: RotationConfig) -> None:
    """Cut an overflowing protected group by priority, then top it back up."""
    if config.equal_scale:
        total = sum(p["alloc"] for p in group_players)
        factor = budget / total
        for player in group_players:
            player["alloc"] *= factor
            player["floor"] = min(float(player.get("floor") or 0.0), player["alloc"])
        return

    center: dict[str, float] = {}
    scale: dict[str, float] = {}
    for stat in config.weights:
        values = [float((p.get("blends") or {}).get(stat) or 0.0) for p in group_players]
        mean = sum(values) / len(values)
        var = sum((v - mean) ** 2 for v in values) / len(values)
        center[stat] = mean
        scale[stat] = var ** 0.5
    ranked = sorted(
        group_players,
        key=lambda p: (-_priority(p, config, center, scale), -p["mpg_claim"], p["age"]),
    )
    for order, player in enumerate(ranked, start=1):
        player["rotation_order"] = order
        player["alloc"] *= config.keep(order)

    while True:
        gap = sum(p["alloc"] for p in ranked) - budget
        if gap <= 1e-8:
            break
        victim = next((p for p in reversed(ranked) if p["alloc"] > 1e-8), None)
        if victim is None:
            break
        victim["alloc"] -= min(victim["alloc"], gap)

    spare = budget - sum(p["alloc"] for p in ranked)
    for player in ranked:
        if spare <= 1e-8:
            break
        room = min(player["mpg_claim"], CAP) - player["alloc"]
        take = min(max(room, 0.0), spare)
        player["alloc"] += take
        spare -= take

    for player in ranked:
        player["floor"] = min(float(player.get("floor") or 0.0), player["alloc"])


def _credible_bodies(players: list[dict], group: str) -> int:
    return sum(1 for p in players if p["group"] == group and p["mpg_claim"] >= MIN_ROLE)


def _flex_cap(short_group: str, players: list[dict]) -> float:
    bodies = _credible_bodies(players, short_group)
    if bodies >= 4:
        return FLEX_WHEN_STOCKED
    cap = FLEX_BY_BODIES[bodies]
    if cap is None:
        return GROUP_BUDGET[short_group]
    return cap


def _adjacent_flex(players: list[dict]) -> dict[str, float]:
    """Let a thin group borrow minutes from a neighbor that had some trimmed.

    Returns the budgets the fill step should respect. They still add to 240.
    Borrowed minutes are given back to the best trimmed player on the border,
    up to his own claim, so a star on the thin side is not the one who grows.
    """
    budgets = dict(GROUP_BUDGET)
    boundaries = (("G", "W"), ("W", "B"))
    for left, right in boundaries:
        for short, donor in ((left, right), (right, left)):
            hole = budgets[short] - _group_sum(players, short)
            if hole <= 1e-6:
                continue
            prefer = BORDER_POS[(donor, short)]
            room = []
            for p in players:
                if p["group"] != donor or p["mpg_claim"] < MIN_ROLE:
                    continue
                gap = min(p["mpg_claim"], CAP) - p["alloc"]
                if gap > 1e-6:
                    room.append((0 if p["pos"] == prefer else 1, -p["mpg_claim"], p, gap))
            if not room:
                continue
            room.sort(key=lambda item: (item[0], item[1]))
            move = min(hole, sum(item[3] for item in room), _flex_cap(short, players))
            left_to_give = move
            for _, _, player, gap in room:
                take = min(left_to_give, gap)
                player["alloc"] += take
                left_to_give -= take
                if left_to_give <= 1e-8:
                    break
            moved = move - left_to_give
            budgets[short] -= moved
            budgets[donor] += moved
    return budgets


def _fill_weights(pool: list[dict]) -> list[float]:
    weights = []
    for p in pool:
        headroom = CAP - p["alloc"]
        age_w = 1.0 + max(0.0, 28.0 - p["age"]) * 0.05
        pick = p["draft_pick"]
        if pick is not None and pick <= 14:
            draft_w = 1.25
        elif pick is not None and pick <= 30:
            draft_w = 1.10
        else:
            draft_w = 1.0
        role_w = 0.5 + p["alloc"]
        weights.append(max(headroom, 0.0) * age_w * draft_w * role_w)
    return weights


def _fill_to_budget(players: list[dict], budgets: dict[str, float]) -> float:
    """Give leftover minutes to real roles on the short group. Return unnamed minutes."""
    closed: set[str] = set()
    for _ in range(10000):
        deficit = TEAM_MINUTES - _team_sum(players)
        if deficit <= 1e-8:
            return 0.0
        under = []
        for group, budget in budgets.items():
            if group in closed:
                continue
            gap = budget - _group_sum(players, group)
            if gap > 1e-8:
                under.append((gap, group))
        if not under:
            return deficit
        under.sort(reverse=True)
        group = under[0][1]
        group_room = under[0][0]
        pool = [
            p for p in players
            if p["group"] == group and p["alloc"] < CAP - 1e-8 and p["mpg_claim"] >= MIN_ROLE
        ]
        if not pool:
            pool = [
                p for p in players
                if p["group"] == group and p["alloc"] < CAP - 1e-8 and p["mpg_claim"] > 0
            ]
        if not pool:
            closed.add(group)
            continue
        weights = _fill_weights(pool)
        wsum = sum(weights)
        if wsum <= 0:
            closed.add(group)
            continue
        room = min(deficit, group_room)
        given = 0.0
        for p, w in zip(pool, weights):
            share = min(room * (w / wsum), CAP - p["alloc"])
            p["alloc"] += share
            given += share
        if given <= 1e-8:
            closed.add(group)
    return max(0.0, TEAM_MINUTES - _team_sum(players))


def allocate_roster(
    players: list[dict],
    config: RotationConfig | None = None,
) -> tuple[float, dict[str, float]]:
    """Seat one team. Returns unnamed minutes and the flexed group budgets."""
    config = config or DEFAULT_ROTATION
    for p in players:
        if "base_floor" not in p:
            p["base_floor"] = float(p.get("floor") or 0.0)
        floor = min(float(p["base_floor"]), CAP)
        p["floor"] = floor
        p["alloc"] = min(max(p["mpg_claim"], floor, 0.0), CAP)
    _cut_to_budget(players, config)
    budgets = _adjacent_flex(players)
    return _fill_to_budget(players, budgets), budgets


def project_minutes(season: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Project full-health minutes for every player and team on `season`'s rosters."""
    claims = build_claims(season)
    player_rows: list[dict] = []
    team_rows: list[dict] = []

    for team, block in claims.groupby("team", sort=True):
        players = block.to_dict("records")
        if team in {"TOT", "2TM", "3TM"} or not str(team).strip():
            for p in players:
                p["proj_mpg"] = round(p["mpg_claim"], 4)
                p["unnamed_team"] = True
                player_rows.append(p)
            continue

        team_games = max((p["g"] for p in players), default=0.0) or 1.0
        unnamed, budgets = allocate_roster(players)
        for p in players:
            p["team_games"] = team_games
            p["availability"] = p["g"] / team_games
            p["proj_mpg"] = p["alloc"]
            p["unnamed_team"] = False
            player_rows.append(p)

        def _pos_minutes(code: str) -> float:
            return sum(p["alloc"] for p in players if p["pos"] == code)

        allocated = sum(p["alloc"] for p in players)
        team_rows.append({
            "team": team,
            "roster_season": season,
            "players": len(players),
            "team_games": team_games,
            "sum_claim": sum(p["mpg_claim"] for p in players),
            "proj_mpg": allocated,
            "unnamed_minutes": unnamed,
            "minutes_accounted": allocated + unnamed,
            "proj_pg": _pos_minutes("PG"),
            "proj_sg": _pos_minutes("SG"),
            "proj_sf": _pos_minutes("SF"),
            "proj_pf": _pos_minutes("PF"),
            "proj_c": _pos_minutes("C"),
            "proj_guards": _group_sum(players, "G"),
            "proj_wings": _group_sum(players, "W"),
            "proj_bigs": _group_sum(players, "B"),
            "budget_guards": budgets["G"],
            "budget_wings": budgets["W"],
            "budget_bigs": budgets["B"],
            "dual_pg": max(0.0, _pos_minutes("PG") - 48.0),
            "dual_sg": max(0.0, _pos_minutes("SG") - 48.0),
            "dual_sf": max(0.0, _pos_minutes("SF") - 48.0),
            "dual_pf": max(0.0, _pos_minutes("PF") - 48.0),
        })

    players_out = pd.DataFrame(player_rows)
    keep = [
        "player_id", "player", "team", "pos", "group", "age", "g", "gs",
        "team_games", "availability", "mpg_observed", "mpg_claim", "proj_mpg",
        "seasons_in_claim", "draft_pick",
    ]
    for col in keep:
        if col not in players_out.columns:
            players_out[col] = pd.NA
    players_out = players_out[keep].sort_values(
        ["team", "proj_mpg", "player"], ascending=[True, False, True]
    ).reset_index(drop=True)
    teams_out = pd.DataFrame(team_rows).sort_values("team").reset_index(drop=True)
    return players_out, teams_out


def write_minutes(season: int, out_dir: Path | None = None) -> tuple[Path, Path]:
    players, teams = project_minutes(season)
    out = out_dir or OUT_DIR
    out.mkdir(parents=True, exist_ok=True)
    player_path = out / f"player_minutes_{season}.csv"
    team_path = out / f"team_minutes_{season}.csv"
    players.to_csv(player_path, index=False)
    teams.to_csv(team_path, index=False)
    return player_path, team_path
