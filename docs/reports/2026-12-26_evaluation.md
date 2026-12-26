# Evaluation report, 2026-12-26

Methods and sources: docs/EVALUATION.md. Negative differences = the first forecaster is better. Intervals are 95%, clustered by game. With fewer than 30 games an interval is shown but should not be trusted.

## NBA: priced props against bet365
- 368 props from **2 games**.
- Blend minus bet365 log loss: -0.0065 [-0.0083, -0.0035]; model alone minus bet365: -0.0087 [-0.0137, -0.0005].
- Per game: 2026-12-18 NY @ WSH -0.0035 (140 props); 2026-12-23 DET @ ATL -0.0083 (228 props)
- Horse race against the price: b_mkt 0.32, b_model +0.77 [+0.60, +0.95], implied model weight 0.71.
- Calibration slope (1 = right; <1 too extreme): model 1.08 [0.50, 1.67], market 0.96 [0.49, 1.43], blend 1.01 [0.50, 1.52]
- Money gate: 40+ priced games: no; 300+ priced props: yes; blend beats bet365 (game-clustered, one-sided 95%): no; model adds information to the price (encompassing b_mod > 0, 95%): no; blend calibrated (slope 0.8-1.25, |intercept| < 0.2): yes

## NFL: priced props against bet365
- 389 props from **2 games**.
- Blend minus bet365 log loss: +0.0069 [+0.0068, +0.0069]; model alone minus bet365: +0.0424 [+0.0364, +0.0492].
- Per game: 2026-12-20 JAX @ HOU +0.0069 (205 props); 2026-12-24 HOU @ PHI +0.0068 (184 props)
- Horse race against the price: b_mkt 1.45, b_model -0.43 [-0.46, -0.40], implied model weight -0.42.
- Calibration slope (1 = right; <1 too extreme): model 0.97 [0.68, 1.26], market 1.18 [0.64, 1.72], blend 1.15 [0.70, 1.60]
- Money gate: 40+ priced games: no; 300+ priced props: yes; blend beats bet365 (game-clustered, one-sided 95%): no; model adds information to the price (encompassing b_mod > 0, 95%): no; blend calibrated (slope 0.8-1.25, |intercept| < 0.2): yes

## Tracked lists (no real prices): hits against their own probabilities
| sport | list | n | hits | expected | percentile | two-sided p |
|---|---|---|---|---|---|---|
| nba | dd_per_game | 19 | 11 | 9.4 | 78 | 0.59 |
| nba | long_shot | 4 | 2 | 0.8 | 89 | 0.37 |
| nba | one_per_game | 20 | 14 | 10.0 | 96 | 0.11 |
| nba | sleeper | 5 | 1 | 1.9 | 22 | 0.71 |
| nfl | long_shot | 3 | 2 | 0.7 | 93 | 0.27 |
| nfl | receptions_call | 4 | 2 | 2.6 | 28 | 0.87 |
| nfl | receptions_sleeper | 2 | 1 | 0.9 | 54 | 1.00 |
| nfl | td_most_likely | 2 | 0 | 1.0 | 10 | 0.41 |
| nfl | td_sleeper | 2 | 1 | 0.6 | 72 | 0.95 |
| nba | ALL | 48 | 28 | 22.2 | 96 | 0.11 |
| nfl | ALL | 13 | 6 | 5.8 | 55 | 1.00 |

Units at the price to beat are not reported: that price is built from the model's own probability, so the units only restate it.

## Closing line
- 230 rungs with an opening and closing price, 133 moved. Mean CLV +0.51 (one game: no interval)%.
- Did the price move toward the model? coefficient +0.016 (se 0.009); >0 = yes.
