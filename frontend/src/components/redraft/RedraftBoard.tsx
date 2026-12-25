"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useState } from "react";
import siteBtn from "@/styles/siteButton.module.css";
import type {
  PlayerStatLine,
  RedraftBoardPlayer,
  RedraftBoardResponse,
  RedraftModel,
} from "@/lib/redraftProjections";
import styles from "@/styles/redraftProjections.module.css";
import RedraftMethodology from "@/components/redraft/RedraftMethodology";
import MinutesSearchNote from "@/components/redraft/MinutesSearchNote";
import { teamAccent } from "@/data/teamColors";

const ModelComparisonModal = dynamic(() => import("@/components/ModelComparisonModal"), {
  ssr: false,
});

const POS_TABS = ["Overall", "PG", "SG", "SF", "PF", "G", "F", "C"] as const;
type PosTab = (typeof POS_TABS)[number];
type StatView = "projected" | "actual";

function matchesPos(row: RedraftBoardPlayer, tab: PosTab): boolean {
  if (tab === "Overall") return true;
  return row.pos_tags.includes(tab);
}

function fmt(n: number, d = 1): string {
  return Number.isFinite(n) ? n.toFixed(d) : "—";
}

function deltaClass(d: number): string {
  if (d > 0) return styles.deltaPos;
  if (d < 0) return styles.deltaNeg;
  return "";
}

