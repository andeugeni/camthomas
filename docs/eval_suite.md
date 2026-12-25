# CAMTHOMAS modeling + backtesting suite

Python package: `src/models/eval/`

## Prerequisites

1. Raw player CSVs under `data/raw/`
2. Historical tables from `python -m src.data.pipeline` (or `make historical`):
   - `data/processed/historical_sps_projections.csv`
   - `data/processed/historical_actuals.csv`

## Layers

| Layer | Config fields | Notes |
| --- | --- | --- |
| SPS baseline | `layer_mode: sps-only` | Same historical projection columns as legacy `backtest.py` |
| Similarity | `similarity`, `age_window`, `min_similarity` | `camthomas-global` or `f538-pool` |
| Adjustment | `weighting`, `horizon_lambdas`, `max_delta_per_horizon`, `comp_min_games`, `comp_lookback` | Baseline-relative comp deltas |

Legacy `src/models/backtest.py` is unchanged; this suite is the configurable path for v2 selection.

## Commands

```bash
export PYTHONPATH=.
# Single config, full year range
python -m src.models.eval backtest --config config/projection_v1.json --start-year 1990 --end-year 2024

# SPS vs v1 on train / validate / test splits
python -m src.models.eval compare-v1 --config config/projection_v1.json --splits config/eval_splits.json

# Grid search (slow) — writes search_summary.csv and optional projection_v2_candidate.json
python -m src.models.eval search --grid config/search_grid_v2.json --splits config/eval_splits.json
```

Outputs default to `data/eval/`.

## Progress while running

Long runs write **`data/eval/run_progress.json`** (updated every ~5s) and log:

| Interval | Log line | Purpose |
| --- | --- | --- |
| **60s** (default) | `heartbeat ok \| …% (n/N) \| current task` | Confirm the process is alive |
| **300s** (default) | `progress \| …% complete \| ETA …` | Coarse completion + ETA |

Override: `--heartbeat-sec 60 --summary-sec 300` on any subcommand.

Watch in another terminal:

```bash
tail -f data/eval/monitor.log          # monitor script (progress + log tail)
tail -f data/eval/run_progress.json    # or: watch -n 30 cat data/eval/run_progress.json
```

**Note:** Shell redirect (`> search_run.log`) often leaves that file empty on OneDrive; the CLI now writes logs via a flushing `FileHandler` and still prints to the terminal. Prefer `monitor.log` or `run_progress.json` while a run is active.

On failure, `status` becomes `failed` and `error` is set before the process exits.

## Metrics

- **Point:** RMSE, MAE, bias, Spearman per horizon (pooled over split)
- **Redraft:** y₁ top-100 precision/recall, mean rank error on actual top-100, per snapshot year then averaged
- **Dynasty proxy:** Spearman / top-100 on Σ γ^(t−1) fpts_t (γ fixed in config, not tuned)

## v2 selection

Search mode ranks configs on the **validate** split using `selection_score` (rank-first), after `passes_rmse_guard` (y₁ RMSE ≤ SPS + 0.15 on that split). Winner is written to `data/eval/projection_v2_candidate.json` for human review before wiring into `camthomas_adjust.py`.