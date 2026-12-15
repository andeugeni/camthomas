"use client";

import { useState } from "react";
import { PlayerCard } from "@/data/mockPlayers";
import {
  currentFantasyPts, perGame, trueShooting, ftPct,
  fmtPct, fmtNum, pctColor, shortTeam, shortPos, normaliseActual,
  fantasyChartYAxis, seasonFantasyPts, SNAPSHOT_YEAR,
} from "@/data/playerUtils";
import {
  AreaChart, Area, LineChart, Line,
  XAxis, YAxis, Tooltip, ResponsiveContainer, ReferenceLine,
} from "recharts";
import styles from "@/styles/PlayerCardView.module.css";
import { buildHorizonBands } from "@/data/projectionUncertainty";

type ProjectionModel = "sps" | "camthomas";

function getProj(player: PlayerCard, model: ProjectionModel, i: number): number {
  let v: number | null | undefined;
  if (model === "camthomas") {
    v = player[`carmelo_y${i}` as keyof PlayerCard] as number | null;
    if (v == null || v <= 0) {
      v = player[`proj_fpts_y${i}` as keyof PlayerCard] as number | null;
    }
  } else {
    v = player[`proj_fpts_y${i}` as keyof PlayerCard] as number | null;
  }
  return v != null && v > 0 ? v : 0;
}


// ── ModelToggle ───────────────────────────────────────────────────────────────

interface ModelToggleProps {
  model: ProjectionModel;
  onChange: (m: ProjectionModel) => void;
  player: PlayerCard;
  className?: string;
}

function ModelToggle({ model, onChange, player, className }: ModelToggleProps) {
  return (
    <div className={`${styles.modelToggle} ${className ?? ""}`}>
      <button
        className={`${styles.modelBtn} ${model === "sps" ? styles.modelBtnActive : ""}`}
        onClick={() => onChange("sps")}
      >
        SPS
      </button>
      <button
        className={`${styles.modelBtn} ${model === "camthomas" ? styles.modelBtnActive : ""}`}
        onClick={() => onChange("camthomas")}
        disabled={!player?.carmelo_y1}
      >
        CAMTHOMAS
      </button>
    </div>
  );
}

// ── StatBar ──────────────────────────────────────────────────────────────────

function StatBar({ label, value, rank }: {
  label: string; value: string; rank: number;
}) {
  const color = pctColor(rank);
  return (
    <div className={styles.statBar}>
      <span className={styles.statBarLabel}>{label}</span>
      <span className={`${styles.statBarValue} mono`}>{value}</span>
      <div className={styles.statBarTrack}>
        <div className={styles.statBarFill} style={{ width: `${rank}%`, background: color }} />
      </div>
      <span className={styles.dot} style={{ background: color }} />
    </div>
  );
}

// ── ProjectionChart ───────────────────────────────────────────────────────────

