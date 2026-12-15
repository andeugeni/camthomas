"""
CAMTHOMAS eval suite CLI.

Examples:
  python -m src.models.eval backtest --config config/projection_v1.json
  python -m src.models.eval compare-v1 --config config/projection_v1.json --splits config/eval_splits.json
  python -m src.models.eval search --grid config/search_grid_v2.json --splits config/eval_splits.json
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from src.models.eval.selection import run_full_suite

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUT = ROOT / "data" / "eval"


class _FlushFileHandler(logging.FileHandler):
    """OneDrive-friendly: flush after each record so tail/monitor see lines."""

    def emit(self, record: logging.LogRecord) -> None:
        super().emit(record)
        self.flush()


def _configure_logging(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "search_run.log"
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    root.addHandler(logging.StreamHandler())  # visible in terminal
    fh = _FlushFileHandler(log_path, mode="a", encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)


def main() -> None:
    parser = argparse.ArgumentParser(description="CAMTHOMAS modeling + backtesting suite")
    sub = parser.add_subparsers(dest="command", required=True)

    p_bt = sub.add_parser("backtest", help="Run one config over a year range")
    p_bt.add_argument("--config", type=Path, default=ROOT / "config" / "projection_v1.json")
    p_bt.add_argument("--start-year", type=int, default=1990)
    p_bt.add_argument("--end-year", type=int, default=2024)
    p_bt.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)

    p_cmp = sub.add_parser("compare-v1", help="SPS vs v1 config on train/validate/test splits")
    p_cmp.add_argument("--config", type=Path, default=ROOT / "config" / "projection_v1.json")
    p_cmp.add_argument("--splits", type=Path, default=ROOT / "config" / "eval_splits.json")
    p_cmp.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)

    p_search = sub.add_parser("search", help="Grid search + optional v2 candidate JSON")
    p_search.add_argument("--grid", type=Path, default=ROOT / "config" / "search_grid_v2.json")
    p_search.add_argument("--splits", type=Path, default=ROOT / "config" / "eval_splits.json")
    p_search.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)

    for p in (p_bt, p_cmp, p_search):
        p.add_argument(
            "--heartbeat-sec",
            type=float,
            default=60.0,
            help="Log 'heartbeat ok' while running (default: 60)",
        )
        p.add_argument(
            "--summary-sec",
            type=float,
            default=300.0,
            help="Log progress %% + ETA (default: 300 = 5 min)",
        )

    args = parser.parse_args()
    out_dir = getattr(args, "out_dir", DEFAULT_OUT)
    _configure_logging(out_dir)

    kw = dict(heartbeat_sec=args.heartbeat_sec, summary_sec=args.summary_sec)

    if args.command == "backtest":
        run_full_suite(
            args.config,
            ROOT / "config" / "eval_splits.json",
            None,
            args.start_year,
            args.end_year,
            args.out_dir,
            "backtest",
            **kw,
        )
    elif args.command == "compare-v1":
        run_full_suite(args.config, args.splits, None, None, None, args.out_dir, "compare-v1", **kw)
    elif args.command == "search":
        run_full_suite(
            ROOT / "config" / "projection_v1.json",
            args.splits,
            args.grid,
            None,
            None,
            args.out_dir,
            "search",
            **kw,
        )


if __name__ == "__main__":
    main()