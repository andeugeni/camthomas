"use client";

import { useState, useMemo, useEffect } from "react";
import Link from "next/link";
import dynamic from "next/dynamic";
import { MOCK_PLAYERS, PlayerCard } from "@/data/mockPlayers";
import { seasonFantasyPts, shortTeam, shortPos } from "@/data/playerUtils";
import { teamAccent } from "@/data/teamColors";
import PlayerCardView from "@/components/PlayerCardView";
import styles from "@/styles/page.module.css";
import siteBtn from "@/styles/siteButton.module.css";
import simData from "@/data/similarities.json";

const AboutModal = dynamic(() => import("@/components/AboutModal"), { ssr: false });
const ModelComparisonModal = dynamic(() => import("@/components/ModelComparisonModal"), {
  ssr: false,
});

let RAW_PLAYERS: PlayerCard[];
try {
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const raw = require("@/data/player_cards.json") as PlayerCard[];
  RAW_PLAYERS = raw.length > 0 ? raw : MOCK_PLAYERS;
} catch {
  RAW_PLAYERS = MOCK_PLAYERS;
}

const PLAYERS = [...RAW_PLAYERS].sort(
  (a, b) => seasonFantasyPts(b) - seasonFantasyPts(a),
);

const IS_MOCK = RAW_PLAYERS === MOCK_PLAYERS;

function rankColor(rank: number, total: number) {
  const pct = 1 - rank / total;
  if (pct >= 0.9) return "var(--good)";
  if (pct >= 0.6) return "var(--mid)";
  return "var(--text3)";
}

