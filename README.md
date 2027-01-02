# Player-prop prediction system (bet365 Ontario)

NBA points / rebounds / assists / double-doubles first; NFL receptions / yards / TDs second.

**Success = beating bet365's prices on props the model has never seen** (log loss, Brier score,
calibration), not hit rate. No money until the sport passes the money gate (`propmodel/config.py`,
`LIMITS['money_gate']`, approved Dec 26): 40+ priced games, 300+ props, blend beats bet365 game-clustered at
one-sided 95%, the model adds information beyond the price, and the blend is calibrated. If it can't, the scoreboard says so.

## Ground rules
- Real-life data only (sportsdataverse ESPN box scores, nflverse). No video-game ratings.
- Every prediction is written to `data/predictions/predictions.csv` before tip-off, with the bet365 price
  and the time the price was captured, then graded automatically from box scores (`propmodel/predlog.py`).
- Raw downloads are not committed (`data/raw/`); everything else is: lineups, price snapshots,
  projections, predictions, backtests, blend state.

## One command
    bash scripts/rebuild.sh        # download data, re-grade, scoreboard, walk-forward backtest

## Daily run (NBA)
    python scripts/run_daily.py --date YYYY-MM-DD --lineups data/lineups/YYYY-MM-DD_nba.json \
        --spreads '{"BOS":-10,"POR":10,...}' [--prices data/prices/YYYY-MM-DD_nba_b365.txt]
Steps: grade yesterday -> weekly blend refit -> project every player (20,000 sims) -> log priced rungs
and the tracked lists -> scoreboard -> bets only if money is allowed.

## Closing price, news and the weekly report
    python scripts/capture_close.py --sport nba --date YYYY-MM-DD --prices data/prices/..._close_....txt
    python scripts/rerun_on_news.py --date YYYY-MM-DD --new data/lineups/YYYY-MM-DD_nba_HHMM.json
    python scripts/weekly_report.py --date YYYY-MM-DD      # writes docs/reports/YYYY-MM-DD.md
- **Closing-line value:** bet365 is captured twice, at the morning run and about 30 minutes before the start.
  CLV = opening decimal price / closing decimal price - 1. Positive CLV on the would-be bets shows an edge
  in weeks, long before 40 priced games do.
- **Every rung is priced:** every line on a captured bet365 ladder is logged (list `ladder`), not just the
  picks, so the market comparison and the blend refit use everything.
- **News re-run:** compares a fresh lineup file with the one used, prints who changed, re-runs the day with
  the saved settings and shows which tracked picks changed.

## What the model does (after the Dec 23 additions)
1. **Minutes and role first.** NBA minutes are their own model (recent minutes, injured teammates' minutes
   redistributed, blowout cut). NFL targets and carries are their own share model. Questionable players run
   as scenarios: NBA probable 85%, questionable or game-time decision 50%, doubtful 15% (8 scenarios);
   NFL questionable 50% (6 scenarios). Teammates' minutes or shares change in each scenario.
2. **Whole-game simulation.** NBA: one shared pace factor per game and one scoring factor per team, so
   teammates' and opponents' lines move together. NFL: one shared game script per simulated game (the
   trailing team throws more, the leading team runs more) on top of the play-by-play game simulator.
3. **Correction layer** (`propmodel/correction.py`). Learns repeated misses by stat, probability level,
   minutes and position from graded outcomes. Kept only because it improved games it was not trained on
   (trained on 2025-26, tested on 2026-27; see docs/BACKTEST.md).
4. **Blend with bet365**, refit weekly once 100+ graded priced props exist.
5. **Gap audit.** Every priced rung where the model and bet365 differ by 20+ points is listed in
   `data/picks/<date>_<sport>_gap_audit.csv` to be checked for a data error before it is trusted.

## Tracked NBA lists (no money until the scoreboard allows it)
One pick per game (30-62%), a sleeper (25-42%), a long shot (10-22%) and the most likely double-double,
all where the model and the player's own history agree within 10 points.

## Middle and range (Dec 27)
Every simulated projection is shown as its **middle** (median: half the simulated games above, half below) and its
**8-in-10 range** (10th to 90th percentile), e.g. "Middle 5 catches (2-10), 68 yds (21-137)". `propmodel/ranges.py`
reads them off the stored probability ladders; the runs save `<stat>_mid/_p10/_p90` columns in the projections files,
and the sheet rows (`scripts/report/nba_sheet_rows.py`, `nfl_sheet_rows.py`) and the simulation PDF use them.
Checked on Dec 27 results: 83-91% of NBA and 90-92% of NFL results landed inside the range (target about 80%).
Dec 30 fix: a yards range whose low end falls under the first 10-yard rung is shown as "≤9" instead of being
interpolated from zero, because the ladder can't see the spike at 0 yards (no catch, no carry).

## Threes (added Dec 26)
    python scripts/threes_today.py --date YYYY-MM-DD     # after the day's main run
