# NFL game simulator: upgrade plan and results

Goal: the most accurate NFL game simulation for pricing against the market. Rule: a change stays only if it
improves results on games it has not seen (walk-forward backtest).

## Backtest harness (Dec 25)
`scripts/backtest_gamesim.py TAG [w0 w1] [SIMOPTS]` simulates every 2026 game from week 6 to 15 (145 games,
2,000 sims each) using only data from earlier weeks: the real active players, the QB who threw most that day,
and play-by-play/player stats filtered to weeks before the game (`MAXWEEK`). `scripts/score_gamesim.py`
scores it against results and closing lines: total/margin bias and error, win/over/cover log loss (raw), the
market-anchored distributions (alternate totals and margins, 80% bands), and player props for the same
players against the share model.

## Results so far

| Version | Total bias | Total MAE | Margin MAE | Win log loss | Over log loss |
|---|---|---|---|---|---|
| Market (closing lines) | — | 10.26 | 9.11 | 0.594 | — |
| v7.2 as it was | +4.4 | 11.43 | 10.28 | 0.739 | 0.813 |
| **fix: 0 interceptions -> NaN** | +4.3 | 11.48 | 9.37 | 0.618 | 0.814 |
| **+ field goals out to 57 yards (kept)** | +3.5 | 11.38 | 9.38 | 0.618 | 0.793 |
| + penalties (not kept) | +5.7 | 11.80 | 9.38 | 0.619 | 0.854 |
| + pass rate -5 points (not kept) | +6.4 | 12.01 | 9.39 | 0.622 | 0.882 |
| + player factors redistribute, not change, team efficiency (kept) | +5.0 | 11.76 | 9.33 | 0.616 | 0.845 |
| **+ yardage sampled from plays not cut short by the goal line (kept) = v7.3** | **+0.4** | **11.24** | 9.41 | **0.610** | **0.759** |
| v7.3 + pass rate -3 points (not kept: game lines worse, player volume better) | +1.7 | 11.33 | 9.43 | 0.615 | 0.774 |
| v7.3 + penalties (not kept) | +1.9 | 11.33 | 9.37 | 0.612 | 0.776 |
| v7.3 without player-factor normalisation (Dec 26; no detectable difference, not changed) | −1.1 | 11.09 | 9.39 | 0.609 | 0.742 |
| v7.3 + 4th-down go rates from real 2026 decisions (Dec 26; punts 4.42 → 3.85 vs 3.74 real, game lines no better: not kept) | −0.7 | 11.28 | 9.45 | 0.614 | 0.755 |
| v7.3 + shared per-game scoring factor, sd 0.08 (Dec 26; not kept) | — | — | — | 0.614 | 0.753 |
| v7.3 + shared per-game scoring factor, sd 0.15 (Dec 26; over log loss −0.016, Holm p 0.07; anchored alt totals no better; not kept) | — | — | — | 0.615 | 0.743 |

From Dec 26 every comparison is paired by game with a game-clustered interval (docs/EVALUATION.md); the numbers in
the table are the plain averages, the decisions come from the paired tests in data/backtests/registry.csv.

**The big one:** completion and run yardage were sampled from all plays, including red-zone plays already cut short
by the goal line, and the sim then applied the goal-line cap again. Yards per completion ran 10.4 against 11.4 for
real and teams scored ~4 points a game too few. Sampling from plays that started outside the 30 (passes) and 20
(runs) fixed it: totals are now unbiased over 145 held-out games. v7.3 anchored win log loss 0.596 vs closing
moneylines 0.594.

Total bias = actual minus simulated (positive = the sim scores too few points).

- **Bug fixed:** a team whose QB had thrown no interceptions yet got a 0/0 interception factor; that NaN made
  every completion fail, so the team scored ~2 points (GB @ DET week 7, HOU @ JAX week 6 ...). Fixing it took
  win log loss from 0.739 (worse than a coin) to 0.618.
