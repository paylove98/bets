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

## Next steps (in order)
1. Done Dec 25: per-play diagnostics (found the double goal-line cap). Still open: pass attempts 35.5 vs 32.1 a
   team-game and punts 4.4 vs 3.7; fix the pass-rate model so volume is right without losing game-line accuracy.
2. Down-and-distance aware outcomes (pass/run yardage conditional on down and distance, league shapes scaled by
   team strength), tested together with a pass-rate recalibration so volumes match reality.
3. Fourth-down decisions from real go rates by field position and distance (real teams go 1.5 times a game).
4. Team-strength shrinkage and per-game form noise, tuned on margin MAE and win log loss.
5. Feed the share model's player distributions into the game sim so box scores, props and correlations come from
   one engine.
6. Post-game grading of every report (BUF @ DEN Dec 25, WAS @ MIN Dec 26) with percentile checks.
