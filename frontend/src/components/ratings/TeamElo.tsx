"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { teamAccent } from "@/data/teamColors";
import raw from "@/data/team_elo.json";
import oddsRaw from "@/data/market_odds.json";
import styles from "@/styles/teamElo.module.css";

type GameRow = {
  date: string;
  opponent: string;
  home: boolean;
  result: string;
  points: number;
  opponentPoints: number;
  before: number;
  after: number;
  delta: number;
};

type Club = {
  team: string;
  abbr: string;
  elo: number[];
  wins: number[];
  losses: number[];
  draws: number[];
  games: GameRow[];
};

type SlateGame = {
  date: string;
  home: string;
  away: string;
  homeAbbr: string;
  awayAbbr: string;
  homeWin: number;
};

type Payload = {
  epoch: string;
  k: number;
  homeCourt: number;
  leagueElo: number;
  through: string | null;
  games: number;
  days: { point: number; label: string; date: string }[];
  teams: Club[];
  upcoming: SlateGame[];
};

const data = raw as Payload;

type Book = Record<string, number>;
type KalshiQuote = { bid: number; ask: number; price?: number };
type OddsPayload = {
  games: Record<string, { kalshi?: Record<string, KalshiQuote>; polymarket?: Book }>;
};
const odds = oddsRaw as OddsPayload;

function pretty(team: string): string {
  return team
    .toLowerCase()
    .split(" ")
    .map(word => (word === "76ers" ? "76ers" : word.charAt(0).toUpperCase() + word.slice(1)))
    .join(" ");
}

