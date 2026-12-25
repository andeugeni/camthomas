"""Chess.com Elo for NBA clubs.

The published chess.com update, not Glicko and not a margin multiplier:

    E = 1 / (1 + 10 ** ((R_opponent - R) / 400))
    R' = R + K * (S - E)

K is 16. S is 1, 1/2, or 0. Both clubs move from the pre-game ratings.

Home court is 41 Elo, the regular-season value Neil Paine fit for the era
that begins in 2020. It is added to the home club only while E is computed.
A game between equals is then about a 56 percent home win, which is where
home teams have actually sat since 2021. The stored rating does not keep it.
"""

from __future__ import annotations

K = 16.0
HOME_COURT = 41.0
LEAGUE_ELO = 1500.0


def expected_score(rating: float, opponent: float) -> float:
    return 1.0 / (1.0 + 10.0 ** ((opponent - rating) / 400.0))


def apply_result(
    home_elo: float,
    away_elo: float,
    home_points: int,
    away_points: int,
    k: float = K,
    home_court: float = HOME_COURT,
) -> tuple[float, float]:
    """Post-game ratings. Equal point totals are a draw."""
    home_expected = expected_score(home_elo + home_court, away_elo)
    if home_points > away_points:
        home_score = 1.0
    elif home_points < away_points:
        home_score = 0.0
    else:
        home_score = 0.5
    delta = k * (home_score - home_expected)
    return home_elo + delta, away_elo - delta
