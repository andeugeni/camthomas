# Team ratings

The list that is built now is the chess.com version. Every club starts at 1500 before the first game of the season. A result scores 1, ½, or 0, with K = 16, and the margin does not matter. The chart keeps the rating on each Saturday. Home court is 41 Elo inside the win probability only. `make ratings` rewrites the series. The page is `/ratings`.

The notes below are the earlier design, including a win-share opening rating and a market gap. They are not what the current list does.

# Earlier design

A season rating for all 30 clubs. It opens from player win shares seated by the minutes engine, then moves one game at a time with the chess.com Elo update. Every Monday–Sunday is stored, so a chart can be drawn from the series instead of from a single end-of-season number. The same ratings price the games still on the schedule, and those prices sit next to a market price so a gap is visible.

The card snapshot is the 2026–27 season (`2027` in this repo). Opening talent uses completed seasons only. `src/data/seasons.py` already treats a file whose max games are under 70 as unfinished, which is the same cut.

## What is already in the repo

The minutes engine (`src/minutes_engine/allocate.py`) seats a roster inside 240 minutes. Guards and wings start at 96, centers at 48, neighbors can borrow, and nobody plays over 36. Claims are a 6/3/1 games-weighted blend of appearance minutes, then the SPS age nudge. When protected floors overflow a group, order is a games-weighted blend of win shares. That order is the shipped default. The engine writes `player_minutes_2027.csv` and `team_minutes_2027.csv`. It does not write a team win total.

Win shares and WS/48 already land in `data/raw/player_advanced_{year}.csv`. The rotation workbook reads the in-progress season’s WS/48 for display. The rating must not. Those rows already include the games the Elo walk is supposed to score one by one.

There is no game log, no schedule, no Elo, and no market price in the repo. Fantasy projections, SPS, and CAMTHOMAS stay where they are. This rating does not replace a player’s fantasy points.

## Opening rating

One number per club, dated before the first game.

**Who is on the roster.** The season totals file is the roster list. A player traded in October is on the club that file shows. The opening number is therefore “this roster, as the file stands,” not a frozen opening-night roster. Rebuilding the series after a trade changes history unless the roster is snapshotted on opening night and kept. The first build should snapshot that roster and stop editing it.

**What each player is worth.** Minute claims and WS/48 come from the three completed seasons before the card year, weights 6/3/1, games capped at 40 in the weight so a short season does not count as a full one. That is the same blend `stat_blends` already uses. The in-progress season is left out. If it were included, those games would be inside the baseline and then scored again when the Elo walk reached them.

The minutes engine then seats those claims. A player with no prior minutes and a draft year equal to the summer before this season keeps the rookie floor the engine already has. His WS/48 has no history, so his win shares are zero until a later design gives rookies a prior. He still occupies minutes, which is the point: those minutes are not given to a veteran who has a rate.

**Season win shares.**

```
player WS = (WS/48) × (engine minutes per game) × 82 / 48
team wins = sum of player WS
```

League-average WS/48 is .100. Across a full 240-minute rotation that product is exactly 41 wins. The scale does not need a separate calibration constant. Unnamed minutes, when the engine cannot fill 240, add nothing. They are empty chairs, not average players.

**Wins to Elo.** League average is 1500, the rating that expects to split games with a .500 club. For a team whose projected wins are W,

```
p = W / 82, clipped to [0.02, 0.98]
Elo = 1500 + 400 × log10(p / (1 − p))
```

The clip only stops a zero or a perfect season from sending the logarithm to infinity. The stored win-share total stays unclipped.

The player table is the explanation of that opening number. Each row is position, engine minutes, WS/48, and season win shares. The rows add to the team’s projected wins. They are not a decomposition of the rating after week six. Once games start, Elo is a team state. It does not remember which player produced the point.

## How a game moves the rating

Use the Elo update chess.com documents, not Glicko. Glicko is what the site runs in production, and it needs a rating deviation we do not have. The formula they publish for Elo is the one that matches a win, a loss, and a draw:

```
E = 1 / (1 + 10 ^ ((R_opponent − R) / 400))
R' = R + K × (S − E)
```

K is 16. S is 1 for a win, 1/2 for a draw, and 0 for a loss. Both clubs update from the pre-game ratings, so one club’s gain is the other’s loss.

A regular-season NBA game does not draw. The 1/2 score stays in the formula so a tied result, if one is ever ingested, does not have to be invented as a win.

**Home court, still a choice.** Chess has no home court. If the expected score ignores it, a club that plays more home games early will drift up, because home teams win more often when the teams are equal. FiveThirtyEight added 100 Elo to the home side inside the expected score and did not store it on the rating. Between equals that is about a 64% home win. Recommendation: use that 100, and show it on the page as part of the expectation. Dropping it is a one-line change if the series should be pure chess.

Margin of victory stays out. A 20-point win and a one-point win move the rating by the same K step. That is the chess.com rule asked for here.

## The weekly series

Walk the regular season in date order.

Week 0 is opening night: every club at its opening Elo, record 0–0. A later week is Monday through Sunday. The value stored for that week is the Elo and the cumulative record after the last game inside it. A Sunday loss is on that Sunday’s week. A Monday game is on the next week. A week with no games carries the previous Elo and record forward, so the chart does not skip a column.

Each stored row is:

