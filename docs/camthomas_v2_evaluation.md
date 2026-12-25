# CAMTHOMAS v2 parameter search

**Post-mortem on walk-forward tuning, December 2025**

We ran a structured search for a “v2” adjustment layer on top of the existing SPS + similarity stack. The work produced a reproducible eval pipeline and a concrete candidate config, but **the measured gains from knob-tuning alone are too small to justify a separate model tab in the product.** This document records what we attempted, what we measured, and how we plan to treat the result in the UI.

**Shipped to production (same CAMTHOMAS tab):** `comp_min_games = 20` and horizon **λ** shrinkage `[1, 0.92, 0.84, 0.76, 0.68]` in `camthomas_adjust.py`, with **sim²** weighting unchanged. Linear comp weights from the validate winner were **not** adopted.

---

## Overview

CAMTHOMAS v1 (production) is unchanged in architecture:

1. **SPS layer** — three-season weighted regression, iterated five years forward.
2. **Similarity layer** — historical comps at the same age, baseline-relative deltas vs each comp’s own SPS path.
3. **Adjustment** — similarity-weighted average of those deltas applied to the current player’s SPS fantasy points per game (y₁–y₅).

The v2 effort did **not** replace SPS iteration, add new features, or change fantasy scoring. It only asked whether a **small, fixed set of adjustment hyperparameters** could be chosen on past data to improve **redraft rankings (y₁)** and **discounted multi-year value** on future snapshot years—without overtuning.

After a 48-config grid and held-out test years, the answer is: **modest, stable tweaks exist (especially comp eligibility), but no second product surface is warranted.**

---

## Motivation

Earlier analysis noted that production could be refined with walk-forward guards, horizon shrinkage on comp deltas, and cleaner comp pools—while keeping the CARMELO-style baseline-relative logic that already ships in `camthomas_adjust.py`.

We wanted to:

- Formalize **train / validate / test** snapshot years before touching production constants.
- Compare **camthomas-global** vs **538-pool** similarity, **linear** vs **squared** comp weights, **`comp_min_games`**, and **per-horizon λ** on the adjustment only.
- Emit a single **reviewable JSON** candidate for merge into `camthomas_adjust.py` if metrics justified it.

See **operational detail** in [eval_suite.md](./eval_suite.md). Legacy aggregate backtests remain in `src/models/backtest.py`.

---

## Eval architecture

Same historical inputs as the main pipeline:

```
historical_sps_projections.csv + historical_actuals.csv
        │
        ▼
  src/models/eval/datasets.py   (features, comp deltas, global vectors)
        │
        ▼
  For each snapshot_year in split:
        SPS fantasy pts (from projection table)
        → adjust_snapshot_year(ProjectionConfig)
        → pred_fpts_y1..y5
        │
        ▼
  Compare to actuals (eval_min_games ≥ 20) → metrics
```

**Config object** — `ProjectionConfig` in `src/models/eval/config.py` — describes one full stack: similarity family, `min_similarity`, `age_window`, `comp_lookback`, `weighting`, `horizon_lambdas`, `comp_min_games`, and fixed reporting gammas for dynasty-style scores (γ is **not** tuned).

**Selection policy** — On the **validate** split: maximize a rank-first `selection_score` (top-100 precision, Spearman, dynasty ρ) subject to **y₁ RMSE ≤ SPS + 0.15** on that split. Winner written to `data/eval/projection_v2_candidate.json`.

---

## Walk-forward splits

Inclusive **snapshot years** (BR end-year convention):

| Split | Years | Role |
| --- | --- | --- |
| Train | 1990–2015 | In-grid stability only (reported, not used to pick the winner) |
| Validate | 2016–2019 | **Config selection** |
| Test | 2020–2024 | **Held-out** check for this write-up |

Defined in `config/eval_splits.json`.

---

## Production v1 vs grid baseline

Production after this write-up (`camthomas_adjust.py`): **camthomas-global** similarity, **squared** weights (sim²), `min_similarity = 45`, **`comp_min_games = 20`**, **`horizon_lambdas = [1, 0.92, 0.84, 0.76, 0.68]`**. The grid’s pre-ship baseline used `comp_min_games = 0` and flat λ.

The grid’s v1-like reference row: `camthomas-global_squared_45_1_0` with λ = `[1, 1, 1, 1, 1]` (sim², no comp games filter). That row is the fair “what we almost ship already” comparator inside the search.

---

## Search grid

`config/search_grid_v2.json` — **48** configs after constraints (non-increasing λ, max λ spread):

| Axis | Values |
| --- | --- |
| Similarity | `camthomas-global`, `f538-pool` |
| Comp weighting | `linear`, `squared` |
| `min_similarity` | 45, 50 |
| `comp_min_games` | 0, 20 |
| `horizon_lambdas` | flat; `[1, 0.95, 0.9, 0.85, 0.8]`; `[1, 0.92, 0.84, 0.76, 0.68]` |

SPS weights (6/3/1), age curves, feature set, and DK scoring were **fixed**.

---

## Validate winner (candidate config)

Chosen on **validate**; full payload in `data/eval/projection_v2_candidate.json`.

