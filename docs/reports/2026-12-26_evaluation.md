# Evaluation report, 2026-12-26

Methods and sources: docs/EVALUATION.md. Negative differences = the first forecaster is better. Intervals are 95%, clustered by game. With fewer than 30 games an interval is shown but should not be trusted.

## NBA: priced props against bet365
- 368 props from **2 games**.
- Blend minus bet365 log loss: -0.0065 [-0.0083, -0.0035]; model alone minus bet365: -0.0087 [-0.0137, -0.0005].
- Per game: 2026-12-18 NY @ WSH -0.0035 (140 props); 2026-12-23 DET @ ATL -0.0083 (228 props)
- Horse race against the price: b_mkt 0.32, b_model +0.77 [+0.60, +0.95], implied model weight 0.71.
- Calibration slope (1 = right; <1 too extreme): model 1.08 [0.50, 1.67], market 0.96 [0.49, 1.43], blend 1.01 [0.50, 1.52]
- Proposed gate: 40+ priced games: no; 300+ priced props: yes; blend beats bet365 (game-clustered, one-sided 95%): no; model adds information to the price (encompassing b_mod > 0, 95%): no; blend calibrated (slope 0.8-1.25, |intercept| < 0.2): yes

## NFL: priced props against bet365
- 389 props from **2 games**.
- Blend minus bet365 log loss: +0.0069 [+0.0068, +0.0069]; model alone minus bet365: +0.0424 [+0.0364, +0.0492].
- Per game: 2026-12-20 JAX @ HOU +0.0069 (205 props); 2026-12-24 HOU @ PHI +0.0068 (184 props)
- Horse race against the price: b_mkt 1.45, b_model -0.43 [-0.46, -0.40], implied model weight -0.42.
- Calibration slope (1 = right; <1 too extreme): model 0.97 [0.68, 1.26], market 1.18 [0.64, 1.72], blend 1.15 [0.70, 1.60]
- Proposed gate: 40+ priced games: no; 300+ priced props: yes; blend beats bet365 (game-clustered, one-sided 95%): no; model adds information to the price (encompassing b_mod > 0, 95%): no; blend calibrated (slope 0.8-1.25, |intercept| < 0.2): yes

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

## NBA walk-forward backtest (191 nights, 1415 games, 241,864 player-lines)
- Model vs player-history baseline: -0.0208 [-0.0226, -0.0189].
| line | mean p | rate | cal. intercept | cal. slope [95%] | ECE / perfect-calibration floor | resolution |
|---|---|---|---|---|---|---|
| ast5 | 0.187 | 0.176 | -0.108 | 1.20 [1.16, 1.24] | 6.02 (p 0.00) | 0.0509 |
| ast7 | 0.089 | 0.081 | -0.125 | 1.24 [1.19, 1.29] | 6.37 (p 0.00) | 0.0208 |
| dd | 0.080 | 0.072 | -0.137 | 1.00 [0.94, 1.06] | 4.67 (p 0.00) | 0.0133 |
| pts15 | 0.278 | 0.286 | +0.070 | 0.84 [0.81, 0.87] | 3.28 (p 0.00) | 0.0770 |
| pts20 | 0.146 | 0.156 | +0.114 | 0.89 [0.85, 0.93] | 3.92 (p 0.00) | 0.0441 |
| pts25 | 0.075 | 0.076 | +0.035 | 0.94 [0.89, 0.99] | 3.10 (p 0.00) | 0.0182 |
| reb10 | 0.075 | 0.072 | -0.051 | 1.07 [1.02, 1.13] | 4.76 (p 0.00) | 0.0154 |
| reb8 | 0.139 | 0.142 | +0.033 | 1.01 [0.97, 1.06] | 4.42 (p 0.00) | 0.0346 |

## NBA feature tests, paired and Holm-corrected
| config | games | alt minus current | 95% | Holm p | verdict |
|---|---|---|---|---|---|
| disp_high | 1415 | +0.00045 | [+0.00008, +0.00084] | 0.04 | current better |
| recent_5 | 1415 | +0.00005 | [-0.00027, +0.00035] | 0.76 | no detectable difference |
| v6 | 1415 | +0.00101 | [+0.00062, +0.00142] | 0.00 | current better |

## NFL game simulator (145 held-out games, weeks 6-15)
| step | vs | win log loss diff | over log loss diff | total abs error diff (pts) |
|---|---|---|---|---|
| + field goals to 57 yds | base | -0.0007 [-0.0058, +0.0041] | -0.0204 [-0.0320, -0.0086] | -0.10 [-0.25, +0.05] |
| + player factors normalised | diag | -0.0022 [-0.0147, +0.0102] | +0.0521 [+0.0270, +0.0764] | +0.37 [+0.09, +0.65] |
| + yardage not cut at goal line (v7.3) | normp | -0.0059 [-0.0196, +0.0088] | -0.0867 [-0.1453, -0.0272] | -0.52 [-1.26, +0.22] |
| v7.3 + pass-rate shift | uncap | +0.0057 [-0.0009, +0.0119] | +0.0157 [-0.0014, +0.0328] | +0.09 [-0.13, +0.31] |
| v7.3 + penalties | uncap | +0.0023 [-0.0050, +0.0095] | +0.0176 [-0.0016, +0.0364] | +0.09 [-0.16, +0.34] |
| v7.3 without player-factor normalisation | uncap | -0.0007 [-0.0119, +0.0105] | -0.0163 [-0.0376, +0.0055] | -0.14 [-0.44, +0.15] |

- v7.3 vs market, win log loss: +0.0160 [-0.0242, +0.0571]; total abs error: +0.98 [+0.34, +1.60] pts; margin abs error: +0.30 [-0.30, +0.92] pts.
- v7.3 over/under against a coin flip at the market total: +0.0654 [+0.0160, +0.1147]; spread cover vs coin flip: +0.0124 [-0.0315, +0.0572]. Positive = worse than 50/50.
- Player props (weeks 9-15): game sim minus share model +0.0067 [-0.0003, +0.0137]; anchored sim minus share model +0.0056 [-0.0016, +0.0127]; share model calibration slope 0.96 [0.89, 1.04].
