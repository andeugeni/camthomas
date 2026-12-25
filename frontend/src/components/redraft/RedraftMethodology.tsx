import {
  ACTUAL_SEASON,
  MARKET_SEASON,
  type RedraftBoardResponse,
  type RedraftModel,
} from "@/lib/redraftProjections";
import styles from "@/styles/redraftProjections.module.css";

type StatView = "projected" | "actual";

const DK_SCORING: [string, string][] = [
  ["2PM", "+1.5"],
  ["3PM", "+2.25"],
  ["FTM", "+0.75"],
  ["REB", "+1.25"],
  ["AST", "+1.5"],
  ["STL", "+2.0"],
  ["BLK", "+2.0"],
  ["TOV", "−1.0"],
];

export default function RedraftMethodology({
  data,
  model,
  statView,
}: {
  data: RedraftBoardResponse | null;
  model: RedraftModel;
  statView: StatView;
}) {
  const n = data?.player_count;
  const modelName =
    model === "me"
      ? "ME-CAMTHOMAS (year 0, 2026–27)"
      : model === "camthomas"
        ? "CAMTHOMAS (year 0, 2026–27)"
        : "SPS baseline (year 0, 2026–27)";
  const actualLabel = data?.actual_season_label ?? "2026–27";

  return (
    <article className={styles.methodology} aria-label="Redraft board methodology">
      <header className={styles.methodologyHeader}>
        <p className={styles.methodologyKicker}>CAMTHOMAS · Redraft Rankings · Methodology</p>
        <h2 className={`${styles.inkBarStandalone} ${styles.methodologyTitleInk}`}>
          How this board is built
        </h2>
        <p className={styles.methodologyLead}>
          This page ranks eligible NBA players for single-season (redraft) fantasy value. It combines
          a statistical baseline projection (Basketball Reference Simple Projection System, extended
          five years), a similarity-adjusted layer modeled on FiveThirtyEight&apos;s CARMELO, and a
          market-proxy rank so you can see where the model disagrees with consensus pricing.
        </p>
      </header>

      <section>
        <h3 className={styles.methodologyH2}>1. Purpose and scope</h3>
        <p>
          The redraft board answers one question: <strong>who should I target relative to where
          the market prices them?</strong> Rankings are not auction values or punt-strategy
          optimized—they are full-category DraftKings fantasy points per game, derived from the same
          pipeline that powers the player explorer ({data?.snapshot_year ?? ACTUAL_SEASON} snapshot).
        </p>
        <ul className={styles.methodologyList}>
          <li>
            <strong>In scope:</strong> NBA players with sufficient current-season minutes (see
            eligibility), all positions, redraft (year-0 value for 2026–27 when viewing projections).
          </li>
          <li>
            <strong>Out of scope (for now):</strong> Official ADP/ECR panels, injury status flags,
            schedule strength, punt builds, and multi-year dynasty discounting (see roadmap on main
            README).
          </li>
          <li>
            <strong>Eligible pool size:</strong> {n != null ? `${n} players` : "computed at request time"}{" "}
            after filters; API: <code>GET /redraft-projections?model=me|camthomas|sps</code>.
          </li>
        </ul>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>2. Data inputs and refresh</h3>
        <p>
          Player-season totals and advanced rates come from Basketball Reference (via{" "}
          <code>basketball_reference_web_scraper</code>). Bio and draft position are merged from
          BallDontLie where available. The frontend consumes a flat export,{" "}
          <code>player_cards.json</code>, produced by <code>build_player_cards.py</code> after SPS
          projections, similarity scoring, and CARMELO adjustment are run for the active base year.
        </p>
        <p>
          Multi-team seasons use the Basketball Reference <code>TOT</code> row. Fantasy points use
          the scoring table below on the full counting line, including threes, free throws, and
          turnovers. The table beside that total shows only points, rebounds, assists, steals, and
          blocks.
        </p>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>3. Fantasy scoring (DraftKings-class weights)</h3>
        <p>All FPTS columns are fantasy points per game unless noted.</p>
        <table className={styles.methodologyTable}>
          <thead>
            <tr>
              <th>Stat</th>
              <th>Weight</th>
            </tr>
          </thead>
          <tbody>
            {DK_SCORING.map(([stat, w]) => (
              <tr key={stat}>
                <td>{stat}</td>
                <td className={styles.mono}>{w}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>4. Projection stack</h3>

        <h4 className={styles.methodologyH3}>4.1 SPS baseline (years 0–4)</h4>
        <p>
          Year 0 is the 2026–27 season. Years 1–4 are the four seasons after it. The files still
          store those seasons as columns y1–y5, so year 0 is y1 and year 4 is y5. For each counting
          stat, the year-0 SPS applies a weighted three-season regression toward
          league average per-36 production, with weights <strong>6 / 3 / 1</strong> on the most
          recent seasons (missing years dropped and weights renormalized). Rates are converted to
          per-game using projected minutes. Age adjustment improves players under 28 toward a peak
          at 28 (+0.4% per year from 28) and declines older players (−0.2% per year from 28);
          turnovers use the inverse sign.
        </p>
        <p>
          Years 1–4 are generated by iterating: each projected season becomes the new
          &ldquo;current&rdquo; season (weight 6 only) in the next pass. In the board&apos;s{" "}
          <strong>Projected</strong> view, <strong>Pts, Reb, Ast, Stl, and Blk</strong> stay on
          the SPS year-0 chain whether the model toggle is CAMTHOMAS or SPS. Threes, free throws, and
          turnovers stay in the fantasy total and are not columns.
        </p>

        <h4 className={styles.methodologyH3}>4.2 Similarity engine</h4>
        <p>
          Each player is embedded with z-scored features across physical/draft, volume, shooting,
          playmaking, and defense buckets (see repository README for feature weights). Candidates
          are restricted to ±1 year of the target&apos;s age. Distance is Euclidean on weighted
          features; similarity is mapped to 0–100 via an exponential decay.
        </p>
        <p>
          The explorer <strong>Comps</strong> tab is a reading list: the ten closest historical
          seasons, one season per player, scored with a per-player median distance.
        </p>
        <p>
          CAMTHOMAS scores the full historical pool on one global scale (<em>k</em> is the median
          pairwise distance in that pool). Every age-matched season at similarity{" "}
          <strong>45</strong> or above can enter the sum, weighted by similarity squared.
        </p>

        <h4 className={styles.methodologyH3}>4.3 CAMTHOMAS (CARMELO-style) adjustment</h4>
        <p>
          When <strong>CAMTHOMAS</strong> is selected, year-0 <strong>fantasy points</strong> start from
          SPS then add a similarity-weighted average of each comp&apos;s <em>baseline-relative</em>{" "}
          error: how much that historical player over- or under-performed their own SPS projection
          at the same career stage—not how they compared to the target player&apos;s level. The sum
          runs over that global pool above the similarity cutoff. Counting stats on the row stay
          SPS. The formula below uses the stored column index, where column 1 is year 0:
        </p>
        <p className={styles.methodologyFormula}>
          camthomas_y<sub>i</sub> = sps_y<sub>i</sub> + λ<sub>i</sub> · Σ<sub>j</sub> (sim<sub>j</sub>
          ² · δ<sub>j,i</sub>) / Σ<sub>j</sub> sim<sub>j</sub>², where δ<sub>j,i</sub> = actual
          <sub>j,i</sub> − sps<sub>j,i</sub>.
        </p>
        <p>
          Comps below similarity <strong>45</strong> are dropped. Comps must also have played at
          least <strong>20</strong> games in that forward season to contribute δ. Default λ for
          years 0–4: 1.0, 0.92, 0.84, 0.76, 0.68 (year 0 unchanged; later years shrink toward SPS). See{" "}
          <code>camthomas_adjust.py</code>. The <strong>SPS</strong> toggle on this board skips this
          adjustment and ranks raw year-0 fantasy points instead. Default ranking mode:{" "}
          <code>{modelName}</code>.
        </p>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>5. Ranks on this table</h3>
        <p>Three ordinals are computed over the same eligible pool (dense rank, 1 = best).</p>
        <dl className={styles.methodologyDl}>
          <dt>Projected rank (P)</dt>
          <dd>
            Sort by year-0 fantasy points (
            {model === "me" ? "ME-CAMTHOMAS" : model === "camthomas" ? "CAMTHOMAS-adjusted" : "SPS"}
            ) descending.
            Used as <strong>RK</strong> in <strong>Projected</strong> view.
          </dd>
          <dt>Actual rank (A)</dt>
          <dd>
            Sort by DraftKings fantasy points per game for the ongoing {actualLabel} season (BR year{" "}
            {data?.actual_season ?? ACTUAL_SEASON} on the card file). Uses{" "}
            <code>actual_fpts_*</code> when present, else live totals from the snapshot row. Used as{" "}
            <strong>RK</strong> in <strong>Actual</strong> view.
          </dd>
          <dt>Market-proxy rank (M)</dt>
          <dd>
            Sort by prior completed season DK fpts/g (BR year {MARKET_SEASON}, i.e. 2025–26). This
            proxies &ldquo;where drafters last saw the player&rdquo; until live ADP is integrated.
            Drives <strong>CAM vs MKT</strong> and does not change when you flip Projected/Actual for
            stat columns.
          </dd>
        </dl>
        <p>
          <strong>CAM vs MKT</strong> = M − P. Positive values mean the model ranks the player
          higher (lower number) than the market proxy—interpret as model value vs last-year
          finish. Negative values mean the market proxy is more optimistic than CAMTHOMAS year 0.
        </p>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>6. Dispersion columns (BEST, WORST, AVG., STD.DEV)</h3>
        <p>
          These columns summarize disagreement between the <strong>market-proxy rank</strong> and the{" "}
          <strong>projected rank</strong> for each player—not expert panel high/low across analysts.
        </p>
        <ul className={styles.methodologyList}>
          <li>
            <strong>BEST</strong> = min(M, P) — the optimistic rank across the two systems.
          </li>
          <li>
            <strong>WORST</strong> = max(M, P) — the conservative rank.
          </li>
          <li>
            <strong>AVG.</strong> = (M + P) / 2, one decimal.
          </li>
          <li>
            <strong>STD.DEV</strong> = √(((M − AVG)² + (P − AVG)²) / 2), the standard deviation of
            those two ranks (population form for n = 2). Larger values mean model and market proxy
            diverge more for that player.
          </li>
        </ul>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>7. Views, filters, and position tabs</h3>
        <p>
          <strong>Projected / Actual</strong> chooses which rank orders the table and which season
          sits behind the counting columns. <strong>Fpts</strong> is the DraftKings total used for
          that rank. In Projected view it is the CAMTHOMAS total or the SPS total, matching the
          model toggle; <strong>Pts–Blk</strong> stay SPS year 0 either way. In Actual view, Fpts and
          Pts–Blk both come from the ongoing season. In every view the five counting columns omit
          threes, free throws, and turnovers, so they do not add up to Fpts. You are viewing{" "}
          <strong>{statView === "projected" ? "Projected (year 0, ordered by P)" : `Actual (${actualLabel}, ordered by A)`}</strong>.
        </p>
        <p>
          Position tabs filter by eligibility tags derived from Basketball Reference position (e.g.
          guards appear under PG, SG, and G). <strong>Overall</strong> shows the full pool.
        </p>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>8. Eligibility</h3>
        <p>
          Players must have played at least <strong>20 games</strong> in the current snapshot row (
          <code>g ≥ 20</code>) to appear on the board. This removes small-sample two-way and
          late-season call-ups that would otherwise create unstable ranks.
        </p>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>9. Uncertainty and limits</h3>
        <p>
          The explorer exposes year-0 confidence bands derived from historical backtest RMSE by age and
          stat profile (<code>projection_uncertainty.json</code>). This table does not surface CIs per
          row yet; ranks are point estimates.
        </p>
        <ul className={styles.methodologyList}>
          <li>Market proxy ≠ live ADP; replace M with imported ADP when available.</li>
          <li>
            Rookies and low-minute players may have few historical seasons above the similarity
            cutoff. The Comps tab shows style and trajectory for the closest ten seasons.
          </li>
          <li>Projections assume health and role continuity; they do not model trades or coaching change.</li>
        </ul>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>10. References</h3>
        <ul className={styles.methodologyList}>
          <li>
            Basketball Reference Simple Projection System —{" "}
            <a
              href="https://www.basketball-reference.com/about/projections.html"
              target="_blank"
              rel="noreferrer"
            >
              basketball-reference.com/about/projections.html
            </a>
          </li>
          <li>
            FiveThirtyEight CARMELO —{" "}
            <a
              href="https://fivethirtyeight.com/features/how-were-predicting-nba-player-career/"
              target="_blank"
              rel="noreferrer"
            >
              How we&apos;re predicting NBA player careers
            </a>
          </li>
          <li>Implementation: repository <code>README.md</code>, <code>src/models/projections.py</code>,{" "}
            <code>compute_similarities.py</code>, <code>camthomas_adjust.py</code>.</li>
        </ul>
      </section>
    </article>
  );
}