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
2. **NBA minutes: last-season minutes as a prior** for players with few games this season (same idea that won for rates).
3. **NBA minutes: rest days** (3+ days off, and the size of the back-to-back cut, now fixed at 0.97).
4. **NBA double-doubles: a threshold-aware correction** like the one points and rebounds use.
5. **NBA blowout rule**: the live run trims starters' minutes in lopsided games, but it has never been backtested
   because historical spreads are not in the data. Test it if historical lines can be sourced.
6. **Per-stat prior weights** (points, rebounds and assists may each want a different weight on last season).
7. **Threes: team pace** (more possessions, more attempts).
8. **NFL game simulator: make the two teams' scores move together** (simulated -0.07 vs +0.13 in real games;
   docs/NFL_SIM_PLAN.md step 0). Affects the game reports, not the prop picks.
9. **NFL backup quarterbacks**: use the starting QB's own history when he has one (Brissett, Willis, Beck...).

## Done (most recent first)
- Dec 31: own last-season prior (adopted, model v8); five other candidates rejected (see registry).
- Dec 26: correction v2 and threes model adopted; evaluation overhaul; new money gate.
