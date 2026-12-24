# NBA walk-forward backtest

Each night is predicted only from games before it, using the players who actually played (a stand-in for the
confirmed-lineup run). 189 nights: 2025-26 (Nov 15 - Apr 12) and 2026-27 (Nov 1 - Dec 22), 29,781 player-games.
Score = average held-out log loss over 8 prop lines (lower is better). A change is kept only if it lowers it.
Re-running with a different random stream moves the score by about 0.00002, so smaller gaps count as ties.

## Dec 23: minutes and whole-game tests (current model = v7)

| Version | Log loss | vs v6 | Keep? |
|---|---|---|---|
| v6 (previous model) | 0.24806 | | replaced |
| shared game factors 0.025 | 0.24808 | +0.00002 | tie |
| shared game factors 0.04 | 0.24798 | -0.00008 | better |
| shared game factors 0.06 | 0.24793 | -0.00013 | better |
| shared game factors 0.08 | 0.24771 | -0.00035 | better |
| minutes absorb 0.4 | 0.24830 | +0.00024 | worse |
| minutes absorb 0.8 | 0.24802 | -0.00004 | small gain |
| minutes decay 0.7 | 0.24872 | +0.00066 | worse: keep 0.8 |
| minutes decay 0.9 | 0.24825 | +0.00019 | worse: keep 0.8 |
| factors 0.06 + absorb 0.8 | 0.24789 | -0.00017 | better |
| **factors 0.10 + absorb 0.8 (v7)** | **0.24754** | **-0.00052** | **kept** |
| factors 0.12 + absorb 0.8 | 0.24756 | -0.00050 | slightly worse than 0.10 |

v7 beats v6 in both seasons on their own (7 player lines): 2025-26 0.26045 -> 0.25987, 2026-27 0.24795 -> 0.24742.
The shared factors are one pace draw per game (both teams) and one scoring draw per team, so teammates and
opponents move together. Their gain on single props comes from slightly wider, better-calibrated spreads;
their main job is keeping same-game props and team totals consistent.

## Correction layer (Dec 23)

Trained on the 2025-26 nights, tested on 2026-27 nights it never saw (`scripts/fit_correction.py`):

| Stat | v7 alone | v7 + correction | Props |
|---|---|---|---|
| Points (15/20/25) | 0.2739 | 0.2696 | 22,629 |
| Rebounds (8/10) | 0.2233 | 0.2179 | 15,086 |
| Assists (5/7) | 0.2318 | 0.2268 | 15,086 |
| Double-double | 0.1779 | 0.1725 | 7,543 |

It improved every stat, so it stays. Live weights are refit on both seasons. It will also be refit on
graded bet365-priced props once there are enough of them.

## Earlier feature tests (on v6, Dec 23 morning)

| Version | Log loss | vs v6 | Keep? |
|---|---|---|---|
| slower_decay | 0.2479 | -0.0001 | tie: keep 0.95 |
| v6 | 0.2480 | | |
| no_pace | 0.2482 | +0.0002 | pace stays (small gain) |
| no_opponent | 0.2487 | +0.0006 | opponent adjustment stays |
| faster_decay | 0.2494 | +0.0014 | worse: keep 0.95 |
| no_usage_bump | 0.2502 | +0.0021 | usage bump stays |

## v7 vs benchmarks by line (before the correction layer)

| Line | Model | Player history | Flat rate | Predicted | Actual |
|---|---|---|---|---|---|
| pts15 | 0.4033 | 0.4415 | 0.5992 | 0.278 | 0.287 |
| pts20 | 0.2823 | 0.3094 | 0.4328 | 0.146 | 0.156 |
| pts25 | 0.1718 | 0.1892 | 0.2699 | 0.075 | 0.076 |
| reb8 | 0.2864 | 0.3083 | 0.4094 | 0.139 | 0.142 |
| reb10 | 0.1733 | 0.1894 | 0.2592 | 0.075 | 0.072 |
| ast5 | 0.3039 | 0.3315 | 0.4659 | 0.188 | 0.176 |
| ast7 | 0.1760 | 0.1930 | 0.2820 | 0.089 | 0.081 |
| dd | 0.1833 | 0.1960 | 0.2589 | 0.080 | 0.072 |

The model beats each player's own history on every line. None of this says whether it beats bet365: that
needs bet365 prices captured before each game, which is what `data/predictions/predictions.csv` and
`propmodel/scoreboard.py` track (target: 500 graded, priced props).

## Dec 24: more tests on v7 (190 nights, Dec 23 added)

| Version | Log loss | vs v7 | Keep? |
|---|---|---|---|
| **v7 (current)** | **0.247304** | | stays |
| wider stat spreads (r 18/12/9) | 0.247313 | +0.000009 | tie: keep current |
| narrower stat spreads (r 11/7/5.5) | 0.247720 | +0.000416 | worse |
| more minutes uncertainty (0.16) | 0.247430 | +0.000126 | worse |
| less minutes uncertainty (0.10) | 0.247430 | +0.000126 | worse |
| minutes from last 5 games | 0.247409 | +0.000105 | worse |
| minutes from last 2 games | 0.247666 | +0.000362 | worse |

None of the six beat v7, so nothing changed. The correction layer was refit with Dec 23 included and still
helps every stat on held-out nights (points .2751 -> .2704, rebounds .2214 -> .2163, assists .2309 -> .2258,
double-doubles .1760 -> .1707).

What Dec 23 showed: most big minutes misses were in-game injuries or blowouts (White (CHA) 13 min,
Garland (LAC) 8 min), which no pre-game model can see; 9 projected players sat (late scratches).

## Dec 24: NFL

| Version | Log loss (weeks 9-15) | Keep? |
|---|---|---|
| v7.1 shares (current) | 0.2746 | stays |
| a missing back's carries go only to the other backs | 0.2747 | no (rushing lines got worse) |

Data fix (not a model setting, so no backtest): practice-squad players elevated for one of the team's last
two games are now eligible. Jawhar Jordan (HOU) had been left out, which had pushed all of Houston's carries
onto Woody Marks (HOU) and produced a fake 15-18% "edge" on his rushing yards against bet365.

New safeguard: both daily runs now list every priced rung where the model and bet365 differ by 20+ points
(`scoreboard.gap_audit`). Those gaps have mostly been data errors (a missing player, a role change), so they
are checked before anyone trusts them.

# NFL backtest (weeks 9-15, 2026)

| Version | Log loss | Receptions bias |
|---|---|---|
| v7 (before fix) | 0.2775 | +0.29 catches |
| v7.1: injured starters' shares go to the players left (0.97) | 0.2746 | -0.11 |
| same, shares sum to 0.92 | 0.2743 | tie: keep 0.97 |

v7.2 adds one shared game script per simulated game and questionable players as play/sit scenarios. The
game script is built to leave each player's own spread unchanged, so it changes how props in the same game
move together, not single-prop chances; a single-prop backtest can't score it.
