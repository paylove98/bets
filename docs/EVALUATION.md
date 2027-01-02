# How predictions and outcomes are evaluated

Overhauled Dec 26, 2026. Code: `propmodel/evaluate.py` (tests), `propmodel/evalreport.py` (daily and weekly
summaries), `scripts/evaluate_all.py` (full report to `docs/reports/<date>_evaluation.md`),
`scripts/fit_correction.py` and `scripts/backtest_nba.py` (feature tests).

## What the research says, and what it changes here

| Finding | Source | What it changes |
|---|---|---|
| Score probability forecasts with strictly proper scores (log loss, Brier); they reward honest probabilities. | Gneiting & Raftery (2007) | Hit rate and units are no longer used to judge the model. |
| For betting, choose models on calibration, not accuracy. In their NBA test, the calibration-selected model returned +34.7% and the accuracy-selected one −35.2%. | Walsh & Joshi (2024), *ML with Applications* 16 | Calibration is checked at three levels on every report (below). |
| Calibration hierarchy: mean, weak (intercept and slope of the outcome on logit p), moderate (forecast = observed rate at every level). A slope below 1 means forecasts are too extreme. | Van Calster et al. (2016, 2019) | Intercept and slope with clustered intervals, plus reliability bins. |
| Compare calibration error with what a perfectly calibrated forecaster would show at the same sample size. Test whether the model adds anything beyond the current price with a horse-race regression. Disagreeing with a price is not evidence the price is wrong. | "Model Edge or Model Miscalibration? A Prospective Test on Polymarket Tennis", arXiv 2612.08019 (2026) | ECE is shown against a simulated floor; the encompassing test is the main "do we know something bet365 doesn't" check. |
| Combine a fundamental model with the public's implied probabilities through a logit model; the combination, not the model alone, made money. | Benter (1994) | The blend stays, and the encompassing regression is its test. |
| Comparing two forecasters means testing the mean loss difference. That test is wrong if the losses are dependent. | Diebold & Mariano (1995); Coroneo & Iacone (2024, *IJF*) | Every interval is clustered by game, because props from one game share pace, script and minutes. |
| Trying many variants on the same data produces false winners. | Bailey, Borwein, López de Prado & Zhu (2017), *J. Computational Finance*; White (2000) | Feature tests are paired on identical player-games, clustered, one-sided at 95%, and Holm-corrected across each batch. |
| Bookmakers are better forecasters than bettors and shade prices to exploit bettor biases rather than balancing their books. | Levitt (2004), *Economic Journal* | bet365's price is the benchmark to beat. The model is not the truth. |
| Favourite–longshot bias: long shots are overbet because bettors misjudge small probabilities. | Snowberg & Wolfers (2010), *JPE* | Long-shot "edges" get extra suspicion, and price bands are evaluated separately. |
| Removing the margin: the power method beats the multiplicative method and matches or beats Shin; Štrumbelj (2014) found Shin best. | Clarke, Kovalchik & Ingram (2017); Štrumbelj (2014), *IJF* | Ladders are one-sided, so the margin is fitted (A, B in the blend). Two-sided markets should use power or Shin, not proportional scaling. |
| Profit comes from where the model differs from the bookmaker, not from raw accuracy. | Hubáček, Šourek & Železný (2019, *IJF*); Hubáček & Šír (2023, *IJF*) | Report the model's weight against the price, not just its log loss. |
| Positive closing-line value is a signal, not proof: across 3,670 NBA games, most positive-CLV deciles still lost after the margin. | Whelan, "The Truth about Closing Line Value" (karlwhelan.com) | CLV is reported with an interval and a line-move regression, and never on its own as a money test. |
| Kelly staking with an estimated probability over-bets; the stake should shrink as uncertainty grows. | Baker & McHale (2013), *Decision Analysis* | Supports quarter Kelly. No staking change has been made (that needs approval). |
| Bookmakers limit winning accounts. | Kaunitz, Zhong & Kreiner (2017) | Practical ceiling to keep in mind for any money phase. |
| NFL margin over the spread is roughly normal with an SD of about 13.5–13.9 points. | Stern (1991), *Am. Statistician*; later replications | Sanity check for the game simulator's margin spread. |

