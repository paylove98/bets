# Player-prop prediction system (bet365 Ontario)

NBA points / rebounds / assists / double-doubles first; NFL receptions / yards / TDs second.

**Success = beating bet365's prices on props the model has never seen** (log loss, Brier score,
calibration), not hit rate. No money until the blended model beats bet365 on 500 graded, priced props
(`propmodel/config.py`, `LIMITS`). If it can't, the scoreboard says so.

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

## How the pieces fit
| File | What it does |
|---|---|
| `propmodel/nba_model.py` | minutes x per-minute rates x opponent, pace, usage, rest, blowout; NB simulation |
| `propmodel/nfl_model.py`, `nfl_gamesim.py` | NFL volume/share model; play-by-play game simulator |
| `propmodel/market.py` | odds math, bet365 market baseline, blend, price to beat, blend refit |
| `propmodel/staking.py` | 5% edge threshold, quarter Kelly capped at 2% of bankroll, money gate |
| `propmodel/predlog.py` | prediction log and automatic grading |
| `propmodel/scoreboard.py` | model vs bet365 vs blend on graded, priced props |
| `propmodel/backtest.py`, `scripts/backtest_nba.py` | walk-forward backtest, feature on/off tests, player-history benchmark |

## Price snapshots
bet365 ladders are saved as text, one line per player and market:
`P|Player|TEAM|20:+150,25:+400` (P points, R rebounds, A assists, DD double-double;
NFL: RC receptions, RY receiving yards, RU rushing yards, TD anytime TD).

## Limits (from the build prompt)
500 graded priced props before money · 60+ night backtest · bet only at 5%+ edge · quarter Kelly,
2% cap · no parlays unless every leg qualifies alone · ask before changing staking or adding a sport.