function ratingText(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

function recordText(club: Club): string {
  const i = club.wins.length - 1;
  return `${club.wins[i]}–${club.losses[i]}–${club.draws[i]}`;
}

function favorite(game: SlateGame): { abbr: string; win: number } {
  if (game.homeWin >= 0.5) return { abbr: game.homeAbbr, win: game.homeWin };
  return { abbr: game.awayAbbr, win: 1 - game.homeWin };
}

function marketFavorite(game: SlateGame, source: "kalshi" | "polymarket"): { abbr: string; text: string } | null {
  const row = odds.games[`${game.date}|${game.awayAbbr}|${game.homeAbbr}`];
  const sides = [game.homeAbbr, game.awayAbbr].map(abbr => {
    if (source === "polymarket") {
      const price = row?.polymarket?.[abbr];
      return price == null ? null : { abbr, level: price, text: `${(price * 100).toFixed(1)}%` };
    }
    const quote = row?.kalshi?.[abbr];
    if (!quote) return null;
    if (quote.price != null) {
      return { abbr, level: quote.price, text: `${(quote.price * 100).toFixed(1)}%` };
    }
    const bid = Math.round(quote.bid * 100);
    const ask = Math.round(quote.ask * 100);
    return { abbr, level: (quote.bid + quote.ask) / 2, text: `${bid}–${ask}¢` };
  }).filter((side): side is { abbr: string; level: number; text: string } => side != null);
  if (sides.length === 0) return null;
  sides.sort((a, b) => b.level - a.level || (a.abbr === game.homeAbbr ? -1 : 1));
  return { abbr: sides[0].abbr, text: sides[0].text };
}

type View = "ratings" | "upcoming";

const VIEWS: { id: View; label: string }[] = [
  { id: "ratings", label: "Ratings" },
  { id: "upcoming", label: "Upcoming" },
];

export default function TeamElo() {
  const [view, setView] = useState<View>("ratings");
  const [focus, setFocus] = useState<string | null>(null);

  const ranked = useMemo(() => {
    const rows = data.teams.map(club => ({
      ...club,
      rating: club.elo[club.elo.length - 1],
    }));
    rows.sort((a, b) => b.rating - a.rating || a.abbr.localeCompare(b.abbr));
    return rows.map((club, index) => {
      const prev = index > 0 ? rows[index - 1].rating : null;
      const next = index < rows.length - 1 ? rows[index + 1].rating : null;
      const tied = prev === club.rating || next === club.rating;
      let rank = index + 1;
      if (prev === club.rating) {
        rank = rows.findIndex(row => row.rating === club.rating) + 1;
      }
      return { ...club, rank, tied };
    });
  }, []);

  const chartRows = useMemo(
    () =>
      data.days.map((day, index) => {
        const row: Record<string, string | number> = { label: day.label };
        for (const club of data.teams) row[club.abbr] = club.elo[index];
        return row;
      }),
    [],
  );

  const yDomain = useMemo(() => {
    const values = data.teams.flatMap(club => club.elo);
    const lo = Math.min(...values);
    const hi = Math.max(...values);
    if (hi - lo < 40) {
      const mid = (lo + hi) / 2;
      return [Math.floor(mid - 40), Math.ceil(mid + 40)] as [number, number];
    }
    return [Math.floor(lo - 15), Math.ceil(hi + 15)] as [number, number];
  }, []);

  const visible = focus ? data.teams.filter(club => club.abbr === focus) : data.teams;
  const focused = ranked.find(club => club.abbr === focus) ?? null;

  const slateDates = useMemo(() => {
    const games = focus
      ? data.upcoming.filter(game => game.homeAbbr === focus || game.awayAbbr === focus)
      : data.upcoming;
    const dates: string[] = [];
    for (const game of games) {
      if (!dates.includes(game.date)) dates.push(game.date);
      if (dates.length === 3) break;
    }
    const keep = new Set(dates);
    return games.filter(game => keep.has(game.date));
  }, [focus]);

  const homePrice = data.upcoming[0] ? Math.round(data.upcoming[0].homeWin * 1000) / 10 : null;
  const flat = data.teams.every(club => club.elo.every(value => value === data.leagueElo));

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div>
          <Link href="/" className={styles.back}>
            CAMTHOMAS
          </Link>
          <h1 className={styles.title}>Team Elo</h1>
          <p className={styles.lede}>
            Every team opened at {data.leagueElo} before the first game ({data.epoch}). Each point on the
            chart is a Saturday, after the games through that day. A win is 1, a draw is ½, a loss is 0.
            K is {data.k}. Home court is {data.homeCourt} points inside the win chance only. The margin does
            not move the rating.
          </p>
        </div>
        <div className={styles.meta}>
          <span>{data.games} counted {data.games === 1 ? "game" : "games"}</span>
          <span>{data.through ? `through ${data.through}` : "no counted games yet"}</span>
        </div>
      </header>

      <div className={styles.tabs} role="tablist" aria-label="Team Elo views">
        {VIEWS.map(item => (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={view === item.id}
            className={view === item.id ? styles.tabOn : styles.tab}
            onClick={() => setView(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>

      {view === "ratings" && (
      <section className={styles.stage}>
        <div className={styles.chartHead}>
          <h2>History</h2>
          <span className={styles.chartActions}>
            {focus ? `${focus} only` : "Saturday snapshots, all teams"}
            {focus && (
              <button type="button" className={styles.seeAll} onClick={() => setFocus(null)}>
                See all
              </button>
            )}
          </span>
        </div>
        {flat && (
          <p className={styles.note}>
            The list is one day old and nobody has played in it, so every line sits on {data.leagueElo}.
          </p>
        )}
        <div className={styles.chart}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartRows} margin={{ top: 12, right: 12, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="#252d3d" vertical={false} />
              <XAxis
                dataKey="label"
                tick={{ fill: "#5c677a", fontSize: 11, fontFamily: "DM Mono" }}
                axisLine={{ stroke: "#252d3d" }}
                tickLine={false}
              />
              <YAxis
                domain={yDomain}
                tick={{ fill: "#5c677a", fontSize: 11, fontFamily: "DM Mono" }}
                axisLine={false}
                tickLine={false}
                width={42}
              />
              <ReferenceLine y={data.leagueElo} stroke="#323c50" strokeDasharray="4 4" />
              <Tooltip
                content={({ active, payload, label }) => {
                  if (!active || !payload || payload.length === 0) return null;
                  const rows = focus
                    ? payload.filter(item => item.dataKey === focus)
                    : payload.slice(0, 6);
                  return (
                    <div className={styles.tip}>
                      <div className={styles.tipLabel}>{label}</div>
                      {rows.map(item => (
                        <div key={String(item.dataKey)}>
                          {item.dataKey} {typeof item.value === "number" ? ratingText(item.value) : item.value}
                        </div>
                      ))}
                      {!focus && payload.length > 6 && <div>select a team for the rest</div>}
                    </div>
                  );
                }}
              />
              {visible.map(club => (
                <Line
                  key={club.abbr}
                  type="monotone"
                  dataKey={club.abbr}
                  stroke={teamAccent(club.abbr)}
                  strokeWidth={focus ? 2.4 : 1.6}
                  dot={{ r: data.days.length < 3 ? 3 : 0 }}
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className={styles.split}>
          <div className={styles.board}>
            <div className={styles.boardHead}>
              <h2>Ratings</h2>
              <span>W–L–D since opening night</span>
            </div>
            <div className={styles.tableWrap}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Team</th>
                    <th>Rating</th>
                    <th>Record</th>
                  </tr>
                </thead>
                <tbody>
                  {ranked.map(club => {
                    const on = focus === club.abbr;
                    return (
                      <tr
                        key={club.abbr}
                        className={on ? styles.rowOn : undefined}
                        onClick={() => setFocus(on ? null : club.abbr)}
                      >
                        <td className={styles.rank}>{club.tied ? `T${club.rank}` : club.rank}</td>
                        <td>
                          <span className={styles.swatch} style={{ background: teamAccent(club.abbr) }} />
                          <span className={styles.abbr}>{club.abbr}</span>
                          <span className={styles.name}>{pretty(club.team)}</span>
                        </td>
                        <td className={styles.rating}>{ratingText(club.rating)}</td>
                        <td className={styles.record}>{recordText(club)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          <aside className={styles.side}>
            {focused ? (
              <>
                <div className={styles.sideHead}>
                  <div>
                    <div className={styles.sideTeam}>
                      <span className={styles.swatch} style={{ background: teamAccent(focused.abbr) }} />
                      {focused.abbr}
                    </div>
                    <div className={styles.sideRating}>{ratingText(focused.rating)}</div>
                    <div className={styles.sideRecord}>{recordText(focused)}</div>
                  </div>
                  <button type="button" className={styles.sideClear} onClick={() => setFocus(null)}>
                    All teams
                  </button>
                </div>
                <div className={styles.sideLabel}>Recent games</div>
                <div className={styles.log}>
                  {[...focused.games].reverse().map(game => (
                    <div key={`${game.date}-${game.opponent}`} className={styles.logRow}>
                      <span>{game.date.slice(5)}</span>
                      <span className={game.result === "W" ? styles.up : game.result === "L" ? styles.down : undefined}>
                        {game.result}
                      </span>
                      <span>{game.home ? "vs" : "@"} {game.opponent}</span>
                      <span className={game.delta >= 0 ? styles.up : styles.down}>
                        {game.delta > 0 ? "+" : ""}{game.delta.toFixed(1)}
                      </span>
                      <span>{ratingText(game.after)}</span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div className={styles.sidePrompt}>
                <p>Click a team to see its Elo history and how each game changed the rating.</p>
              </div>
            )}
          </aside>
        </div>
      </section>
      )}

      {view === "upcoming" && (
      <section className={styles.board}>
        <div className={styles.boardHead}>
          <h2>Upcoming</h2>
          <span>Next three dates</span>
        </div>
        <p className={styles.note}>
          Each column is that book&apos;s own favorite, snapped at 7:42pm PT on Dec 24.
          A cent range means the bid and the ask never met, so there is no single price.
          A dash means Kalshi had not listed the game. DraftKings did not return a price.
        </p>
        {flat && homePrice != null && (
          <p className={styles.note}>
            With every team at {data.leagueElo}, the home team is the favorite at {homePrice.toFixed(1)}%.
            That number moves once the two teams have different ratings.
          </p>
        )}
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Date</th>
                <th>Game</th>
                <th>Favorite</th>
                <th>Kalshi</th>
                <th>Polymarket</th>
              </tr>
            </thead>
            <tbody>
              {slateDates.map(game => {
                const pick = favorite(game);
                const kalshi = marketFavorite(game, "kalshi");
                const polymarket = marketFavorite(game, "polymarket");
                return (
                <tr key={`${game.date}-${game.homeAbbr}-${game.awayAbbr}`}>
                  <td className={styles.record}>{game.date.slice(5)}</td>
                  <td>
                    <button type="button" className={styles.teamBtn} onClick={() => setFocus(game.awayAbbr)}>
                      {game.awayAbbr}
                    </button>
                    <span className={styles.at}>@</span>
                    <button type="button" className={styles.teamBtn} onClick={() => setFocus(game.homeAbbr)}>
                      {game.homeAbbr}
                    </button>
                  </td>
                  <td className={styles.rating}>
                    <span style={{ color: teamAccent(pick.abbr) }}>{pick.abbr}</span>
                    {" "}
                    {(pick.win * 100).toFixed(1)}%
                  </td>
                  <td className={styles.rating}>
                    {kalshi == null ? "—" : (
                      <>
                        <span style={{ color: teamAccent(kalshi.abbr) }}>{kalshi.abbr}</span>
                        {" "}
                        {kalshi.text}
                      </>
                    )}
                  </td>
                  <td className={styles.rating}>
                    {polymarket == null ? "—" : (
                      <>
                        <span style={{ color: teamAccent(polymarket.abbr) }}>{polymarket.abbr}</span>
                        {" "}
                        {polymarket.text}
                      </>
                    )}
                  </td>
                </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
      )}
    </div>
  );
}