function ProjectionChart({
  player,
  model,
  onModelChange,
}: {
  player: PlayerCard;
  model: ProjectionModel;
  onModelChange: (m: ProjectionModel) => void;
}) {
  const hasCarmelo = player.carmelo_y1 != null;
  const BASE_YEAR = 2027;
  const ACTUAL_YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027] as const;

  const actuals = ACTUAL_YEARS.map(yr => {
    const raw = player[`actual_fpts_${yr}` as keyof PlayerCard] as number | null;
    let val: number | null =
      raw != null ? normaliseActual(raw, player.g) : null;
    if (val == null && yr === BASE_YEAR && (player.season ?? BASE_YEAR) === BASE_YEAR) {
      const live = currentFantasyPts(player);
      val = live > 0 ? live : null;
    }
    if (val === null) return null;
    return { year: String(yr), actual: val };
  }).filter((d): d is { year: string; actual: number } => d !== null);

  const projData = buildHorizonBands(
    player,
    model,
    BASE_YEAR,
    h => getProj(player, model, h),
  );

  const yValues: number[] = [
    ...actuals.map(d => d.actual),
    ...(["sps", "camthomas"] as const).flatMap(m =>
      buildHorizonBands(player, m, BASE_YEAR, h => getProj(player, m, h)).flatMap(b => [
        b.proj,
        b.lo,
        b.hi,
      ]),
    ),
  ];
  const { domainMax: yMax, ticks: yTicks } = fantasyChartYAxis(yValues);

  const futureYears = projData.map(d => d.year);
  const allYears = [...ACTUAL_YEARS.map(String), ...futureYears].filter(
    (y, i, arr) => arr.indexOf(y) === i,
  );

  const actualMap = Object.fromEntries(actuals.map(d => [d.year, d.actual]));

  const anchorYear = String(BASE_YEAR - 1);

  const combined = allYears.map(year => {
    const y = Number(year);
    const actual = actualMap[year] ?? null;
    const row = y >= BASE_YEAR ? projData.find(d => d.year === year) : undefined;
    let proj = row?.proj != null && row.proj > 0 ? row.proj : null;
    // Continue dashed line from last actual into first forecast year
    if (proj == null && year === anchorYear && actual != null) {
      proj = actual;
    }
    const lo = row && row.sigma > 0 ? row.lo : null;
    const hi = row && row.sigma > 0 ? row.hi : null;
    return { year, actual, proj, lo, hi };
  });

  const bandGradId = `ci-${player.player_id}-${model}`;

  const projColor = model === "camthomas" ? "#a855f7" : "#8884d8";

  return (
    <div className={styles.chartWrap}>
      <div className={styles.chartHeader}>
        <span className={`${styles.chartTitle} cond`}>Fantasy Pts Projection</span>
        <div className={styles.chartHeaderEnd}>
          {hasCarmelo && (
            <ModelToggle
              model={model}
              onChange={onModelChange}
              player={player}
              className={styles.modelToggleChart}
            />
          )}
          <div className={styles.chartLegend}>
            <span className={styles.legendActual}>— Actual</span>
            <span className={styles.legendProj} style={{ color: projColor }}>
              - - {model === "camthomas" ? "CAMTHOMAS" : "SPS"}
            </span>
            <span className={styles.legendCI}>90% interval</span>
          </div>
        </div>
      </div>
      <div className={styles.chartPlot}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart
            data={combined}
            margin={{ top: 8, right: 8, bottom: 0, left: 4 }}
          >
            <defs>
              <linearGradient id={bandGradId} x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={projColor} stopOpacity={0.28} />
                <stop offset="95%" stopColor={projColor} stopOpacity={0.04} />
              </linearGradient>
            </defs>
            <XAxis
              dataKey="year"
              tick={{ fill: "#505a69", fontSize: 10, fontFamily: "DM Mono" }}
              axisLine={{ stroke: "#1e2430" }}
              tickLine={false}
            />
            <YAxis
              domain={[0, yMax]}
              ticks={yTicks}
              allowDecimals={false}
              tick={{ fill: "#505a69", fontSize: 10, fontFamily: "DM Mono" }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              contentStyle={{
                background: "#111318", border: "1px solid #252d3a",
                borderRadius: 6, fontSize: 11, fontFamily: "DM Mono",
              }}
              labelStyle={{ color: "#8a95a3" }}
              itemStyle={{ color: "#e8ecf1" }}
              formatter={(val: number | string) =>
                typeof val === "number" && Number.isFinite(val) ? val.toFixed(1) : "—"
              }
            />
            <ReferenceLine x={String(BASE_YEAR)} stroke="#252d3a" strokeDasharray="3 3" />
            <Area
              type="monotone"
              dataKey="hi"
              name="90% hi"
              stroke="none"
              fill={`url(#${bandGradId})`}
              connectNulls
              isAnimationActive={false}
              legendType="none"
            />
            <Area
              type="monotone"
              dataKey="lo"
              name="90% interval"
              stroke="none"
              fill={`url(#${bandGradId})`}
              connectNulls
              isAnimationActive={false}
            />
            <Area
              type="monotone"
              dataKey="actual"
              stroke="#2563eb"
              strokeWidth={3}
              fill="transparent"
              name="Actual"
              activeDot={{ r: 6 }}
              connectNulls
              isAnimationActive={false}
            />
            <Area
              type="monotone"
              dataKey="proj"
              stroke={projColor}
              strokeWidth={3}
              strokeDasharray="5 5"
              fill="transparent"
              name={model === "camthomas" ? "CAMTHOMAS" : "SPS"}
              connectNulls={false}
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

// ── CompSparkline ─────────────────────────────────────────────────────────────

function CompSparkline({ trajectory }: { trajectory: (number | null)[] }) {
  const labels = ["−3", "−2", "−1", "0", "+1", "+2", "+3"];
  const data = trajectory.map((v, i) => ({ x: labels[i], v }));
  const vals = trajectory.filter((v): v is number => v !== null && v > 0);
  const maxV = vals.length > 0 ? Math.max(...vals) : 30;

  return (
    <div className={styles.sparkPlot}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 4, right: 2, bottom: 0, left: 2 }}>
          <ReferenceLine x="0" stroke="#252d3a" strokeDasharray="2 2" />
          <Line
            type="monotone" dataKey="v"
            stroke="#a78bfa" strokeWidth={1.5}
            dot={false} connectNulls isAnimationActive={false}
          />
          <YAxis domain={[0, Math.ceil(maxV * 1.15)]} hide />
          <XAxis dataKey="x" hide />
          <Tooltip
            contentStyle={{
              background: "#111318", border: "1px solid #252d3a",
              borderRadius: 4, fontSize: 10, fontFamily: "DM Mono", padding: "2px 6px",
            }}
            labelStyle={{ color: "#505a69", fontSize: 9 }}
            itemStyle={{ color: "#e8ecf1" }}
            formatter={(val: number) => [val?.toFixed(1) ?? "—", "fpts/g"]}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

// ── CompsSection ──────────────────────────────────────────────────────────────

export type PlayerComp = {
  rank: number;
  player: string;
  player_id: string;
  comp_year: number;
  comp_age: number;
  similarity: number;
  trajectory: (number | null)[];
};

function simColor(score: number): string {
  if (score >= 80) return "var(--good)";
  if (score >= 55) return "var(--avg, #f59e0b)";
  return "var(--text3)";
}

function CompsSection({ comps }: { comps: PlayerComp[] }) {
  if (!comps || comps.length === 0) return null;
  return (
    <section className={styles.section}>
      <h3 className={`${styles.sectionTitle} cond`}>10 Most Comparable Players</h3>
      <div className={styles.compGrid}>
        {comps.map((comp) => (
          <div key={comp.player_id + comp.comp_year} className={styles.compCard}>
            <div className={styles.compHeader}>
              <span className={styles.compRank}>{comp.rank}</span>
              <div className={styles.compMeta}>
                <span className={`${styles.compName} cond`}>{comp.player}</span>
                <span className={styles.compSub}>
                  YEAR: {comp.comp_year} · AGE: {comp.comp_age}
                </span>
              </div>
              <span
                className={`${styles.compSim} mono`}
                style={{ color: simColor(comp.similarity) }}
              >
                SIMILARITY SCORE: {comp.similarity.toFixed(0)}
              </span>
            </div>
            <CompSparkline trajectory={comp.trajectory} />
          </div>
        ))}
      </div>
    </section>
  );
}

// ── FiveYearTable ─────────────────────────────────────────────────────────────

function FiveYearTable({ player, model }: { player: PlayerCard; model: ProjectionModel }) {
  const baseYear = 2027;
  const rows = buildHorizonBands(
    player,
    model,
    baseYear,
    h => getProj(player, model, h),
  ).map(b => ({
    season: `${baseYear + b.horizon - 1}–${String(baseYear + b.horizon).slice(2)}`,
    age: b.age,
    proj: b.proj,
    lo: b.lo,
    hi: b.hi,
    sigma: b.sigma,
  }));

  const maxVal = Math.max(...rows.map(r => r.proj), 1);
  const projColor = model === "camthomas" ? "#a855f7" : "var(--proj)";

  return (
    <table className={styles.fiveYearTable}>
      <thead>
        <tr><th>Season</th><th>Age</th><th>Proj</th><th>Range</th><th></th></tr>
      </thead>
      <tbody>
        {rows.map(r => (
          <tr key={r.season}>
            <td className="mono">{r.season}</td>
            <td className="mono">{r.age}</td>
            <td className="mono" style={{ color: projColor, fontWeight: 500 }}>
              {r.proj > 0 ? r.proj.toFixed(1) : "—"}
            </td>
            <td className="mono" style={{ color: "var(--text3)", fontSize: "0.72rem" }}>
              {r.sigma > 0 && Number.isFinite(r.lo)
                ? `${r.lo.toFixed(1)}–${r.hi.toFixed(1)}`
                : "—"}
            </td>
            <td>
              <div className={styles.miniBar}>
                <div
                  className={styles.miniBarFill}
                  style={{
                    width: `${(r.proj / (maxVal * 1.1)) * 100}%`,
                    background: projColor,
                  }}
                />
              </div>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}



// ── Main component ────────────────────────────────────────────────────────────

export default function PlayerCardView({ player, comps }: {
  player: PlayerCard;
  comps?: PlayerComp[];
}) {
  const [model, setModel] = useState<ProjectionModel>("sps");

  const pg     = perGame(player);
  const fpts   = seasonFantasyPts(player);
  const spsY1  = getProj(player, "sps", 1);
  const ts     = trueShooting(player);
  const ftPct_ = ftPct(player);
  const pts_pg = pg.pts;

  return (
    <div className={`${styles.card} fade-up`}>

      {/* ── Header ───────────────────────────────────────── */}
      <div className={styles.header}>
        <img
          src={`https://cdn.nba.com/headshots/nba/latest/1040x760/${player.nba_person_id}.png`}
          onError={(e) => (e.target as HTMLImageElement).src = '/fallback-silhouette.png'}          
          alt={player.player}
          height="100"
        />
        <div className={styles.headerLeft}>
          <h1 className={`${styles.playerName} cond`}>{player.player}</h1>
          <div className={styles.headerMeta}>
            <span className={styles.team}>{shortTeam(player.tm)}</span>
            <span className={styles.sep}>·</span>
            <span className={styles.pos}>{shortPos(player.pos)}</span>
            <span className={styles.sep}>·</span>
            <span className={styles.age}>{player.age} YRS</span>
            <span className={styles.sep}>·</span>
            <span className={styles.age}>{player.g} G</span>
          </div>
        </div>
        <div className={styles.headerRight}>
          <div className={styles.bigStat}>
            <span className={`${styles.bigStatVal} mono`}>
              {Number.isFinite(fpts) ? fpts.toFixed(1) : "—"}
            </span>
            <span className={styles.bigStatLabel}>{SNAPSHOT_YEAR} season · fpts/g</span>
            {spsY1 > 0 && (
              <span className={`${styles.bigStatSub} mono`}>
                SPS y1 proj {spsY1.toFixed(1)}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* ── Body ─────────────────────────────────────────── */}
      <div className={styles.body}>

        {/* ── Left col ─────────────────────────────────── */}
        <div className={styles.leftCol}>
          <section className={styles.section}>
            <h3 className={`${styles.sectionTitle} cond`}>Vitals</h3>
            <div className={styles.vitalGrid}>
              <VitalRow 
                label="Height" 
                value={`${Math.floor((player.height_in ?? 0) / 12)}'${(player.height_in ?? 0) % 12}"`} 
              />
              <VitalRow 
                label="Weight"        
                value={fmtNum(Math.floor(player.weight_lbs ?? 0))} 
              />
              <VitalRow label="MPG"        value={fmtNum(player.mpg)} />
              <VitalRow label="Draft pick" value={player.draft_pick != null ? `#${player.draft_pick}` : "Undrafted"} />
            </div>
          </section>

          <section className={styles.section}>
            <h3 className={`${styles.sectionTitle} cond`}>Scoring</h3>
            <StatBar label="True Shoot %" value={fmtPct(ts)}             rank={player.ts_pct_rank ?? 50} />
            <StatBar label="Free Throw %" value={fmtPct(ftPct_)}         rank={player.ft_pct_rank ?? 50} />
            <StatBar label="Usage %"      value={fmtPct(player.usg_pct)} rank={player.usg_pct_rank ?? 50} />
          </section>

          <section className={styles.section}>
            <h3 className={`${styles.sectionTitle} cond`}>Tendencies</h3>
            <StatBar label="3PT Freq" value={fmtPct(player.x3_freq)} rank={player.x3_freq_rank ?? 50} />
            <StatBar label="FT Freq"  value={fmtPct(player.ft_freq)} rank={player.ft_freq_rank ?? 50} />
          </section>

          <section className={styles.section}>
            <h3 className={`${styles.sectionTitle} cond`}>Passing / Ball Handling</h3>
            <StatBar label="Assist %"   value={fmtPct(player.ast_pct)} rank={player.ast_pct_rank ?? 50} />
            <StatBar label="Turnover %" value={fmtPct(player.tov_pct)} rank={100 - (player.tov_pct_rank ?? 50)} />
          </section>

          <section className={styles.section}>
            <h3 className={`${styles.sectionTitle} cond`}>Defense / Rebounding</h3>
            <StatBar label="Rebound %" value={fmtPct(player.trb_pct)} rank={player.trb_pct_rank ?? 50} />
            <StatBar label="Block %"   value={fmtPct(player.blk_pct)} rank={player.blk_pct_rank ?? 50} />
            <StatBar label="Steal %"   value={fmtPct(player.stl_pct)} rank={player.stl_pct_rank ?? 50} />
          </section>
        </div>

        {/* ── Right col ────────────────────────────────── */}
        <div className={styles.rightCol}>

          <ProjectionChart player={player} model={model} onModelChange={setModel} />

          <section className={styles.section}>
            <h3 className={`${styles.sectionTitle} cond`}>This Season · Per Game</h3>
            <div className={styles.projGrid}>
              <ProjStat label="PTS" value={fmtNum(pts_pg)} />
              <ProjStat label="REB" value={fmtNum(pg.trb)} />
              <ProjStat label="AST" value={fmtNum(pg.ast)} />
              <ProjStat label="3PM" value={fmtNum(pg.x3p)} />
              <ProjStat label="FTM" value={fmtNum(pg.ft)} />
              <ProjStat label="STL" value={fmtNum(pg.stl)} />
              <ProjStat label="BLK" value={fmtNum(pg.blk)} />
              <ProjStat label="TOV" value={fmtNum(pg.tov)} neg />
            </div>
          </section>

          <section className={styles.section}>
            <h3 className={`${styles.sectionTitle} cond`}>
              5-Year Projection · Fpts/G
              {model === "camthomas" && (
                <span className={styles.modelBadge}>CAMTHOMAS</span>
              )}
            </h3>
            <FiveYearTable player={player} model={model} />
          </section>

          {comps && <CompsSection comps={comps} />}
        </div>
      </div>
    </div>
  );
}

// ── Sub-components ────────────────────────────────────────────────────────────

function VitalRow({ label, value }: { label: string; value: string }) {
  return (
    <div className={styles.vitalRow}>
      <span className={styles.vitalLabel}>{label}</span>
      <span className={`${styles.vitalValue} mono`}>{value}</span>
    </div>
  );
}

function ProjStat({ label, value, neg }: { label: string; value: string; neg?: boolean }) {
  return (
    <div className={styles.projStat}>
      <span className={`${styles.projStatVal} mono`} style={{ color: neg ? "var(--bad)" : "var(--text)" }}>
        {value}
      </span>
      <span className={styles.projStatLabel}>{label}</span>
    </div>
  );
}