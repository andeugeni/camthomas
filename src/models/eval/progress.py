"""Heartbeat + periodic progress summaries for long eval runs."""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class ProgressTracker:
    """
    Thread-safe progress state with:
      - heartbeat log every `heartbeat_sec` (default 60s)
      - summary log + JSON rewrite every `summary_sec` (default 300s)
    """

    label: str
    total_steps: int
    progress_path: Path | None = None
    heartbeat_sec: float = 60.0
    summary_sec: float = 300.0

    completed_steps: int = 0
    current_task: str = "starting"
    status: str = "running"
    error: str | None = None
    started_at: float = field(default_factory=time.monotonic)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _stop: threading.Event = field(default_factory=threading.Event, repr=False)
    _thread: threading.Thread | None = field(default=None, repr=False)
    _last_heartbeat: float = field(default=0.0, repr=False)
    _last_summary: float = field(default=0.0, repr=False)

    def start(self) -> None:
        self._last_heartbeat = time.monotonic()
        self._last_summary = self._last_heartbeat
        self._write_json(force=True)
        self._thread = threading.Thread(target=self._watch_loop, name="eval-progress", daemon=True)
        self._thread.start()
        log.info(
            "[%s] progress tracker on (heartbeat=%ds, summary=%ds, total_steps=%d)",
            self.label,
            int(self.heartbeat_sec),
            int(self.summary_sec),
            self.total_steps,
        )

    def stop(self, final_status: str = "completed") -> None:
        self.status = final_status
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._emit_summary(final=True)
        self._write_json(force=True)

    def fail(self, message: str) -> None:
        with self._lock:
            self.status = "failed"
            self.error = message
        self.stop(final_status="failed")

    def set_task(self, task: str) -> None:
        with self._lock:
            self.current_task = task

    def advance(self, message: str | None = None, steps: int = 1) -> None:
        with self._lock:
            self.completed_steps += steps
            if message:
                self.current_task = message

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            done = self.completed_steps
            total = max(self.total_steps, 1)
            elapsed = time.monotonic() - self.started_at
            pct = min(100.0, 100.0 * done / total)
            rate = done / elapsed if elapsed > 0 and done > 0 else 0.0
            remaining = total - done
            eta_sec = remaining / rate if rate > 0 else None
            return {
                "label": self.label,
                "status": self.status,
                "error": self.error,
                "updated_at": _utc_iso(),
                "elapsed_sec": round(elapsed, 1),
                "completed_steps": done,
                "total_steps": total,
                "percent": round(pct, 2),
                "current_task": self.current_task,
                "eta_sec": round(eta_sec, 1) if eta_sec is not None else None,
            }

    def _watch_loop(self) -> None:
        while not self._stop.wait(timeout=5.0):
            now = time.monotonic()
            if now - self._last_heartbeat >= self.heartbeat_sec:
                self._emit_heartbeat()
                self._last_heartbeat = now
            if now - self._last_summary >= self.summary_sec:
                self._emit_summary()
                self._last_summary = now
            self._write_json()

    def _emit_heartbeat(self) -> None:
        s = self.snapshot()
        log.info(
            "[%s] heartbeat ok | %.1f%% (%d/%d) | %s | elapsed %ds",
            self.label,
            s["percent"],
            s["completed_steps"],
            s["total_steps"],
            s["current_task"],
            int(s["elapsed_sec"]),
        )

    def _emit_summary(self, final: bool = False) -> None:
        s = self.snapshot()
        tag = "FINAL" if final else "progress"
        eta = s["eta_sec"]
        eta_str = f"~{int(eta // 60)}m {int(eta % 60)}s" if eta is not None else "unknown"
        log.info(
            "[%s] %s | %.1f%% complete | %d/%d steps | task=%s | elapsed %s | ETA %s",
            self.label,
            tag,
            s["percent"],
            s["completed_steps"],
            s["total_steps"],
            s["current_task"],
            _fmt_duration(s["elapsed_sec"]),
            eta_str,
        )

    def _write_json(self, force: bool = False) -> None:
        if self.progress_path is None:
            return
        try:
            self.progress_path.parent.mkdir(parents=True, exist_ok=True)
            self.progress_path.write_text(json.dumps(self.snapshot(), indent=2))
        except OSError as exc:
            if force:
                log.warning("Could not write progress file %s: %s", self.progress_path, exc)


def _fmt_duration(sec: float) -> str:
    sec = int(sec)
    m, s = divmod(sec, 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}h{m:02d}m"
    return f"{m}m{s:02d}s"


def count_snapshot_years(proj, start_year: int, end_year: int) -> int:
    years = proj["snapshot_year"].unique()
    return int(sum(1 for y in years if start_year <= int(y) <= end_year))


def estimate_search_steps(
    n_configs: int,
    splits: dict[str, tuple[int, int]],
    proj,
    *,
    include_sps_baselines: int = 3,
) -> int:
    """One step = one (config, split) backtest; SPS baselines + per-year work grouped per backtest."""
    n_splits = len(splits)
    per_config = n_configs * n_splits
    return include_sps_baselines + per_config