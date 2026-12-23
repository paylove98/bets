# NBA projection model — rules and change log
Engine: nba_model.py (fixed PARAMS). Daily inputs: inputs_YYYY-MM-DD.json (rosters, minutes, injuries, lines).
Daily run: ~1 hour before first tip, after final injury report + confirmed lineups. Re-check later slates if news breaks.
Grading: next morning vs box scores; MAE and bias overall, by tier (star/mid/bench), by back-to-back, by home/away.
Change rule: alter PARAMS only when the same-direction error shows up across >=2 slates (or >=40 players) — not for one-off misses.

## Change log
- v1 (Nov 14): season per-minute rates, opponent pts/reb/ast adjustment, -3% B2B, blowout trims.
- v2 (Nov 15): after grading Nov 14 (69 players, MAE 4.4/2.1/1.6): removed B2B scoring penalty (+5 pts bias on B2B teams),
  B2B rest-risk flag, team totals anchored to betting lines, stars protected in scaling (star bias -0.2, bench +2.6),
  15% recent-form blend, larger usage bumps for injury replacements, smaller blowout trims, points ranges + confidence.
- v2.1 (Nov 15): added props layer (props.py) — no change to mean PARAMS. 20k Monte Carlo sims/player: minutes CV 10%,
  blowout game script (margin SD 12; >15 shifts starter minutes to bench), team pace/efficiency shock (SD 6%),
  gamma-Poisson stat noise (var = 1.8x mean pts, 1.3x reb, 1.4x ast). Prop probabilities conditional on playing.
  Decision rule: blend model 50/50 with market no-vig prob; Play >=5% blended edge, Lean 2.5-5% or flagged risk.
  Grading for props: log P(over) vs outcome (Brier score) and calibration buckets, in addition to MAE.

## NFL props v1 (2026-11-15)
Files: nfl_model.py, nfl_inputs_2026-11-15.py, nfl_out.json, nfl_lines_tiered.json. Sheet: https://claude.ai/artifact/U8q8HCahJP3iAw1dnQYGi5
- Volume: team targets/carries per game x (1+0.004*(total-45)) x script (pass 1-0.006*margin, rush 1+0.008*margin).
- Shares: per-game share; OUT players' share -> 60% same position group, 10% all actives, 30% unlisted; cap 1.35x own rate; manual overrides for role changes.
- Efficiency: regressed catch rate (8 tgt prior), YPR (4 rec prior), YPC (40 car prior); QB factors MIA .88, LV .92, ARI .88, SEA .96, CLE .97, LAR .97, MIN 1.08.
- TDs: implied pts x 0.105; pass share = 50% team mix + 50% 0.60.
- 20k sims, seed 20261115; margin sd 13.5; team shock sd 0.09.
- Blend 50/50 with no-vig market; Play >= 5% no hard flags (new role needs >= 6%); Lean >= 2.5% or flagged.
- Change rule (same as NBA): only adjust after a same-direction error across 2+ slates or 40+ players.
- Nov 15 12:15 PM refresh (inputs only, PARAMS unchanged): lines updated from ESPN odds (ATL -7.5/234.5, OKC -10.5/222.5, CHA now -1.5 fav, etc.);
  Doncic and Brandon Miller off the injury report -> High confidence; DAL Gafford/Christie day-to-day (not projected), Lively out.
  No projection moved 3+ pts; props calls unchanged. Morning inputs saved as inputs_2026-11-15_morning.json.

## v2.2 (Nov 16, after grading Nov 15) — files: grade_1115.py, actual_1115.py, graded_1115.json; sheet tab "Nov 15 – Results"
Grading: 162 players who played (full box scores for 7 of 9 games from CBS gametracker; the Sportradar feed is partial,
IND@PHI and HOU@WAS only partly checkable). 14 projected players did not play (11 not on the injury report at run time); 8 unverifiable.
- Accuracy: MAE 5.1 pts / 2.0 reb / 1.4 ast (Nov 14: 4.4 / 2.1 / 1.6 on 69 mostly-starter rows; on players projected 10+: 5.08 vs 3.78).
- Bias (actual - proj, pts): stars -1.7, mid -0.3, bench +2.3. Home +0.9 / away +1.0; fav +0.5 / dog +1.4; DAL (B2B, n=9) +2.0.
- Points-range coverage 59% vs 80% target (stars 81%, mid 73%, bench 45%; bench misses 33 above / 17 below).
- Teams scored 116.5 avg vs 111.8 implied. Favorites 8-1 straight up.
Change-rule decisions:
- CHANGED bench_add = +1.0 pts for final projections under 10 (flag != 'if'). Same-direction bench bias on 2 slates (+2.6, +2.3).
  Took about half of the pooled bias to stay conservative; pooled MAE 4.87 -> 4.79, neither slate's MAE worsens materially.
- CHANGED ranges: lo = 0.65*P - 3, hi = 1.30*P + 6 (was 0.68*P - 1 / 1.32*P + 2). 162 players (>= 40) with coverage 59%.
  In-sample re-run of Nov 15 with v2.2: coverage 84%, MAE 4.97, bias +0.36. Expect lower out of sample; re-check next slate.
- NOT CHANGED: star scaling (-0.2 then -1.7: inconsistent), fav/dog split (one slate), B2B (one team, 37-pt blowout),
  home/away (no gap), props layer (only 5 settled bets: Plays 2-0, Leans 1-2, Hart void; +1.05u at 1u each).
Process notes: availability was the largest error source. Before acting on a prop, confirm the player is active ~30 min before his tip.
For grading, use CBS gametracker box scores (NBA_YYYYMMDD_AWAY@HOME, read from offset ~100000; Spurs = SA, Suns = PHO) and check team sums.
Sleepers: 4 of 8 who played beat projection by 7+ (Bamba 26, Grimes 22, Coby White 21, Mara 16); Aldama DNP.
Previous engine kept as nba_model_v2_1.py.

## NFL v1.1 (Nov 16, after grading Nov 15 / 2026 week 10) — files: grade_nfl_1115.py, nfl_graded_1115.json; sheet tabs "NFL Nov 15 – Results", "Calibration log"
Data: nflverse stats_player_week_2026.csv + snap_counts_2026.csv (GitHub release download from the shell works; ESPN/CBS pages via WebFetch
returned stale in-game snapshots, so do not use them for finals). Verified vs Sportradar team totals (KC-ATL exact).
Graded 175 projected players; 11 did not play; Josh Downs traded IND -> KC before kickoff (roster miss: re-check trades each week).
- Projections: receptions MAE 1.53 (median bias -0.18, mean bias -0.44), rec yds MAE 21.6, rush yds MAE 11.0.
  20th-80th ranges (target ~60%): rec 72%, rec yds 59%, rush yds 68% -> dispersion fine, no change.
- Volume: team targets 693 actual vs 685 projected (fine). Listed WR got 93%, TE 72% of projected targets (WR+TE 0.86, n=111). RB 1.00.
- TDs: 43 scorers vs 38.4 expected; Brier 0.170 vs 0.185 base rate; buckets calibrated. No change.
- Bets: PLAY 2-5 (-3.1u), LEAN 22-31 (-5.0u), PASS 80-100. Reception PLAY/LEAN 8-21 (-13.2u); ATD LEAN 3-0 (+7.75u).
  Raw model >= 60% on non-TD lines hit 21/55 (38%). Log loss on 164 non-TD lines is best at model weight 0 (market only); TD lines flat in weight.
Change-rule decisions (40+ players / bets, same direction, one slate):
- CHANGED w_model_yds_rec 0.50 -> 0.25 (market 75%). Evidence: 55 strong model calls at 38%, 164-line log-loss fit. Kept ATD at 0.50.
- CHANGED wrte_tgt_scale = 0.93 on WR/TE mean targets (half of the 14% over-projection, n=111). Rec mean bias -0.44 -> -0.30 on Nov 15.
- Tiering now computed in nfl_model.py (tier field): PLAY edge >= 5% with no hard flags (new role needs >= 6%); LEAN >= 2.5% or flagged.
- In-sample re-run of Nov 15 with v1.1: 0 PLAY, 21 LEAN went 10-11 (+3.5u). Sanity check only.
- NOT CHANGED (watch next slate): TE-specific target cut (TE 0.72, n=38 < 40); new-role players +9.7 rec yds vs median (n=30);
  QB rushing +4.4 (n=22); RB rec yds above median (n=42, skewed by McCaffrey 161).
