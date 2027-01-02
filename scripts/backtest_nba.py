"""Walk-forward NBA backtest with feature on/off tests. Usage: python scripts/backtest_nba.py [config ...]"""
import sys, json, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd
from propmodel import nba_model as M, backtest as BT
from propmodel.config import RAW, BACKTESTS
CONFIGS = {'full': {}, 'no_prior': {'k_prior': 0.0}, 'v6': {'game_sd': 0.0, 'team_sd': 0.0, 'absorb': 0.6}, 'no_opponent': {'use_opp': False}, 'no_pace': {'use_pace': False}, 'no_usage_bump': {'use_usage': False},
           'slower_decay': {'decay': 0.98}, 'faster_decay': {'decay': 0.90},
           'whole_game': {'game_sd': 0.04, 'team_sd': 0.04}, 'whole_game_small': {'game_sd': 0.025, 'team_sd': 0.025}, 'whole_game_large': {'game_sd': 0.06, 'team_sd': 0.06}, 'whole_game_xl': {'game_sd': 0.08, 'team_sd': 0.08}, 'combo': {'game_sd': 0.06, 'team_sd': 0.06, 'absorb': 0.8}, 'wg10': {'game_sd': 0.10, 'team_sd': 0.10, 'absorb': 0.8}, 'wg12': {'game_sd': 0.12, 'team_sd': 0.12, 'absorb': 0.8},
           'disp_low': {'r_pts': 11.0, 'r_reb': 7.0, 'r_ast': 5.5}, 'disp_high': {'r_pts': 18.0, 'r_reb': 12.0, 'r_ast': 9.0}, 'min_sd_16': {'min_sd': 0.16}, 'min_sd_10': {'min_sd': 0.10}, 'recent_5': {'recent_games': 5}, 'recent_2': {'recent_games': 2}, 'absorb_04': {'absorb': 0.4}, 'absorb_08': {'absorb': 0.8}, 'min_decay_07': {'min_decay': 0.7}, 'min_decay_09': {'min_decay': 0.9},
           # Dec 31 batch (chosen on 2025-26, confirmed on 2026-27)
           # Jan 2 batch (settings fixed in advance; decision = corrected 2026-27)
           'minprior': {'min_prior': 4.0}, 'no_b2b': {'b2b': 1.0}, 'home': {'home_adv': 0.015}, 'posopp': {'pos_opp': 15.0},
           'prior60': {'k_prior': 60.0}, 'prior150': {'k_prior': 150.0}, 'prior400': {'k_prior': 400.0}, 'role_min': {'role_min': True}}
PREV = {'2025-26': RAW / 'nba/player_box_2025.csv', '2026-27': RAW / 'nba/player_box_2026.csv'}
WINDOWS = [('2025-26', RAW / 'nba/player_box_2026.csv', RAW / 'nba/team_box_2026.csv', '2025-11-15', '2026-04-12'),
           ('2026-27', RAW / 'nba/player_box_2027.csv', RAW / 'nba/team_box_2027.csv', '2026-11-01', '2026-12-31')]
names = sys.argv[1:] or list(CONFIGS)
data = {}
for lab, bp, tp, s, e in WINDOWS:
    b, t = M.load(bp, tp)
    if 'season_type' in b: b = b[b.season_type == 2]
    data[lab] = (b, t, s, e)
BACKTESTS.mkdir(parents=True, exist_ok=True)
for name in names:
    t0 = time.time(); parts = []
    for lab, (b, t, s, e) in data.items():
        if CONFIGS[name].get('k_prior', M.P['k_prior']):
            pb = pd.read_csv(PREV[lab], low_memory=False); pb['key'] = pb.athlete_display_name.map(M.norm); M.set_prior(pb)
        R = BT.run(b, t, s, e, CONFIGS[name]); R = BT.baseline_probs(b, R); R['season'] = lab; parts.append(R)
    R = pd.concat(parts, ignore_index=True)
    res = BT.score(R)
    if name in ('full',): R.to_csv(BACKTESTS / f'nba_{name}_predictions.csv.gz', index=False)
    # every config keeps its per-player predictions so feature tests can be paired and clustered by game
    # (scripts/compare_backtests.py; docs/EVALUATION.md)
    (BACKTESTS / 'preds').mkdir(exist_ok=True)
    keep = ['key', 'date', 'season', 'team', 'opp', 'min', 'points', 'rebounds', 'assists', 'act_min'] + [c for c in ('pts15', 'pts20', 'pts25', 'reb8', 'reb10', 'ast5', 'ast7', 'dd') if c in R]
    R[keep].round(4).to_csv(BACKTESTS / 'preds' / f'nba_{name}.csv.gz', index=False)
    json.dump(res, open(BACKTESTS / f'nba_{name}.json', 'w'), indent=1)
    res['_min_mae'] = float((R['min'] - R.act_min).abs().mean()); json.dump(res, open(BACKTESTS / f'nba_{name}.json', 'w'), indent=1)
    print(name, f"{time.time()-t0:.0f}s nights {res['_nights']} players {res['_players']} logloss {res['_total_logloss']:.4f} pts_mae {res['_pts_mae']:.2f} min_mae {res['_min_mae']:.2f}", flush=True)