export default function Home() {
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<PlayerCard>(() => PLAYERS[0] ?? MOCK_PLAYERS[0]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [modelEvalOpen, setModelEvalOpen] = useState(false);

  const comps = (simData as Record<string, { comps: unknown[] }>)[selected.player_id]?.comps ?? [];

  const filtered = useMemo(
    () =>
      PLAYERS.filter(
        p =>
          p.player.toLowerCase().includes(search.toLowerCase()) ||
          shortTeam(p.tm).toLowerCase().includes(search.toLowerCase()) ||
          shortPos(p.pos).toLowerCase().includes(search.toLowerCase()) ||
          p.pos?.toLowerCase().includes(search.toLowerCase()),
      ),
    [search],
  );

  const selectPlayer = (p: PlayerCard) => {
    setSelected(p);
    setDrawerOpen(false);
  };

  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("player");
    if (!id) return;
    const match = PLAYERS.find(p => p.player_id === id);
    if (match) setSelected(match);
  }, []);

  useEffect(() => {
    if (window.localStorage.getItem("camthomas.sidebar") === "collapsed") {
      setSidebarCollapsed(true);
    }
  }, []);

  useEffect(() => {
    window.localStorage.setItem(
      "camthomas.sidebar",
      sidebarCollapsed ? "collapsed" : "expanded",
    );
  }, [sidebarCollapsed]);

  useEffect(() => {
    if (!drawerOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setDrawerOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawerOpen]);

  const sidebar = (
    <aside
      className={`${styles.sidebar} ${sidebarCollapsed ? styles.sidebarCollapsed : ""} ${
        drawerOpen ? styles.sidebarDrawerOpen : ""
      }`}
      aria-label="Player list"
    >
      <div className={styles.sidebarHeader}>
        <div className={styles.logoBlock}>
          <span className={`${styles.logo} cond`}>CAMTHOMAS</span>
          <span className={styles.logoSub}>
            2026–27 · sorted by season fpts/g
            <br />
            SPS + CAMTHOMAS · snapshot 2027
          </span>
        </div>
        <button
          type="button"
          className={styles.collapseBtn}
          onClick={() => setSidebarCollapsed(c => !c)}
          aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={sidebarCollapsed ? "Expand" : "Collapse"}
        >
          <span className={styles.collapseLabel}>{sidebarCollapsed ? "›" : "‹"}</span>
        </button>
      </div>

      <Link href="/ratings" className={`${siteBtn.btn} ${styles.redraftNavBtn}`}>
        Team Elo
      </Link>
      <Link href="/redraft-projections/board" className={`${siteBtn.btn} ${styles.redraftNavBtn}`}>
        Redraft projections
      </Link>

      <input
        className={styles.search}
        placeholder="Search player, team, pos…"
        value={search}
        onChange={e => setSearch(e.target.value)}
        aria-label="Search players"
      />

      <div className={styles.playerList}>
        {filtered.map(p => {
          const rank = PLAYERS.findIndex(x => x.player_id === p.player_id) + 1;
          const fpts = seasonFantasyPts(p);
          const accent = teamAccent(p.tm);
          const isActive = selected.player_id === p.player_id;
          return (
            <button
              key={p.player_id}
              type="button"
              className={`${styles.playerRow} ${isActive ? styles.playerRowActive : ""}`}
              style={isActive ? { borderLeftColor: accent } : undefined}
              onClick={() => selectPlayer(p)}
            >
              <span className={`${styles.rankNum} mono`} style={{ color: rankColor(rank, PLAYERS.length) }}>
                {rank}
              </span>
              <div className={styles.playerInfo}>
                <span className={styles.playerName}>{p.player}</span>
                <span className={styles.playerMeta}>
                  {shortTeam(p.tm)} · {shortPos(p.pos)} · {p.age}
                </span>
              </div>
              <span className={`${styles.playerPts} mono`}>{fpts.toFixed(1)}</span>
            </button>
          );
        })}
        {filtered.length === 0 && <div className={styles.noResults}>No players found</div>}
      </div>

      <div className={styles.sidebarFooter}>
        <div className={styles.sidebarFooterInner}>
          <span className={styles.footerNote}>
            {IS_MOCK ? "⚠ Mock data · run build_player_cards.py" : `${PLAYERS.length} players`}
          </span>
          <span className={styles.footerNote}>Data: Basketball Reference</span>
          <Link href="/ratings" className={siteBtn.btn}>
            Team Elo
          </Link>
          <Link href="/redraft-projections/board" className={siteBtn.btn}>
            Redraft projections
          </Link>
          <button type="button" className={siteBtn.btn} onClick={() => setModelEvalOpen(true)}>
            Top 100 · CAMTHOMAS vs SPS
          </button>
          <button type="button" className={siteBtn.btn} onClick={() => setAboutOpen(true)}>
            About CAMTHOMAS
          </button>
        </div>
      </div>
    </aside>
  );

  return (
    <div className={styles.root}>
      {drawerOpen && (
        <button
          type="button"
          className={styles.drawerBackdrop}
          aria-label="Close player list"
          onClick={() => setDrawerOpen(false)}
        />
      )}

      {sidebar}

      <main className={styles.main}>
        <div className={styles.mobileBar}>
          <button
            type="button"
            className={styles.mobilePlayersBtn}
            onClick={() => setDrawerOpen(true)}
          >
            Players
          </button>
          <Link href="/ratings" className={`${siteBtn.btn} ${styles.mobileRedraftBtn}`}>
            Elo
          </Link>
          <Link href="/redraft-projections/board" className={`${siteBtn.btn} ${styles.mobileRedraftBtn}`}>
            Redraft
          </Link>
          <span className={styles.mobileSummary}>
            {selected.player}
            <span className={styles.mobileSummaryPts}>
              {seasonFantasyPts(selected).toFixed(1)}
            </span>
          </span>
        </div>

        <PlayerCardView key={selected.player_id} player={selected} comps={comps as never} />
      </main>

      {aboutOpen && <AboutModal onClose={() => setAboutOpen(false)} />}
      {modelEvalOpen && <ModelComparisonModal onClose={() => setModelEvalOpen(false)} />}
    </div>
  );
}