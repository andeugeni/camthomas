# Minutes engine search, 1990–2026

Record of the attempts to replace CAMTHOMAS minutes with a roster allocation. The shipped engine is unchanged. The point forecast remains each player’s recent minutes.

## Sample

Unless a section says otherwise, a player-season counts when all of the following hold.

- The forecast is formed at the end of the prior season. Target seasons run from 1990 through 2026. The holdout is 2016–2026. The fit window, when one is used, is 1990–2015.
- He is in the prior-year top 100 by fantasy points per game, with at least 20 games, and he is not a rookie in the target season.
- He plays at least 20 games in the target season.
- The error is appearance minutes (minutes per game played), or fantasy points per game on the DraftKings weights used by CAMTHOMAS. It is not minutes per team game, and it is not season totals.

That sample is 2,276 player-seasons in 1990–2015, 930 in 2016–2026, and 3,206 combined.

Two references sit under every minutes comparison.

| Reference | What it is | 1990–2015 | 2016–2026 | 1990–2026 |
| --- | --- | ---: | ---: | ---: |
| CAMTHOMAS minutes | `mpg_y1` already inside SPS / CAMTHOMAS | 3.14 | 2.32 | 2.90 |
| No calculation | Recent appearance minutes, before any team budget | 3.11 | 2.29 | 2.87 |

Lower is closer to the minutes the player actually played. No calculation is the number the forecast kept.

## What the engine is

A team has 240 minutes. Guards (PG+SG) start at 96, wings (SF+PF) at 96, centers at 48. Adjacent groups can borrow when one side is thin. Nobody plays over 36. Claims are a games-weighted blend of the last three seasons of appearance minutes, weights 6/3/1, then the same age nudge SPS uses. Protected floors keep a recent high-minute player from being zeroed until the rest of the group is gone.

When protected floors themselves overflow the group, a rotation order decides the cut. The lead keeps his floor. Everyone else keeps a share of theirs. Order is a games-weighted blend of advanced stats. The search below is that share, the youth term added to the order, and which stat defines the order.

| Curve | 2nd | 3rd | 4th | 5th and on |
| --- | ---: | ---: | ---: | ---: |
| Mild | 97% | 94% | 85% | 70% |
| Slight | 94% | 88% | 72% | 55% |
| Steep (shipped default) | 90% | 80% | 60% | 40% |

The shipped default is steep, youth bump off, win shares only. It was the best of the rotation rules on minutes. It is still worse than leaving the minutes alone, which is why the fantasy forecast does not use it.

## Rotation curves

Minutes of error, prior-year top 100. Youth bump off. Win shares only. An equal shrink, the same factor for everyone in an overflow, is the old rule.

```mermaid
xychart-beta
    title "2016–2026 minutes MAE"
    x-axis ["No calculation", "CAMTHOMAS", "Steep", "Slight", "Mild", "Equal shrink"]
    y-axis "Minutes of error" 0 --> 3.2
    bar [2.29, 2.32, 2.70, 2.73, 2.75, 2.81]
```

| Rule | 1990–2015 | 2016–2026 | 1990–2026 | Rank correlation, 2016–2026 |
| --- | ---: | ---: | ---: | ---: |
| No calculation | 3.11 | 2.29 | 2.87 | — |
| CAMTHOMAS minutes | 3.14 | 2.32 | 2.90 | — |
| Steep | 3.58 | 2.70 | 3.32 | 0.666 |
| Slight | 3.60 | 2.73 | 3.35 | 0.660 |
| Mild | 3.61 | 2.75 | 3.36 | 0.653 |
| Equal shrink | 3.70 | 2.81 | 3.44 | 0.634 |

Steep is the best cut and is about 0.4 minutes worse than no calculation on the holdout. The lead keeps his seat only 56% of the time before 2016 and 59% of the time after. The curves assume a stickier order than the league has.

## Youth bump and win shares with VORP

The youth term adds `opportunity × max(0, 25 − age)` to the within-group z-score, so a young player can jump a veteran. Win shares and VORP were then weighted equally. The box blend already in the grid (win shares, win shares per 48, BPM, and VORP) is worse than win shares alone and is omitted here.

| Curve | Youth bump | 1990–2015 | 2016–2026 | 1990–2026 |
| --- | ---: | ---: | ---: | ---: |
| No calculation | — | 3.11 | 2.29 | 2.87 |
| CAMTHOMAS minutes | — | 3.14 | 2.32 | 2.90 |
| Steep | 0 | 3.58 | 2.70 | 3.32 |
| Steep | 0.25 | 3.57 | 2.72 | 3.32 |
| Steep | 0.50 | 3.60 | 2.75 | 3.36 |
| Steep | 1.00 | 3.65 | 2.74 | 3.39 |
| Slight | 0 | 3.60 | 2.71 | 3.34 |
| Slight | 1.00 | 3.65 | 2.74 | 3.39 |
| Mild | 0 | 3.60 | 2.73 | 3.35 |
| Mild | 1.00 | 3.68 | 2.76 | 3.41 |

