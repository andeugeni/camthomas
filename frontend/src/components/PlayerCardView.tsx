"use client";

import { useState, useEffect, type ReactNode } from "react";
import { PlayerCard } from "@/data/mockPlayers";
import {
  currentFantasyPts, perGame, trueShooting, ftPct,
  fmtPct, fmtPctPoints, fmtNum, pctColor, shortTeam, shortPos, normaliseActual,
  fantasyChartYAxis, productYear, seasonFantasyPts, SNAPSHOT_YEAR,
} from "@/data/playerUtils";
import {
  LineChart, Line,
  XAxis, YAxis, Tooltip, ResponsiveContainer, ReferenceLine,
} from "recharts";
import SiteNav from "@/components/SiteNav";
import styles from "@/styles/PlayerCardView.module.css";
import { buildHorizonBands, type UncertaintyModel } from "@/data/projectionUncertainty";
import { minutesAdjusted, minutesFpts } from "@/data/minutesAdjusted";
import { teamAccent } from "@/data/teamColors";

type ProjectionModel = "me" | "camthomas" | "sps";
type CardView = "outlook" | "box" | "percentiles" | "comps";

/** Season ending in `endYear` (2027 → "2026–27"). */
function nbaSeason(endYear: number): string {
  return `${endYear - 1}–${String(endYear).slice(-2)}`;
}

const VIEW_TABS: { id: CardView; label: string; blurb: string }[] = [
  { id: "outlook", label: "Outlook", blurb: "Years 0–4. Year 0 is the 2026–27 season." },
  { id: "box", label: "Box score", blurb: "This season counting stats" },
  { id: "percentiles", label: "Profile", blurb: "Percentile ranks vs league" },
  { id: "comps", label: "Comps", blurb: "Closest ten seasons, for reading style" },
];

function defaultProjectionModel(player: PlayerCard): ProjectionModel {
  if (minutesAdjusted(player.player_id)) return "me";
  return player.camthomas_y1 != null ? "camthomas" : "sps";
}

function bandModel(model: ProjectionModel): UncertaintyModel {
  return model === "sps" ? "sps" : "camthomas";
}

function getProj(player: PlayerCard, model: ProjectionModel, i: number): number {
  if (model === "me") {
    const adjusted = minutesFpts(player.player_id, i);
    if (adjusted != null) return adjusted;
  }
  let v: number | null | undefined;
  if (model === "me" || model === "camthomas") {
    v = player[`camthomas_y${i}` as keyof PlayerCard] as number | null;
    if (v == null || v <= 0) {
      v = player[`proj_fpts_y${i}` as keyof PlayerCard] as number | null;
    }
  } else {
    v = player[`proj_fpts_y${i}` as keyof PlayerCard] as number | null;
  }
  return v != null && v > 0 ? v : 0;
}

function modelLabel(model: ProjectionModel): string {
  if (model === "me") return "ME-CAMTHOMAS";
  if (model === "camthomas") return "CAMTHOMAS";
  return "SPS";
}

function modelColor(model: ProjectionModel): string {
  if (model === "me") return "var(--proj-me)";
  if (model === "camthomas") return "#c084fc";
  return "#9aa3b0";
}

function ModelToggle({ model, onChange, player, className }: {
  model: ProjectionModel;
  onChange: (m: ProjectionModel) => void;
  player: PlayerCard;
  className?: string;
}) {
  return (
    <div className={`${styles.modelToggle} ${className ?? ""}`} role="group" aria-label="Projection model">
      <button
        type="button"
        className={`${styles.modelBtn} ${model === "me" ? styles.modelBtnActiveMe : ""}`}
        onClick={() => onChange("me")}
        disabled={!minutesAdjusted(player.player_id)}
      >
        ME-CAMTHOMAS
      </button>
      <button
        type="button"
        className={`${styles.modelBtn} ${model === "camthomas" ? styles.modelBtnActive : ""}`}
        onClick={() => onChange("camthomas")}
        disabled={!player?.camthomas_y1}
      >
        CAMTHOMAS
      </button>
      <button
        type="button"
        className={`${styles.modelBtn} ${model === "sps" ? styles.modelBtnActive : ""}`}
        onClick={() => onChange("sps")}
      >
        SPS
      </button>
    </div>
  );
}