`propmodel/threes.py`: attempts per minute x projected minutes (negative binomial) x shrunk 3P% (beta), recalibrated
per line. Tested with `scripts/backtest_threes.py`: settings chosen on 2025-26, held-out 2026-27 (370 games) beats the
player-history baseline by 0.023 log loss per prop [-0.027, -0.019]. One pick per game goes to the tracked list
`threes_per_game` (same rule as the one-per-game list: 22+ minutes, lines 2+ to 4+, 30-62%, history within 10 points).

## Betting rules
- Bet only at a 5%+ edge; quarter Kelly, capped at 2% of bankroll per game: props in the same game move
  together, so they share one cap. At most 5% of bankroll at risk per day (`staking.allocate`).
- **Market selection:** results are tracked by prop type and price band (favourite, +100 to +300,
  +301 to +900, +901 or longer). A band whose blend still loses to bet365 after 150 graded props is stopped
  (stake 0) until it recovers (`scoreboard.by_band`).
- No money at all until the sport passes the money gate (40+ priced games and the game-clustered tests in docs/EVALUATION.md).

## Evaluation (overhauled Dec 26; details and sources in docs/EVALUATION.md)
    python scripts/evaluate_all.py      # full report: docs/reports/<date>_evaluation.md
- Proper scores only (log loss, Brier). Units at the "price to beat" are not evidence (that price comes from the model).
- The sample that counts is **games**: every interval is clustered by game, since one game's 150-230 ladder rungs move together.
- "Beats bet365" = blend-minus-bet365 log loss below zero at one-sided 95% (game-clustered), the model's coefficient in a
  horse-race regression against the price above zero, and a calibrated blend. This is the money gate (40+ priced
  games), active since Dec 26.
- Tracked lists are judged against the Poisson-binomial distribution of their own probabilities.
- Feature tests are paired on identical player-games, clustered, Holm-corrected; every config saves its predictions
  to data/backtests/preds/.
- Single-game misses are investigated only for data or process errors (roster, team, injury, line).

## How the pieces fit
| File | What it does |
|---|---|
| `propmodel/nba_model.py` | minutes x per-minute rates x opponent, pace, usage, rest, blowout; NB simulation |
| `propmodel/nfl_model.py`, `nfl_gamesim.py` | NFL volume/share model; play-by-play game simulator |
| `propmodel/market.py` | odds math, bet365 market baseline, blend, price to beat, blend refit |
| `propmodel/staking.py` | 5% edge threshold, quarter Kelly, 2% per-game and 5% daily caps, money gate |
| `propmodel/correction.py` | correction layer for repeated misses |
| `propmodel/predlog.py` | prediction log and automatic grading |
| `propmodel/evaluate.py`, `propmodel/evalreport.py` | game-clustered tests, calibration, encompassing test, list tests, money gate |
| `propmodel/scoreboard.py` | model vs bet365 vs blend; by prop type and price band; stopped bands; CLV |
| `propmodel/backtest.py`, `scripts/backtest_nba.py` | walk-forward backtest, feature on/off tests, player-history benchmark |

## Price snapshots
bet365 ladders are saved as text, one line per player and market:
`P|Player|TEAM|20:+150,25:+400` (P points, R rebounds, A assists, DD double-double;
NFL: RC receptions, RY receiving yards, RU rushing yards, TD anytime TD).

## Limits (from the build prompt)
money gate (40+ priced games, game-clustered tests; approved Dec 26) · 60+ night backtest · bet only at 5%+ edge · quarter Kelly,
2% cap per game · 5% per day · no parlays unless every leg qualifies alone · ask before changing staking or adding a sport.

## Dec 31 refinement (model v8)
NBA rates now shrink toward each player's **own last-season rate** (150 minutes of weight) instead of the league average;
rookies keep the league prior. Chosen on 2025-26, confirmed on 403 held-out 2026-27 games after the correction layer:
-0.0024 log loss per prop [-0.0032, -0.0015], better on points, rebounds, assists and double-doubles. `run_daily.py`
loads last season's box scores for this automatically. Five other candidates were tested the same way and not kept
(role-based minutes, NFL rushing spread, NFL player-history correction, threes opponent factor, threes own prior):
see `docs/EVALUATION.md` and `data/backtests/registry.csv`. The correction layer was refit on the new baseline
(assists now use v1: v2 no longer beat it).

## Roster moves (Jan 1)
`data/roster_moves.json` lists trades the box scores don't show yet. From the move date, `run_daily.py` marks the player
out for his old team until he has played for the new one. Added after the Jan 1 first pass picked Anthony Davis
(traded WSH -> GS on Dec 29) for Washington; caught and re-run before the board was published.

## Pick reasons (Jan 2)
Each pick in the sheet now carries a "why" column written by `propmodel/reasons.py` from the model's own inputs
(minutes change, blowout trimming, opponent allowances, pace, last season's rate, target share, game script, QB,
line vs middle). Jan 2 also tested seven new signals, including new nflverse data (snap counts, air yards); none
beat the current model, so none are live (docs/EVALUATION.md).
