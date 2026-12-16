// src/data/playerUtils.ts
// ─────────────────────────────────────────────────────────────────────────────
// All computed/derived values that the frontend needs but aren't in the CSV.
// Everything is derived from the raw counting stats that ARE in the CSV.
// ─────────────────────────────────────────────────────────────────────────────

import { PlayerCard } from "./mockPlayers";

// DraftKings scoring
const FW: Record<string, number> = {
  x2p: 1.5, x3p: 2.25, ft: 0.75,
  trb: 1.25, ast: 1.5, stl: 2.0, blk: 2.0, tov: -1,
};


// ── Per-game stats derived from raw totals ────────────────────────────────────

export function perGame(p: PlayerCard) {
  const g = p.g || 1;
  return {
    pts:  p.pts  / g,
    x2p:  p.x2p  / g,
    x3p:  p.x3p  / g,
    ft:   p.ft   / g,
    trb:  p.trb  / g,
    ast:  p.ast  / g,
    stl:  p.stl  / g,
    blk:  p.blk  / g,
    tov:  p.tov  / g,
    orb:  p.orb  / g,
    drb:  p.drb  / g,
    fg:   p.fg   / g,
    fga:  p.fga  / g,
  };
}

/** Matches pipeline snapshot (see export_frontend --base-year). */
export const SNAPSHOT_YEAR = 2027;

/**
 * Product year 0 is the 2026–27 card season (SNAPSHOT_YEAR).
 * Stored projection columns stay y1–y5; product year k is column y{k+1}.
 */
export function productYear(fileHorizon: number): number {
  return fileHorizon - 1;
}

// ── Current-season fantasy pts/g from raw totals ──────────────────────────────

export function currentFantasyPts(p: PlayerCard): number {
  const g = p.g || 1;
  return (
    (p.x2p / g) * FW.x2p +
    (p.x3p / g) * FW.x3p +
    (p.ft  / g) * FW.ft  +
    (p.trb / g) * FW.trb +
    (p.ast / g) * FW.ast +
    (p.stl / g) * FW.stl +
    (p.blk / g) * FW.blk +
    (p.tov / g) * FW.tov
  );
}

// ── Derived shooting stats (when advanced CSV fields are null) ────────────────

export function trueShooting(p: PlayerCard): number | null {
  if (p.ts_pct != null) return p.ts_pct;
  const denom = 2 * (p.fga + 0.44 * p.fta);
  return denom > 0 ? p.pts / denom : null;
}

export function ftPct(p: PlayerCard): number | null {
  if (p.ft_pct != null) return p.ft_pct;
  return p.fta > 0 ? p.ft / p.fta : null;
}

// ── Display helpers ───────────────────────────────────────────────────────────

export function fmtHeight(inches: number | null | undefined): string {
  if (!inches) return "—";
  return `${Math.floor(inches / 12)}'${inches % 12}"`;
}

export function fmtPct(v: number | null | undefined, decimals = 1): string {
  if (v == null || isNaN(v)) return "—";
  // Fractions (TS%, shot frequencies, FT%) are stored on 0–1.
  // Counting-style rates above 1 are already percentage points.
  const scaled = Math.abs(v) <= 1 ? v * 100 : v;
  return `${scaled.toFixed(decimals)}%`;
}

/** BLK% and STL% are percentage points even when the value is 1 or below. */
export function fmtPctPoints(v: number | null | undefined, decimals = 1): string {
  if (v == null || isNaN(v)) return "—";
  return `${v.toFixed(decimals)}%`;
}

export function fmtNum(v: number | null | undefined, decimals = 1): string {
  if (v == null || isNaN(v)) return "—";
  return v.toFixed(decimals);
}

// ── Percentile color ──────────────────────────────────────────────────────────

export function pctColor(rank: number): string {
  if (rank >= 75) return "var(--good)";
  if (rank >= 40) return "var(--mid)";
  return "var(--bad)";
}

// ── Short team name (CSV has full name like "OKLAHOMA CITY THUNDER") ──────────