function StatBar({ label, value, rank }: { label: string; value: string; rank: number }) {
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

function ProjectionChart({
  player,
  model,
}: {
  player: PlayerCard;
  model: ProjectionModel;
}) {
  const ACTUAL_YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027] as const;

  const actuals = ACTUAL_YEARS.map(yr => {
    const raw = player[`actual_fpts_${yr}` as keyof PlayerCard] as number | null;
    let val: number | null = raw != null ? normaliseActual(raw, player.g) : null;
    if (val == null && yr === SNAPSHOT_YEAR && (player.season ?? SNAPSHOT_YEAR) === SNAPSHOT_YEAR) {
      const live = currentFantasyPts(player);
      val = live > 0 ? live : null;
    }
    if (val === null) return null;
    return { year: String(yr), actual: val };
  }).filter((d): d is { year: string; actual: number } => d !== null);

  const projData = buildHorizonBands(player, bandModel(model), SNAPSHOT_YEAR, h => getProj(player, model, h));

  const yValues: number[] = [
    ...actuals.map(d => d.actual),
    ...(["me", "sps", "camthomas"] as const).flatMap(m =>
      buildHorizonBands(player, bandModel(m), SNAPSHOT_YEAR, h => getProj(player, m, h)).flatMap(b => [
        b.proj, b.lo, b.hi,
      ]),
    ),
  ];
  const { domainMax: yMax, ticks: yTicks } = fantasyChartYAxis(yValues);

  const futureYears = projData.map(d => d.year);
  const allYears = [...ACTUAL_YEARS.map(String), ...futureYears].filter(
    (y, i, arr) => arr.indexOf(y) === i,
  );

  const actualMap = Object.fromEntries(actuals.map(d => [d.year, d.actual]));
  const anchorYear = String(SNAPSHOT_YEAR - 1);

  const combined = allYears.map(year => {
    const actual = actualMap[year] ?? null;
    const row = Number(year) >= SNAPSHOT_YEAR ? projData.find(d => d.year === year) : undefined;
    let proj = row?.proj != null && row.proj > 0 ? row.proj : null;
    if (proj == null && year === anchorYear && actual != null) proj = actual;
    const lo = row && row.sigma > 0 ? row.lo : null;
    const hi = row && row.sigma > 0 ? row.hi : null;
    return { year, actual, proj, lo, hi };
  });

  const hasPlotData =
    actuals.length > 0 || combined.some(d => d.proj != null && d.proj > 0);

  const projStroke = modelColor(model);

  const ciTicks = combined.filter(
    d => Number(d.year) >= SNAPSHOT_YEAR && d.lo != null && d.hi != null && d.lo < d.hi,
  );

  return (
    <div className={styles.chartWrap}>
      <div className={styles.chartHeader}>
        <div className={styles.chartTitleBlock}>
          <span className={styles.chartTitle}>Fantasy points · career arc</span>
          <span className={styles.chartHint}>
            Year 0 is the full-season projection of {nbaSeason(SNAPSHOT_YEAR)}, made from seasons through {nbaSeason(SNAPSHOT_YEAR - 1)}. Solid line is this season’s pace. Vertical ticks = 90% backtest RMSE
          </span>
        </div>
      </div>

      {!hasPlotData ? (
        <div className={styles.chartEmpty}>No projection data for this player yet.</div>
      ) : (
        <div className={styles.chartPlot}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={combined} margin={{ top: 14, right: 12, bottom: 4, left: 4 }}>
              <XAxis
                dataKey="year"
                interval="preserveStartEnd"
                tick={{ fill: "#5c677a", fontSize: 11, fontFamily: "DM Mono" }}
                axisLine={{ stroke: "#252d3d" }}
                tickLine={false}
              />
              <YAxis
                domain={[0, yMax]}
                ticks={yTicks}
                allowDecimals={false}
                tick={{ fill: "#5c677a", fontSize: 11, fontFamily: "DM Mono" }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  background: "#12161f", border: "1px solid #323c50",
                  borderRadius: 2, fontSize: 12, fontFamily: "DM Mono",
                }}
                labelStyle={{ color: "#9aa6b8" }}
                itemStyle={{ color: "#e8edf4" }}
                formatter={(val: number | string) =>
                  typeof val === "number" && Number.isFinite(val) ? val.toFixed(1) : "—"
                }
              />
              <ReferenceLine
                x={String(SNAPSHOT_YEAR)}
                stroke="#323c50"
                strokeDasharray="4 4"
                label={{
                  value: `Y0 · ${SNAPSHOT_YEAR}`,
                  position: "top",
                  fill: "#5c677a",
                  fontSize: 11,
                  fontFamily: "DM Mono",
                }}
              />
              {ciTicks.map(d => (
                <ReferenceLine
                  key={`ci-${d.year}`}
                  segment={[
                    { x: d.year, y: d.lo as number },
                    { x: d.year, y: d.hi as number },
                  ]}
                  stroke="#3a4558"
                  strokeWidth={3}
                  strokeLinecap="round"
                  ifOverflow="extendDomain"
                />
              ))}
              <Line
                type="monotone"
                dataKey="actual"
                stroke="#f4f6fa"
                strokeWidth={2.25}
                dot={{ r: 3, fill: "#f4f6fa", strokeWidth: 0 }}
                activeDot={{ r: 5 }}
                connectNulls
                isAnimationActive={false}
                name="Actual"
              />
              <Line
                type="monotone"
                dataKey="proj"
                stroke={projStroke}
                strokeWidth={2}
                strokeDasharray="6 4"
                dot={false}
                connectNulls={false}
                isAnimationActive={false}
                name="Proj"
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}

function CompSparkline({ trajectory }: { trajectory: (number | null)[] }) {
  const labels = ["−3", "−2", "−1", "0", "+1", "+2", "+3"];
  const data = trajectory.map((v, i) => ({ x: labels[i], v }));
  const vals = trajectory.filter((v): v is number => v !== null && v > 0);
  const maxV = vals.length > 0 ? Math.max(...vals) : 30;

  return (
    <div className={styles.sparkPlot}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 2, right: 2, bottom: 0, left: 2 }}>
          <ReferenceLine x="0" stroke="#283044" strokeDasharray="2 2" />
          <Line type="monotone" dataKey="v" stroke="#9aa3b0" strokeWidth={1.5} dot={false} connectNulls isAnimationActive={false} />
          <YAxis domain={[0, Math.ceil(maxV * 1.15)]} hide />
          <XAxis dataKey="x" hide />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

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
  if (score >= 55) return "var(--avg)";
  return "var(--text3)";
}

function CompsSection({ comps }: { comps: PlayerComp[] }) {
  const [limit, setLimit] = useState(5);
  if (!comps?.length) return null;
  const visible = comps.slice(0, limit);

  return (
    <section className={styles.section}>
      <div className={styles.compSectionHead}>
        <h3 className={styles.inkBarStandalone}>Comparable players</h3>
        <button
          type="button"
          className={styles.compToggle}
          onClick={() => setLimit(l => (l >= 10 ? 5 : 10))}
        >
          {limit >= 10 ? "Show 5" : "Show 10"}
        </button>
      </div>
      <p className={styles.panelIntro}>
        Closest historical seasons, for reference. CAMTHOMAS weights every comp at similarity 45
        or above on a separate global scale.
      </p>
      <div className={styles.compList}>
        {visible.map(comp => (
          <div key={`${comp.player_id}-${comp.comp_year}`} className={styles.compCard}>
            <span className={styles.compRank}>{comp.rank}</span>
            <div className={styles.compMeta}>
              <span className={styles.compName}>{comp.player}</span>
              <span className={styles.compSub}>
                {comp.comp_year} · age {comp.comp_age}
              </span>
            </div>
            <span
              className={`${styles.compSimPill} mono`}
              style={{ color: simColor(comp.similarity), borderColor: "var(--border)" }}
            >
              {comp.similarity.toFixed(0)} sim
            </span>
            <div className={styles.compSpark}>
              <CompSparkline trajectory={comp.trajectory} />
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

function FiveYearTable({ player, model }: { player: PlayerCard; model: ProjectionModel }) {
  const rows = buildHorizonBands(player, bandModel(model), SNAPSHOT_YEAR, h => getProj(player, model, h)).map((b, i) => ({
    productYear: productYear(b.horizon),
    season: nbaSeason(Number(b.year)),
    age: b.age,
    proj: b.proj,
    lo: b.lo,
    hi: b.hi,
    sigma: b.sigma,
    highlight: i === 0,
  }));

  const projColor = model === "me" ? "var(--proj-me)" : model === "camthomas" ? "var(--proj-cam)" : "var(--proj)";

  return (
    <div className={styles.tableScroll}>
      <table className={styles.fiveYearTable}>
        <thead>
          <tr>
            <th>Year</th>
            <th>Season</th>
            <th>Age</th>
            <th>Proj</th>
            <th>90% range</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(r => (
            <tr key={r.season} className={r.highlight ? styles.rowHighlight : undefined}>
              <td className="mono">{r.productYear}</td>
              <td className="mono">{r.season}</td>
              <td className="mono">{r.age}</td>
              <td className="mono" style={{ color: projColor, fontWeight: 500 }}>
                {r.proj > 0 ? r.proj.toFixed(1) : model === "me" ? "0.0" : "—"}
              </td>
              <td className="mono" style={{ color: "var(--text3)", fontSize: "0.72rem" }}>
                {r.sigma > 0 && Number.isFinite(r.lo) ? `${r.lo.toFixed(1)}–${r.hi.toFixed(1)}` : "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function InkPanel({
  title,
  alt,
  children,
}: {
  title: string;
  alt?: boolean;
  children: ReactNode;
}) {
  return (
    <div className={`${styles.statsPanel} ${alt ? styles.statsPanelAlt : ""}`}>
      <h3 className={styles.inkBar}>{title}</h3>
      {children}
    </div>
  );
}

function StatsColumn({ player }: { player: PlayerCard }) {
  const ts = trueShooting(player);
  const ftPct_ = ftPct(player);
  const h = player.height_in ?? 0;

  return (
  <>
    <InkPanel title="Vitals">
      <div className={styles.vitalGrid}>
        <VitalRow label="Height" value={`${Math.floor(h / 12)}'${h % 12}"`} />
        <VitalRow label="Weight" value={`${fmtNum(Math.floor(player.weight_lbs ?? 0))} lb`} />
        <VitalRow label="MPG" value={fmtNum(player.mpg)} />
        <VitalRow label="Draft" value={player.draft_pick != null ? `#${player.draft_pick}` : "Undrafted"} />
      </div>
    </InkPanel>
    <InkPanel title="Scoring" alt>
      <StatBar label="True Shoot %" value={fmtPct(ts)} rank={player.ts_pct_rank ?? 50} />
      <StatBar label="Free Throw %" value={fmtPct(ftPct_)} rank={player.ft_pct_rank ?? 50} />
      <StatBar label="Usage %" value={fmtPct(player.usg_pct)} rank={player.usg_pct_rank ?? 50} />
    </InkPanel>
    <InkPanel title="Tendencies">
      <StatBar label="3PT Freq" value={fmtPct(player.x3_freq)} rank={player.x3_freq_rank ?? 50} />
      <StatBar label="FT Freq" value={fmtPct(player.ft_freq)} rank={player.ft_freq_rank ?? 50} />
    </InkPanel>
    <InkPanel title="Playmaking" alt>
      <StatBar label="Assist %" value={fmtPct(player.ast_pct)} rank={player.ast_pct_rank ?? 50} />
      <StatBar label="Turnover %" value={fmtPct(player.tov_pct)} rank={player.tov_pct_rank ?? 50} />
    </InkPanel>
    <InkPanel title="Defense">
      <StatBar label="Rebound %" value={fmtPct(player.trb_pct)} rank={player.trb_pct_rank ?? 50} />
      <StatBar label="Block %" value={fmtPctPoints(player.blk_pct)} rank={player.blk_pct_rank ?? 50} />
      <StatBar label="Steal %" value={fmtPctPoints(player.stl_pct)} rank={player.stl_pct_rank ?? 50} />
    </InkPanel>
  </>
  );
}

export default function PlayerCardView({ player, comps }: { player: PlayerCard; comps?: PlayerComp[] }) {
  const [model, setModel] = useState<ProjectionModel>(() => defaultProjectionModel(player));
  const [view, setView] = useState<CardView>("outlook");
  const pg = perGame(player);
  const fpts = seasonFantasyPts(player);
  const spsY1 = getProj(player, "sps", 1);
  const camY1 = getProj(player, "camthomas", 1);
  const meY0 = getProj(player, "me", 1);
  const h = player.height_in ?? 0;
  const hasComps = Boolean(comps?.length);
  const hasCarmelo = player.camthomas_y1 != null;
  const projColor = model === "camthomas" ? "#c084fc" : "#9aa3b0";
  const accent = teamAccent(player.tm);

  useEffect(() => {
    setView("outlook");
    setModel(defaultProjectionModel(player));
  }, [player.player_id, player.camthomas_y1]);

  useEffect(() => {
    if (view === "comps" && !hasComps) setView("outlook");
  }, [view, hasComps]);

  return (
    <div className={`${styles.card} fade-up`}>
      <div className={styles.navSlot}>
        <SiteNav current="players" />
      </div>
      <header className={styles.header}>
        <div
          className={styles.headshotWrap}
          style={{ borderLeft: `3px solid ${accent}` }}
        >
          <img
            className={styles.headshot}
            src={`https://cdn.nba.com/headshots/nba/latest/1040x760/${player.nba_person_id}.png`}
            onError={e => { (e.target as HTMLImageElement).src = "/fallback-silhouette.svg"; }}
            alt=""
          />
        </div>
        <div className={styles.headerLeft}>
          <h1 className={`${styles.playerName} cond`}>{player.player}</h1>
          <div className={styles.headerMeta}>
            <span className={styles.team} style={{ color: accent }}>{shortTeam(player.tm)}</span>
            <span className={styles.sep}>·</span>
            <span className={styles.pos}>{shortPos(player.pos)}</span>
            <span className={styles.sep}>·</span>
            <span className={styles.age}>{player.age} yrs · {player.g} gp</span>
            <span className={styles.sep}>·</span>
            <span className={styles.vitalsInline}>
              {Math.floor(h / 12)}′{h % 12}″ · {fmtNum(Math.floor(player.weight_lbs ?? 0))} lb · {fmtNum(player.mpg)} mpg
            </span>
          </div>
        </div>
        <div className={styles.headerRight}>
          <div className={styles.bigStat}>
            <span className={`${styles.bigStatVal} mono cond`}>
              {Number.isFinite(fpts) ? fpts.toFixed(1) : "—"}
            </span>
            <span className={styles.bigStatLabel}>{SNAPSHOT_YEAR} season · fpts/g</span>
            {spsY1 > 0 && (
              <span className={`${styles.bigStatSub} mono`}>
                {minutesAdjusted(player.player_id) ? `ME y0 · ${meY0.toFixed(1)} · ` : ""}
                SPS y0 · {spsY1.toFixed(1)}
                {camY1 > 0 ? ` · CAM y0 · ${camY1.toFixed(1)}` : ""}
              </span>
            )}
          </div>
        </div>
      </header>

      <section className={styles.chartPermanent} aria-label="Projection chart">
        <ProjectionChart player={player} model={model} />
        <div className={styles.chartFooter}>
          {hasCarmelo ? (
            <ModelToggle model={model} onChange={setModel} player={player} />
          ) : (
            <span className={styles.chartFooterLabel}>SPS projection</span>
          )}
          <div className={styles.chartSwatches}>
            <span className={styles.swatch}>
              <span className={`${styles.swatchLine} ${styles.swatchLineActual}`} /> Actual
            </span>
            <span className={styles.swatch}>
              <span className={`${styles.swatchLine} ${styles.swatchLineProj}`} style={{ borderColor: projColor }} />
              {modelLabel(model)}
            </span>
            <span className={styles.swatch}>
              <span className={styles.swatchTick} /> 90% tick
            </span>
          </div>
        </div>
      </section>

      <nav className={styles.viewNav} aria-label="Player detail views">
        <div className={styles.viewTabs} role="tablist">
          {VIEW_TABS.map(tab => {
            if (tab.id === "comps" && !hasComps) return null;
            const active = view === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                aria-controls={`panel-${tab.id}`}
                className={`${styles.viewTab} ${active ? styles.viewTabActive : ""}`}
                onClick={() => setView(tab.id)}
              >
                <span className={styles.viewTabLabel}>{tab.label}</span>
                {tab.id === "comps" && hasComps && (
                  <span className={styles.viewTabBadge}>{comps!.length}</span>
                )}
              </button>
            );
          })}
        </div>
        <p className={styles.viewBlurb}>
          {VIEW_TABS.find(t => t.id === view)?.blurb}
        </p>
      </nav>

      <div className={styles.viewPanels}>
        {view === "outlook" && (
          <div id="panel-outlook" role="tabpanel" className={styles.viewPanel}>
            <section className={styles.section}>
              <h3 className={styles.inkBarStandalone}>
                Years 0–4
                {model !== "sps" && (
                  <span
                    className={styles.modelBadge}
                    style={model === "me" ? { color: "var(--proj-me)" } : undefined}
                  >
                    {modelLabel(model)}
                  </span>
                )}
              </h3>
              <FiveYearTable player={player} model={model} />
            </section>
          </div>
        )}

        {view === "box" && (
          <div id="panel-box" role="tabpanel" className={styles.viewPanel}>
            <section className={styles.section}>
              <h3 className={styles.inkBarStandalone}>Per game · {SNAPSHOT_YEAR} season</h3>
              <div className={styles.projGrid}>
                <ProjStat label="PTS" value={fmtNum(pg.pts)} />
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
              <h3 className={styles.inkBarStandalone}>Bio</h3>
              <div className={styles.bioGrid}>
                <BioItem label="Height" value={`${Math.floor(h / 12)}′${h % 12}″`} />
                <BioItem label="Weight" value={`${fmtNum(Math.floor(player.weight_lbs ?? 0))} lb`} />
                <BioItem label="MPG" value={fmtNum(player.mpg)} />
                <BioItem
                  label="Draft"
                  value={player.draft_pick != null ? `#${player.draft_pick}` : "Undrafted"}
                />
              </div>
            </section>
          </div>
        )}

        {view === "percentiles" && (
          <div id="panel-percentiles" role="tabpanel" className={styles.viewPanel}>
            <p className={styles.panelIntro}>
              Dots and bars vs league for players with qualifying minutes.
            </p>
            <div className={styles.percentilesGrid}>
              <StatsColumn player={player} />
            </div>
          </div>
        )}

        {view === "comps" && hasComps && (
          <div id="panel-comps" role="tabpanel" className={styles.viewPanel}>
            <CompsSection comps={comps!} />
          </div>
        )}
      </div>
    </div>
  );
}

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

function BioItem({ label, value }: { label: string; value: string }) {
  return (
    <div className={styles.bioItem}>
      <span className={styles.bioLabel}>{label}</span>
      <span className={`${styles.bioValue} mono`}>{value}</span>
    </div>
  );
}