- **Market anchoring works for game lines:** anchored win log loss 0.599 vs market 0.594; alternate margins
  (home by 7+, away by 7+) beat base rates clearly (0.511 vs 0.640, 0.469 vs 0.575); alternate totals match base
  rates (no gain, no loss); 87-88% of home scores land inside the 80% band (bands slightly wide).
- **Player props:** on the same players, the share model (`nfl_model.simulate`) beats the game sim's player
  stats (avg log loss 0.301 vs 0.312, weeks 9-15). Player props should keep coming from the share model; the game
  sim is for game lines, team totals and same-game correlations.

## Where the sim still falls short (measured, per team-game, weeks 6-15)

| | Actual | Sim |
|---|---|---|
| Points | 23.0 | 21.3 (v7.3: 22.8) |
| Offensive TDs | 2.46 | 2.29 |
| First downs by gain (+ by penalty) | 17.6 (+1.8) | 16.2 (v7.3: 16.6) |
| Punts | 3.74 | 4.58 (v7.3: 4.42) |
| Dropbacks / designed runs | 36.3 / 24.9 | 39.9 / 22.9 |
| Turnovers | 1.25 | 1.12 |

Unconditional yardage sampling already over-states third-down conversions (runs on 3rd-and-short convert 79% in
the sim vs 70% for real), so the first-down shortfall comes from early downs, not third downs.

## Dec 26 findings (evaluation overhaul and BUF @ DEN post-mortem)
- **Over/under:** v7.3's over/under chances at the market total did worse than a coin flip over 145 held-out games
  (log loss 0.759 vs 0.693; calibration slope −0.32 [−0.88, +0.25]). Its disagreements with the market total carry no
  information, so no total or spread leans are published from it. Its win chances are calibrated
  (slope 0.96) but no better than the moneyline.
- **Why its totals are overconfident:** the simulated total SD is 11.8 against 14.5 real spread around its own mean.
  The two teams' simulated scores are slightly *negatively* correlated (−0.07); real scores around the market's team
  totals are positively correlated (+0.13), because of a shared game environment. Meanwhile each team's own score
  band is already a bit wide (88% of home scores inside the 80% band).
  - A shared per-game factor fixes the total SD but widens team bands further, which is why it didn't pass.
  - The fix needs positive score correlation without wider team distributions (e.g. a shared factor with smaller
    team-level noise).
- **Fourth downs:** real 2026 teams go 82–95% on 4th-and-1 from the opponent's 50 in, and 56–64% on 4th-and-3 between
  the 33 and the 50. The old rule went 55% and almost never on 4th-and-2 to 5. Data-based go rates fix the punt
  count, but game lines don't improve. They stay a switch (`go4`), to be retried with the correlation fix.
- **BUF @ DEN:** no data or process errors. Both teams threw more, converted more and punted less than simulated,
  in line with the known bias.

## Next steps (in order)
0. Score correlation: make the two teams' scores positively correlated (shared environment) while keeping each
   team's band at 80% coverage; then retry `go4` and `game_sd` together. Judge on paired, clustered alt-total and
   over log loss.
1. Done Dec 25: per-play diagnostics (found the double goal-line cap). Still open: pass attempts 35.5 vs 32.1 a
   team-game and punts 4.4 vs 3.7; fix the pass-rate model so volume is right without losing game-line accuracy.
2. Down-and-distance aware outcomes (pass/run yardage conditional on down and distance, league shapes scaled by
   team strength), tested together with a pass-rate recalibration so volumes match reality.
3. Fourth-down decisions from real go rates by field position and distance (real teams go 1.5 times a game).
4. Team-strength shrinkage and per-game form noise, tuned on margin MAE and win log loss.
5. Feed the share model's player distributions into the game sim so box scores, props and correlations come from
   one engine.
6. Post-game grading of every report: `scripts/postmortem_nfl.py` (BUF @ DEN done Dec 26:
   docs/reports/2026-12-26_BUF-DEN_postmortem.md; WAS @ MIN done Dec 27 with a two-game summary:
   docs/reports/2026-12-27_WAS-MIN_postmortem.md). Both games: no data errors; receiver percentiles averaged 50.