The best cell is still steep with the bump off, 2.70 in 2016–2026. Win shares alone, same curve, was also 2.70. Raising the bump makes every curve worse. Win shares plus VORP at the best cell is 2.70 as well (2.696 against 2.704). It does not change the order.

## Where the allocation moves minutes

On the same 3,206 player-seasons the engine’s mean allocation is 31.7 minutes. CAMTHOMAS minutes are 32.7. Actual minutes are 32.5. The engine is closer to the truth than CAMTHOMAS minutes in 20% of seasons. When it moves the number, the direction is right 58% of the time, and the misses are larger than the hits.

| What the engine did | Seasons | Minutes vs CAMTHOMAS | Actual vs CAMTHOMAS | CAMTHOMAS fantasy error | Engine fantasy error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cut more than 2 | 533 | −6.2 | −1.7 | 3.24 | 5.19 |
| Within 2 | 2,573 | −0.1 | −0.1 | 3.31 | 3.31 |
| Added more than 2 | 100 | +3.9 | +3.4 | 4.23 | 2.96 |

The adds are right. There are 100 of them. The cuts are about four times the real decline, and they are the entire loss.

## Fantasy points, full engine

ME-CAMTHOMAS rescales the CAMTHOMAS per-game total by `engine minutes / CAMTHOMAS minutes`. Counting stats stay SPS. Rookies are already out of the top 100.

```mermaid
xychart-beta
    title "2016–2026 fantasy points per game, mean absolute error"
    x-axis ["SPS", "CAMTHOMAS", "Minutes engine"]
    y-axis "Fantasy points" 0 --> 4
    bar [3.21, 3.24, 3.56]
```

| Window | n | SPS | CAMTHOMAS | Minutes engine |
| --- | ---: | ---: | ---: | ---: |
| 1990–2015 | 2,276 | 3.38 | 3.36 | 3.64 |
| 2016–2026 | 930 | 3.21 | 3.24 | 3.56 |
| 1990–2026 | 3,206 | 3.33 | 3.33 | 3.61 |

Rank correlation in 2016–2026 is 0.815, 0.821, and 0.805. The engine’s bias is −0.91 early and −1.09 recently. It sits about one fantasy point per game too low.

Widening the pool makes the engine worse, because ranks 101–150 are who the budget trims.

| Pool, 2016–2026 | n | CAMTHOMAS | Minutes engine |
| --- | ---: | ---: | ---: |
| Top 50 | 487 | 3.29 | 3.47 |
| Top 100 | 930 | 3.24 | 3.56 |
| Top 150 | 1,353 | 3.24 | 3.81 |
| Ranks 101–150 | 423 | 3.25 | 4.35 |

Knowing the minutes and keeping a rate adjustment would have cut the 2016–2026 fantasy error from 3.24 to 2.21, and the early window from 3.36 to 1.75. The gap is real. This allocator does not collect it.

## Partial use of the engine

Same top 100. The forecast is CAMTHOMAS, scaled only by the stated fraction of `(engine minutes / CAMTHOMAS minutes − 1)`.

| Policy | 2016–2026 | 1990–2015 |
| --- | ---: | ---: |
| Engine, raises only | 3.18 | 3.32 |
| Recent-minutes claim, full | 3.21 | 3.35 |
| No adjustment (CAMTHOMAS) | 3.24 | 3.36 |
| Engine, 25% of the move | 3.24 | 3.33 |
| Engine, 50% | 3.31 | 3.39 |
| Engine, 100% (shipped direction) | 3.56 | 3.64 |
| Engine, cuts only | 3.61 | 3.68 |

The only version that beats CAMTHOMAS in both windows is raises only, by about 0.05 points. It fires in about 3% of top-100 seasons. Every policy that keeps the cuts is worse than no adjustment, and the loss grows as more of the cut is allowed through.

## Rate comps, minutes applied once

The CAMTHOMAS delta is one number per game. A comp who played more minutes and a comp who scored more per minute look the same. This test rebuilds the comp delta in fantasy points per 36, adds it to the player’s SPS rate with the production similarity settings (sim², minimum similarity 45, λ decaying from 1.00 to 0.68), and multiplies by minutes once.

| Forecast, 2016–2026 | MAE | Bias |
| --- | ---: | ---: |
| SPS | 3.21 | −0.32 |
| CAMTHOMAS, mixed delta | 3.24 | −0.45 |
| Rate comps × CAMTHOMAS minutes | 3.29 | −0.84 |
| Rate comps × recent minutes | 3.26 | −0.80 |
| Rate comps × engine | 3.63 | −1.47 |
| Rate comps × raises only | 3.22 | −0.72 |
| Mixed delta × engine | 3.56 | −1.09 |
| Rate comps × actual minutes | 2.21 | −1.04 |

