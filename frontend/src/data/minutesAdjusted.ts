import raw from "@/data/minutes_adjusted.json";

/** Year 0–4 fantasy points after rescaling CAMTHOMAS by engine minutes / SPS minutes. */
export type MinutesAdjusted = {
  engine_mpg: number;
  sps_mpg: number;
  y: number[];
};

const TABLE = raw as Record<string, MinutesAdjusted>;

export function minutesAdjusted(playerId: string): MinutesAdjusted | null {
  return TABLE[playerId] ?? null;
}

/** File horizon is 1–5. Product year 0 is index 0. */
export function minutesFpts(playerId: string, fileHorizon: number): number | null {
  const row = TABLE[playerId];
  if (!row) return null;
  const value = row.y[fileHorizon - 1];
  return value != null && Number.isFinite(value) ? value : null;
}
