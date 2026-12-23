# NBA walk-forward backtest

Each night is predicted only from games before it, using the players who actually played (a stand-in for the
confirmed-lineup run). 189 nights: 2025-26 (Nov 15 - Apr 12) and 2026-27 (Nov 1 - Dec 22), 29,781 player-games.

## Feature tests (average held-out log loss over 8 prop lines; lower is better)

| Version | Log loss | vs full | Points miss | Keep? |
|---|---|---|---|---|
| slower_decay | 0.2479 | -0.0001 | 4.54 | tie: keep 0.95 |
| full | 0.2480 | +0.0000 | 4.56 | current model |
| no_pace | 0.2482 | +0.0002 | 4.56 | pace stays (small gain) |
| no_opponent | 0.2487 | +0.0006 | 4.56 | opponent adjustment stays |
| faster_decay | 0.2494 | +0.0014 | 4.59 | worse: keep 0.95 |
| no_usage_bump | 0.2502 | +0.0021 | 4.49 | usage bump stays |

## Full model vs benchmarks by line

| Line | Model | Player history | Flat rate | Predicted | Actual |
|---|---|---|---|---|---|
| pts15 | 0.4053 | 0.4415 | 0.5992 | 0.280 | 0.287 |
| pts20 | 0.2837 | 0.3094 | 0.4328 | 0.145 | 0.156 |
| pts25 | 0.1726 | 0.1892 | 0.2699 | 0.072 | 0.076 |
| reb8 | 0.2868 | 0.3083 | 0.4094 | 0.136 | 0.142 |
| reb10 | 0.1734 | 0.1894 | 0.2592 | 0.072 | 0.072 |
| ast5 | 0.3035 | 0.3315 | 0.4659 | 0.187 | 0.176 |
| ast7 | 0.1757 | 0.1930 | 0.2820 | 0.088 | 0.081 |
| dd | 0.1833 | 0.1960 | 0.2589 | 0.077 | 0.072 |

The model beats each player's own history on every line. This test cannot say whether it beats bet365:
that needs bet365 prices captured before each game, which is what `data/predictions/predictions.csv` and
`propmodel/scoreboard.py` track (target: 500 graded, priced props).