export function shortTeam(tm: string): string {
  const MAP: Record<string, string> = {
    "ATLANTA HAWKS": "ATL", "BOSTON CELTICS": "BOS",
    "BROOKLYN NETS": "BKN", "CHARLOTTE HORNETS": "CHA",
    "CHICAGO BULLS": "CHI", "CLEVELAND CAVALIERS": "CLE",
    "DALLAS MAVERICKS": "DAL", "DENVER NUGGETS": "DEN",
    "DETROIT PISTONS": "DET", "GOLDEN STATE WARRIORS": "GSW",
    "HOUSTON ROCKETS": "HOU", "INDIANA PACERS": "IND",
    "LOS ANGELES CLIPPERS": "LAC", "LOS ANGELES LAKERS": "LAL",
    "MEMPHIS GRIZZLIES": "MEM", "MIAMI HEAT": "MIA",
    "MILWAUKEE BUCKS": "MIL", "MINNESOTA TIMBERWOLVES": "MIN",
    "NEW ORLEANS PELICANS": "NOP", "NEW YORK KNICKS": "NYK",
    "OKLAHOMA CITY THUNDER": "OKC", "ORLANDO MAGIC": "ORL",
    "PHILADELPHIA 76ERS": "PHI", "PHOENIX SUNS": "PHX",
    "PORTLAND TRAIL BLAZERS": "POR", "SACRAMENTO KINGS": "SAC",
    "SAN ANTONIO SPURS": "SAS", "TORONTO RAPTORS": "TOR",
    "UTAH JAZZ": "UTA", "WASHINGTON WIZARDS": "WAS",
  };
  return MAP[tm?.toUpperCase()] ?? tm?.slice(0, 3) ?? "—";
}

// ── Short position label ──────────────────────────────────────────────────────

export function shortPos(pos: string): string {
  const MAP: Record<string, string> = {
    "POINT GUARD": "PG", "SHOOTING GUARD": "SG", "SMALL FORWARD": "SF",
    "POWER FORWARD": "PF", "CENTER": "C",
    "PG": "PG", "SG": "SG", "SF": "SF", "PF": "PF", "C": "C",
    "GUARD": "G", "FORWARD": "F",
  };
  return MAP[pos?.toUpperCase()] ?? pos ?? "—";
}

// ── Category from proj_y1 ────────────────────────────────────────────────────

export function category(proj_fpts_y1: number): string {
  if (proj_fpts_y1 >= 55) return "MVP candidate";
  if (proj_fpts_y1 >= 45) return "Star";
  if (proj_fpts_y1 >= 35) return "Starter";
  if (proj_fpts_y1 >= 22) return "Rotation";
  return "Fringe";
}

// ── Historical actuals (per-game DK fpts from build_player_cards.py) ───────────

export function normaliseActual(raw: number, g?: number): number {
  if (!raw) return 0;
  // Legacy exports stored season totals; modern pipeline stores per-game only.
  if (raw > 200) return g ? raw / g : raw / 75;
  return raw;
}

/** DK fpts/g for a calendar season (snapshot year or historical actual_fpts_*). */
/** Shared Y-axis for projection chart (same scale for SPS vs CAMTHOMAS). */
export function fantasyChartYAxis(values: number[]): { domainMax: number; ticks: number[] } {
  const finite = values.filter(v => Number.isFinite(v) && v > 0);
  const peak = finite.length > 0 ? Math.max(...finite) : 45;
  const padded = peak * 1.06;

  // Elite seasons (high fpts/g): wider range → 10pt ticks; otherwise 5.
  const step = peak >= 52 || padded > 58 ? 10 : 5;
  const domainMax = Math.max(step * 2, Math.ceil(padded / step) * step);

  const ticks: number[] = [];
  for (let t = 0; t <= domainMax; t += step) ticks.push(t);
  return { domainMax, ticks };
}

export function seasonFantasyPts(p: PlayerCard, year: number = SNAPSHOT_YEAR): number {
  const key = `actual_fpts_${year}` as keyof PlayerCard;
  const raw = p[key] as number | null | undefined;
  if (raw != null && raw > 0) return normaliseActual(raw, p.g);

  const cardSeason = Math.round(Number(p.season) || year);
  if (cardSeason === year) {
    const live = currentFantasyPts(p);
    if (live > 0) return live;
  }
  return 0;
}
