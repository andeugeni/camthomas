"use client";

import { useEffect, useRef, useState } from "react";
import type { ModelEvaluationResponse } from "@/lib/modelEvaluation";
import styles from "@/styles/AboutModal.module.css";
import modalStyles from "@/styles/ModelComparisonModal.module.css";

function pct(x: number): string {
  return `${(x * 100).toFixed(1)}%`;
}

function fmt(n: number, d = 1): string {
  return Number.isFinite(n) ? n.toFixed(d) : "—";
}

export default function ModelComparisonModal({ onClose }: { onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [data, setData] = useState<ModelEvaluationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    ref.current?.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = "";
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch("/redraft-projections/eval", {
          headers: { Accept: "application/json" },
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const json = (await res.json()) as ModelEvaluationResponse;
        if (!cancelled) setData(json);
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : "Failed to load evaluation");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const winner =
    data?.rank_error_winner === "camthomas"
      ? "CAMTHOMAS"
      : data?.rank_error_winner === "sps"
        ? "SPS"
        : null;

  return (
    <dialog
      ref={ref}
      className={styles.dialog}
      onClick={e => {
        if (e.target === ref.current) onClose();
      }}
    >
      <div className={styles.inner}>
        <button className={styles.close} onClick={onClose} aria-label="Close" type="button">
          ✕
        </button>

        <h1 className={styles.title}>Top {data?.top_k ?? 100} model check</h1>

        {loading && <p className={modalStyles.muted}>Crunching ranks…</p>}
        {error && <p className={modalStyles.error}>{error}</p>}

        {data && !error && (
          <>
            <p className={modalStyles.lead}>{data.summary}</p>
            <p className={modalStyles.muted}>
              Eligible pool: {data.eligible_count} players (≥20 games). Outcome = DK fpts/g in{" "}
              {data.actual_season_label} snapshot; projections = year-0 model outputs ranked
              against that same pool.
            </p>

            <table className={modalStyles.table}>
              <thead>
                <tr>
                  <th scope="col">Metric</th>
                  <th scope="col">CAMTHOMAS</th>
                  <th scope="col">SPS</th>
                </tr>
              </thead>
              <tbody>
                <MetricRow
                  label="Top-100 precision"
                  hint="Predicted top 100 that actually finished top 100"
                  cam={pct(data.camthomas.top_k_precision)}
                  sps={pct(data.sps.top_k_precision)}
                  camWin={
                    data.camthomas.top_k_precision > data.sps.top_k_precision
                  }
                  spsWin={data.sps.top_k_precision > data.camthomas.top_k_precision}
                />
                <MetricRow
                  label="Top-100 recall"
                  hint="Actual top 100 captured in predicted top 100"
                  cam={pct(data.camthomas.top_k_recall)}
                  sps={pct(data.sps.top_k_recall)}
                  camWin={data.camthomas.top_k_recall > data.sps.top_k_recall}
                  spsWin={data.sps.top_k_recall > data.camthomas.top_k_recall}
                />
                <MetricRow
                  label="Mean rank error"
                  hint="Among actual top 100: avg |proj rank − actual rank|"
                  cam={fmt(data.camthomas.mean_rank_error_actual_top)}
                  sps={fmt(data.sps.mean_rank_error_actual_top)}
                  camWin={
                    data.camthomas.mean_rank_error_actual_top <
                    data.sps.mean_rank_error_actual_top
                  }
                  spsWin={
                    data.sps.mean_rank_error_actual_top <
                    data.camthomas.mean_rank_error_actual_top
                  }
                />
                <MetricRow
                  label="Mean fpts error"
                  hint="Among actual top 100: avg |proj − actual| fpts/g"
                  cam={fmt(data.camthomas.mean_fpts_mae_actual_top)}
                  sps={fmt(data.sps.mean_fpts_mae_actual_top)}
                  camWin={
                    data.camthomas.mean_fpts_mae_actual_top <
                    data.sps.mean_fpts_mae_actual_top
                  }
                  spsWin={
                    data.sps.mean_fpts_mae_actual_top <
                    data.camthomas.mean_fpts_mae_actual_top
                  }
                />
                <MetricRow
                  label="Rank correlation (ρ)"
                  hint="Spearman ρ: projected vs actual rank, full pool"
                  cam={fmt(data.camthomas.spearman_rank, 3)}
                  sps={fmt(data.sps.spearman_rank, 3)}
                  camWin={data.camthomas.spearman_rank > data.sps.spearman_rank}
                  spsWin={data.sps.spearman_rank > data.camthomas.spearman_rank}
                />
                <MetricRow
                  label="Head-to-head (actual top 100)"
                  hint="Times closer rank than the other model"
                  cam={fmt(data.camthomas.rank_duels_won_vs_other, 1)}
                  sps={fmt(data.sps.rank_duels_won_vs_other, 1)}
                  camWin={
                    data.camthomas.rank_duels_won_vs_other >
                    data.sps.rank_duels_won_vs_other
                  }
                  spsWin={
                    data.sps.rank_duels_won_vs_other >
                    data.camthomas.rank_duels_won_vs_other
                  }
                />
              </tbody>
            </table>

            {winner && (
              <p className={modalStyles.verdict}>
                Tighter top-100 ranks: <strong>{winner}</strong>
              </p>
            )}
          </>
        )}
      </div>
    </dialog>
  );
}

function MetricRow({
  label,
  hint,
  cam,
  sps,
  camWin,
  spsWin,
}: {
  label: string;
  hint: string;
  cam: string;
  sps: string;
  camWin: boolean;
  spsWin: boolean;
}) {
  return (
    <tr>
      <th scope="row" title={hint}>
        {label}
      </th>
      <td className={camWin ? modalStyles.better : undefined}>{cam}</td>
      <td className={spsWin ? modalStyles.better : undefined}>{sps}</td>
    </tr>
  );
}