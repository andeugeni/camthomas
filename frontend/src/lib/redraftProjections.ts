import { MOCK_PLAYERS, PlayerCard } from "@/data/mockPlayers";
import {
  category,
  seasonFantasyPts,
  shortPos,
  shortTeam,
  SNAPSHOT_YEAR,
} from "@/data/playerUtils";
import historyData from "@/data/redraft_board_history.json";
import { minutesFpts } from "@/data/minutesAdjusted";

/** Prior completed season — market-proxy rank until ADP is wired. */
export const MARKET_SEASON = 2026;

/** Current snapshot year on cards (= ongoing 2026–27 season stats). */
export const ACTUAL_SEASON = SNAPSHOT_YEAR;

const MIN_GAMES = 20;

export type RedraftModel = "me" | "camthomas" | "sps";

export interface PlayerStatLine {
  fpts: number;
  pts: number;
  trb: number;
  ast: number;
  stl: number;
  blk: number;
}

export interface RedraftBoardPlayer {
  player_id: string;
  player: string;
  pos: string;
  pos_tags: string[];
  tm: string;
  age: number;
  market_rank: number;
  actual_rank: number;
  proj_rank: number;
  /** market_rank − proj_rank (positive = model likes them more than market proxy). */
  delta: number;
  rank_best: number;
  rank_worst: number;
  rank_avg: number;
  rank_stddev: number;
  market_fpts_pg: number;
  proj_fpts_y1: number;
  projected: PlayerStatLine;
  actual: PlayerStatLine;
  tier: string;
  ci_lo_y1: number | null;
  ci_hi_y1: number | null;
  wow_proj_rank: number | null;
  wow_market_rank: number | null;
}

export interface RedraftBoardResponse {
  as_of: string;
  week_id: string;
  snapshot_year: number;
  market_label: string;
  market_season: number;
  actual_season: number;
  actual_season_label: string;
  model: RedraftModel;
  model_label: string;
  player_count: number;
  risers: number;
  fallers: number;
  players: RedraftBoardPlayer[];
}

type HistorySnapshot = {
  as_of: string;
  model?: RedraftModel;
  players: Record<string, { market_rank: number; proj_rank: number }>;
};

export function loadRedraftPlayerPool(): PlayerCard[] {
  return loadPlayers().filter(eligible);
}

export function projectedY1Fpts(p: PlayerCard, model: RedraftModel): number {
  return projY1(p, model);
}

export function rankEligiblePlayers<T>(
  items: T[],
  score: (t: T) => number,
): Map<T, number> {
  return assignRanks(items, score);
}

function loadPlayers(): PlayerCard[] {
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const raw = require("@/data/player_cards.json") as PlayerCard[];
    return raw.length > 0 ? raw : MOCK_PLAYERS;
  } catch {
    return MOCK_PLAYERS;
  }
}

function eligible(p: PlayerCard): boolean {
  return (p.g ?? 0) >= MIN_GAMES;
}

function projY1(p: PlayerCard, model: RedraftModel): number {
  if (model === "me") {
    const adjusted = minutesFpts(p.player_id, 1);
    if (adjusted != null) return adjusted;
  }
  if ((model === "me" || model === "camthomas") && p.camthomas_y1 != null && p.camthomas_y1 > 0) {
    return p.camthomas_y1;
  }
  return p.proj_y1 ?? 0;
}

function numField(p: PlayerCard, key: string): number {
  const v = p[key as keyof PlayerCard];
  return typeof v === "number" && Number.isFinite(v) ? v : 0;
}

function actualLine(p: PlayerCard, year: number): PlayerStatLine {
  const y = String(year);
  return {
    fpts: seasonFantasyPts(p, year),
    pts: numField(p, `actual_pts_${y}`),
    trb: numField(p, `actual_trb_${y}`),
    ast: numField(p, `actual_ast_${y}`),
    stl: numField(p, `actual_stl_${y}`),
    blk: numField(p, `actual_blk_${y}`),
  };
}

function projectedLine(p: PlayerCard, model: RedraftModel): PlayerStatLine {
  const fpts = projY1(p, model);
  return {
    fpts,
    pts: numField(p, "proj_pts_y1"),
    trb: numField(p, "proj_trb_y1"),
    ast: numField(p, "proj_ast_y1"),
    stl: numField(p, "proj_stl_y1"),
    blk: numField(p, "proj_blk_y1"),
  };
}

/** Position eligibility tags for tab filters (FantasyPros-style). */
export function posTagsFromCard(p: PlayerCard): string[] {
  const raw = (p.pos ?? "").toUpperCase();
  const tags = new Set<string>();
  const map: Record<string, string[]> = {
    "POINT GUARD": ["PG", "G"],
    PG: ["PG", "G"],
    "SHOOTING GUARD": ["SG", "G"],
    SG: ["SG", "G"],
    GUARD: ["PG", "SG", "G"],
    G: ["PG", "SG", "G"],
    "SMALL FORWARD": ["SF", "F"],
    SF: ["SF", "F"],
    "POWER FORWARD": ["PF", "F"],
    PF: ["PF", "F"],
    FORWARD: ["SF", "PF", "F"],
    F: ["SF", "PF", "F"],
    CENTER: ["C"],
    C: ["C"],
  };
  for (const [key, vals] of Object.entries(map)) {
    if (raw.includes(key)) vals.forEach(t => tags.add(t));
  }
  if (tags.size === 0) tags.add(shortPos(p.pos));
  return Array.from(tags);
}