Process: confirm actives/health at kickoff; parlay legs do not void when a player leaves early (Bowers 11 snaps, Wan'Dale 20, Warren 23).
Files kept: nfl_model_v1.py, nfl_out_2026-11-15.json, nfl_lines_tiered_2026-11-15.json. nfl_model.py now takes an optional output path.
- Nov 16 MNF build (v1.1): nfl_inputs_2026-11-16.py (stats from nflverse weeks 1-9), nfl_out_2026-11-16.json. LINES now accept an optional
  7th element = other-side price (proper two-way no-vig). Leans: Kimani Vidal ATD +492 (blend 20.3%, edge +3.4%),
  Justice Hill o12.5 rush yds -120 (blend 57.7%, edge +3.1%). Proposed $10 ticket = those 2 legs (10.85x, blended 11.7%, market 8.0%).
  Scheduled: NBA pre-tip run 6:00 PM ET Nov 16 (trig_01VNvnJW8E9NcKBwU7zCcqkV); grading run 8:31 AM ET Nov 17 (trig_01EEHQC122Z3y4BA3EtDVtF6).

## Nov 16 NBA pre-tip run (v2.2, PARAMS unchanged) — inputs_2026-11-16.json (build_1116.py), out_1116.json (out_1116_vis.json without placeholders)
- 8 games, lines from ESPN/DraftKings; injuries from ESPN injuries page + RotoWire expected lineups (6:20 PM ET).
- New input rule: unlisted rotation minutes are filled with a hidden "(unlisted minutes)" row at league-average per-minute rates, so a short
  roster (e.g., MEM with Jerome/Stewart/Edey out, players without loaded season lines: Edey, VanVleet, Gardner, Missi) doesn't inflate listed players.
- Season lines: Nov 15 inputs (WAS, BOS, PHI, HOU, PHX), Nov 14 model.py rosters (MEM, CHI, CLE, MIA, NOP, MIN, DEN, BKN), ESPN team stats (ORL, GSW, POR).
  ORL/GSW/POR defense = league average (not pulled tonight).
- Props (props.py + 50/50 market blend; unposted side priced at standard ~4.5% hold): props_1116_blended.json.
  Leans with posted prices: Cam Spencer o7.5 ast -104, Jeremiah Fears u5.5 ast +144 (Kalshi 41c), DeMar DeRozan o9.5 pts +122.
  Leans on estimated prices only (not on ticket): Zion u5.5 reb (Play-level edge but price unposted), Paul George u19.5 pts, Booker u24.5 pts, Murray u24.5 pts.
- Ticket (NFL sheet "$10 to $100K" rows 26-30): Hill o12.5 rush, Vidal ATD, Spencer, Fears, DeRozan = 115.3x ($1,153 on $10); blended 1.4%, market 0.66%.

## v2.3 NBA / v1.2 NFL (Nov 17, after grading NBA Nov 16 and MNF LAC @ BAL) — files: actual_1116.py, grade_1116.py, graded_1116.json; NBA sheet tab "Nov 16 – Results"
NBA grading: 119 of 147 projected players (Sportradar game_stats; only ORL and CLE complete, 27 not checkable incl. Jokic, AD, J. Brown, PG). 1 DNP (Jase Richardson).
- MAE 4.5 / 2.0 / 1.5 (Nov 15: 5.1 / 2.0 / 1.4); within 5 pts 73% (62%).
- Bias pts: stars -0.9 (n=19), mid -0.3, bench -0.3 (bench_add worked). Home -0.3 / away -0.5; fav -0.9 / dog +0.1; B2B (HOU/PHI/BOS/PHX, n=29) -0.4.
- Range coverage (v2.2 ranges, out of sample): 84% (stars 79, mid 85, bench 85); 6 above / 13 below.
- Teams 115.5 avg vs 113.8 implied; favorites won 4 of 8.
- Availability miss, opposite of Nov 15: questionable players dropped from projections played big (Embiid 37, Edey 23/10).
- Props: posted Leans 1-2 (-1.04u: Spencer W, Fears L 10 ast, DeRozan L 2 pts); estimated-price calls 1-2 (Zion u5.5 reb L, Booker W, Murray L), PG unverifiable; Pass 6-5.
Change-rule decisions (NBA):
- CHANGED star_add = -0.7 pts for final projections >= 18 (flag != 'if'). Stars under 3 straight slates (-0.2, -1.7, -0.9); pooled Nov 15-16 n=45 mean -1.36,
  median -2.0 (SE 1.1). Took half. Pooled MAE 4.851 -> 4.838. Previous engine kept as nba_model_v2_2.py.
- NOT CHANGED: bench_add and ranges (both fine out of sample); fav/dog and home/away (flipped sign vs Nov 15); B2B (-0.4); reb/ast.
  Watch: players projected 7+ ast came in under both slates (-0.44 n=9, -1.80 n=10; n=19 < 40).
- INPUT RULE (not a PARAM): questionable players get an 'if' row (conditional line, excluded from team scaling) instead of being dropped;
  pre-tip run re-checks them ~30 min before tip.
NFL MNF grading (LAC @ BAL, v1.1): Lean 0-2 (-2u: Hill 3 car/4 yds, Vidal 2 car/0 TD). Pass 8-24 (pred 40.6%, -15.06u hypothetical; one game, correlated).
- Targets: WR 30.6 proj -> 29 (0.95), TE 15.8 -> 15 (0.95), RB 11.6 -> 17. QB rush over-median 1 of 2 (Nov 15: 11 of 22).
Change-rule decisions (NFL):
- CHANGED te_tgt_scale = 0.90 on TE mean targets (on top of wrte 0.93). TE got 0.77 of v1.1-equivalent targets Nov 15 (n=38) and 0.95 MNF (n=5);
  same direction 2 slates, n=43; pooled 0.79 -> took half the gap. Rec over/under median for TE Nov 15 was 10/22. Previous engine nfl_model_v1_1.py.
- NOT CHANGED: QB rushing (watch item was a mean-vs-median artifact; over-median rate 12 of 24 = 50%); new-role flag (Lambert-Smith 1 snap,
  opposite of Nov 15); WR targets (1.00 Nov 15 at v1.1, 0.95 MNF); model weights (34 lines, one game).
Sheets: NFL "$10 to $100K" rows 26-30 marked (Miss, Miss, Hit, Miss, Miss); Calibration log rows 17-22 added. Running Play+Lean record: see row 3.
Scheduled: NBA pre-tip run 6:30 PM ET Nov 17 (trig_01Aa12hiM3BAbM3vejMyKhnw; ticket proposed there once posted prices are in); grading run 8:31 AM ET Nov 18 (trig_01FSUAGWrh4y5iw9DnyDbxPo).
Schedule change (user request, 5:29 PM ET Nov 17): grade tonight, not tomorrow morning. Early-games pass 10:45 PM ET (trig_01DZ9qAHPa9UkhjkxbCYSXRS: NYK@TOR, DET@SAS, POR@MIN; no model changes);
full-slate grading moved from 8:31 AM to 1:45 AM ET Nov 18 (trig_01FSUAGWrh4y5iw9DnyDbxPo: late games, change rule, plan Wed + TNF).

## Nov 17 NBA run (v2.3, PARAMS unchanged) — run early at the user's request (5:50 PM ET); build_1117.py -> inputs_2026-11-17.json -> out_1117.json / out_1117_vis.json
- User instruction (5:31 PM ET): no automatic grading runs. Grading of tonight's games happens only when the user asks for new picks
  (they'll say to take tonight into account). Disabled: trig_01DZ9qAHPa9UkhjkxbCYSXRS, trig_01FSUAGWrh4y5iw9DnyDbxPo.
  Could NOT disable the 6:30 PM pre-tip task (trig_01Aa12hiM3BAbM3vejMyKhnw; permission denied) — when it fires, only re-check
  injuries (Barnes, Avdija) and update projections/ticket notes if status changed; no duplicate tab or ticket.
- 5 games: NYK -4.5/214.5, SAS -9.5/222, MIN -3.5/225.5, LAC -6.5/225.5, LAL -7.5/221 (RotoWire consensus). B2B: POR, MIN.
- Injuries (ESPN + RotoWire 5:35 PM): Barnes (illness) and Avdija (foot) questionable -> projected as playing, Low confidence.
  Kuminga newly out (MIN); Kessler and Reaves out (LAL); Duren/Robinson/Joe/Prince/Holland out (DET).
- Season lines: Nov 15 inputs (7 teams), Nov 14 rosters (DET, MIN), build_1116 POR. Recent form: last box score per team.
- Props: blend_props.py (new, generic: both sides priced where posted; unposted side = 1.045 - q, marked est.) -> props_1117_blended.json.
  8 Plays, 5 Leans on 23 lines (mostly rebound unders). Sheet tabs: "Nov 17 – By game", "Nov 17 – Props".
- Ticket #3 (NFL sheet "$10 to $100K" rows 35-42): Camara u4.5 reb -125, Bamba u9.5 reb +100, LaMelo u21.5 pts -120, Huerter u3.5 reb -106
  = 12.83x ($128 on $10); blended 14.0%, market no-vig 6.5%. Backup: Ausar Thompson o7.5 reb +108 if Avdija out.
  CMB u5.5 reb (biggest edge) left off: depends on Barnes's status and a new starting role.
- Sleepers: Shamet (NYK), Paul Reed (DET), Trey Lyles (MIN), Brice Sensabaugh (UTA), Collin Sexton (LAL).
- Ticket #4 sleeper overs (NFL sheet "Sneaky overs ticket" rows 27-38, user request 5:44 PM): Wagler o3.5 reb +127 (Kalshi 44c),
  Ausar Thompson o7.5 reb +108, Keldon Johnson o5.5 reb +115, Brook Lopez o5.5 reb -105 = 19.82x ($198 on $10); blended 7.3%, market 4.5%.
  Rules applied from grading: blended (not raw) chances; posted prices only; no legs tied to questionable players; sleeper points overs
  only as optional add-ons (no posted lines found): Shamet o7.5, Reed o7.5, Lyles o6.5, Sensabaugh o10.5, Sexton o11.5 (raw model ~63-66%).

## Data sources check (Nov 17, 5:55 PM)
- NEW: complete ESPN NBA player box scores, updated daily, reachable from the workspace:
  https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores/player_box_2027.csv
  (5,478 rows through 2026-11-16; minutes, starter, did_not_play, reason). Saved to /home/claude/data_hoopr/player_box_2027.csv.
  Use for grading (replaces partial Sportradar lists), season lines, game logs and a minutes model.
- Blocked from the workspace shell (proxy 403): cdn.nba.com, stats.nba.com, ESPN site API, The Odds API, balldontlie, Kalshi API.
  Live two-sided odds would have to come through the built-in browser on the user's PC. No odds connector found in the directory.

## v3.0 NBA (Nov 17, 6:30 PM) — data-driven rates and minutes, validated by walk-forward backtest
Files: backtest.py, backtest2.py (results backtest_result.json, backtest2_result.json), season_lines.py -> lines_v3_1117.json,
build_1117_v3.py -> inputs_2026-11-17_v3.json -> out_1117_v3.json / out_1117_v3_vis.json; props_1117_v3_blended.json. Old engine: nba_model_v2_3.py.
Backtest: every 2026-27 game Oct 30 - Nov 16 (2,891 player-games; predict each date only from earlier games; conditional on playing).
  Train = before Nov 9, held-out = Nov 9-16. Production-style baseline (season rate x season mpg, 15% last-game form, opp exps .5/1/.8):
  held-out MAE 4.603 / 1.854 / 1.315, minutes MAE 5.00.
  v3: rates = (season stats + 150 min x last-season per-minute rate) / (season min + 150); no last-game form; minutes = EWMA over games
  played (half-life 2 games) + 6 x (starting tonight - recent start share), team minutes scaled toward 240 with exponent 0.5.
  Held-out MAE 4.467 / 1.821 / 1.279 (-3.0% pts), minutes MAE 4.63. Opponent factors add nothing yet (kept as before);
  freed-minutes usage bump and blowout minutes cut tested, no gain (dropped). With actual minutes, pts MAE would be 3.72:
  minutes remain the biggest error source.
  Bias by tier (no line anchoring): stars -0.52, mid -0.62, bench +0.05. 10th/90th residuals: stars -10.2/+9.5, mid -8.2/+7.9, bench -5.3/+6.2.
CHANGED (PARAMS): bench_add 1.0 -> 0.0; star_add -0.7 -> -0.5; ranges lo = 0.70P - 3.3, hi = 1.20P + 5.0. Manual usage bumps dropped.
Kept: line anchoring (team_share 0.96, star_scale_exp 0.5), opponent exps, props layer.
Tonight: both v2.3 ("Nov 17 – By game (v2.3, old)") and v3 ("Nov 17 – By game") are saved -> grade head-to-head.
Revised ticket #3 (NFL sheet rows 44-51): Bamba u9.5 reb +100, Wembanyama u12.5 reb -119, LaMelo u21.5 pts -120, Wagler o3.5 reb +127
  = 15.32x; blended 11.9%, market 5.5%. Sleeper ticket #4: v3 sees only Wagler with an edge -> note added: skip if not placed.
Roadmap (next): calibrate prop variance factors on the backtest (P(over) calibration); position-vs-opponent defense; pace from
possessions; learned with/without-teammate usage splits; automatic injury-driven rotation; grade v2.3 vs v3 nightly.
- Ticket #5 v3 sneaky sleepers (NFL sheet "Sneaky overs ticket" rows 42-50, user request 7:12 PM): Jenkins o3.5 reb -111, Mamukelashvili u6.5 reb +115,
  Thybulle u2.5 reb -114, Hachimura u5.5 reb 50c = 15.34x; blended 10.4%, market 5.3%. Lines: lines_2026-11-17_sneaky.json (SportsBettingDime two-way
  DET lines, Covers, Steezanomics) -> props_1117_v3_sneaky.json. v3 puts bench-scorer points overs (Sexton 14.5, Grimes 12.5, Mamu 13.5) at 32-40%.
- True sleepers (user request 7:19 PM; NFL sheet "Sneaky overs ticket" rows 52-59): Jenkins 20+ pts (19.0%), Reed double-double (17.8%),
  Bamba double-double (13.5%), Huerter 20+ (13.3%), Sensabaugh 20+ (9.9%). Chance = avg(v3 sim, empirical hit rate at same projection).
  FINDING (bt_preds.npz from backtest2_dump.py): the props sims' upper tails are too light for role players: players projected 10.5-12.5 pts
  hit 20+ 10.2% of the time vs ~5-7% in sims; 12.5-14.5: 12-14% vs ~9-10%; 14.5-15.5: 20.5% vs ~17%. Reb 7.5-8.5 projections hit 10+ 24.7%
  (sim ~28%, fine). Next update: calibrate var_factor (pts) and tail shape on the backtest before using sims for milestone/alt lines.

## Nov 17 graded / Nov 18 run (v3.0 + rotation filter) — 6:20-7:05 PM ET Nov 18
Feed refreshed (complete box scores through Nov 17). grade_feed.py (new, generic) -> out_1117_v3_vis_graded.json, out_1117_vis_graded.json.
- v3 vs v2.3 on the same 88 players: pts 4.84 vs 4.86, reb 2.30 vs 2.23, ast 1.38 vs 1.47, min 4.71 vs 4.78 -> v3 slightly ahead, not decisive.
  (First message to user quoted 4.76 vs 4.86 = different player sets; corrected in the final reply.)
- v3 all 94: bias pts +1.16 (Grimes 47, Sensabaugh 40), coverage 78%. Props posted: Play 4-4 (-0.12u), Lean 2-2 (+0.61u). Rebound unders 3-4.
- Tickets all lost (#3 1/4, #3rev 1/4, #4 2/4, #5 3/4). True sleepers 3/5 (Jenkins 25, Bamba 15/10, Sensabaugh 40); +17.75u at fair odds.
- 9 projected fringe players were DNP-CD -> CHANGED build_v3.py rotation filter r5 >= 8 (was 5) unless starting. (Production fix to match the
  backtest, which only normalized minutes over players who actually played.)
- NOT CHANGED: scoring bias (+1.2, one slate), rebound unders (3-4), opponent factors.
Nov 18: build_v3.py (generic) + slate_1118.json -> inputs_2026-11-18.json -> out_1118.json/_vis (12 games, 200 rows on sheet "Nov 18 – By game").
True sleepers (NFL sheet "Sneaky overs ticket" rows 63-70): Okongwu DD 32%, Spencer 10+ ast 29%, Bey 25+ 18%, Murray-Boyles DD 14%,
Jenkins 25+ 13%, Cryer 20+ 10%. No posted prop lines gathered tonight (user: analysis over odds).

## NFL v1.3 (Nov 19, TNF IND @ HOU) — files: nfl_inputs_2026-11-19.py, nfl_out_2026-11-19.json, nfl_sims_2026-11-19.npz; previous engine nfl_model_v1_2.py
- Engine change: nfl_model.py takes an optional 3rd arg (.npz) and saves every player's simulated rec / rec yds / rush yds / TD arrays.
  Arrays share game index within a run, so same-game parlays and milestones are scored jointly (ticket joint 16.1% vs 16.2% independent).
- Roster learning applied: re-checked trades before the build (Allen -> SF and Downs -> KC on Nov 10; Q. Nelson and Buckner also traded).
  Post-trade roles taken from Week 10 snap shares as explicit target shares (Warren .23, Treadwell .16, Taylor .14, Burks .12, Gould .11).
  Season-rate fallbacks were wrong for: Mallory (2 GP, 0 snaps since; out), Noel (inactive wk 9-10), Ogunbowale (vacated Marks carries
  went to him; capped at 2) -> rule: any player with 0 snaps in the last 2 games gets status 0 unless news says otherwise.
- Milestone check (empirical, 2026 weekly data, leave-one-out by player average): NFL sim tails roughly match real rates for WR1 types
  (Collins 100+: sim 31% vs 32%) but are heavy for high-YPR low-volume WRs (Dell 100+: 20% vs 8.5%) and light for RBs (80+ rush: sim 15-17% vs 23%).
  True-sleeper chance = average of sim and empirical (TD props: sim only).
- Picks (sheet tab "TNF Nov 19 – Picks"): Warren u40.5 rec yds -115 (model 74.8%), Collins o5.5 rec +130 (54.3%), Dell o35.5 rec yds -111 (64.3%),
  Demercado o21.5 rush -113 (62.0%), sleeper TD Demercado +350 (29.3%). Fades: Montgomery ATD -124 (45%), Schultz ATD +186 (22%).
- Ticket #6 ("$10 to $100K" rows 54-61): the 4 yardage/reception legs = 15.41x. True sleepers ("Sneaky overs ticket" rows 72-79).
- Grade when the user next asks for picks (no automatic grading).

## NBA v3.1 + props v2.2 (Nov 21, after grading NBA Nov 18 and TNF Nov 19) — previous engines nba_model_v3_0.py, props_v2_1.py
Grading Nov 18 (grade_feed.py -> out_1118_vis_graded.json): 221 players, MAE 4.54/1.90/1.38, pts bias +0.63 (stars -0.42, mid +1.29,
bench +0.42), min bias -0.7, 79% inside range. DNP: Maxey, Cade (late scratches), 6 coach's decisions. 6 of 8 checkable games beat the total;
2026-27 league pts/min .4704 vs .4792 last season -> no team_share change. True sleepers Nov 18: 0/6 (running 3/11, +11.75u fair; ~1.9 expected).
Backtest refresh (backtest2_dump.py, data through Nov 20): 3,535 player-games; valid (Nov 9-20) MAE 4.411/1.825/1.288, bias -0.01/-0.09/+0.03.
- CHANGED reb_hi_add -0.25 for proj reb >= 7 (bias -0.46, n=389, halves -0.44/-0.47; live Nov 18 -1.58 n=38) and ast_hi_add -0.25 for proj
  ast >= 6 (bias -0.52, n=232, halves -0.62/-0.42). Half the gap. In-sample MAE reb 1.813 -> 1.809, ast 1.304 -> 1.300.
- CHANGED props sim variance (props.py v2.2): residual variance / mean from the backtest: pts 3.6 (proj 6) -> 2.6 (proj 25); sim gave ~2.0.
  vf_pts = max(2.0, 3.75 - 0.062*mean), vf_reb = max(1.05, 1.45 - 0.03*mean), vf_ast = 1.2. Synthetic check: P(20+) at proj 11.5/13/15/16.5/18.5
  = .098/.142/.224/.287/.387 vs real .112/.120/.231/.318/.415. nba_model rows now carry unrounded pts_x/reb_x/ast_x used by the sim.
- Empirical milestone tables refreshed (bt_preds.npz): P(20+) by proj band .054 (9.5-10.5) ... .415 (17.5-20.5); DD by proj reb .091 (5.5-6.5)
  ... .404 (9.5-10.5); 10+ ast .155 (6.5-7.5), .259 (7.5-9). Use empirical only for proj < 20.5.
- Known gap: shrinkage to last season under-rates improving 2nd-year players (Coward, Flagg); not changed (needs a backtest by experience).
NFL TNF Nov 19 grading: Warren u40.5 hit (22), Demercado o21.5 hit (33), Collins o5.5 rec miss (3), Dell o35.5 miss (27), Demercado ATD miss;
ticket #6 lost 2/4; true sleepers 0/6; fades right (Montgomery, Schultz no TD). HOU (-12.5) had 26 WR/TE/RB targets (season 33.8/g) and 37 carries
(season 24.3/g). TODO before next NFL slate: fit pass/rush script coefficients on nflverse 2025-26 with closing spreads (current pass 1-0.006*margin
is far too weak for big favorites).
Nov 21 slate (slate_1121.json, inputs_2026-11-21.json, out_1121.json, props_1121_blended.json, lines_2026-11-21.json): manual adds PHI bench
(Philon 12, Edwards 9, Fall 6; minutes reset for a -12 spread), Jerome capped 28 min. Picks all star unders: Embiid u25.5 (-108, model .798),
Jerome u23.5 (-115, .685), Kyrie u22.5 (-110 assumed, .658), Turner u9.5 (-119, day-to-day), LaMelo u20.5 (-116, .637), Flagg u24.5, Wemby u29.5.
Ticket #7 (NFL sheet "$10 to $100K" rows 64-70): Embiid + Jerome + LaMelo unders = 6.71x; model 34.8%. True sleepers ("Sneaky overs ticket"
rows 82-89): Lopez 20+, Coward 20+, Queta DD, Murphy 20+, Jaquez 20+, Shannon 20+. NBA sheet tabs: "Nov 21 – Picks", "Nov 21 – By game", "Nov 18 – Results".

## NBA v3.2 (Nov 21, 11 AM, user request: add matchup/context features) — previous: nba_model_v3_1.py, build_v3_1.py, season_lines_v3.py
Backtest round 3: backtest3_build.py -> bt3_rows.pkl (3,535 walk-forward rows, Oct 30-Nov 20, features from games before each date; 2024-25
box scores added for experience flags), backtest3_split.py (teammate-out splits), backtest3_fit.py (one feature at a time), backtest3_combo.py.
Score = pts MAE + 0.5 reb + 0.5 ast; train < Nov 9, valid >= Nov 9, plus 3 date folds.
- KEPT: rookie shrink K=50 (no prior season; train -0.006, valid -0.008); 3rd game in 4 nights x0.96 on rates (train -0.022, valid -0.008);
  defense vs position G/F/C (allowed per minute vs league, shrunk n/(n+8); exponents pts .25, reb .5, ast 0); opponent team-allowed reb/ast
  exponent 0.5 (production had reb 1.0, ast 0.8). Combined vs production: train -0.033, valid -0.018, folds -0.031/-0.039/-0.004.
- REJECTED: teammate with/without splits (worse at every strength: ~39 min of 'without' sample per player is noise), usage-weighted shot bump,
  second-year K (train -0.0005, valid +0.0016), back-to-back factor beyond 3-in-4 (valid +0.0004), home factor, pace for reb/ast (~0), K overall.
- Noise floor: if projections were exactly right, pts MAE would still be ~4.19 (dispersion 3); model is at 4.41. Remaining gains are in
  availability/minutes (late scratches), not rates.
Today: inputs_2026-11-21_v32.json (overrides_1121.py), out_1121_v32.json, props_1121_v32_blended.json. 3-in-4: MEM, MIL, NOP, SAC.
Pick changes: Kyrie u22.5 dropped (59.5%; LAC allow more to guards), Flagg u24.5 now Play (65%, caution flag), Embiid u25.5 77.7%,
Jerome u23.5 71.0%, LaMelo u20.5 63.7%, Wemby u29.5 62.1%. Ticket #7 model 35.1%. NBA sheet "Nov 21 – By game" re-imported (v3.2).

## Sheet layout change (Nov 21, 9:30 AM, user request: fewer tabs)
Main spreadsheet is now https://claude.ai/artifact/U8q8HCahJP3iAw1dnQYGi5 (node f0674425-690e) with exactly three tabs:
- "NBA": today's picks (rows 5-12, result dropdown K), sleepers per game (16-22), results log by date (25-32, totals row 32 = SUM formulas),
  projections by game (35+). Each new slate: replace picks/sleepers/projections, append a log row above Total.
- "NFL": latest picks with results (5-11), results log (14-18, totals row 18), latest projections (21+).
- "Sleepers & tickets": today's $10 ticket (5-10, formulas row 9), true-sleeper log both sports (13-37; units at fair odds per row,
  record row 37, headline formula A2), ticket history newest first (40-49, dropdown Won/Lost/Pending).
Old tabs deleted from this workbook (restorable from Version history). Running records at consolidation: NBA bets 10-10 +0.50u;
NFL bets 26-41 -11.32u; true sleepers 3 of 17 (both sports) +5.77u at fair odds; tickets 0-8, 1 pending.
The separate NBA workbook (8yfNMrDKCpYUNbqFaUwVnj) is now an archive; not deleted (user not asked yet).

## Props sim v2.3 + far-from-market rule (Nov 21, 4:30 PM, after Embiid u25.5 lost: 26 pts, FT with 1 s left, PHI 132-129)
- Diagnosis: v2.2 sim had starters at 100% of projected minutes in close games and cut them 18% in blowouts. Real data (bt3 rows, final
  margin from box scores): starters 1.064x projected minutes when final margin < 6, 1.024 at 6-11, 1.006 at 11-16, 0.963 at 16-21, 0.908 at
  21-26, 0.865 at 26+; 32+ min stars 1.033 -> 0.829; bench 0.956 close -> 1.05 blowout. Star unders were too confident.
- CHANGED props.py v2.3 (props_v2_2.py kept): minutes multiplied by the empirical curve of simulated |margin| (separate curves for stars,
  other starters, bench). Embiid u25.5 re-priced 77.7% -> 74.8%; LaMelo u20.5 63.7% -> 59.7% (now a pass).
- NEW RULE: when the projection is 20%+ away from the posted line, cap at Lean and headline the market-blended chance (Embiid was 21% below).
- Evening rebuild: slate_1121_pm.json (Murphy out, Anunoby doubtful -> out, Lawal out; NYK -3.5/215.5, MIN -6.5/230, SAS -18.5/227.5),
  inputs_2026-11-21_pm.json (overrides_1121_pm.py: Jerome 28 min), out_1121_pm.json, props_1121_pm_blended.json.
  Picks: Jerome u23.5 Play (model .672, blend .592); Leans Flagg u24.5, Wemby u29.5, Kyrie u4.5 reb (assumed prices). No ticket.
  True sleepers: Lopez 20+ .185, Coward 20+ .178, Queta DD .143, Shamet 20+ .130 (new), Shannon 20+ .114; Murphy void; Jaquez miss (9).
- Sheet: NBA and "Sleepers & tickets" tabs re-imported (rows: NBA picks 6-12, sleepers 17-22, log 26-32, projections 36-130;
  Sleepers: ticket 6-9, true sleepers 14-37, record 38, ticket history 42-50).

## NFL v1.4 + Sunday Week 11 slate (Nov 21, 4 PM ET)
- Game-script refit on 1,390 team-games (nflverse 2024-26, closing lines): per point of total vs 45, targets +0.8%, carries -0.67%;
  per point of expected margin, targets -0.15%, carries +0.63%; per SD of in-game margin surprise, targets -7%, carries +15%.
  Team volume noise sd 0.14. CORRECTION: the TNF note that game script was "far too small" was wrong; pre-game effect is near zero.
  HOU's run-heavy TNF came from leading 26-3 (in-game flow) plus noise.
- nfl_build_slate.py: target share 0.75 season + 0.25 last 3; carry share 0.5/0.5 (2024-25 test: carry MAE .0427 -> .0407).
  Long-absent players (no games in last 3) dropped, so their volume isn't redistributed twice (fixed Hubbard 26.6 -> 19.9 carries).
  Active if stats in last 2 team weeks (fixed Gainwell name mismatch).
- Sat pm manual overrides in nfl_inputs_2026-11-22.py (pre-override outputs kept as *_pre):
  * Role trends the 50/50 blend lags: Hampton 19 carries/g (22 of 27 RB carries wk10), Mitchell/Vidal 3.5; Coleman 14, Dobbins 5.5.
    Dobbins ATD went 36% -> 26% (= market): dropped from the ticket. LESSON: check last-game carry split for every RB leg.
  * DeVonta Smith cleared (no designation; builder had dropped him as long-absent): share .24, other PHI targets x0.78.
    Darius Cooper ATD 19.5% -> 15.1%. LESSON: check "returning" for every team, not just ones flagged in notes.
  * PIT @ PHI kickoff is 1:00 PM (nflverse said 4:25). Added Coleman o59.5 rush (-115, VegasInsider).
  * Model has no opponent run-defense term (MATCHUP empty). LV allows 130+ rush yds/g; next build: add rush/pass defense factors.
- Outputs: nfl_out_2026-11-22.json (315 players, 46 lines), nfl_sims_2026-11-22.npz. Tab built by build_nfl_tab_1122.py.
- Lottery ticket (#10, 11 legs, one per game): Cook o100.5, Hubbard o70.5, Etienne o13.5 rec, J. Williams u80.5, Gainwell TD +490,
  Kelce u40.5, Freiermuth TD +328, Hampton TD +126, Likely TD +220, Coleman o59.5, Jefferson u80.5 +104. 17,758x.
  Model 1 in 1,839; blended 1 in 10,296; market 1 in 32,376. 4-TD mini 183x, model 1 in 64.
- True sleepers: Coleman 100+ rush .215, Hampton 2+ TD .214, A. Mitchell 100+ rec .210, Burden 100+ .207, P. Washington 100+ .196,
  Tyson 100+ .152. Sleeper TD per game on the NFL tab (rows 22-32).
- Sheet rev 47: NFL tab rebuilt (ticket 6-17, note 18, sleeper TDs 22-32, log 36-38 + total 39, projections 43-191);
  Sleepers tab: NFL true sleepers rows 14-19, ticket history 48-57 (#10 pending).

## NFL v1.5: receptions (Nov 21, 4:45 PM ET; user asked for receptions as an analyzed prop, NBA-style columns)
- Walk-forward backtest (bt_rec_run.py, bt_rec_run25.py, bt_rec_eval*.py; rows in bt_rec/rows_all.pkl and rows_v15.pkl):
  builder+model rerun for 2025 weeks 5-17 and 2026 weeks 5-10 with closing lines and actual starting QBs (4,899 player-games).
  v1.4: players projected 5.5+ catches caught 0.89x (n=219), 4.5-5.5 0.97x, 3.5-4.5 0.97x; same direction both seasons.
- CHANGED nfl_model.py v1.5 (v1.4 kept as nfl_model_v1_4.py): expected catches above 3.5 shrunk to 3.5 + 0.80 x excess (targets scaled).
  Result: high-volume (3.5+) catch bias -0.26 -> -0.005, MAE 1.944 -> 1.913; P(over k.5) calibrated within ~2-3 pts (2026: 0.247/0.27,
  0.35/0.34, 0.45/0.44, 0.55/0.57, 0.65/0.64, 0.75/0.77). Side effect: top-WR yards now slightly low (median 60-80 beaten 54% of
  the time vs 45% before), so treat big-WR yardage unders with some caution. Possible refinement: slope 0.85.
- Reception lines found (5): Olave o5.5 +112 (model .504), Likely 4.5 -156/+122 (model over .471 -> lean U), Bowers o4.5 -113
  (model .467 -> lean U), Jeanty o3.5 -134 (.567 = market), CMC 7+ +579 (.145 = market). Books price catches tightly: no Play.
- NFL tab rebuilt (rev 51): ticket 6-17, sleeper TDs 22-32, RECEPTIONS 36-89 (fair line + over 3.5..7.5 per receiver),
  log 93-95 total 96, projections 100-249 in NBA style (REC, REC YDS, RUSH YDS, TD chance; 🎟 ★ ⚡ markers).
  Apostrophe gotcha: in CSV import a leading ' before text that is text anyway stays literal (ranges like '0–19); write them plain.
- True sleepers: Tyson 100+ (now .107) replaced by Kamara 7+ catches (.177). Ticket #10 model chance now 1 in 1,779.

## Reception true sleepers, one per game (Nov 21, 5 PM ET; user request)
- Method: sims (v1.5) P(catches >= k) for non-star receivers, threshold >= median + 2, chance 13-25%; justified with recent usage and
  opponent catches allowed per game by position (2026 weeks 1-10; rank 1 = most allowed). Opponent defense is NOT in the model yet,
  so picks vs the softest defenses (TEN vs WR, DET vs TE, PIT vs RB, DEN vs TE) likely understate the true chance.
- Picks: Douglas 6+ .176, Andrews 5+ .230 (Brissett TE-heavy), Kamara 7+ .177 (already logged), Flournoy 6+ .200, Otton 4+ .216,
  Allgeier 5+ .135, E. Mitchell 5+ .195, M. Taylor 5+ .140, Strange 5+ .158, Mayer 5+ .246 (Bowers ankle: DNP Wed, practiced Thu),
  Hockenson 6+ .194. Sleepers tab rows 20-29 (sheet rev 52); NFL tab notes marked ⚡.
- Gap found: Bowers (ankle) was not in the slate config's questionable list; model gives him a full role. Check every team's
  Wed-Fri practice report, not just the final designations I scraped.

## Edge research + NFL v1.6 TD calibration (Nov 21, 6 PM ET; user asked for a high-paying prop with a real bettor edge)
- Research (web): parlays hold ~20% vs ~6% straights (NJ/IL/MD/CO); SGP 14-22%; blind prop ROI at close (sickfade, 1.2M props):
  NFL over -10.1% / under -2.9%, NBA over -9.4% / under -4.2%; longshot overs worst (MLB SB over -39%). Promotions = the books'
  loss leader: GINA Promotions Index 30% of online win (Q1 2026), 34% (June). NBA 2026-27 banned same-player-under parlays and
  "first of" markets. No free multi-season archive of prop closing prices exists (paid: prop-line.com $99, theoddsgap).
- Snap-verified anytime-TD base rates by pre-game role (atd_roles2.py; nflverse 2024-26 wk4+, snaps downloaded to
  /home/claude/dl_snaps; bt_rec/atd_roles_snap.pkl) vs median best price by role (steezanomics, 2026 wk3):
  RB1 .436 vs .48 (+110) ROI -8%; WR1 .327 vs .32 +2%; RB2 .199 vs .23 (+335) -14%; TE1 .230 vs .23 +1%; WR2 .256 vs .23 (+340) +13%;
  QB1 .160 vs .152 (+560) +5%; WR3 .129 vs .15 (+560) -15%; TE2 .085 vs .095 (+950) -11%; RB3 .079 vs .069 (+1350) +14%;
  TE3 .055 vs .043 (+2200) +26%. Deep TEs: TE3 with 1.5+ prior targets/g .116 (n=207), TE2 with 3+ .167 (n=239);
  TE2/TE3 on teams implied 25.5+ .096. Caveat: market side is one week of medians; ROI estimates are rough.
- Model TD calibration (v1.5, 4,766 backtest player-games): pred .193 vs act .215; QB1 .120/.161, TE1 .195/.242, WR1 .292/.327.
  CHANGED nfl_model.py v1.6 (v1.5 kept): td_per_pt 0.105 -> 0.109 (nflverse 2024-26 offensive TDs per implied point = 0.109);
  receiving TD share weighted by position (TE 1.13, WR 1.05, RB 0.65; renormalized per team); QB rushing TD weight 1.40.
  Log loss .4686 -> .4666, Brier .1507 -> .1503; QB1 now .143, TE1 .215, WR1 .308. RB2 slightly under (.179 vs .218): watch.
- Sunday rerun with v1.6: Likely ATD .393, Freiermuth .310, Hampton .549, Gainwell .250. Ticket model 1 in 1,585. Sheet rev 55.
- Data gap: Carnell Tate (TEN WR, questionable) zeroed by the no-snaps rule, but BetMGM prices him +175 ATD; TEN targets may be off.

## NFL v1.7 + Sunday morning re-run (Nov 22, 9:45 AM ET; user: "reevaluate, double the simulations")
- N 20,000 -> 40,000 (Monte Carlo SE on a 50% chance 0.35 -> 0.25 pts; model error is far larger than sim noise).
- Rushing backtest (bt_rush_cal.py, 818 RB games 2025 wk5-17 + 2026 wk5-10, snap-verified): v1.6 rushing medians beaten only 44.6%;
  20+ projected carries got 18.0 actual (0.83x), 16-20 got 0.95x; high-confidence rush milestones (p>=.55) pred .731 obs .643.
  CHANGED nfl_model.py v1.7 (v1.6 kept): carries above 12 shrunk 12 + 0.72 x excess (non-QB); TD share still uses unshrunk carries.
  Opponent defense factors (def_factors.py): RB yards/carry and yards/target allowed vs league, shrunk n/(n+6), applied via MATCHUP
  rush (ypc) and rec (ypr). Alone they barely move MAE (rec 23.79 -> 23.74), kept because direction is right and cost is nil.
  v1.7 result: rush MAE 25.91 -> 25.53, Brier .1661 -> .1638, over-median .446 -> .467, p>=.55 pred .718 obs .690.
- Inputs Sun am: lines from edraft 7:48 AM consensus (DAL total 55, DET -3.5/47.5, LAC 42, NYG 45.5, DEN 41, SF -3.5, CAR -2.5);
  McConkey expected to play (Rapoport); Carnell Tate expected back (share .18, other TEN WR/TE x0.92); Roman Wilson activated from IR
  (share .12, other PIT x0.88); Pittman not activated; Mayfield plays; Bowers questionable (limited). Weather: rain + gusts 25-30 at
  CHI, rain PIT-PHI and JAX-NYG (not modeled; market totals already include it).
- Ticket changes: Cook o100.5 (.589 -> .489) and Hubbard o70.5 (.653 -> .490) dropped; Shakir o32.5 rec (-115, .570) and Flowers u69.5
  rec (-109, .639) added. Javonte u80.5 .742, Jefferson u80.5 .695, Coleman o59.5 .667 strengthened; Kelce u40.5 .545 weakest.
  Ticket 17,470x; model 1 in 1,485; blended 1 in 9,473; market 1 in 31,808. Sheet rev 58.
- 9:30 AM: user reports Coleman rushing line now 71.5 (was 59.5 Sat, -115). v1.7 sims: over 59.5 .667, 65.5 .598, 69.5 .553,
  71.5 .532, median 74.3 -> no edge at 71.5 (-110 needs .524). Market moved 12 yds toward our view (CLV if bet at 59.5).
  Ticket leg 10 swapped to Bowers u55.5 rec (-108, model .579, mkt .496; questionable ankle, voids if inactive; risk: 4 of 5
  over 55.5 before injury). Ticket 17,991x, model 1 in 1,711, blended 1 in 10,096. Sheet rev 60.
- 9:25 AM: user asked for a separate, narrow list of the ⚡ true sleepers (team, prop, reason). Added at the top of the
  Sleepers & tickets tab (rows 4-22, columns A-E: kickoff/game, player, team, prop + min price + chance, why), sorted by kickoff.
  20 rows inserted above the old sections: NBA Sat ticket now rows 24-30, true-sleeper log 34-73, ticket history 78-87 (rev 61).
- 10:30 AM: user asked for a 3-5 leg true-sleeper parlay for ~$5. Picked 4 catch props in 4 separate 1 PM games, each with a
  catches-allowed matchup the catch model does NOT include (DET most TE catches, TEN most WR catches, PIT most RB catches;
  Brissett TE target rate): Andrews 5+ .230, Otton 4+ .213, Flournoy 6+ .199, E. Mitchell 5+ .192. Independent games -> product
  .00187 (1 in 534); fair payout $2,671 on $5. 3-leg (no Mitchell) .00973 (1 in 103, $514). Hit distribution 0..4:
  .392/.414/.163/.029/.002. Logged as ticket #11 (row 78); note in Sleepers tab row 23. Mayer 5+ suggested only as a separate
  single after the 2:55 PM inactives if Bowers sits. Sheet rev 62.
- 10:30 AM: Elijah Mitchell receptions not offered at the user's book. Swapped in Kamara 7+ rec (.182; same game slot, same theme).
  4-leg chance .00177 (1 in 566), fair $2,828 on $5. Backup 4th leg: A. Mitchell 100+ rec yds (1 in 476, $2,382). LESSON: backup
  RBs often have no alt receptions market; prefer starters/known names for parlay legs. Sheet rev 63.
- 3:05 PM: Bowers INACTIVE (Schefter; Raiders inactives), McConkey active. Re-ran with Bowers play 0 (inputs backup *_am.py; outputs
  *_am.json/.npz). Vacated targets redistribute proportionally (Mayer 4.1 -> 5.3 tgt; a TE-to-TE tilt would give him more).
  4 PM receptions slip (#12): G. Wilson 6+ .61, Nabers 4+ .75, Mayer 4+ .57, Jeanty 4+ .58; joint via sims .157 (fair +539).
  Long-shot version: Wilson 8+, Nabers 7+, Mayer 6+, Jeanty 6+: .0092 (1 in 109). Same-team corr Mayer-Jeanty +0.08, Nabers-Likely +0.10
  (team volume dominates target competition in the sim). Lottery ticket Bowers leg void -> 10 legs, 9,341x. Sheet rev 64.

## Grading Nov 21 NBA / Nov 22 NFL + NFL v1.8 + NBA v3.3 (Thu Nov 26, 6-8 PM ET; user: "analyze past games and reconfigure again")
Files: grade_1122.py, nfl_graded_1122_lines.pkl, pool_lines.py -> bt_rec/pooled_lines.pkl, bt_rec/wk11_version_acc.pkl,
bt_known_run.py + bt_known_eval.py (tags k17 = v1.7 engine, k18 = v1.8), nfl_out_2026-11-22_v18.json, nba_bt_1126.py, bt3_rows_1126.pkl,
nba_milestones.py -> nba_milestones.json, blend_props.py (v1 kept as blend_props_v1.py), nfl_model_v1_7.py (previous engine).
RESULTS
- NFL Wk 11: ticket #10 lost 2/10 (Shakir o32.5 101, J. Williams u80.5 67 hit; Bowers void). Dropped legs: Coleman o59.5 (111) and
  Hubbard o70.5 (120) would have hit, Cook o100.5 (89) missed. #11 sleeper parlay 0/4, #12 4 PM catch slip 2/4. Catch leans Olave o5.5 +112
  (9) and Likely u4.5 +122 (1) won. Sleeper TDs 0/11. True sleepers 3/15 (+1 void): Coleman 100+ rush, P. Washington 100+ rec, Hockenson
  6+ rec; expected 2.9. Log row: 4-8, -3.91u. NFL totals 30-49, -15.23u.
- NBA Nov 21: day 3-3, -0.38u (Turner, Jerome 18, Flagg 22 won; Embiid 26, Wemby 50, Kyrie 6 reb lost; LaMelo void). True sleepers 3/5:
  Lopez 21, Coward 23, Shamet 20 (Queta 15/7, Shannon 15 missed). Day MAE 4.73/2.18/1.30. NBA totals 13-13, +0.12u.
- True sleepers both sports 9 of 38, +19.14u at fair odds. NBA 6/17 vs 2.8 expected; NFL 3/21 vs 3.9 expected. Tickets 0-12.
KEY FINDING 1 - market vs model on main lines (355 graded posted lines, 4 slates): log loss model .6615 vs no-vig market .6218; best model
  weight 0 in every market (fit k on logit(mkt)+k*(logit(model)-logit(mkt)): all -0.5 bound, v1.0 -0.44, v1.4+ -0.09). Model side chance
  avg .58 on O/U picks, market .50, actual .45. Where model - market > .10 (n=81): .644 / .485 / actual .358.
  -> CHANGED w_model_yds_rec 0.25 -> 0.10, w_model_atd 0.50 -> 0.20 (NFL); NBA blend 0.50 -> 0.25 (W_MODEL in blend_props.py).
KEY FINDING 2 - the old walk-forward backtest was blind to inactives (cfg out = {}), so missing players' volume was never redistributed:
  that made TEs (1.12x), TDs (1.06x) and deep players look under-projected. On team-weeks where every projected player played (26%), TEs
  were 1.018x and TDs 0.989x. NEW bt_known_run.py marks every player with 0 offensive snaps that week as OUT (what we know at kickoff).
  Under v1.7 with known inactives (5,937 player-games 2025 wk5-17 + 2026 wk5-11): catches WR .944x, RB .949x, TE 1.062x; ypr WR 1.028,
  TE 1.042, RB 1.038; RB rush medians beaten 41.1% (PIT piled in low tail: real rushing is right-skewed); TDs calibrated above 5% but
  <5% bucket .030 pred vs .044 actual; QB carries above 5 ran hot (5.84 -> 4.99, 7.8 -> 6.2).
CHANGED nfl_model.py v1.8: pos_tgt_adj WR .945 / TE 1.06 / RB .95; ypr_mult 1.035; QB carries above 4.5 shrunk (slope .5); rushing noise
  sd 8.5 with standardized gamma(1) skew (was normal 6.2) and carry dispersion 1.5 (was .3); deep-role TD boost +0.016*exp(-lambda/0.08).
  Backtest k17 -> k18: catches MAE 1.1565 -> 1.1462, rec yds 15.154 -> 15.163, RB rush over-median .411 -> .496, MAE vs median 26.02 ->
  25.42, TD log loss .42604 -> .42549 (pred 1127 = act 1127). Both seasons improve on catches and TDs.
  Held-out live Wk 11 (245 players, true inactives): v1.7 vs v1.8 catches MAE 1.066 / 1.075, yds 12.77 / 12.80, rush CRPS 14.98 / 15.12,
  TD ll .3816 / .3820 -> about even (one week, noise); kept v1.8 on the 24x larger backtest. Version history on Wk 11: v1.7 carry shrink
  helped rushing (MAE 23.2 -> 21.9 vs v1.4); bell cows proj 15.4 carries vs 16.0 actual (fine on average).
  REJECTED (draft v1.8): te_tgt_scale 1.0 and TD floor 0.016+0.99*lambda fitted on the inactive-blind backtest (artifacts).
NBA v3.3: walk-forward refreshed through Nov 25 (4,281 rows): Nov 21-25 out of sample MAE 4.46/1.83/1.31, bias -0.08/+0.17/+0.02 -> no
  change to means. Milestones: P(20+) doubles for low projections when teammates are out (proj 8-10.5: .034 -> .088; 10.5-12.5: .097 ->
  .179 with freed share >= 12%). nba_milestones.py: logistic P(20+) on proj pts, freed share and interaction; P(DD) on proj reb, pts, share
  (calibrated by decile). True-sleeper chance = average(sim, this table).
STRATEGY NOTES: main-line O/U and TD "edges" vs the market have not held up -> few or no main-line Plays under v1.8. The evidence-backed
  spots are long-shot singles (true sleepers: 9/38, +19.1u at fair odds; NFL calibrated, NBA better than expected) and deep-role TDs.
  Multi-leg tickets 0-12: legs were main-line edges (~45% real hit rate) and parlays carry ~20% hold -> prefer singles.
Sheet rev 66: graded all rows; NFL log row 93 + totals row 94; NBA log row 31; Sleepers tab results (F5:F21 new Result column).

## Week 12 Sunday (Nov 29) projections, built Thu Nov 26 ~10 PM ET (v1.8, 40,000 sims)
Files: slate_nfl_1129.json -> nfl_inputs_2026-11-29.py -> nfl_out_2026-11-29.json / nfl_sims_2026-11-29.npz; build_nfl_tab_1129.py ->
consolidate/NFL_1129.csv (imported as NFL tab, rev 68); consolidate/w12_true_sleepers.json; data /home/claude/data_nfl_1129 (stats through wk 11
for Sunday teams). Games (nflverse lines Thu night): NO@CIN (CIN -10, 49.5), BAL@HOU (HOU -6.5, 47.5), NYG@IND (NYG -6, 41.5), TEN@JAX
(JAX -14.5, 49.5), NYJ@MIA (NYJ -4.5, 39.5), ATL@MIN (MIN -7, 41.5), NE@LAC 4:05 (NE -2.5, 35.5), WAS@ARI (WAS -6.5, 41.5), SEA@SF (SF -3,
43.5), LV@CLE SNF (CLE -4.5, 40.5; flexed from NE@LAC).
QBs: NE Tommy DeVito (Maye fractured ankle; qbf .85), ARI Josh Johnson (Minshew IR, Beck DNP; .85), SEA Sam Darnold back (.98, set as returning),
IND Daniel Jones (nflverse listed Richardson: wrong), MIN Cousins (Kyler Murray hamstring, limited; may start), MIA McCord (.9), LV Mendoza (.93).
OUT: Omar Cooper Jr., Jared Wayne, Jordan Addison, A.J. Brown, Maye, Branch, Brevin Jordan, Will Mallory. Returning: Darnold, Bowers (LP),
Isaiah Williams (LP), Woody Marks (FP), Marvin Harrison Jr. (LP). DNP Thu kept active with notes: Tuten, Diggs, Juwan Johnson, Boutte, Dotson,
Denzel Boston, Burks, McGowan, Ogletree. Source: NFL.com 2026 REG12 report page + news searches.
Format change per Nov 26 findings: no main-line Plays (market-anchored); no 10-leg lottery ticket; $10 plan = ~$1 singles on 11 true sleepers
(expected ~2.1 hits) + optional $1 3-leg sleeper parlay (Olave/Flowers/London 100+ rec yds, model 1 in 70, take at 88x+).
True sleepers: Olave 100+ rec .281, Flowers 100+ rec .230, Skattebo 100+ rush .218, Tate 100+ rec .127, O. Gordon 100+ rush .220,
London 100+ rec .221, Hampton 100+ rush .143, McBride 9+ rec .218, Antonio Williams 6+ rec .151, Evans 100+ rec .177, Fannin 7+ rec .105.
Sleeper TDs: Gesicki .27, X. Hutchinson .27, T. Warren .24, C. Rodriguez .32, M. Taylor .19, Pitts .22, H. Henry .17, Okonkwo .20, Barner .22,
Concepcion .26. TODO Sunday AM: re-run with final statuses/inactives (Tuten, Diggs, Murray, Bowers, Flowers, Fannin), posted prices.

## NBA Fri Nov 27 run (v3.3; 10:30 AM ET) — user: "run your nba projections for today"
Files: slate_1127.json (RotoWire lineups page: starters, injuries, composite lines), lines_v3_1127.json (season_lines_v3.py, feed through Nov 25),
inputs_2026-11-27.json (build_v3.py), out_1127.json (nba_model.py), nba_tonight_1127.py -> nba_tonight_1127.json (props sims + nba_milestones
teammates-out table; share = recent-rotation (12+ min, last 5 team games) players out tonight, as in the backtest), build_nba_tab_1127.py ->
consolidate/NBA_1127.csv (imported as NBA tab, rev 71-72), consolidate/nba_1127_true_sleepers.json. No NBA picks since Nov 21 -> nothing to grade.
11 games, no back-to-backs or 3-in-4. Teammates-out shares: BKN .128, PHI .099, DET .097, ATL .069, TOR .065, NYK .057 (long-term absences
already in recent minutes do not count). No posted player prop lines found (RotoWire props page empty) -> no main-line Plays.
True sleepers (Sleepers tab rows 4-13, log 33-39): Isaiah Joe 20+ .311, Sharpe DD .243, Nembhard 10+ ast .218, Jalen Green 20+ .228,
Darryn Peterson 20+ .188, Bassey DD .123, Castle 10+ ast .180 (expected 1.49). Sleepers per game on NBA tab rows 6-16.
Watch: model has Luka 29.9 (season 36.6) vs SAS; questionable starters projected as playing (Embiid, LaMelo, Reaves, Fox, Edey, Oubre, Hayes).
Sleepers tab now: NBA list 4-13, NFL Week 12 list 15-29, log 33-90 (record 91; A2 formula updated), tickets 95-106.

## Sunday receptions ticket #13 (Fri Nov 27, 10:55 AM ET; user: "make me a receptions ticket for sunday again")
Calibration check first (bt_rec/k18_rec_calib.pkl; v1.8 known-inactive backtest, WR/TE/RB with 4+ targets, thresholds 3-9): overall pred vs actual
within ~2 pts per decile (.548/.543, .747/.753, .845/.833). WR calibrated; TE .75-.90 bucket .811 -> .722 (n=126); RB overconfident in the middle
(.670 -> .536, .498 -> .402) -> no RB legs. Legs (4 different games, no injury tags): JSN, McBride, Chase, Jefferson.
Sizes: all 4+ = .407 (fair 2.5x, take 3.1x+); all 6+ = .0785 (fair 12.7x, take 15.9x+; logged as #13); all 8+ = .0061 (fair 165x, take 206x+).
Sheet: Sleepers tab rows 30-39 (ticket block), ticket history row 106; log now rows 44-101 (record 102), tickets 106-118; A2 updated.

## Ticket #13 scrapped + receptions matchup calls (Fri Nov 27, 11:10 AM-12 PM ET; user: "scrap this ticket, analyze each game for receptions
## against matchups, schemes, conditions; one noteworthy reception prop from each game")
- Ticket #13 deleted from the Sleepers tab (block and history row); A2/record formulas re-pointed (log I33:I90, tickets I95:I106).
- NEW data: nflverse play_by_play_2026.csv.gz + ftn_charting_2026.csv (n_blitzers, screens, etc.; 97% of plays matched) + roster_weekly_2026 in
  /home/claude/data_pbp_1127 (no 2026 participation/man-zone file: 404). rec_matchups_1129.py -> bt_rec/def_profiles_wk11.pkl (catches/targets/
  catch rate allowed by WR/TE/RB, short middle/outside completion %, blitz rate, pressure, aDOT allowed), off_profiles_wk11.pkl (PROE, dropbacks,
  blitz faced), rec_profiles_wk11.pkl (target share vs blitz / no blitz, aDOT, middle share, screens).
- Rain check 2026 (10 rain games vs 104): completion 61.7% vs 66.7%, dropbacks per team-game 34.2 vs 37.6.
- WALK-FORWARD TEST (bt_rec_scheme.py; k18 sims, 2026 wks 6-11, 732 player-games, thresholds 2.5-6.5): log loss base .48438; blitz split .48385;
  position catch rate allowed .48377; position target share allowed .48608 (worse); rain x.95 .48382; blitz x catch x rain .48274;
  same at exponent .75 .48258 (best) -> ADOPTED for receptions calls: f = (blitz_f x catchrate_f x rain_f)^0.75 (rec_adjust_1129.py ->
  bt_rec/rec_adj_1129.pkl, second pass bt_rec/rec_adj2_1129.pkl). Blitz-factor buckets: bf .85-.95 actual/model .80 (n=38).
  NOT yet in nfl_model.py (only in the receptions-call layer); candidate for v1.9 after more weeks.
- Weather (NWS, Fri): CIN rain 100%; CLE rain after 1 PM 90%, night 100%, breezy; SF rain likely 70%; JAX dry 66F; MIA 20% showers.
- Calls (NFL tab rows 17-29, result dropdown I19:I28): Olave u5.5 (54%; u6.5 68%), Andrews u3.5 (63%), Nabers u5.5 (64%), P. Washington o3.5 (57%),
  G. Wilson o4.5 (58%), Bijan u3.5 (74%; MIN blitz 72%, his share vs blitz .085 vs .202), Tre Harris o2.5 (55%), McBride u7.5 (68%; fair 6.5),
  Keenan Allen u3.5 (58%), Bowers u4.5 (59%). NFL tab: results log now rows 76-82.

## Ticket #13 (new): $4 -> $1M receptions ticket (Fri Nov 27, 11:40 AM ET; user: "4 dollars to make a million, receptions pick from each game,
## not over/under but how many you think they get")
Legs = N+ catches from the adjusted catch sims (f = (blitz x catch-rate x rain)^0.75; bt_rec/million_cands.pkl), one per game, chosen to agree with
the matchup calls (no legs on players I called unders: Olave, Andrews, Nabers, Bijan, Keenan Allen, Bowers, McBride u7.5) and to need ~+250 per leg:
Chase 8+ .270, Collins 6+ .335, Warren 5+ .316, P. Washington 6+ .276, G. Wilson 7+ .312, London 7+ .219, Tre Harris 5+ .227, Antonio Williams 5+
.269, JSN 8+ .321, Fannin 5+ .300 -> 1 in 315,806 (fair 315,806x; $4 -> ~$1.26M). Needs book payout >= 250,000x. Projection-number version
(each at round(proj)+): 1 in 599, ~$2,394. consolidate/million_ticket.json. Sheet: Sleepers tab rows 30-43 (block), history row 110;
log 48-105, record 106, tickets 110-122 (A2 updated).

## 2026-11-28 · NBA Nov 27 graded · milestones v3.4
- Nov 27 projections: avg miss 3.95 pts / 1.89 reb / 1.39 ast (best night so far), bias ~0.
- 20+ pts (players projected 6-22): 20.4 predicted (sim), 19.3 (table), 20 actual. Double-doubles 15.1 predicted, 12 actual. 10+ assists 4.6 predicted, 2 actual.
- True sleepers 2 of 7 (Joe 22, Peterson 20). Log now 11 of 45, +20.68 units at fair odds.
- By type: NBA 20+ pts long shots 7 of 14 (2.3 expected); double-double / 10+ ast long shots 1 of 10 (2.0 expected).
- Tested: blending last-5-game per-minute rates into projections. Worse at every weight. Not adopted.
- Tested: is the 20+ table off for players whose role grew? 1,699 past games (proj 8-18): 221 predicted, 228 hit. Minutes up 4+: 54 vs 54. Two+ 20-pt games in last 8: 94 vs 100. No bias, so no boost; the 7-of-14 run is mostly variance.
- Added: 10+ assists logistic table (proj ast, teammates-out share; rows with 2.5-12 proj ast). a10 = average(sim, table). Example: Castle at 6.9 proj ast, table .12 vs sim .18.
- Rule for long shots: lean on 20+ points; use double-double / assist long shots only when sim and table agree.
- Builder: slate config takes an `add` key to force bench players into thin rotations (PHI, OKC tonight).
- Nov 28 slate (5 games): sleepers Dybantsa, Coby White, Jalen Smith, Ajay Mitchell, Simons. True sleepers Diabate DD (.317), Coby White 20+ (.135), Jalen Smith 20+ (.208), Simons 20+ (.277); 0.94 expected.

## 2026-11-28 (later) · bet365 only · milestones v3.5
- User bets only at bet365 (Ontario). bet365 milestone ladders (Points 10/15/20/25+, Assists 3/5/7/10+, Rebounds 5/7/10/13+, Double Double, Triple Double) are readable from the home page "Same Game Parlay+ > Quick Pick" panel in the built-in browser; game pages do not render there. Prices saved in b365/b365_1128.py, comparison in b365/b365_compare_1128.json.
- New rule: a pick needs bet365's price >= my min price (1/(0.8p) - 1). Units logged at the bet365 price from Nov 28 (earlier rows are at fair odds, so they overstate real returns).
- Nov 28 at bet365 prices: 144 player-milestone prices, 17 with my chance above bet365's. Average implied vs mine: 20+ pts .432 vs .334; DD .174 vs .131; 10+ ast .116 vs .077; 10+ reb .223 vs .200. My four morning long shots all failed: Simons +255 (needs +351), Coby White +160 (needs +826), Jalen Smith +240 (needs +501), Diabate DD +170 (about fair). Pacers-Bulls: nothing above bet365's price.
- Found: the double-double table ignored assists. Held-out test (train to Nov 15, test Nov 16-27, 1,163 rows): old log loss .2217, max(reb, ast) version .2094; passers (proj ast 6+) 6.8 predicted vs 16 actual -> 12.4. Adopted as dd2 (v3.5). Trae Young DD table .02 -> .35.
- bet365-checked picks: Kyshawn George 20+ pts +225 (mine .382), Trae Young 10+ ast +182 (.404, smaller edge), Jabari Walker 10+ reb +475 (.263), Dominick Barlow 10+ reb +1300 (.124). Walker/Barlow depend on my PHI minutes (Walker 30.9, Barlow 27.3).

## 2026-11-29 · Week 12 Sunday re-run (10 AM ET) · user: "review your NFL stat lines today, suggest changes; reception projections per game"
- Thursday outputs kept as *_thu (nfl_out/nfl_sims/nfl_inputs, NFL_1129_thu.csv, rec_adj_1129_thu.pkl). New config slate_nfl_1129_sun.json.
- Final statuses (NFL.com report, team sites): OUT Purdy (Mac Jones starts, qbf .92), Herbert (DJ Uiagalelei first start, qbf .80), P. Washington, Tuten,
  Juwan Johnson, Dotson, Doubs, Boutte, McGowan, Keaton Mitchell, Jordan Watkins; Brenen Thompson doubtful. Cleared: Henry, Flowers, Bateman, Kyler
  Murray (QB2; Cousins starts). Q: Higgins, Iosivas, Fant, Bowers (DNP Fri), Evans, Njoku, Boston, Ogletree, Hunter Long.
- Lines from bet365 Ontario home page 9:40 AM: CIN -9.5/48.5, MIN -6.5/41.5, NYG -4.5/41.5, JAX -13.5/47.5, HOU -6.5/47.5, NYJ -6.5/39.5,
  NE -3.5/36.5, SEA -1.5/41.5, WAS -6.5/41.5, CLE -5.5/38.5. Weather: CIN rain 90-100% gusts ~30, CLE 99% gusts 28, SF 64%.
- Review fixes: Kamara share override 8% (11% snaps wk 11 after Etienne's return; model had 4.1 tgt / 3.2 catches -> ~2.3). Scan for snap-share
  drops found no other material case. Bias check on k18 backtest (WR/TE/RB, 5,212 player-games): actual/projected catches by projected-target
  bucket 0.95-1.05 for 6.5+ targets -> stars' lower-than-season target projections are regression, not bias; no change.
- rec_adjust_1129_sun.py now uses the adopted formula (blitz x catch-rate x rain)^0.75 (the Thursday first pass had used share x cr with no exponent).
- bet365 receptions ladders (N+) readable only for the default-expanded game (NO @ CIN) in the built-in browser; other panels/pages don't load.
  Direct calls to bet365's props API were refused (not allowed) -> don't retry. b365/b365_nfl_1129.py. Chase ladder (8+ at -120) far above my
  5.9 projection; Kamara 3+ +210 vs my (pre-fix) 58% was the flag that exposed the Kamara role change.
- One receptions projection per game (NFL tab rows 17-28): Tyson 5.0 (bet365 7+ +400 value, Vele 6+ +700 value), Collins 5.0, Nabers 4.9,
  Meyers 4.4, G. Wilson 5.4, London 5.4, Hollins 3.8, McBride 6.3, JSN 6.2, Fannin 3.5. Thursday calls: P. Washington void (OUT); Tre Harris
  o2.5 now 50% (dropped); others still hold (Olave u5.5 54%, Andrews u3.5 63%, Nabers u5.5 63%, Bijan u3.5 74%, McBride u7.5 68%, Allen u3.5 57%,
  Bowers u4.5 61%). True sleepers re-priced (London .297, Hampton .181, Evans .149). TD sleeper JAX: C. Rodriguez (now .46, lead back) -> Strange.
- Million ticket #13: Washington leg void; 9 legs 1 in 68,131.
- TODO: test a "teammate returned" rule (weight last-2-games snap share when a same-position teammate comes back) on the k18 backtest.
- 11:45 AM: Tee Higgins INACTIVE (CIN). Re-ran: Chase 10.5 tgt, 7.3 adj catches, 100 rec-yd median, TD .51. bet365 (11:50): Chase TD -155,
  Brown -110, Gesicki +160, Perine +175, Etienne +175, Olave +205; Chase rec ladder unchanged (8+ -120); Chase rec-yds market missing (repricing).
  Ticket #14 (SGP heater, NO @ CIN): Chase TD + Chase 8+ rec + Olave 70+ yds + Tyson 7+ rec. Joint from 40k sims .0387 (1 in 26, fair +2484);
  bet365 singles multiplied +3218. Sims carry little cross-team correlation (Chase TD vs NO legs r=.01); same-player legs r=.2-.6.

## 2026-11-30 · Graded NBA Nov 28 + NFL Week 12 ("review all picks, learn from the mistakes")
Data: data_hoopr_1130 (box through Nov 29), data_nfl_1130 (nflverse week 12; stats_player release path is stats_player/, not stats_player_week/).
NBA Nov 28 (v3.5): MAE 5.02/1.87/1.42, bias +1.4 pts (9 projected players sat: MIL rested Herro/Jaquez/Kuzma on B2B; AD, Giddey, Diabate,
  Barlow, A. Black, S. Adams out). bet365 picks 0-3 + 1 void (-3u): George 13 in 30 min (WAS lost by 25), Trae 7 ast, Walker 5 reb in 23 min
  (PHI lost by 38), Barlow DNP. Dropped morning pick Coby White scored 37 (bet365 38% vs my 14%: my minutes 23 vs real 31).
  bet365 vs me on 119 resolved props: log loss mine .340 vs b365 .350 (their margin), but AUC b365 .833 vs mine .804 -> bet365 ranks better.
  My 10 "+EV vs bet365" props went 1-9 (-8.6u). B2B 2nd night: healthy regulars (28+ min) sat 5.2% vs 1.0% otherwise (undercounted).
NFL Week 12 (v1.8): catches MAE 1.17, bias +0.02 (Thu 1.18 -> Sun 1.17); TDs 32.5 pred vs 30. Per-game main numbers 6/10, long shots 2/10.
  Thursday catch calls 6-2 (2 void: P. Washington, Bowers inactive). True sleepers 5 of 11 (+13.76u fair): Olave 129, Flowers 110, Tate 141,
  London 108, Hampton 100. Sleeper TDs 0 of 10 (0 of 21 over two weeks; band calibration fine: 18-32% band 12.5 pred / 11 act this week;
  k18 TE .18-.25 bin .214 pred / .186 act). Tickets #13-#16 all lost (0-16 overall).
  Rain: Week 12 heavy-rain team-games CIN 9 vs 24 proj catches, LV 11 vs 21, NO 20 vs 25, CLE 24 vs 20 (total -29% vs -7% dry);
  2026 k18 backtest rain games (12 team-games) actual/proj 0.925 vs dry 1.041 -> relative 0.89.
CHANGES ADOPTED:
  1. rec_adjust_v2.py: rain applied in full outside the ^0.75 shrink; heavy rain 0.88, light/likely 0.94 (was 0.95/0.97 inside ^0.75 = ~0.96).
     Week 12 rain-game catch log loss .5727 -> .5574 (all players .509 -> .504).
  2. NBA: no manual minute bumps for role players on 10+ pt underdogs; an "edge vs bet365" that comes from my own minutes override doesn't count.
  3. NBA: lock picks after the final injury report (~30 min before tip); B2B second-night teams always re-checked.
  4. Sleeper TDs: kept as information only, not bets (bet365 prices TDs shorter than my chances in every case checked).
  5. No heavy-rain stacks on a passing star (Chase 1 catch on 5 targets); weak-QB big-underdog WRs keep volume (Tre Harris 6 catches after
     I dropped the over).
  6. Big parlays: stop offering them as the main play (0-16); if asked, only bet365-value legs and say the expected loss plainly.
  Best product so far: NFL 100+ yard true sleepers (WR) and NBA 20+ pt long shots; NBA bet365 milestone edges not proven (1-9).

## 2026-11-30 · NBA Monday (7 games) · v3.5 with the Nov 30 rules
- RotoWire 9:45 AM; Zion out (injury management) confirmed by team report; LaVine out. B2B: DEN, DET, LAL, BOS, NOP, SAS, SAC (7 teams).
  Starter fixes: DET Javonte Green for Cade, NOP Saddiq Bey for Zion, SAC Emanuel Sharp for LaVine (Sunday's lineups). No manual minute bumps.
- bet365 Quick Pick (~10 AM): 194 prices (b365/b365_1130.py, compare json). Mine > b365 on 28.
- Picks: clear my price: MPJ 10+ reb +575 (.191), PJ Washington 10+ reb +875 (.142). Half-stake smaller edges: Naz Reid DD +172 (.425; sim/table
  agree), Ware 10+ reb +110 (.559), Hunter 20+ +270 (.324). Skipped: Diabate DD (sim .385 vs table .73 disagree; DNP Saturday), Isaiah Joe 20+ +200
  (my .28; bet365 likely right on his role, cf. Coby White), Amen Thompson 20+ +235 (my .19).
- Per-game sleepers: Isaiah Joe, Naz Reid, Amen Thompson, MPJ, PJ Washington, Ware, Hunter.

## 2026-12-02 · Grade Nov 30 + loss review + NBA v4.0 (bet365-anchored) + Wed slate (11 games)
- Nov 30 graded (data_hoopr_1202, box through Dec 1; grade_b365.py -> b365/b365_graded_1130.pkl, 170 of 194 props graded, 24 void):
  bets 2 of 5: Naz Reid DD hit (16/10), Ware 10+ reb hit (11); MPJ 8 reb, PJW 7 reb in 21 min, Hunter 7 pts missed. -1.09u at stakes used
  (-0.18u flat). Sleepers 3 of 7 (Amen 22 was a no-bet). Projections MAE pts 4.76 / reb 1.99 / ast 1.59 (113 players).
  18 projected players did not play (Wemby, Jamal Murray, Gordon, Braun, Harper, Trey Murphy, Missi, Jaquez, P. George...): ESPN box omits
  late inactives entirely.
- LOSS REVIEW (b365/b365_pooled_1202.pkl, 289 graded bet365 milestone props, Nov 28 + Nov 30):
  log loss bet365 .3649 vs mine .3715; joint logistic fit weight on mine NEGATIVE (-0.42) once bet365 is known.
  Props where mine > bet365 implied: 35, 5 hits (mine expected 11.9, bet365 10.5), -23.7u flat.
  Long-shot bias: +200..+499 hit 14% vs 25% implied (-28.4u/59); +500+ hit 5% vs 9% (-75.2u/154); favourites lose least.
  Leave-one-night-out: calibrated bet365 + 0.2-0.33 weight on mine is best; my raw number alone is worst.
  Sheet record caveat: units before Nov 28 were computed at MY fair odds; at real bet365 prices NBA picks are 2 of 8, -3.18u.
- CHANGED v4.0:
  * nba_market.py: market_p = sigmoid(-0.325 + 1.144*logit(bet365 implied)); final = sigmoid(0.25*logit(mine) + 0.75*logit(market_p));
    bet only if final * decimal odds > 1 (no extra cushion). Old rule (min price on raw mine) retired.
  * props.py SIM dnp: 'B2B': 0.13 (2nd-night regulars absent 13.2% vs 4.8% otherwise, 346 b2b cases; 18.6% since Nov 20).
    (props_v35.py kept.)
- Dec 2 slate: slate_1202.json (RotoWire ~6 PM, all lineups 'expected'), lines_v3_1202.json, inputs_2026-12-02.json, out_1202.json,
  nba_tonight_1202.json. B2B: MEM, PHI, IND, ATL, NYK, TOR, PHX, MIN, LAC. bet365 Quick Pick ~6:10 PM: b365/b365_1202.py (P20 80, R10 100,
  DD 119); compare b365/b365_compare_1202.json (295 props). v4: 0 props with positive EV (old rule would have flagged 30).
- Slip (one per game, best v4 plus-money): Joe 20+ +180, Edgecombe 20+ +155, Diabate 10+ reb +105*, Okongwu 10+ reb +155, Luka DD +180,
  W. Carter 10+ reb +150, Ware DD +105, Harper 20+ +140, Hartenstein DD +200*, Brooks 20+ +200, Dosunmu 20+ +122*. (* = closest to fair,
  logged on Sleepers tab at $1-2; rest tracking only.) NBA tab rebuilt (rev 98): slip rows 6-16, log 20-28 total 29, projections 33-239.

## 2026-12-02 (7 PM) · NFL v1.9 recalibration + TNF Week 13 KC @ LA (user: "review thursday's game, recalibrate intelligently, usual picks")
Data: data_nfl_1202 (nflverse stats/snaps through Week 12 incl. MNF CAR@TB), data_pbp_1202 (pbp + FTN charting + weekly rosters wk <= 12),
data_nfl_2025 (2025 weekly stats/snaps for the role test). nfldata games.csv download is blocked (repo not enabled) -> reused data_nfl_1130/games.csv.
RECALIBRATION (evidence by market, not copied from NBA):
- Yardage tails: k18 backtest PIT, WR/TE mean 45-85 yds (n=774): >0.9 9.3% (exp 10%), >0.95 4.3%; RB rush 45-85 (n=518) tails slightly fat.
  Live 100+ yd true sleepers 7 of 14 vs 2.8 expected -> selection/luck, not thin tails. NO CHANGE.
- Catch ladders: k18_rec_calib (11,914 rungs) run ~1.5-2.5 pts high in the 15-45% band (live catch long shots 1 of 13 vs 2.3).
  CHANGED (rec_adjust_1203.py c-columns): p_cal = sigmoid(-0.057 + 0.993*logit(p)); ll .45093 -> .45072.
- Role-change rule (role_change_test.py, 6,252 player-weeks 2025-26): weighting last-2 target share when snap share moved >= 0.2:
  flagged MAE .0540 -> .0530 (w .3) overall, but 2026 got worse at w .5 (.0540 -> .0603). REJECTED; builder 0.75/0.25 stays.
- bet365 NO@CIN receptions ladders (Nov 29, 38 rungs, rain game): mine ll .574 vs bet365 .715 -> too small/odd to act on.
- NEW nfl_market.py pricing: 100+ yd long shots 50% model; 50-80 yd rungs 25%; ATD 20%; bet365 margin removal borrowed from NBA fit.
- NEW practice: when bet365's rush ladders disagree with my RB role, anchor carries 75/25 to the market-implied median (ov 'car'):
  Walker 18.1 -> 15.3, E. Johnson 14.2 -> 7.5, Corum 12.8 -> 16.1, Kyren 12.5 -> 10.3 (pre-anchor outputs kept as *_premkt).
TNF build: slate_nfl_1203.json (Puka Nacua reserve/out, Davante Adams IR, T. Ferguson IR, Thornton IR; Walker returning (FP Wed); Q notes Royals DNP,
Kyren/Higbee limited). bet365 ~6:40 PM Wed: KC -1.5, 42.5. b365/b365_nfl_1203.py (ATD, rec yds 50/70/80/100, rush 50/70/100);
compare b365/b365_nfl_compare_1203.pkl -> 0 props +EV under v1.9 (model-only edges were RB-role disagreements).
bet365 game/SGP pages still don't load ("no longer available"); no receptions ladders for this game.
Picks (NFL tab rows 6-11): Rice 4+ catches 48% (take +163+); Kyren caution (proj 3.9 but 2.4 avg last 5); Walker 100+ rush +450 (20% -> 15%,
logged on Sleepers row 44); Rice 6+ 19% (take +554+); E. Johnson ATD info (31% -> 21%); heater Walker TD + 70+ rush + Rice 50+ = 1 in 12
(sims), skip unless +1379. NFL tab rebuilt rev 101-102 (picks 6-11, receptions 15-31, log 35-39 total 40, projections 44-68).
TODO after TNF: grade bet365 NFL props (first NFL sample for margin calibration); check Kyren catches vs projection; re-test role anchoring.

## 2026-12-05 · Grade Dec 2 NBA + TNF, NBA v4.1, Sat slate (2 games: BOS @ DET 7:30, MEM @ POR 10:00)
- Dec 2 graded (data_hoopr_1205, box through Dec 4): b365/b365_graded_1202.pkl, 281 graded / 14 void. Star bets 0 of 3 (Diabate 9 reb,
  Hartenstein 2/11, Dosunmu 10 pts) = -3u. Full one-per-game slip 5 of 11 = +1.80u flat (Edgecombe 26, Luka 45/12/11 DD, Ware 18/13 DD,
  Harper 31, Brooks 20). Night hit rate 23.8% vs 22.3% implied. Projections MAE 4.97/2.17/1.25 (186 players, 12+ min).
- TNF Dec 3 graded (data_nfl_1205): Walker 20-60, TD (100+ miss; heater lost on 70+); Rice 4 for 52 (4+ catches hit, unpriced);
  Kyren 1 catch (no-bet right); Corum 19-107; E. Johnson 1 carry. Market-anchored RB roles were right in direction for all four backs.
- LEARN (b365/b365_pooled_1205.pkl, 570 props over 3 nights): bet365 ll .4030 vs mine .4215; joint fit still negative on mine (-0.17).
  Gap buckets (logit mine - logit calibrated market): gap > 0.4 -> 24 props hit 16.7% vs market 29% (my big 'edges' are traps);
  agreement (|gap| < .15) -> market right. Price bands flat ROI: favourites -14%, +100..+150 +3%, +150..+300 -7%, +300..+600 -12%,
  +600+ -26% (275 props). Band +100..+300 with gap <= 0.4: 106 props, ROI -1.1%.
  Live calibration (bt_rec/nba_live_calib_1205.pkl, 554 player-games, 4 nights): 20+ pts too LOW mid-range (.092->.151, .208->.300,
  .386->.458); pts bias +0.70. DD and 10+ reb fine. Leave-one-night-out: p20 recal better on 3 of 4 nights; dd/r10 recal not better.
- CHANGED v4.1 (nba_market.py; v4.0 kept as nba_market_v40.py):
  * market_p refit: sigmoid(-0.179 + 0.973*logit(implied)); W stays 0.25 (LONO average best .25-.4).
  * p20_cal(p) = sigmoid(0.195 + 0.903*logit(p)) applied in nba_tonight_1205.py (p20_raw kept).
  * eligible(): sleepers only at +100..+300 and gap <= 0.4.
- Sat slate: slate_1205.json (no B2B teams), lines_v3_1205, inputs/out/nba_tonight_1205. bet365 home 'Player Props' panel now shows full
  ladders (points/assists/rebounds/threes) for the default game only (BOS @ DET); MEM @ POR accordion and the props sub-page don't load.
  b365/b365_1205.py, compare b365/b365_compare_1205.json: 0 +EV. Eligible best: Tatum 10+ reb +220 (35% -> 30%, EV -5%); Ausar 10+ reb +270;
  George 20+ +122; Joe 20+ +200. Queta 10+ reb +375 shows +1% EV but gap 0.64 -> excluded (trap rule).
  Sleepers: Tatum 10+ reb +220 (logged Sleepers row 44); Coward 10+ reb (model 27%, fair +265; take +265..+300, price not loaded).
  NBA tab rebuilt rev 104-105 (sleepers 6-7, log 11-20 total 21, projections 25-63). Sleepers top rows 4-9 rewritten.
- Real-money (bet365-priced) record since Nov 28: NBA 2 of 11 (-6.18u); NFL 0 of 1 (-1u).

## 2026-12-05 (10 AM) · NHL props model v1.0 + shared engine edge.py (all three sports)
User asked: analyze all NHL games this season, build an NHL betting model for points, goals and shots on goal (teams, players, systems),
and make every sport's algorithm as strong as possible.
DATA (GitHub sportsdataverse releases; API listing blocked, direct downloads work): data_nhl_1205/ player_box, team_box, schedule and full
play-by-play (on-ice ids, strength, coordinates, fastRhockey xg) for 2026-27 (463 games through Dec 4) and 2025-26 (priors). pyarrow installed.
CODE (proj/nhl/): nhl_data.py (skater/team/goalie game tables; strength-split TOI from pbp on-ice snapshots scaled to box TOI;
  sog/xg/goals/a1/a2 by EV/PP/SH/EN) -> cache/*.parquet; nhl_engine.py (pre-game features with no leakage, EB rates with role-scaled
  priors, TOI EWMA, opponent shot suppression, PP exposure, team scoring model, goalie GSAx, NB shots, Poisson-gamma thinning for goals/points);
  nhl_backtest.py / nhl_tune.py / nhl_pick.py / nhl_gamma.py / nhl_tier.py / nhl_final_bt.py (walk-forward fit Oct 15-Nov 15, test Nov 16-Dec 4);
  nhl_profiles.py (team systems); nhl_tonight.py (synthetic pre-game rows for tonight; returning players inferred from bet365 listings);
  nhl_market_lines.py (bet365 total + moneyline -> team goal means); nhl_compare.py (edge pricing); nhl_sgp.py (joint same-game sim);
  build_nhl_tab_1205.py.
PARAMS (cache/params_final.json): team model Lg 3.13, c_att 1.45, c_def 1.17, c_gk 0.18, home 0.022 (B2B terms tested: better train,
  worse test -> rejected); shots nb_r 12, beta 0.5, k_sog_ev 150, k_sog_pp 40; points k_pts_ev 500, k_pts_pp 500, kappa 80, k_g 600, k_xg 300;
  last-season weight 0.3; role priors gam 0.5 (improved both windows); hl 5. Full grid tune overfit shots (better train, worse test) -> only
  changes that improved both windows were kept.
BACKTEST (test Nov 16-Dec 4, 4,788 player-games; log loss model vs season-average baseline): 2+ SOG .6214/.6384 (-2.7%), 3+ SOG .4560/.4734
  (-3.7%), 4+ SOG .2684/.2802 (-4.2%), anytime goal .4022/.4372 (-8.0%), 1+ pt .6031/.6259 (-3.6%), 2+ pts .2590/.2686 (-3.6%); predicted
  rates within 1.3 pts of actual. Per-market logistic recal fitted on the fit window did NOT improve the test window -> not adopted.
  Known limit: stars under-predicted (players 1.4+ ppg: 66% vs 77% actual, n=43) and bet365 prices stars far higher (Kaprizov 1+ pt -550).
  Linemate correlation (top-2 scorers both point): joint sim 36.3% vs independent 35.7% vs actual 40.2% -> correlation real but small.
TEAM SYSTEMS (cache/team_profiles.parquet): pace, CF%, xGF%, slot vs perimeter shot mix, slot protection, blocks, hits, PP xGF/60, PK xGA/60,
  goalie GSAx, scoring concentration -> style tags (e.g. CAR high-event/controls play/dangerous PP; DAL slow, slot-driven, shot suppression).
TONIGHT Dec 5 (12 games): bet365 lines -> cache/lam_mkt_1205.json; DailyFaceoff goalies for 5 afternoon games (cache/goalies_1205.json),
  heuristic for evening games (send_later check at 6:15 PM). bet365 Quick Pick (home page NHL; JS helpers tab/thr/more/nq; viewport
  emulation 1280 to reach the threshold selector): PT1/PT2 171, G1 184, S2/S3/S4 177 players -> b365/b365_nhl_1205.json.
  compare: 1,051 priced props; 3 with EV>0 (all gap > 0.4 -> trap rule). One sleeper per game (sent 11:20 AM; sheet NHL rows 6-17;
  Sleepers rows 44-55): Lundell 3+ SOG +295, Finnie goal +290, Marchessault 1+ pt +110, Luke Hughes 3+ SOG +185, Tuch goal +180,
  Malinski 3+ SOG +275, Carlson 3+ SOG +210, Blake 2+ pts +210, Perfetti 1+ pt +110, Drysdale 1+ pt +160, Laferriere goal +230,
  DeBrusk 3+ SOG +140. Tracked (not bets): Olofsson 2+ pts +500, K. Johnson 2+ pts +400, Roslovic 3+ SOG +290, Gostisbehere 2+ +375.
SHARED ENGINE proj/edge.py + edge_state.json (all sports): market calibration (A,B), blend weight W learned by leave-one-night-out and
  shrunk to a prior by n/(n+n0); eligibility (+100..+300, gap <= 0.4); 1/4-Kelly stake capped at 2% and $0 when EV <= 0; market_median()
  for role anchoring. Fits: NBA 570 props A -0.179 B 0.973 W 0.25 (LONO best .2-.3); NFL 86 props (Nov 29 receptions ladders + TNF):
  raw W 0.5 (my NFL numbers beat bet365: ll .492 vs .549) shrunk to A -0.370 B 0.894 W 0.306; NHL: prior (no graded props yet).
  nba_market.py and nfl_market.py now read edge params (backups nba_market_v40.py, nfl_market_v19.py); nfl_market: W mid 0.25 -> 0.30,
  anchor_volume() standardises the TNF role-anchoring step (Corum example: 12.8 -> 15.7 carries).
NOT DONE (honest): NBA season replay for milestone recalibration (production pipeline needs per-date slate configs; a simplified replay
  would calibrate a different model) -> the live 554-row recal (v4.1) stands; NHL star bias unresolved (market handles it).
NEXT: grade NHL Dec 5 (first graded night -> edge.refit('NHL')), keep refitting all sports nightly.

## 2026-12-05 ~10:45 AM ET — NBA statline error decomposition (554 live player-games, Nov 27-Dec 4, proj min >= 12, DNPs excluded)
- Points MAE 4.70; with true minutes 3.99 (15% of error is minutes); reb 2.03 -> 1.77 (13%); ast 1.43 -> 1.33 (7%).
- Hindsight oracle (each player's full-season per-minute rate incl. FUTURE games, leave-one-out): pts 4.77 with my minutes,
  4.06 with true minutes -> my per-minute rates already beat hindsight season averages. More "talent" inputs won't help.
- Distribution widths OK: actual inside my p10-p90 -> pts 80% (8% below / 12% above: upper tail slightly thin, matches p20 issue),
  reb 82/7/11, ast 88/3/9 (ast low tail too heavy).
- Minutes MAE 4.5; 16% of games miss by 8+ min. 106 of 697 projected players DNP (35 projected 20+ min).
  Nights a projected 20+ min teammate sat: minutes MAE 5.5 vs 4.1 normal; 43% of 8+ min misses (23 of 37 big over-played misses).
  Blowouts (20+ margin) 1.4 min short on avg, MAE 5.2 vs 4.5 close games (largely unforecastable); foul trouble small (7 of 87).
- Priority: (1) lineup lock + "if X sits" scenario minutes, (2) on/off redistribution from pbp, (3) bet365 ladder medians as prior,
  (4) player-specific dispersion (replace p20_cal patch). Realistic target pts MAE ~4.3-4.4. ~85% of error = shooting noise.

## 2026-12-05 ~11:30 AM ET — NBA v5.0: lineup lock + play-by-play redistribution (built and tested; user approved)
DATA: ESPN NBA pbp 2027 (sportsdataverse-data release espn_nba_pbp/play_by_play_2027.parquet, 327 games Oct 20-Dec 4).
  lock/pbp_lineups.py rebuilds on-court lineups: 99.7% of player-games within 1 min of box minutes (MAE 0.26); pts/reb/ast
  attribution exact in 99-99.9%. lock/pair_tables.py -> cache/pairs_game.parquet (101,556 teammate pair-games, on/off seconds+stats).
  Refresh daily: sh lock/refresh_pbp.sh <MMDD>.
TESTS (walk-forward, train Nov 1-20 / test Nov 21-Dec 4, 478 team-games with actual starters + inactive list):
- Minutes rules (lock/bt_minutes*.py). Candidates absorb only part of missing minutes: regression gain = 0.47*shortfall,
  0.82*surplus, -9.3 const; non-rotation players take 10 min normally, 29 when 20+ min are missing, 27 in blowouts.
  Ablation (test MAE): current rule 4.051 (bias -0.36) | calibrated absorption 4.066 (+0.09) | + pbp replacement shares 4.049
  (+0.09; new-absence teams 4.307 vs 4.337) <- ADOPTED. Returning-player discount, blowout-normalised history, half-life 4:
  better on train, not on test -> rejected.
- Rates (lock/bt_rates*.py, actual minutes): pts on/off (k=400 min) test 4.081 -> 4.066 on players with a teammate out;
  reb/ast on/off and share-based bumps: worse out of sample -> not used. Pattern noted: with 60+ absent minutes teammates beat
  season rates by ~15% pts / 14% ast (pts already handled by team-total scaling).
- FULL PIPELINE REPLAY of the 4 live nights (lock/replay4.py, same 553 player-games; replay A matches as-sent 4.68 vs 4.69):
    A v4.1 as configured   min 4.49 | pts 4.682 reb 2.035 ast 1.426 | LL 20+ .3431 10reb .2020 10ast .0820 DD .2228
    B v4.1 + lock          min 4.19 | pts 4.551 reb 2.004 ast 1.426 | LL 20+ .3331 10reb .1942 10ast .0796 DD .2122
    C v5.0 + lock          min 4.17 | pts 4.512 reb 1.994 ast 1.422 | LL 20+ .3316 10reb .1952 10ast .0792 DD .2150
    D v5.0, no lock        min 4.48 | pts 4.667 reb 2.026 ast 1.423 | LL 20+ .3431 10reb .2022 10ast .0846 DD .2245
  Paired bootstrap: B vs A better on pts/20+/10reb/DD with P .95-1.00. C vs B: pts better all 4 nights (P .97), 20+ P .74,
  10reb and DD slightly worse (DD P .06, driven by Dec 2) -> WATCH ITEM: if DD log loss is worse than v4.1-lock over the
  next 3 graded nights, drop the pts on/off multiplier for DD.
PRODUCTION: build_v5.py (v3 + new minutes + pts on/off; PRM dict), nba_lock.py <MMDD> [lock.json] [--scenarios]:
  lock.json {"out":{TEAM:[..]}, "active":[..], "starters":{TEAM:[5]}, "add":{TEAM:[..]}, "games":[..]} -> nba_lock_MMDD.json,
  prints changes vs the morning nba_tonight_MMDD.json; --scenarios writes "if X sits"/"if X plays" files for questionable players.
  Morning picks stay on v4.1 inputs (v5 without lock is no better); the lock run ~30 min before each tip is the v5.0 product.
TONIGHT (pre-lock v5 run): Tatum 10+ reb 34.6% -> 32.5% (EV at +220 -5.4% -> -7.0%); Coward 10+ reb 27.4% -> 25.9%
  (EV at +265 -9.4%). Scenarios: if Jrue Holiday sits -> Morant 20+ .33 -> .44, Clingan DD .61 -> .68, Avdija DD .20 -> .26;
  if Robert Williams III plays -> 16.9 min, Henderson/Holiday -1 min; Okorie not a rotation player.

## 2026-12-14 12:45 PM · user: "sim tonight's football game 10,000 times" (container was replaced: v1.9 model files lost)
- NEW mnf_sim_1214.py: vectorized play-by-play sim (10,000 games) from 2026 nflverse pbp: team neutral pass rates, sack/scramble/INT/comp
  rates (shrunk k=300 plays), each offence's own completion/rush yardage draws scaled by the opposing defence, Rudolph (PIT) factor
  (comp .98, yds .96, INT x1.15, sack x1.05), rain (comp .97, yds .96, fumbles x1.25, pass rate -3 pts, FG -0.25 logit), HFA +/-2%,
  player target/carry shares from the morning anchored v1.9 run (+ Dobbins, Hunter for JAX), 4th-down/FG/punt/clock logic, simple OT.
  Bug fixed: kickoff starts must use the first scrimmage play of the drive (mean 69.6), not the kickoff play (35).
- Result: JAX 71% | JAX 21.3 - PIT 14.8 (median 21-14) | total 36.1 (bet365 37.5: under 57%) | JAX -6.5 covers 49% -> sim matches bet365's spread.
  Disagrees with the morning v1.9 model on the money long shots: D. Washington (PIT) 40+ rec 11% (v1.9 18%, break-even 11.8%),
  Dowdle (PIT) 60+ rush 11% (v1.9 20%, break-even 14.3%). Agrees/likes: Metcalf (PIT) 4+ rec 60% (+110), Cameron (JAX) 4+ 47% (+135), Meyers 5+ 57%.
  Limits: no penalties; TDs come from yardage only (no red-zone roles, so TE TD rates run low); simplified clock/OT.

## 2026-12-18 ~4:10-5:15 PM · user: "run the model" (Fri, 12 NBA games; NFL next = Sat SEA @ PHI 5:00, CHI @ BUF 8:20)
- Workspace reset confirmed: only MODEL.md, nfl_model.py v1, nfl_build_slate.py v1.4 and the MNF sim survived. edge.py, nba_lock pipeline, NHL code, NFL v1.9 gone.
- GRADED Mon Dec 14. MNF (JAX 27-9): D. Washington (PIT) 40+ rec yds miss (1-6), Dowdle (PIT) 60+ rush miss (6-8, active). Receptions calls 2/3 (Meyers (JAX) 9 HIT, Cameron (JAX) 5 HIT, Metcalf (PIT) 3 miss/91 yds). TD: Tuten (JAX) hit, Freiermuth (PIT) miss. Sim said JAX 71%, total 36.1 -> final total 36.
  NBA: Brooks (PHX) 20+ miss (16). DD per game 5/11 (-2.57u), one per game 2/10 (-5.18u, Sengun void). v5.1 projection miss (178 pl): pts 4.97 bias +1.41, reb 1.91, ast 1.37. Money Monday -$1.50.
- NEW nba6.py (v6 lean): minutes = recency-weighted (0.80^k) + starter floor 24 + 60% absorption of shortfall to 240 (weights base^1.5, cap 40); rates = 0.95^k weighted per-minute, shrunk k=80 min to positional league prior; opp allowance (shrink 15 g) + pace avg; usage bump 0.5*(ref/cur) clipped .85-1.35 on pts (half on ast); NB sims r_pts 14, r_reb 9, r_ast 7, minutes sd .13. Blowout: starters' minutes x(1-0.008*(|spread|-6)).
  Backtest 26 nights (Nov 20-Dec 17, true actives+starters): pts MAE 4.72 bias -0.22, reb 1.89, ast 1.44; logloss pts20 .266 (base .417), reb10 .177, dd .188. Top-bin reb10/DD still under-predicted (0.57 pred -> 0.74 act).
- bet365: home NBA tab Player Props widget (.prp-4) gives full ladders (pts/reb/ast, 12 players) but ONLY the default game (NY @ WAS) renders; other game cards toggle class but content never loads (playerprops API 200 with empty body); game pages and the Player Props page render blank / "no longer available"; Quick Pick capped at 6 rows and disappeared after reload. Do not burn time on this again: try once, then fall back to price-to-beat.
  NY @ WSH: 103 rungs (8%-92%) model vs bet365 implied corr .97, model mean .362 vs implied .417 (vig). Best after blend: Shamet (NY) 3+ ast +195, +2.7c. No play.
- Blend used: NBA A -0.1769, B 1.0452, W 0.40 (cut from 0.50 while v6 is untested live). PRICE TO BEAT = smallest bet365 price where blended chance x decimal >= 1.03.
- Picks (price-gated, $0.50 only if bet365 >= price): Barrett (TOR) 20+ pts +144 (51%), Adebayo (MIA) 25+ pts +234 (40%), Brooks (PHX) 20+ pts +141 (52%). Also listed: Naz Reid (CHA) 10+ reb +220, Ausar Thompson (DET) 7+ ast +315, McDaniels (MIN) 20+ +349, Spencer (MEM) 7+ ast +197, Missi (NO) 10+ reb +281. DD per game list with prices to beat in NBA rows 19-32. Not logged as money unless the user says they placed them.
- Sheet rev 204: NBA rows 1-37 (tonight + Monday graded), log row 82 (Dec 14), Total row 83, projections rows 84-311 (226 players, v6). NFL I7:I18 graded, rows 21-24 Monday graded, log row 38, Total row 39. Sleepers I45:I47 Miss, top rows 4-8, 22, 26.
- TODO: build Sat NFL (SEA @ PHI, CHI @ BUF) from mnf_sim_1214.py; grade Fri NBA (price-to-beat lists at the listed prices, tracked).
- 6:41 PM check (Dec 18): Barrett (TOR) confirmed starter, Curry (GS) starts; Bam (MIA) and Brooks (PHX) expected to play. Changes: Davion Mitchell (MIA) out, Kennard (PHX) out, Anthony Davis (WSH) OUT, Shamet (NY) OUT -> NBA F6 Void, W. Carter Jr. (ORL) out, Melton (GS) out. Luka (LAL), Herro/LeVert (MIL), Joe (DET) still questionable. Sheet rev 205.

## 2026-12-20 ~9:00-10:45 AM · user: "run the model for today" (Sun: NFL Week 15, 12 games; NBA 10 games)
- GRADED Fri Dec 18 NBA (v6): price-to-beat list 1/8 (McDaniels (MIN) 24 at +349; -3.51u at those prices), DD list 5/12 (+3.05u). v6 proj miss 211 pl: pts 4.67 bias +1.14, reb 1.84, ast 1.28. NY@WSH 128 props: model ll .355 = bet365 .355, blend .344. Price-gated money picks (Barrett 19, Bam 18, Brooks 6 in 8 min) all missed; not logged as money. Saturday NFL never built.
- NEW nfl7.py (v7): team targets/carries = 0.80^k recency mean x sqrt(opp allowance) + spread script (-0.30 tgt, +0.45 car per point favoured); shares recency-weighted, shrunk k=25 to 2%; Dirichlet conc 30 (targets) / 18 (carries); catch rate shrunk k=30 to pos prior; yds per catch gamma shape 1.5/catch; rush yds gamma k=0.35/carry; TDs = implied pts x 0.105 split by team pass/rush TD share and 50/50 overall/red-zone shares. Backup QB: cr x0.96, ypr x0.94.
  Backtest wk 9-14 (players with a stat row; biased up): rec MAE 1.47 bias +0.27; rec4 ll .375 (base .511); ryd60 .252 (.357); TD .420 (.480). Slightly low at the top.
  Eligibility: roster ACT wk 15, not Out/Doubtful, played in team's last 6 weeks; questionable players left off lists.
- bet365 NFL home Player Props (.prp-4): same as NBA, only the first game (JAX @ HOU) loads; full ladders for rec yds, receptions, rush yds/att, TD (213 props). Model vs bet365 there: logit corr .89, model lower on catches (.346 vs .393 implied) and rush yds. NFL blend used A -0.2553, B 0.8076, W 0.35.
- MONEY: $0.50 Meyers (JAX) 70+ rec yds +600 (model 32%, blended 20%, EV +0.42) - logged Sleepers row 48. Price-gated $0.50 (only at price or longer): Warren (PIT) 80+ rush +405, Higgins (CIN) 80+ rec +401, St. Brown (DET) 100+ rec +400 - not logged unless user confirms.
- NFL tab rows 1-26 rebuilt (JAX@HOU priced rows 7-10; every game rows 14-25 with 2 receptions calls, receptions sleeper, long shot, TD sleeper, most likely TD). NBA tab rows 1-37 (tracked price-to-beat list + DD list + Friday graded), log row 83 (Dec 18), Total 84, projections 85-274 (188 players). Sheet rev 208.
- 9:50 AM · user: "simulate the sunday nfl game 10,000 times and give me 3 games to bet heavy on". gamesim.py = MNF play-by-play sim generalised (args HOME AWAY qbjson seed; roles from nfl7_proj_1220.csv; QB adj from qbadj_1220.json: today's QB's shrunk comp/ypc/int/sack vs team season, backup prior x0.97/0.95/1.2/1.05 if share<30%; JAX = Quinn Ewers). 10,000 games each, ~3 s per game. bet365 game lines in b365_nfl_lines_1220.json.
  Sim vs bet365: totals 2.7 pts low on average (42.3 vs 45.0) and compressed (CIN@CAR 47 vs 55.5); margins close (bias 0.5). Big disagreements: CIN@CAR (sim CAR by 1.9 vs CIN -3.5), DET@MIN (sim DET by 1.7 vs MIN -4.5), CLE@NYG (sim CLE by 2.3 vs NYG -2.5).
  Bias-corrected (+2.66 total, +0.52 margin) and blended W=0.30 with no-vig bet365: best EV DET ML +165 (+10%), CAR ML +152 (+10%), BAL@PIT o39.5 -106 (+8%). Told user these are the largest model-vs-market disagreements (where bet365 has usually been right), sim validated on one game only; suggested $1 max each. Not logged in the sheet.
- 11:41 AM check (Dec 20): RotoWire NFL lineups: Meyers (JAX), Parker Washington (JAX), Warren (PIT), Higgins (CIN) active/starting; Lawrence (JAX) inactive, Ewers starts; Boutte (HOU) and CJ Williams (JAX) inactive; Malik Willis (not McCord) starts for MIA; Denzel Boston (CLE) starts; Judkins (CLE) inactive. NBA early games unchanged (AD (WSH) and Poeltl (TOR) questionable, Brooks (PHX) doubtful). No sheet changes.

## 2026-12-23 ~10:55-11:30 AM · user: "any looks today?" (Wed: NBA 15 games; NFL Week 16 starts Thu Dec 24 HOU @ PHI)
- Browser tools gone this session (remote-devices browser unavailable): lineups via WebFetch of RotoWire nba-lineups (abbreviated names resolved to full names via team box-score rosters; unresolved only long-term injured). No bet365 prices -> price to beat only.
- GRADED Sun Dec 20 NFL (v7): money Meyers (JAX) 70+ rec yds miss (0 catches on 5 targets). Price-gated: Higgins (CIN) 6-96-TD HIT, Warren (PIT) 19 rush, St. Brown (DET) 34 rec missed. Receptions calls 16/24 (London (ATL) 0, Meyers 0, Vele (NO) 0 = early exits/zeros), rec sleepers 7/12, long shots 3/12 (Higgins, Wallace (ARI) 84, Bryant (DEN) 84), TD sleepers 2/12, most likely TD 7/12. Game-sim picks (tracked): DET ML +165 HIT (27-24), CAR ML +152 HIT (45-20), BAL@PIT o39.5 miss (13-13). Sim total bias confirmed low? CIN@CAR 65 actual vs market 55.5 vs sim 47.
- GRADED Sun Dec 20 NBA (v6): list 4/9 (+2.44u at PTB), DD 4/10 (+1.03u), proj miss 4.57 bias +0.87, reb 1.92, ast 1.37 (177 pl).
- Tonight NBA tracked list (PTB): Flemings (ATL) 7+ ast +221, Reid (CHA) 10+ reb +217, Harden (CLE) 20+ +198, Powell (CHI) 20+ +112, Castle (SA) 7+ ast +189, Towns (NY) 13+ reb +172, Maxey (PHI) 25+ +189, Hartenstein (OKC) 13+ reb +301, LaMelo (MIN) 20+ +152, Spencer (MEM) 7+ ast +202, Bridges (PHX) 20+ +223, Kessler (LAL) 13+ reb +305, Acuff (SAC) 7+ ast +153, Garland (LAC) 20+ +190; POR@BOS no pick. DD list rows 24-38.
- Sheet rev 213: NBA rows 1-44, log row 84 (Dec 20), Total 85, projections 86-363 (276 pl). NFL I7:I25 graded, row 26 summary, log row 39 (Dec 20, 1-3 +1.01u counting price-gated at PTB), Total 40. Sleepers I48 Miss, F6:F9 Miss/Miss/Hit/Miss, rows 4/22/26.