| Setting | Production v1 | v2 candidate |
| --- | --- | --- |
| Similarity | camthomas-global | camthomas-global |
| Weighting | squared (sim²) | **linear** |
| `min_similarity` | 45 | 45 |
| `comp_min_games` | 0 | **20** |
| `horizon_lambdas` | all 1.0 | **1.0, 0.92, 0.84, 0.76, 0.68** |

Config id in results: `camthomas-global_linear_45_1_20_[1.0, 0.92, 0.84, 0.76, 0.68]`.

---

## Results

Summary table: `data/eval/search_summary.csv`. Leaderboard (validate): `data/eval/search_leaderboard_validate.csv`.

### Versus v1-like grid config (squared, flat λ, comp_min_games = 0)

| Split | y₁ top-100 precision | y₁ Spearman (mean) | y₁ RMSE (FPTS/g) |
| --- | --- | --- | --- |
| Validate (2016–19) | **80.5%** vs 80.0% | 0.824 vs **0.825** | **4.56** vs 4.60 |
| Test (2020–24) | **82.8%** vs 82.6% | **0.854** vs 0.853 | **4.53** vs 4.54 |

Validate winner on the same rows: mean rank error among actual top-100 ≈ **22.2** vs **22.3** (production-shaped grid). Dynasty discounted Spearman (γ = 0.97) moves by about **0.001–0.002**—visible in CSVs, not material for users.

### Versus SPS-only

On validate, candidate y₁ RMSE (**~4.56**) is slightly **better** than the split SPS reference embedded in the search (**~4.58**). All **48** configs satisfied the RMSE guard. The adjustment layer continues to buy **ranking quality**, not large point-forecast gains over SPS.

### Train / test (winner)

| Split | y₁ top-100 precision | y₁ Spearman | Dynasty ρ (γ = 0.97) |
| --- | --- | --- | --- |
| Train | 81.5% | 0.837 | 0.770 |
| Test | 82.8% | 0.854 | 0.734 |

No obvious validate-only spike; test does not contradict validate, but **effect sizes remain small**.

### What the knobs taught us

| Knob | Finding |
| --- | --- |
| `comp_min_games = 20` | Most legible improvement: exclude comp seasons with &lt; 20 games from deltas. Averages on validate show slightly better RMSE and top-100 precision vs `comp_min_games = 0`. Aligns with redraft eligibility. |
| Linear vs squared | Nearly tied. Validate #1 and #2 differ by **~0.001** selection score. sim² is not wrong; linear is not a breakthrough. |
| Horizon λ | With λ₁ fixed at 1, **y₁ metrics are unchanged** across λ schedules; dynasty composites move slightly. Shrinkage behaves as designed for y₂–y₅. |
| `min_similarity` 50 | Slightly worse y₁ vs 45 in this grid. Keep 45. |
| 538-pool | Sometimes higher dynasty ρ on validate, slightly worse y₁ precision. Reasonable specialist, not a new default. |

**Clustering** — Validate `selection_score` spans roughly **62.12 → 61.92** across all 48 configs. The search explores a **flat optimum**, not a sharp peak.

---

## Product decision: no separate “v2” tab

A second tab would signal a **new model class**—materially different rankings, a different question, or accuracy users can see without squinting at decimals.

This search does not meet that bar:

- **Magnitude** — Sub–1 percentage point on top-100 precision, hundredths of RMSE, and flat Spearman are smaller than normal disagreement between last year’s stats, injury luck, and market-proxy rank on the redraft board.
- **User cost** — “CAMTHOMAS vs CAMTHOMAS v2” invites false precision; both columns would move together for almost every player.
- **Implementation** — Same player cards, same y₁ column semantics, same methodology story; only backend constants change.

**Conclusion:** Marginal gains from **parameter tweaking alone** are **not enough delta** to merit its own tab. If we adopt anything from the candidate, it should ship as a **silent update** to the existing CAMTHOMAS / projected path, with methodology text revised once (comp games filter, optional linear weights and λ if we choose to match the candidate exactly).

A future **named** variant or tab would need **structural** change—e.g. separate minutes vs rate comp adjustments, availability modeling, or era-aware similarity defaults—not another grid over the same delta formula.

---

## Reproducing the search

Prerequisites: raw totals under `data/raw/`, historical tables from `make historical` or `python -m src.data.pipeline`.

```bash
export PYTHONPATH=.
python -m src.models.eval search \
  --grid config/search_grid_v2.json \
  --splits config/eval_splits.json
```

Artifacts land in `data/eval/`. For progress and logging behavior, see [eval_suite.md](./eval_suite.md).

---

## Artifacts in-repo

| Path | Contents |
| --- | --- |
| `src/models/eval/` | Config-driven runner, metrics, search |
| `config/projection_v1.json` | Production-shaped reference config |
| `config/search_grid_v2.json` | Grid definition |
| `config/eval_splits.json` | Train / validate / test years |
| `data/eval/search_summary.csv` | All metrics, all configs × splits |
| `data/eval/projection_v2_candidate.json` | Validate winner + metric snapshot |
| `src/models/backtest.py` | Pre-eval aggregate backtest (unchanged) |

---

## References

- [eval_suite.md](./eval_suite.md) — CLI, metrics, monitoring
- [README.md](../README.md) — SPS + similarity methodology
- [Basketball Reference Simple Projection System](https://www.basketball-reference.com/about/projections.html)
- [FiveThirtyEight CARMELO (archived)](https://projects.fivethirtyeight.com/carmelo/)