## Rules

1. **Proper scores only.** Log loss is the main score and Brier is secondary. Units at the "price to beat" are no longer
   reported anywhere: that price is computed from the model's own probability, so the units only restate the model.
2. **The sample is games, not props.** Every interval is a game-clustered bootstrap with a cluster-robust standard
   error. Under 30 games an interval is shown but treated as untrustworthy. A 25-rung ladder on one player is
   effectively one observation, not 25.
3. **"Beats bet365"** requires three things on priced props:
   - the blend-minus-bet365 log loss interval is below zero (game-clustered, one-sided 95%);
   - the encompassing coefficient on the model is above zero (it carries information the price lacks);
   - the blend is calibrated.
4. **Calibration at three levels:** calibration-in-the-large; intercept and slope (Van Calster); reliability bins
   with Wilson intervals; ECE against a perfect-calibration floor; Spiegelhalter z.
5. **Tracked lists without real prices** are judged by hits against the Poisson-binomial distribution of their own
   probabilities (percentile and two-sided p). They test calibration, not profit.
6. **Feature tests:**
   - Paired on identical player-games, clustered by game, kept only if the one-sided 95% bound beats the current
     model after a Holm correction across the batch.
   - Every config now saves its predictions (`data/backtests/preds/`), so later tests can be paired.
   - Every test, adopted or not, goes in `data/backtests/registry.csv`, so the number of tries is known.
   - The old practice compared totals computed on different samples (e.g. v6 scored 189 nights and 29,781 players;
     full scored 190 and 30,121).
7. **Single-game misses** are investigated only for a data or process error (wrong roster, team, injury or line).
   Otherwise a miss is noise and is not a reason to change anything.
8. **Game simulator against market lines:** no spread or total "leans" are published unless the simulator beats a
   coin flip at the market number on held-out games (one-sided 95%).

## Money gate (active since Dec 26, approved by the user; `config.LIMITS['money_gate']`)

All five conditions must hold, per sport:
- at least 40 priced games;
- at least 300 priced props;
- blend beats bet365, game-clustered, one-sided 95%;
- encompassing b_model > 0 at 95%;
- blend calibration slope within 0.8–1.25 and |intercept| < 0.2.

