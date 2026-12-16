"use client";

import styles from "@/styles/redraftProjections.module.css";

type Bar = { label: string; value: number; ref?: boolean };

function Bars({
  title,
  unit,
  max,
  rows,
  note,
}: {
  title: string;
  unit: string;
  max: number;
  rows: Bar[];
  note?: string;
}) {
  return (
    <figure className={styles.searchChart}>
      <figcaption className={styles.searchChartTitle}>{title}</figcaption>
      <div className={styles.searchChartBody} role="img" aria-label={title}>
        {rows.map(row => (
          <div className={styles.searchBarRow} key={row.label}>
            <span className={styles.searchBarLabel}>{row.label}</span>
            <span className={styles.searchBarTrack}>
              <span
                className={`${styles.searchBarFill} ${row.ref ? styles.searchBarRef : ""}`}
                style={{ width: `${Math.max(2, (row.value / max) * 100)}%` }}
              />
            </span>
            <span className={styles.searchBarValue}>
              {row.value.toFixed(2)}
              <span className={styles.searchBarUnit}> {unit}</span>
            </span>
          </div>
        ))}
      </div>
      {note && <p className={styles.searchChartNote}>{note}</p>}
    </figure>
  );
}

export default function MinutesSearchNote() {
  return (
    <article className={styles.methodology} aria-label="Minutes engine search">
      <header className={styles.methodologyHeader}>
        <p className={styles.methodologyKicker}>CAMTHOMAS · Minutes engine · Search record</p>
        <h2 className={styles.methodologyTitle}>What the minutes search found</h2>
        <p className={styles.methodologyLead}>
          Every roster rule we scored lost to each player’s recent minutes. The published forecast
          was left on that number. The depth chart is still the scenario where a cut happens for
          certain. This note is the holdout.
        </p>
      </header>

      <section>
        <h3 className={styles.methodologyH2}>Sample</h3>
        <p>
          Forecasts are formed at the end of the prior season. A player counts if he was in the
          prior-year top 100 by fantasy points per game, played at least 20 games, was not a rookie,
          and then played at least 20 games in the target season. That is 2,276 player-seasons in
          1990–2015 and 930 in 2016–2026.
        </p>
        <p>
          Two references sit under the minutes tests. <strong>CAMTHOMAS minutes</strong> are the{" "}
          <code>mpg_y1</code> already inside the projection. <strong>No calculation</strong> is the
          recent appearance-minute blend, before a team budget. On the 2016–2026 holdout those miss
          by 2.32 and 2.29 minutes.
        </p>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>Rotation curves</h3>
        <p>
          When protected floors overflow a group, the lead keeps his floor and everyone else keeps a
          share: mild 97/94/85/70, slight 94/88/72/55, steep 90/80/60/40. Steep, with the youth bump
          off and win shares as the only ordering stat, was the best curve. A rank-1 player keeps
          that rank only 59% of the time in the holdout, and 56% before it.
        </p>
        <Bars
          title="2016–2026 minutes of error. Lower is closer."
          unit="min"
          max={3.2}
          rows={[
            { label: "No calculation", value: 2.29, ref: true },
            { label: "CAMTHOMAS minutes", value: 2.32, ref: true },
            { label: "Steep", value: 2.7 },
            { label: "Slight", value: 2.73 },
            { label: "Mild", value: 2.75 },
            { label: "Equal shrink", value: 2.81 },
          ]}
        />
        <table className={styles.searchTable}>
          <thead>
            <tr>
              <th>Rule</th>
              <th>1990–2015</th>
              <th>2016–2026</th>
              <th>1990–2026</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>No calculation</td>
              <td>3.11</td>
              <td>2.29</td>
              <td>2.87</td>
            </tr>
            <tr>
              <td>CAMTHOMAS minutes</td>
              <td>3.14</td>
              <td>2.32</td>
              <td>2.90</td>
            </tr>
            <tr>
              <td>Steep, win shares, no youth bump</td>
              <td>3.58</td>
              <td>2.70</td>
              <td>3.32</td>
            </tr>
            <tr>
              <td>Steep, win shares + VORP, bump 0</td>
              <td>3.58</td>
              <td>2.70</td>
              <td>3.32</td>
            </tr>
            <tr>
              <td>Steep, same blend, bump 1.0</td>
              <td>3.65</td>
              <td>2.74</td>
              <td>3.39</td>
            </tr>
          </tbody>
        </table>
        <p>
          Win shares and VORP together do not reorder the curves. Turning the youth bump up makes
          every curve worse. The shipped rotation default remains steep, bump off, win shares only.
          It is about 0.4 minutes worse than doing no allocation.
        </p>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>Fantasy points</h3>
        <p>
          The minutes engine rescales the CAMTHOMAS per-game total by engine minutes over CAMTHOMAS
          minutes. Counting stats stay SPS. On the full 3,206 seasons the engine averages 31.7
          minutes against 32.7 for CAMTHOMAS and 32.5 actual. It is closer than CAMTHOMAS minutes in
          20% of seasons.
        </p>
        <Bars
          title="2016–2026 fantasy points per game, mean absolute error."
          unit="fpts"
          max={4}
          rows={[
            { label: "SPS", value: 3.21, ref: true },
            { label: "CAMTHOMAS", value: 3.24, ref: true },
            { label: "Minutes engine", value: 3.56 },
          ]}
          note="1990–2015 is 3.38, 3.36, and 3.64. The engine’s bias is about −1 point per game."
        />
        <table className={styles.searchTable}>
          <thead>
            <tr>
              <th>How the engine moved minutes</th>
              <th>n</th>
              <th>Cut or add</th>
              <th>What they played</th>
              <th>CAMTHOMAS</th>
              <th>Engine</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Cut more than 2</td>
              <td>533</td>
              <td>−6.2</td>
              <td>−1.7</td>
              <td>3.24</td>
              <td>5.19</td>
            </tr>
            <tr>
              <td>Within 2</td>
              <td>2,573</td>
              <td>−0.1</td>
              <td>−0.1</td>
              <td>3.31</td>
              <td>3.31</td>
            </tr>
            <tr>
              <td>Added more than 2</td>
              <td>100</td>
              <td>+3.9</td>
              <td>+3.4</td>
              <td>4.23</td>
              <td>2.96</td>
            </tr>
          </tbody>
        </table>
        <p>
          The adds are the right sign and there are 100 of them. The cuts are about four times the
          real decline. Keeping only the adds, and dropping the cuts, is the one partial rule that
          beats CAMTHOMAS in both windows: 3.18 against 3.24 recently, and 3.32 against 3.36 earlier.
          A quarter of the full move ties CAMTHOMAS. Half, three quarters, and the full solve all
          lose. Ranks 101–150 are worse still, 4.35 against 3.25 in the holdout, because that is who
          the 240-minute budget trims.
        </p>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>Rates separated from minutes</h3>
        <p>
          Comp deltas were rebuilt in fantasy points per 36, so a comp who played more is not treated
          as a comp who scored more per minute. The same similarity settings apply. Minutes are
          multiplied once at the end. Using CAMTHOMAS minutes on that cleaner rate is 3.29 recently,
          against 3.24 for the mixed CAMTHOMAS delta. The average rate adjustment is about −0.7 points
          per 36. Putting the engine on the cleaner rate is 3.63, worse than the mixed delta times the
          engine at 3.56. Knowing the actual minutes would have been 2.21.
        </p>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>Other minutes models, 2016–2026</h3>
        <Bars
          title="Holdout minutes of error against the two references."
          unit="min"
          max={3.2}
          rows={[
            { label: "No calculation", value: 2.29, ref: true },
            { label: "CAMTHOMAS minutes", value: 2.32, ref: true },
            { label: "Expected 8-minute drop", value: 2.36 },
            { label: "Team-change haircut", value: 2.34 },
            { label: "Markov expected rank", value: 3.0 },
            { label: "Reconciled to 240", value: 3.01 },
          ]}
        />
        <ul className={styles.methodologyList}>
          <li>
            Lead-guard concentration, n = 272. His own prior minutes miss by 2.22. Adding a
            Herfindahl index fit before 2016 misses by 2.32. Next-year minutes across concentration
            quartiles are 32.3, 32.7, 32.3, and 33.4.
          </li>
          <li>
            A short season does not drag the rate down. Fifty players had fewer than 50 games and at
            least 32 minutes the year before. They played 32.6. The short season was already 32.9.
            Reverting to the prior year misses by 2.28, against 2.03 for recent minutes.
          </li>
          <li>
            Vacated minutes handed to the next man: the share fit on 1990–2015 is zero.
          </li>
          <li>
            An 8-minute drop happens to 6% of returning players. Age and a same-position arrival
            reproduce that rate. The resulting cut misses by 2.36. Reconciling the freed minutes onto
            the arrival and then to 240 misses by 3.01.
          </li>
        </ul>
      </section>

      <section>
        <h3 className={styles.methodologyH2}>Where the 2.29 actually sits</h3>
        <p>
          Players who played 34 or more minutes last year are already at 1.62 (n = 282). Same-team
          players are at 2.16 (n = 773). Centers are at 2.72, team-changers at 2.96, and anyone under
          28 minutes last year at 3.06. Sixty-one seasons miss by more than 6 minutes and account for
          48% of squared error. Fifty-three of those sixty-one are too high.
        </p>
        <Bars
          title="Season fantasy points at stake, scoring rate known. Same 930 players."
          unit="pts"
          max={400}
          rows={[
            { label: "2.29 minute residual", value: 135, ref: true },
            { label: "Assume 70 games", value: 302 },
            { label: "Last year's games", value: 349 },
          ]}
          note="Mean games played are 64. Last year’s games miss by 12.3. That test has not been run. The minutes search has."
        />
      </section>

      <section>
        <h3 className={styles.methodologyH2}>Decision</h3>
        <p>
          CAMTHOMAS minutes stay the recent-minute projection. The rotation sheet is a depth chart,
          not a replacement for that projection. The full write-up, with both windows and the curve
          grid, is <code>docs/minutes_engine_search.md</code>.
        </p>
      </section>
    </article>
  );
}