function isoWeekId(d: Date): string {
  const utc = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
  const day = utc.getUTCDay() || 7;
  utc.setUTCDate(utc.getUTCDate() + 4 - day);
  const yearStart = new Date(Date.UTC(utc.getUTCFullYear(), 0, 1));
  const week = Math.ceil(((utc.getTime() - yearStart.getTime()) / 86400000 + 1) / 7);
  return `${utc.getUTCFullYear()}-W${String(week).padStart(2, "0")}`;
}

function mondayAsOf(d: Date): string {
  const copy = new Date(d);
  const day = copy.getDay();
  const diff = day === 0 ? -6 : 1 - day;
  copy.setDate(copy.getDate() + diff);
  return copy.toISOString().slice(0, 10);
}

function assignRanks<T>(
  items: T[],
  score: (t: T) => number,
): Map<T, number> {
  const sorted = [...items].sort((a, b) => score(b) - score(a));
  const ranks = new Map<T, number>();
  sorted.forEach((item, i) => ranks.set(item, i + 1));
  return ranks;
}

function previousSnapshot(model: RedraftModel): HistorySnapshot | null {
  const snapshots = (historyData as { snapshots?: HistorySnapshot[] }).snapshots ?? [];
  const forModel = snapshots.filter(s => !s.model || s.model === model);
  return forModel.length > 0 ? forModel[forModel.length - 1]! : null;
}

export function buildRedraftBoard(
  model: RedraftModel = "camthomas",
  asOf: Date = new Date(),
): RedraftBoardResponse {
  const pool = loadPlayers().filter(eligible);
  const marketRanks = assignRanks(pool, p => seasonFantasyPts(p, MARKET_SEASON));
  const actualRanks = assignRanks(pool, p => seasonFantasyPts(p, ACTUAL_SEASON));
  const projRanks = assignRanks(pool, p => projY1(p, model));

  const prev = previousSnapshot(model);
  let risers = 0;
  let fallers = 0;

  const players: RedraftBoardPlayer[] = pool.map(p => {
    const market_rank = marketRanks.get(p)!;
    const actual_rank = actualRanks.get(p)!;
    const proj_rank = projRanks.get(p)!;
    const delta = market_rank - proj_rank;
    const pf = projY1(p, model);

    let wow_proj_rank: number | null = null;
    let wow_market_rank: number | null = null;
    const prevRow = prev?.players[p.player_id];
    if (prevRow) {
      wow_proj_rank = proj_rank - prevRow.proj_rank;
      wow_market_rank = market_rank - prevRow.market_rank;
      if (wow_proj_rank < 0) risers += 1;
      if (wow_proj_rank > 0) fallers += 1;
    }

    const rank_best = Math.min(market_rank, proj_rank);
    const rank_worst = Math.max(market_rank, proj_rank);
    const rank_avg = Math.round(((market_rank + proj_rank) / 2) * 10) / 10;
    const rank_stddev =
      Math.round((Math.sqrt(((market_rank - rank_avg) ** 2 + (proj_rank - rank_avg) ** 2) / 2)) * 10) /
      10;

    return {
      player_id: p.player_id,
      player: p.player,
      pos: shortPos(p.pos),
      pos_tags: posTagsFromCard(p),
      tm: shortTeam(p.tm),
      age: p.age,
      market_rank,
      actual_rank,
      proj_rank,
      delta,
      rank_best,
      rank_worst,
      rank_avg,
      rank_stddev,
      market_fpts_pg: seasonFantasyPts(p, MARKET_SEASON),
      proj_fpts_y1: pf,
      projected: projectedLine(p, model),
      actual: actualLine(p, ACTUAL_SEASON),
      tier: category(pf),
      ci_lo_y1: p.ci_lo_y1 ?? null,
      ci_hi_y1: p.ci_hi_y1 ?? null,
      wow_proj_rank,
      wow_market_rank,
    };
  });

  players.sort((a, b) => a.proj_rank - b.proj_rank);

  const modelLabel =
    model === "me"
      ? "ME-CAMTHOMAS (year 0)"
      : model === "camthomas"
        ? "CAMTHOMAS (year 0)"
        : "SPS (year 0)";

  return {
    as_of: mondayAsOf(asOf),
    week_id: isoWeekId(asOf),
    snapshot_year: ACTUAL_SEASON,
    market_label: `${MARKET_SEASON} season finish (DK fpts/g)`,
    market_season: MARKET_SEASON,
    actual_season: ACTUAL_SEASON,
    actual_season_label: "2026–27",
    model,
    model_label: modelLabel,
    player_count: players.length,
    risers,
    fallers,
    players,
  };
}

export function parseRedraftModel(value: string | null): RedraftModel {
  if (value === "sps") return "sps";
  if (value === "camthomas") return "camthomas";
  return "me";
}