It replaced the old gate (500 priced props, blend log loss below bet365's), which could have been met in about
three games because one game supplies 150–230 correlated rungs. The tests only count from 30 priced games, since
clustered intervals are unreliable with fewer.

## Results of the overhaul

See `docs/reports/2026-12-26_evaluation.md` for the numbers. In short:
- **NBA priced props:** 368 props, but only **2 games**. The model looks informative (encompassing weight 0.71), but
  2 games cannot confirm anything.
- **NFL priced props:** 389 props from **2 games**. The model's information is already in bet365's price
  (encompassing weight −0.42), and the blend lost to bet365 in both games.
- **NBA backtest** (191 nights, about 1,400 games): the raw model was miscalibrated by stat (points too extreme,
  assists too timid; ECE 3–6× the floor). The correction layer fixes most of it (−0.0067 log loss on the held-out
  season, clustered t −6.7).
  - A new threshold-aware correction (v2) beat the pooled one by a further 0.0005–0.0007 per prop
    (intervals below zero for points, rebounds and assists) and is now live.
  - A weekly rolling refit showed no detectable gain and was not adopted.
- **NFL game simulator** (145 held-out games):
  - Its over/under chances at the market total are *worse than a coin flip* (log loss +0.065 [+0.016, +0.115]).
  - Its totals miss the market's by about 1 point per game.
  - Its win chances are not distinguishable from the market's.
  - The "player factors normalised" step (kept on Dec 25) made totals significantly worse on its own. Removing it
    from v7.3 now shows no detectable difference (over log loss −0.016 [−0.038, +0.006]), so v7.3 stays as it is.
- **Old NBA feature decisions re-checked** (paired on 1,415 games, Holm-corrected): v7 beats v6 (v6 +0.00101
  [+0.00062, +0.00142]); the current spreads beat "disp_high" (+0.00045 [+0.00008, +0.00084]), which the old unpaired
  totals had called a tie; "recent_5" shows no detectable difference. All three past decisions stand.
- **Tracked lists:** NBA 28 hits of 48 against 22.2 expected (96th percentile, p 0.11), and NFL 6 of 13 against 5.8.
  Neither is distinguishable from the model's own probabilities.

## Dec 31 refinement round (six pre-registered tests, Holm-corrected as one batch)
Each candidate was set up before looking at the held-out season: settings chosen on 2025-26 (NBA) or on early weeks (NFL),
then scored once on 2026-27 (NBA, 403 games) or weeks 13-16 (NFL), paired and clustered by game. Registry rows dated 2026-12-31.

| Test | Result on held-out games | Decision |
|---|---|---|
| NBA: shrink rates toward the player's own last-season rate (150 minutes of weight; 60/150/400 tried on 2025-26) | −0.0024 log loss per prop after the correction layer [−0.0032, −0.0015]; all four stats better | **adopted** (largest single gain since the correction layer) |
| NBA: role-based minutes (minutes from games started / off the bench) | +0.0003 [−0.0002, +0.0007] | not kept |
| NFL: rushing spread measured per carry (rush_k 0.59) | +0.0016 [+0.0005, +0.0028]: worse | not kept: carries in one game move together |
| NFL: player-history correction | +0.0002 [−0.0010, +0.0014] | not kept: the raw NFL model is already calibrated |
| Threes: opponent's 3PA allowed | −0.0002 [−0.0011, +0.0008] | not kept |
| Threes: own last-season 3PA rate and 3P% | +0.0003 [−0.0006, +0.0014] | not kept (won on 2025-26 only) |

What the NFL tests also showed: in the 15-30% band where the long-shot list lives, the model said 21.7% and 21.0% happened
(weeks 13-16), so the long-shot list's hot run (12 of 24) is not a sign the model underprices long shots.
After adoption the backtest baseline (`full`) was regenerated with the prior and the correction layer refit on it.

## Jan 2 round: new sources (seven tests, one batch, settings fixed in advance)
New data reached this round: nflverse snap counts (2025-26, weekly), FTN charting and PFR advanced receiving
(2026), play-by-play air yards. Not reachable: NextGen Stats and route participation for 2026 (not published in
nflverse releases). Wind: nflverse records it for only 45 of 240 games this season, so the wind test could not run.

| Test | Held-out result (log loss per prop; negative = better) | Decision |
|---|---|---|
| NBA home-court boost | +0.00003 [−0.00016, +0.00023] | not kept |
| NBA positional matchups (guard/forward/centre split of the opponent factor) | +0.00065 [+0.00002, +0.00128]: worse | not kept |
| NBA last-season minutes as a prior | +0.00023 [−0.00037, +0.00082] | not kept |
| NBA remove the back-to-back cut | −0.00006 [−0.00018, +0.00005]; 2025-26 says keep the cut | not kept |
| NFL snap-share trend (new source) | +0.00050 [−0.00053, +0.00161] (catches −0.00104, yards worse) | not kept |
| NFL aDOT-based yards per catch | +0.00014 [−0.00006, +0.00037] | not kept |
| NFL positional matchups | +0.00021 [−0.00039, +0.00079] | not kept |

Reading: the signals the betting public talks about most (matchups by position, home court, snap trends) add
nothing measurable on top of what the model already uses. That matches the research: target share already explains
much of next week's target share, and positional defence splits are mostly noise at this sample size.

Pick reasons (added): `propmodel/reasons.py` writes short notes for every pick from the inputs the model actually
uses (minutes change, blowout trimming, opponent allowances of 3%+, pace, last season's rate, target share, game
script, quarterback, and where the line sits against the middle). A note never comes from a signal that lost a test.
