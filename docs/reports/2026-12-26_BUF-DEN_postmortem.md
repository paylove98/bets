# BUF @ DEN post-mortem (Christmas Day, final BUF 24, DEN 20)

20,000 simulated games from the Dec 25 report, graded against the nflverse box score. Two views:
- **market:** the simulations re-weighted so each team's mean matches the market (BUF −3, total 52.5);
- **model:** the raw simulator.

Percentiles are mid-percentiles: 50 means the result landed right on the median. Full numbers are in
`data/gamesims/2026-12-25_BUF@DEN_postmortem.json` (script: `scripts/postmortem_nfl.py`).

**How to read this:** one game is one observation. Under docs/EVALUATION.md this report looks for data and process
errors and adds to the running tallies. It is not a verdict on the model.

## Data and process check
- Every player with a target or a carry was in the simulation (0 missing).
- QBs were correct (Josh Allen, Bo Nix).
- No team or roster errors.
- **No data or process error found.**

## Score
| | Actual | Market mean | Model mean | Market pct | Model pct |
|---|---|---|---|---|---|
| BUF points | 24 | 27.8 | 25.2 | 35 | 47 |
| DEN points | 20 | 24.8 | 20.7 | 30 | 47 |
| Total | 44 | 52.5 | 45.9 | 25 | 45 |
| DEN margin | −4 | −3.0 | −4.5 | 47 | 52 |

Both views had BUF −3 covering about half the time, and it covered (by 4). The model view's total (45.9) was closer
than the market's (52.5). The 145-game backtest says the market's totals are the better bet over time
(10.3 vs 11.2 points of error), so one game where the model was closer changes nothing.

## Team stats (market-view percentile)
| Stat | BUF actual (pct) | DEN actual (pct) |
|---|---|---|
| Throws | 39 (84) | 46 (77) |
| Completions | 26 (91) | 28 (70) |
| Passing yards | 291 (71) | 311 (69) |
| Passing TDs | 3 (78) | 1 (19) |
| Sacks taken | 4 (84) | 0 (7) |
| Team rushing yards | 82 (9) | 66 (30) |
| Punts | 1 (3) | 3 (21) |
| First downs | 22 (92) | 21 (89) |
| Field goals made | 1 (30) | 4 (93) |
| Touchdowns | 3 (45) | 1 (9) |
| Fumbles lost | 1 (85) | 2 (98) |

Too few punts and too many first downs fit the bias already measured over 145 games: the simulator punts too
often and converts too few drives (4.4 punts against 3.7 real; 16.6 first downs against 17.6).

**One cause found:** the simulator's fourth-down rule is far more timid than 2026 teams.
- The sim goes for it on 4th-and-1 only 55% of the time, and almost never on 4th-and-2 to 4th-and-5.
- In quarters 1–3, real teams go for it:
  - 82–95% of the time on 4th-and-1 between the opponent's 50 and the 33;
  - 56–64% of the time on 4th-and-3 between the 33 and the 50.

That is tested below.

## Players
**Spread of results:** for the 38 receiver lines (catches and receiving yards) with a mean of 1+, the average
percentile was 50. 16% landed above the 90th and 5% below the 10th, against 10% expected for each. No conclusion is
possible from one game.

Biggest surprises (market view):
- **Pat Bryant (DEN):** 10 catches (98th) for 131 yds (96th) on 11 targets (92nd).
- **Dalton Kincaid (BUF):** 7 catches (98th).
- **James Cook (BUF):** 4 catches for 40 yds (98th, 94th), but only 56 rushing yards (17th). Buffalo threw instead
  of running (82 team rushing yards, 9th).
- **RJ Harvey (DEN):** 8 carries (98th), taking work from Jonah Coleman (10 carries, 34th).
- **Evan Engram (DEN):** 0 catches on 4 targets (8th).

## Props
**The report's fair lines:**
- Market view: 20 overs out of 38, log loss 0.699 against a coin flip's 0.693.
- Model view: 0.692.
- Fair lines sit at the simulated median, so they score close to a coin flip by design. They can't show skill.

**Real market lines found after the game** (DraftKings and FanDuel consensus, not bet365):

| Player | Line | Market-view P(over) | Model-view P(over) | Result |
|---|---|---|---|---|
| Pat Bryant (DEN) | 60.5 rec yds | 46% | 41% | 131, over |
| Pat Bryant (DEN) | 4.5 catches | 51% | 48% | 10, over |
| Khalil Shakir (BUF) | 55.5 rec yds | 47% | 44% | 103, over |
| Jaylen Waddle (DEN) | 38.5 rec yds | 51% | 47% | 49, over |
| Jonah Coleman (DEN) | 50.5 rush yds | 35% | 33% | 30, under |
| James Cook (BUF) | 92.5 rush yds | 47% | 48% | 56, under |

The simulator leaned the right way on 2 of 6 lines (both Unders). Six lines from one game prove nothing either way.

**TD scorers:** the market view expected 4.5 scorers and there were 4 (Moore, Shakir, Kincaid of BUF; Bryant of DEN).
TD log loss was 0.419.

## Tracked picks (logged before kickoff)
5 of 7 hit against 3.3 expected (91st percentile, two-sided p 0.31):
- Bryant (DEN) and Harvey (DEN) receptions calls hit;
- Bryant (DEN) 80+ and Shakir (BUF) 80+ receiving-yard long shots hit;
- Moore (BUF) TD sleeper hit;
- Moore (BUF) 4+ catches and Cook (BUF) TD missed.

## What changes
Nothing changes because of this game alone. Its one lead, the fourth-down rule, was tested on all 145 held-out games
(paired, game-clustered; data/backtests/registry.csv):

- **Real 2026 fourth-down go rates:** punts per team fell from 4.42 to 3.85 (real: 3.74). Win, over/under, cover and
  total error showed no detectable change (over log loss −0.0035 [−0.019, +0.012]). Not kept; it stays as switch `go4`.
- **A shared per-game scoring factor**, added because v7.3's totals are too narrow (simulated SD 11.8 against 14.5 real):
  - at sd 0.15 it improved over/under log loss by 0.016 (p 0.04, 0.07 after correcting for two sizes tried);
  - it was still worse than a coin flip, and the anchored alternate totals got no better. Not kept.
- **Diagnosis for the next step:** the simulator's two team scores are slightly negatively correlated (−0.07). Real
  scores around the market's team totals are positively correlated (+0.13), and that gap is why simulated totals
  are too narrow.