| Field | Meaning |
| --- | --- |
| team | Club name, same string as the totals file |
| week | 0 at the open, then 1… |
| week_start | Monday of that week |
| label | `Open`, or the Sunday as `M/D` |
| elo | Rating after that week’s games |
| wins, losses | Cumulative record after that week’s games |

Draws, if any, change Elo and leave the W–L record alone.

The chart reads this table and nothing else. X is the week label. Y is Elo. One line per club. A 1500 line is the league. Selecting a club shows that club’s week rows (record, Elo, change from the previous week) and the opening win-share roster that set week 0. Adding a new week of games extends every line by one point. Past points do not move, because the walk is from the frozen open through results in order.

Play-in and playoff games are a separate series if they are added later. They do not belong on the regular-season week axis.

## Upcoming games and the market

After the last played game, the schedule still lists games with no score. For each of those, the current Elo of the two clubs is the price:

```
E_home = 1 / (1 + 10 ^ ((R_away − (R_home + home_court)) / 400))
```

`home_court` is 100 under the recommendation above, and 0 if that choice is rejected. The page shows that probability as a percent, the opponent, the date, and whether the club is home.

Beside it, a market probability for the same game. The comparison is

```
gap = our win probability − market win probability
```

in percentage points, from the home club’s side. A positive gap means our rating likes the home club more than the market does. Sort the board by the absolute gap. That is the whole “interesting discrepancy” view. It is a comparison of two probabilities. It does not recommend a bet, a size, or a book.

**Where the market number comes from.** One stored price per game, with a source tag and a timestamp, so yesterday’s number is not presented as live.

| Source | What to store | What has to happen before it is comparable |
| --- | --- | --- |
| Polymarket | Best bid and best ask on the game-winner contract, plus the last trade | Midpoint of bid and ask, as a probability. Ignore a book that is wider than a chosen spread, so an empty market does not look like a strong opinion. |
| Kalshi | Same, bid and ask on the game contract | Same midpoint. Confirm the contract pays on the regulation-plus-overtime winner, which matches our game result. |
| A sportsbook | American moneyline for both sides | Remove the hold. Convert both prices to implied probabilities and divide each by their sum, so they add to 1. Compare to that no-vig price, not to the raw moneyline. |

One source is displayed at a time, with the source name on the row. Averaging Polymarket and a book into a single “market” hides which one disagrees. A later pass can show two columns. The first pass should not.

Prices move. The board is a snapshot: “as of” the fetch time, next to Elo “through” the last completed game. Re-fetching prices does not change past Elo. Re-fetching scores appends weeks and refreshes the upcoming list.

Matching is by date and the two clubs. A market that is still open after we have a final score is dropped. A game we cannot match is listed under the rating and left blank on the market side, rather than guessed.

## Records to keep

| Artifact | Role |
| --- | --- |
| `data/raw/games_{season}.csv` | Played and upcoming rows: date, home, away, points if played |
| `data/raw/opening_roster_{season}.csv` | Frozen roster, minutes, WS/48, player win shares |
| `data/processed/team_elo/weekly_elo_{season}.csv` | The series the chart reads |
| `data/raw/market_prices_{season}.csv` | One row per fetch: game, source, bid, ask, no-vig probability, timestamp |
| `frontend/src/data/weekly_elo.json` | Weeks, team series, opening players, upcoming games, latest market gap |

Game results come from Basketball Reference’s monthly schedule, which this project already knows how to scrape. Upcoming rows are the same pages with an empty score. Market rows are a separate fetch and can be empty. The chart and the Elo series still build.

## Pages

Two views, both fed by the weekly file and the upcoming file.

**Season chart.** All 30 lines, team colors already in `frontend/src/data/teamColors.ts`. Toggle a club, a conference, or the current top of the table. Hover a week and read every visible club’s Elo and record for that week. The focused club gets the week-by-week record underneath and the opening win-share roster beside it.

**Upcoming board.** Games from today forward. Columns: date, matchup, our home win probability, market probability, gap, source, quote time. Default sort is absolute gap. Clubs with no market quote sort last.

A link from the home sidebar is enough. The fantasy card and the redraft board stay as they are.

## Build order

1. Freeze the opening roster and write player and team win shares. Check that a flat .100 WS/48 roster lands on 41 wins and Elo 1500, and that the thirty team totals are in a believable band around 41.
2. Cache the schedule. Walk played games. Write the weekly series. Check that Elo is conserved on every game, that week 0 is the opening vector, and that each club’s wins plus losses equals the games it has played.
3. Draw the chart and the focused club’s week table from that file.
4. Price upcoming games from the last Elo. Ship the board with the market column empty.
5. Add one market source, midpoint or no-vig, with timestamp and spread filter. Turn on the gap sort.

Step 5 can wait. Steps 1–3 are the rating. Step 4 is the matchup list. Step 5 is the discrepancy.

## Decisions still open

- Home court inside the expected score: 100 Elo, or 0.
- Rookie WS/48: leave it at zero, or give an undrafted prior (a single league-wide rate, not a prospect model).
- First market source: Polymarket, Kalshi, or one sportsbook. One, until the board is trustworthy.
- Whether the opening roster snapshot is allowed to change after opening night. Recommendation: no. Trades show up only in a separate “roster as of today” talent table, which must not overwrite week 0.

## Out of scope

Player fantasy points, SPS, and CAMTHOMAS. Margin-of-victory Elo. Glicko rating deviation. Playoff series pricing. A staking rule or a recommended bet. Rewriting a past week because the market moved.
