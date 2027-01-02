# Refinement backlog

Ranked by how much each could help, judged from where the errors are. Each item is tested the usual way before it
can go live: settings chosen on 2025-26 (or early weeks for the NFL), scored once on games the model has not seen,
paired and clustered by game, logged in `data/backtests/registry.csv`, Holm-corrected within its batch.

## Evidence behind the order (as of Jan 1)
- NBA minutes are the largest error source: projections miss actual minutes by about 4.3 per player, and a 4-minute
  miss moves a 20-point projection by about 2.5 points.
- NBA double-doubles are slightly cautious on held-out games (calibration slope 1.10).
- NFL: calibrated on held-out weeks, but behind bet365 on the only 2 games with captured prices.
- Nothing can show an edge over bet365 until prices are captured: the money gate has 2 of the 40 priced games it needs.

## Queue
1. **Captured bet365 prices** (not a model change; the biggest gap). Every priced game is a real test against the book.
2. ~~NBA minutes: last-season minutes as a prior~~ (tested Jan 2, not kept) for players with few games this season (same idea that won for rates).
3. ~~NBA minutes: rest days~~ (back-to-back cut re-tested Jan 2: keep it) (3+ days off, and the size of the back-to-back cut, now fixed at 0.97).
4. **NBA double-doubles: a threshold-aware correction** like the one points and rebounds use.
5. **NBA blowout rule**: the live run trims starters' minutes in lopsided games, but it has never been backtested
   because historical spreads are not in the data. Test it if historical lines can be sourced.
6. **Per-stat prior weights** (points, rebounds and assists may each want a different weight on last season).
7. **Threes: team pace** (more possessions, more attempts).
8. **NFL game simulator: make the two teams' scores move together** (simulated -0.07 vs +0.13 in real games;
   docs/NFL_SIM_PLAN.md step 0). Affects the game reports, not the prop picks.
9. **NFL backup quarterbacks**: use the starting QB's own history when he has one (Brissett, Willis, Beck...).

## Added Jan 2
10. **NFL snap share on targets only** (not carries): catches improved by -0.00104 in the Jan 2 test while yards got
    worse. Chosen after seeing that result, so it must be scored on new games only (weeks 17-18 and next season).
11. **A weather source** for the NFL (wind 20+ mph cuts passing sharply in the published studies), since nflverse
    has wind for under a fifth of this season's games.
12. **Player-specific spread** for NBA points (some players are streakier than the league-wide setting assumes).

13. **Tracked lists look cautious**: NBA lists 115 of 230 against 97.2 expected (99th percentile) by Jan 2. The pick
    rule requires the player's own history to agree with the model, which may select cases where the model is low.
    Test a recalibration fitted on the lists' own history (clustered by game), scored on later nights only.

## Done (most recent first)
- Jan 2: fixed two process errors: traded players now projected for their new team from old-team history
  (data/roster_moves.json), and naming a usual starting QB no longer flags a backup QB penalty.
- Jan 2: seven tests (home court, positional matchups both sports, minutes prior, back-to-back, snap trend, aDOT):
  none kept. Pick reasons added.
- Dec 31: own last-season prior (adopted, model v8); five other candidates rejected (see registry).
- Dec 26: correction v2 and threes model adopted; evaluation overhaul; new money gate.
