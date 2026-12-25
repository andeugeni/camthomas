import type { PlayerCard } from "@/data/mockPlayers";
import { seasonFantasyPts } from "@/data/playerUtils";
import {
  ACTUAL_SEASON,
  type RedraftModel,
  loadRedraftPlayerPool,
  rankEligiblePlayers,
  projectedY1Fpts,
} from "@/lib/redraftProjections";

export const TOP_K = 100;

export interface ModelEvalMetrics {
  /** Share of model-predicted top K that landed in actual top K (0–1). */
  top_k_precision: number;
  /** Share of actual top K the model placed in its predicted top K (0–1). */
  top_k_recall: number;
  /** Mean |proj rank − actual rank| among players in the actual top K. */
  mean_rank_error_actual_top: number;
  /** Mean |projected fpts/g − actual fpts/g| among actual top K. */
  mean_fpts_mae_actual_top: number;
  /** Spearman ρ between projected rank and actual rank (full eligible pool). */
  spearman_rank: number;
  /** Head-to-head: players in actual top K where this model beats the other on rank error. */
  rank_duels_won_vs_other: number;
}

export interface ModelEvaluationResponse {
  top_k: number;
  actual_season: number;
  actual_season_label: string;
  eligible_count: number;
  camthomas: ModelEvalMetrics;
  sps: ModelEvalMetrics;
  /** Lower mean rank error on actual top K wins; ties if within 0.05. */
  rank_error_winner: RedraftModel | "tie";
  summary: string;
}

function spearman(xs: number[], ys: number[]): number {
  const n = xs.length;
  if (n < 2) return 0;

  const rank = (arr: number[]) => {
    const order = arr
      .map((v, i) => ({ v, i }))
      .sort((a, b) => a.v - b.v);
    const out = new Array<number>(n);
    for (let j = 0; j < n; ) {
      let k = j;
      while (k + 1 < n && order[k + 1]!.v === order[j]!.v) k += 1;
      const avg = (j + k) / 2 + 1;
      for (let t = j; t <= k; t++) out[order[t]!.i] = avg;
      j = k + 1;
    }
    return out;
  };

  const rx = rank(xs);
  const ry = rank(ys);
  let sumD2 = 0;
  for (let i = 0; i < n; i++) {
    const d = rx[i]! - ry[i]!;
    sumD2 += d * d;
  }
  return 1 - (6 * sumD2) / (n * (n * n - 1));
}

function metricsForModel(
  pool: PlayerCard[],
  model: RedraftModel,
  actualRanks: Map<PlayerCard, number>,
  actualTop: Set<PlayerCard>,
  otherRanks: Map<PlayerCard, number>,
): ModelEvalMetrics {
  const projRanks = rankEligiblePlayers(pool, p => projectedY1Fpts(p, model));

  const predTop = new Set<PlayerCard>();
  for (const p of pool) {
    if (projRanks.get(p)! <= TOP_K) predTop.add(p);
  }

  let overlap = 0;
  predTop.forEach(p => {
    if (actualTop.has(p)) overlap += 1;
  });

  let rankErrSum = 0;
  let fptsErrSum = 0;
  let duelsWon = 0;

  for (const p of pool) {
    if (!actualTop.has(p)) continue;
    const ar = actualRanks.get(p)!;
    const pr = projRanks.get(p)!;
    rankErrSum += Math.abs(pr - ar);
    const actualF = seasonFantasyPts(p, ACTUAL_SEASON);
    const projF = projectedY1Fpts(p, model);
    fptsErrSum += Math.abs(projF - actualF);

    const otherErr = Math.abs(otherRanks.get(p)! - ar);
    const myErr = Math.abs(pr - ar);
    if (myErr < otherErr) duelsWon += 1;
    else if (myErr === otherErr) duelsWon += 0.5;
  }

  const actualTopCount = actualTop.size;
  const actualRanksList: number[] = [];
  const projRanksList: number[] = [];
  for (const p of pool) {
    actualRanksList.push(actualRanks.get(p)!);
    projRanksList.push(projRanks.get(p)!);
  }

  return {
    top_k_precision: overlap / TOP_K,
    top_k_recall: actualTopCount > 0 ? overlap / actualTopCount : 0,
    mean_rank_error_actual_top:
      actualTopCount > 0 ? rankErrSum / actualTopCount : 0,
    mean_fpts_mae_actual_top: actualTopCount > 0 ? fptsErrSum / actualTopCount : 0,
    spearman_rank: spearman(projRanksList, actualRanksList),
    rank_duels_won_vs_other: duelsWon,
  };
}

export function buildModelTop100Evaluation(): ModelEvaluationResponse {
  const pool = loadRedraftPlayerPool();
  const actualRanks = rankEligiblePlayers(pool, p => seasonFantasyPts(p, ACTUAL_SEASON));

  const actualTop = new Set<PlayerCard>();
  for (const p of pool) {
    if (actualRanks.get(p)! <= TOP_K) actualTop.add(p);
  }

  const camRanks = rankEligiblePlayers(pool, p => projectedY1Fpts(p, "camthomas"));
  const spsRanks = rankEligiblePlayers(pool, p => projectedY1Fpts(p, "sps"));

  const camthomas = metricsForModel(pool, "camthomas", actualRanks, actualTop, spsRanks);
  const sps = metricsForModel(pool, "sps", actualRanks, actualTop, camRanks);

  const diff = camthomas.mean_rank_error_actual_top - sps.mean_rank_error_actual_top;
  let rank_error_winner: RedraftModel | "tie" = "tie";
  if (Math.abs(diff) > 0.05) {
    rank_error_winner = diff < 0 ? "camthomas" : "sps";
  }

  const camLabel = "CAMTHOMAS";
  const spsLabel = "SPS";
  let summary: string;
  if (rank_error_winner === "camthomas") {
    summary = `${camLabel} ranks the actual top ${TOP_K} more tightly (mean rank error ${camthomas.mean_rank_error_actual_top.toFixed(1)} vs ${sps.mean_rank_error_actual_top.toFixed(1)}).`;
  } else if (rank_error_winner === "sps") {
    summary = `${spsLabel} ranks the actual top ${TOP_K} more tightly (mean rank error ${sps.mean_rank_error_actual_top.toFixed(1)} vs ${camthomas.mean_rank_error_actual_top.toFixed(1)}).`;
  } else {
    summary = `Rank accuracy on the actual top ${TOP_K} is effectively even between ${camLabel} and ${spsLabel}.`;
  }

  return {
    top_k: TOP_K,
    actual_season: ACTUAL_SEASON,
    actual_season_label: "2026–27",
    eligible_count: pool.length,
    camthomas,
    sps,
    rank_error_winner,
    summary,
  };
}