export default function RedraftBoard() {
  const [data, setData] = useState<RedraftBoardResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [model, setModel] = useState<RedraftModel>("me");
  const [posTab, setPosTab] = useState<PosTab>("Overall");
  const [statView, setStatView] = useState<StatView>("actual");
  const [search, setSearch] = useState("");
  const [methodologyOpen, setMethodologyOpen] = useState(false);
  const [minutesNoteOpen, setMinutesNoteOpen] = useState(false);
  const [modelEvalOpen, setModelEvalOpen] = useState(false);

  const fetchBoard = useCallback(async (m: RedraftModel) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`/redraft-projections?model=${m}`, {
        headers: { Accept: "application/json" },
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setData((await res.json()) as RedraftBoardResponse);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load board");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchBoard(model);
  }, [model, fetchBoard]);

  const rows = useMemo(() => {
    if (!data) return [];
    let list = data.players.filter(p => matchesPos(p, posTab));
    if (search.trim()) {
      const q = search.toLowerCase();
      list = list.filter(
        p =>
          p.player.toLowerCase().includes(q) ||
          p.tm.toLowerCase().includes(q),
      );
    }
    if (statView === "actual") {
      list.sort((a, b) => a.actual_rank - b.actual_rank);
    } else {
      list.sort((a, b) => a.proj_rank - b.proj_rank);
    }
    return list;
  }, [data, posTab, search, statView]);

  const displayRank = (row: RedraftBoardPlayer) =>
    statView === "actual" ? row.actual_rank : row.proj_rank;

  const displayStats = (row: RedraftBoardPlayer): PlayerStatLine =>
    statView === "actual" ? row.actual : row.projected;

  const camProjected = statView === "projected" && model !== "sps";
  const fptsSource =
    statView === "actual" ? "DK total" : model === "me" ? "ME" : model === "camthomas" ? "CAM" : "SPS · DK";
  const countSource = statView === "actual" ? "Season" : "SPS";
  const statLegend =
    statView === "actual"
      ? "Fpts is the DraftKings total for this season. Pts, Reb, Ast, Stl, and Blk are season averages and leave out threes, free throws, and turnovers, so the row does not add up to Fpts."
      : camProjected
        ? "Fpts is the year-0 total for 2026–27 from the selected model. Pts, Reb, Ast, Stl, and Blk stay SPS and leave out threes, free throws, and turnovers, so the row does not add up to Fpts."
        : "Fpts is the SPS year-0 DraftKings total for 2026–27. Pts, Reb, Ast, Stl, and Blk are SPS rates and leave out threes, free throws, and turnovers, so the row does not add up to Fpts.";

  return (
    <div className={styles.fpPage}>
      <header className={styles.fpHeader}>
        <div className={styles.brandBlock}>
          <h1 className={`${styles.fpLogo} cond`}>FANTASY BASKETBALL RANKINGS</h1>
          <p className={styles.fpSub}>
            {data?.model_label ?? "CAMTHOMAS"} · market proxy = prior-season DK finish
            {data ? ` · ${data.player_count} players` : ""}
          </p>
        </div>
        <Link href="/" className={`${siteBtn.btn} ${styles.backLink}`}>
          ← Explorer
        </Link>
      </header>

      <div className={styles.toolbar}>
        <nav className={styles.posTabs} aria-label="Position filter">
          {POS_TABS.map(tab => (
            <button
              key={tab}
              type="button"
              className={posTab === tab ? styles.posTabActive : styles.posTab}
              onClick={() => setPosTab(tab)}
            >
              {tab}
            </button>
          ))}
        </nav>

        <div className={styles.fpControls}>
          <div className={styles.controlGroup}>
            <span className={styles.controlLabel}>View</span>
            <div className={styles.segment} role="group" aria-label="Stat view">
              <button
                type="button"
                className={statView === "actual" ? styles.segmentOn : styles.segmentOff}
                onClick={() => setStatView("actual")}
              >
                Actual
                <span className={styles.segmentHint}>
                  {data?.actual_season_label ?? "2026–27"}
                </span>
              </button>
              <button
                type="button"
                className={statView === "projected" ? styles.segmentOn : styles.segmentOff}
                onClick={() => setStatView("projected")}
              >
                Projected
              </button>
            </div>
          </div>
          <div className={styles.controlGroup}>
            <span className={styles.controlLabel}>Model</span>
            <div className={styles.segment} role="group" aria-label="Projection model">
              <button
                type="button"
                className={model === "me" ? styles.segmentOnMe : styles.segmentOff}
                onClick={() => setModel("me")}
              >
                ME-CAMTHOMAS
              </button>
              <button
                type="button"
                className={
                  model === "camthomas" ? styles.segmentOnCam : styles.segmentOff
                }
                onClick={() => setModel("camthomas")}
              >
                CAMTHOMAS
              </button>
              <button
                type="button"
                className={model === "sps" ? styles.segmentOn : styles.segmentOff}
                onClick={() => setModel("sps")}
              >
                SPS
              </button>
            </div>
          </div>
          <div className={styles.searchWrap}>
            <span className={styles.controlLabel}>Search</span>
            <input
              className={styles.fpSearch}
              placeholder="Player or team…"
              value={search}
              onChange={e => setSearch(e.target.value)}
              aria-label="Search players"
            />
          </div>
          {!loading && data && (
            <span className={styles.resultCount}>
              {rows.length}
              {search.trim() ? ` of ${data.players.length}` : ""} shown
            </span>
          )}
        </div>
      </div>

      {loading && <p className={styles.fpStatus}>Loading rankings…</p>}
      {error && <p className={styles.fpError}>{error}</p>}

      {!loading && !error && data && (
        <>
          <h2 className={styles.inkBarStandalone}>Rankings</h2>
          <p className={styles.statLegend}>{statLegend}</p>
          <div className={styles.tableWrap}>
          <table className={styles.fpTable}>
            <thead>
              <tr>
                <th className={styles.colRk}>#</th>
                <th className={styles.colPlayer}>Player</th>
                <th
                  className={styles.colNum}
                  title={
                    camProjected
                      ? "Year-0 fantasy points per game for the selected model. This total is adjusted; the counting columns are not."
                      : "DraftKings fantasy points per game, including threes, free throws, and turnovers."
                  }
                >
                  <span className={styles.colHeadLabel}>Fpts</span>
                  <span className={`${styles.colHeadSource} ${model === "me" ? styles.colHeadSourceMe : camProjected ? styles.colHeadSourceCam : ""}`}>
                    {fptsSource}
                  </span>
                </th>
                {(
                  [
                    ["Pts", "Points per game"],
                    ["Reb", "Rebounds per game"],
                    ["Ast", "Assists per game"],
                    ["Stl", "Steals per game"],
                    ["Blk", "Blocks per game"],
                  ] as const
                ).map(([label, hint], i) => (
                  <th
                    key={label}
                    className={`${styles.colNum} ${i === 0 ? styles.countStart : ""}`}
                    title={
                      statView === "projected"
                        ? `${hint}. SPS year 0 (2026–27). CAMTHOMAS adjusts the Fpts total only.`
                        : `${hint}. Season average. Fpts also includes threes, free throws, and turnovers.`
                    }
                  >
                    <span className={styles.colHeadLabel}>{label}</span>
                    <span className={styles.colHeadSource}>{countSource}</span>
                  </th>
                ))}
                <th className={`${styles.colNum} ${styles.colRankSpread}`} title="Best of market vs model rank">
                  Best
                </th>
                <th className={`${styles.colNum} ${styles.colRankSpread}`} title="Worst of market vs model rank">
                  Worst
                </th>
                <th className={`${styles.colNum} ${styles.colRankSpread}`}>Avg</th>
                <th
                  className={`${styles.colNum} ${styles.colRankSpread}`}
                  title="Spread between market & model rank"
                >
                  σ
                </th>
                <th className={styles.colNum} title="Market rank minus projected rank">
                  vs Mkt
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map(row => {
                const rk = displayRank(row);
                const s = displayStats(row);
                const accent = teamAccent(row.tm);
                return (
                  <tr key={row.player_id}>
                    <td
                      className={`${styles.mono} ${styles.colRk} ${styles.colRkAccent}`}
                      style={{ borderLeftColor: accent }}
                    >
                      {rk}
                    </td>
                    <td className={styles.colPlayer}>
                      <Link
                        href={`/?player=${encodeURIComponent(row.player_id)}`}
                        className={styles.playerLink}
                      >
                        {row.player}
                      </Link>
                      <span className={styles.playerMeta}>
                        <span style={{ color: accent }}>{row.tm}</span>
                        {" · "}
                        {row.pos_tags.join(" · ")}
                      </span>
                    </td>
                    <td
                      className={`${styles.mono} ${styles.colNum} ${styles.fptsCell} ${
                        camProjected ? styles.fptsCellCam : ""
                      }`}
                    >
                      {fmt(s.fpts)}
                    </td>
                    <td className={`${styles.mono} ${styles.colNum} ${styles.countStart}`}>{fmt(s.pts)}</td>
                    <td className={`${styles.mono} ${styles.colNum}`}>{fmt(s.trb)}</td>
                    <td className={`${styles.mono} ${styles.colNum}`}>{fmt(s.ast)}</td>
                    <td className={`${styles.mono} ${styles.colNum}`}>{fmt(s.stl)}</td>
                    <td className={`${styles.mono} ${styles.colNum}`}>{fmt(s.blk)}</td>
                    <td className={`${styles.mono} ${styles.colNum} ${styles.colRankSpread}`}>
                      {row.rank_best}
                    </td>
                    <td className={`${styles.mono} ${styles.colNum} ${styles.colRankSpread}`}>
                      {row.rank_worst}
                    </td>
                    <td className={`${styles.mono} ${styles.colNum} ${styles.colRankSpread}`}>
                      {row.rank_avg.toFixed(1)}
                    </td>
                    <td className={`${styles.mono} ${styles.colNum} ${styles.colRankSpread}`}>
                      {row.rank_stddev.toFixed(1)}
                    </td>
                    <td className={`${styles.mono} ${styles.colNum} ${deltaClass(row.delta)}`}>
                      {row.delta > 0 ? `+${row.delta}` : row.delta}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {rows.length === 0 && <p className={styles.fpStatus}>No players in this filter.</p>}
        </div>
        </>
      )}

      <footer className={styles.fpFooter}>
        <div className={styles.footerActions}>
          <button
            type="button"
            className={siteBtn.btn}
            onClick={() => setModelEvalOpen(true)}
          >
            Top 100 · CAMTHOMAS vs SPS
          </button>
          <button
            type="button"
            className={siteBtn.btn}
            onClick={() => setMethodologyOpen(o => !o)}
            aria-expanded={methodologyOpen}
          >
            {methodologyOpen ? "Hide methodology" : "Methodology"}
          </button>
          <button
            type="button"
            className={siteBtn.btn}
            onClick={() => setMinutesNoteOpen(o => !o)}
            aria-expanded={minutesNoteOpen}
          >
            {minutesNoteOpen ? "Hide minutes search" : "Minutes search"}
          </button>
        </div>
        {methodologyOpen && (
          <RedraftMethodology data={data} model={model} statView={statView} />
        )}
        {minutesNoteOpen && <MinutesSearchNote />}
      </footer>

      {modelEvalOpen && <ModelComparisonModal onClose={() => setModelEvalOpen(false)} />}
    </div>
  );
}
