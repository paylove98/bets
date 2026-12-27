# WAS @ MIN post-mortem (Saturday Dec 26, final WAS 17, MIN 10)

20,000 simulated games (game simulator v7.3, run the morning of the game), graded against the nflverse box score.
Two views:
- **market:** the simulations re-weighted so each team's mean matches the market (MIN −7, total 42.5);
- **model:** the raw simulator.

Mid-percentiles (50 = on the median). Numbers are in `data/gamesims/2026-12-26_WAS@MIN_postmortem.json`
(`scripts/postmortem_nfl.py`).

**How to read this:** one game is one observation. This report looks for data and process errors and adds to the
running tallies (docs/EVALUATION.md).

## Data and process check
- Every player with a target or carry was simulated (0 missing).
- QBs were correct.
- **No data or process error found.**
- One possible in-game issue: Stefon Diggs (WAS) had 1 target (0.3rd percentile), which looks like an in-game role
  change or injury. The box score can't tell which.

## Score
| | Actual | Market mean | Model mean | Market pct | Model pct |
|---|---|---|---|---|---|
| WAS points | 17 | 17.8 | 19.2 | 50 | 43 |
| MIN points | 10 | 24.8 | 22.3 | 4 | 7 |
| Total | 27 | 42.5 | 41.6 | 9 | 10 |
| MIN margin | −7 | +7.0 | +3.1 | 13 | 20 |

Washington won outright as a 7-point underdog. The model view had MIN by only 3.1 (WAS +7 covering 61%), but that
lean was withdrawn the morning of the game. Over 145 held-out games the simulator's margins have not beaten the market's,
so one game going its way changes nothing.

## What happened
**Washington played keep-away:**
- Jayden Daniels threw only 19 passes (0.5th percentile).
- Jacory Croskey-Merritt (WAS) ran 23 times for 128 yards (99.8th and 99.6th percentiles).
- Team rushing was 144 yards (81st).

**Minnesota stalled:**
- 0 passing TDs (4th percentile);
- 6 punts (86th);
- 1 TD (9th), despite 21 first downs (81st).

**Players:** for the 34 receiver lines (catches and receiving yards) with a mean of 1+, the average percentile was
50; 6% landed above the 90th and 6% below the 10th (10% expected for each).

Biggest surprises:
- **Antonio Williams (WAS):** 103 yds (97th).
- **Stefon Diggs (WAS):** 1 catch for 7 yds (3rd/4th).
- **Chig Okonkwo (WAS):** 2 targets (3rd).
- **Aaron Jones (MIN):** 71 rush yds (91st).

## Props and TDs
**Fair lines:**
- Market view: 16 overs out of 36, log loss 0.674 against a coin flip's 0.693.
- Model view: 0.666.

**TD scorers:** the market view expected 3.5 and there were 2, both from WAS: Croskey-Merritt (27%) and Antonio
Williams (22%). TD log loss was 0.398.

## Tracked picks (logged before kickoff)
3 of 7 hit:
- Jefferson (MIN) 6+ catches and Hockenson (MIN) 4+ catches hit.
- Aaron Jones (MIN) 60+ rush yds long shot hit.
- Diggs (WAS) 4+ catches, Addison (MIN) 60+ rec yds and both TDs (Hockenson, Aaron Jones) missed.

# Two-game summary (BUF @ DEN and WAS @ MIN)
- **Totals:** both games went well under: 44 against 52.5, and 27 against 42.5. The raw model's totals were closer
  in both (45.9 and 41.6, against the market-anchored 52.5 and 42.5).
- **Two games prove nothing:** over 145 held-out games the market's totals beat the simulator's (10.3 vs 11.2 points of error).
- **Margins:** BUF covered −3, and WAS won as a 7-point underdog. The raw model leaned toward both results, but those
  leans stay withdrawn, for the same 145-game reason.
- **Player distributions look about right:** across 72 receiver lines the average percentile was 50; 11% landed above
  the 90th and 5% below the 10th (10% expected for each).
- **Process:** no data or process errors in either game. The only process miss this weekend was elsewhere: Chase
  Brown (CIN) was counted in on practice reports and was then inactive. That override is now used only after inactives.
- **For the simulator plan:** both games had a team finish drives badly (DEN 1 TD and 4 FGs; MIN 1 TD from 21 first
  downs). That fits a simulator whose totals are too narrow because its two team scores don't move together. The next
  fix is unchanged (docs/NFL_SIM_PLAN.md, step 0).
