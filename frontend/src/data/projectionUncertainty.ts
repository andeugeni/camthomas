import uncertainty from "@/data/projection_uncertainty.json";

export type UncertaintyModel = "sps" | "camthomas";

type HorizonKey = "1" | "2" | "3" | "4" | "5";
type AgeBucket = "<=23" | "24-27" | "28-31" | "32-35" | "36+";

const Z = (uncertainty as { zSigma: number }).zSigma ?? 1.645;

export function ageBucket(age: number): AgeBucket {
  const a = Math.round(age);
  if (a <= 23) return "<=23";
  if (a <= 27) return "24-27";
  if (a <= 31) return "28-31";
  if (a <= 35) return "32-35";
  return "36+";
}

function rmse(model: UncertaintyModel, horizon: number, age: number): number {
  const methods = (uncertainty as {
    methods: Record<UncertaintyModel, Record<HorizonKey, Record<string, number>>>;
  }).methods;
  const h = String(horizon) as HorizonKey;
  const bucket = ageBucket(age);
  const row = methods[model]?.[h];
  if (!row) return 5;
  return row[bucket] ?? row._pool ?? 5;
}

/** Age during the forecast season. Horizon 1 is product year 0: the card age. */
export function ageAtHorizon(
  playerAge: number,
  baseYear: number,
  playerSeason: number | undefined,
  horizon: number,
): number {
  const season = playerSeason ?? baseYear;
  return playerAge + (baseYear - season) + horizon - 1;
}

export type PriorProjectionFields = {
  prior_proj_y1?: number | null;
  prior_carmelo_y1?: number | null;
};

/** Band + table center = current snapshot projection (proj_fpts_y* / carmelo_y*). */
export function projectionCenter(
  _player: PriorProjectionFields,
  _model: UncertaintyModel,
  horizon: number,
  getCurrent: (h: number) => number,
): number {
  return getCurrent(horizon);
}

export function fantasyPtsBand(
  center: number,
  model: UncertaintyModel,
  horizon: number,
  age: number,
): { lo: number; hi: number; sigma: number } {
  if (!center || center <= 0) {
    return { lo: 0, hi: 0, sigma: 0 };
  }
  const sigma = rmse(model, horizon, age) * Z;
  return { lo: center - sigma, hi: center + sigma, sigma };
}

export function buildHorizonBands(
  player: PriorProjectionFields & { age: number; season?: number },
  model: UncertaintyModel,
  baseYear: number,
  getCurrent: (h: number) => number,
  horizons: number[] = [1, 2, 3, 4, 5],
) {
  return horizons.map(i => {
    // File column y{i} is product year i-1. Year 0 sits on the actual-season tick.
    const year = baseYear + i - 1;
    const age = ageAtHorizon(player.age, baseYear, player.season, i);
    const proj = projectionCenter(player, model, i, getCurrent);
    const { lo, hi, sigma } = fantasyPtsBand(proj, model, i, age);
    return { horizon: i, year: String(year), proj, lo, hi, sigma, age };
  });
}