Splitting the delta and then using CAMTHOMAS minutes is slightly worse than the mixed delta (3.29 against 3.24). The average rate adjustment is about −0.7 points per 36, so removing the minutes piece from the comps makes the forecast lower. Putting the engine on the cleaner rate is worse than putting it on the mixed total. The double count is real and it is not the loss. The loss is the minutes the engine assigns.

## Mechanisms that do not name the miss

Each of these was scored on 2016–2026 appearance minutes for the top 100, against 2.29 / 2.32.

**Team concentration.** Herfindahl index of the prior year’s minutes, lead returning guards, n = 272. His own prior minutes miss by 2.22. Adding the index, coefficient fit before 2016, misses by 2.32. Next-year minutes by training quartile of concentration are 32.3, 32.7, 32.3, and 33.4. There is no 36-versus-32 split.

**Markov rank.** Rank on the team by prior minutes. Transition probabilities depend on age bin and teammate turnover, fit before 2016. Minutes equal the historical minutes of the expected rank: 37.4, 35.0, 32.5, 29.5, 26.5, and 17.1 from rank 1 down. That forecast misses by 3.00. Scaling the player’s own minutes by the rank move misses by 3.05. A rank-1 player stays rank 1 only 59% of the time in the holdout.

**Short season.** Fewer than 50 games last year and at least 32 minutes the year before, n = 50. They played 32.6. The short season was already 32.9 per game. The year before was 34.2. CAMTHOMAS minutes miss by 2.05. Putting them back at the prior year misses by 2.28. Appearance minutes are not dragged down by games missed.

**Vacated minutes.** Teammates who left, offered to the next man in the group. The share fit on 1990–2015 is zero. Any positive share raises 2016–2026 error.

**Expected drop.** Logistic probability of an 8-minute drop, fit on returning players from 1990–2015, from age and a same-position arrival with a claim of at least 12 minutes. The training drop rate is 6.0%, and the mean predicted probability is 6.0%. At age 27 with no arrival the probability is about 4%. An arrival lifts it to about 7%. The forecast is recent minutes minus 8 times that probability. Freed minutes go to the arrival. A team still over 240 cuts newcomers before returners.

| Forecast | Minutes of error | Bias |
| --- | ---: | ---: |
| No calculation | 2.29 | +0.33 |
| Expected cut | 2.36 | −0.08 |
| Expected cut, reconciled to 240 | 3.01 | −1.03 |

Among the 436 holdout seasons with a same-position arrival, recent minutes miss by 2.29 and the expected cut misses by 2.38. The probability is calibrated and it is not aimed at the players who actually drop.

**Team-change haircut.** Changers in 2016–2026 (n = 157) are over-predicted by 1.5 minutes, and their error is 2.96 against 2.16 for players who stayed. The 1990–2015 bias is +2.4 minutes. Subtracting that 2.4 from the holdout moves the error from 2.29 to 2.34. The sign is stable. The size is not.

## What the holdout misses look like

Recent-minutes error on the 930 holdout seasons, by slice.

| Slice | n | Minutes of error | Bias |
| --- | ---: | ---: | ---: |
| Played 34+ last year | 282 | 1.62 | +0.05 |
| Same team | 773 | 2.16 | +0.09 |
| Guards and small forwards | ~520 | ~2.1 | ~0 |
| Changed team | 157 | 2.96 | +1.49 |
| Played under 28 last year | 120 | 3.06 | +0.44 |
| Centers | 229 | 2.72 | +0.75 |

Sixty-one seasons miss by more than 6 minutes. They are 48% of squared error. Fifty-three of the sixty-one are too high. Making changers as accurate as stayers would move the pool from 2.29 to about 2.16. That is on the order of 8 season fantasy points. It is not a new forecast.

## Games, the larger residual

The per-game score conditions on playing 20 games, so it never grades the missed season. On the same 930 player-seasons the mean is 64 games (10th percentile 45, median 67, 90th percentile 79). Last year’s games miss by 12.3. Assuming 70 misses by 10.8.

Translated at the known scoring rate, the stakes in season fantasy points are:

```mermaid
xychart-beta
    title "Season fantasy points left on the table, rate known"
    x-axis ["2.29 minute error", "Assume 70 games", "Last year's games"]
    y-axis "Season points" 0 --> 400
    bar [135, 302, 349]
```

| Error, rate known | Season fantasy points |
| --- | ---: |
| The 2.29-minute residual | 135 |
| Assume every player plays 70 games | 302 |
| Use last year’s games | 349 |

A small improvement in games is worth more than closing the minutes residual that this search could not close. That test has not been run. The minutes search has.

## Decision

Do not replace CAMTHOMAS minutes with the roster solve, a fraction of it, a rank model, a reversion to the last healthy season, or a probability of an 8-minute drop. Each of those was worse than recent minutes on the holdout, or worse than CAMTHOMAS once converted to fantasy points.

The rotation sheet remains a depth chart. It is the scenario in which the cut happens for certain. The published number is the average, and for this population the average is the recent minutes.
