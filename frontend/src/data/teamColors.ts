import { shortTeam } from "./playerUtils";

/** Primary identity color for broadcast-style accents (headshot frame, sidebar selection). */
const TEAM_ACCENT: Record<string, string> = {
  ATL: "#e03a3e",
  BOS: "#007a33",
  BKN: "#ffffff",
  CHA: "#1d1160",
  CHI: "#ce1141",
  CLE: "#860038",
  DAL: "#00538c",
  DEN: "#fec524",
  DET: "#c8102e",
  GSW: "#ffc72c",
  HOU: "#ce1141",
  IND: "#fdbb30",
  LAC: "#c8102e",
  LAL: "#fdb927",
  MEM: "#5d76a9",
  MIA: "#98002e",
  MIL: "#00471b",
  MIN: "#78be20",
  NOP: "#0c2340",
  NYK: "#f58426",
  OKC: "#007ac1",
  ORL: "#0077c0",
  PHI: "#006bb6",
  PHX: "#e56020",
  POR: "#e03a3e",
  SAC: "#5a2d81",
  SAS: "#c4ced4",
  TOR: "#ce1141",
  UTA: "#002b5c",
  WAS: "#002b5c",
};

/** `tm` may be a full team name or a 3-letter code from exports. */
export function teamAccent(tm: string): string {
  const key = (tm?.trim() ?? "").toUpperCase();
  if (key.length <= 4 && TEAM_ACCENT[key]) return TEAM_ACCENT[key];
  const abbr = shortTeam(tm);
  return TEAM_ACCENT[abbr] ?? "#8b96a8";
}