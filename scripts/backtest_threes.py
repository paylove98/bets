"""Walk-forward test of the three-pointers model (propmodel/threes.py).
Settings are chosen on 2025-26 only; the chosen settings are then scored once on 2026-27 against a player-history
baseline, paired and clustered by game (docs/EVALUATION.md). Minutes are the main model's pre-game projections.
    python scripts/backtest_threes.py"""
import sys, json, pathlib, itertools
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from propmodel import threes as T, evaluate as E, nba_model as M
from propmodel.config import RAW, BACKTESTS

b = pd.concat([pd.read_csv(RAW / f'nba/player_box_{s}.csv', low_memory=False) for s in (2026, 2027)], ignore_index=True)
b = b[b.season_type == 2]; b['key'] = b.athlete_display_name.map(M.norm)
d = T.prep(b)
R = pd.read_csv(BACKTESTS / 'nba_full_predictions.csv.gz', usecols=['key', 'date', 'team', 'opp', 'min', 'act_min', 'season'])
R = R.merge(d[['key', 'game_date', 'fgm3']].rename(columns={'game_date': 'date'}), on=['key', 'date'], how='inner')
R['gid'] = R.date + ' ' + np.where(R.team < R.opp, R.team + '-' + R.opp, R.opp + '-' + R.team)
L = T.league(d[d.game_date < '2026-07-01'])          # league rates from 2025-26 only
LN = (1, 2, 3, 4)

# baseline: the player's own earlier hit rate on each line, shrunk to the league rate with 10 pseudo-games
d['n_prev'] = d.groupby('key').cumcount()
for t in LN:
    h = (d.fgm3 >= t).astype(float); lg = float(h[d.game_date < '2026-07-01'].mean())
    d[f'base{t}'] = ((h.groupby(d.key).cumsum() - h) + 10 * lg) / (d.n_prev + 10)
R = R.merge(d[['key', 'game_date'] + [f'base{t}' for t in LN]].rename(columns={'game_date': 'date'}), on=['key', 'date'])


def run(s, rows):
    S = T.pregame_state(d, s['decay'])
    X = rows.merge(S, on=['key', 'date'], how='left')
    rate, pct, conc = T.rates(X, L, s)
    P = T.probs(rate, pct, conc, X['min'].values, s, n=1500, lines=LN)
    return X, P


def long(X, P, cols=None):
    parts = []
    for j, t in enumerate(LN):
        parts.append(pd.DataFrame({'gid': X.gid.values, 'line': t, 'p': P[:, j], 'base': X[f'base{t}'].values, 'y': (X.fgm3.values >= t).astype(int)}))
    return pd.concat(parts, ignore_index=True)


train, test = R[R.season == '2025-26'].reset_index(drop=True), R[R.season == '2026-27'].reset_index(drop=True)
grid = []
for decay, k_rate, k_pct, r in itertools.product((0.94, 0.97), (30.0, 60.0), (250.0, 500.0), (4.0, 8.0, 16.0)):
    s = dict(T.P3, decay=decay, k_rate=k_rate, k_pct=k_pct, r=r)
    X, P = run(s, train); Lg = long(X, P)
    grid.append(dict(s, train_logloss=float(E.logloss_vec(Lg.p, Lg.y).mean())))
    print({k: v for k, v in grid[-1].items() if k in ('decay', 'k_rate', 'k_pct', 'r', 'train_logloss')}, flush=True)
best = min(grid, key=lambda g: g['train_logloss']); s = {k: best[k] for k in T.P3}
print('chosen on 2025-26:', s)

# held-out season, scored once
X, P = run(s, test); Lt = long(X, P)
res = dict(settings=s, train_rows=len(train), test_rows=len(test), test_games=int(test.gid.nunique()))
res['model_vs_baseline'] = E.compare(Lt.p, Lt.base, Lt.y, Lt.gid)
res['by_line'] = {}
for t, x in Lt.groupby('line'):
    res['by_line'][int(t)] = dict(n=len(x), mean_p=float(x.p.mean()), rate=float(x.y.mean()), vs_baseline=E.compare(x.p, x.base, x.y, x.gid),
                                  cal=E.weak_calibration(x.p, x.y, x.gid), ece=E.ece_vs_floor(x.p.values, x.y.values, sims=100))
# recalibration fitted on 2025-26 (per line, intercept + slope on logit), tested on 2026-27
X0, P0 = run(s, train); L0 = long(X0, P0); W = {}
import statsmodels.api as sm
for t, x in L0.groupby('line'):
    W[int(t)] = sm.GLM(x.y, sm.add_constant(E.logit(x.p)), family=sm.families.Binomial()).fit().params.tolist()
Lt['p_cal'] = [1 / (1 + np.exp(-(W[int(t)][0] + W[int(t)][1] * E.logit(p)))) for t, p in zip(Lt.line, Lt.p)]
res['recal_weights'] = W
res['recal_vs_raw'] = E.compare(Lt.p_cal, Lt.p, Lt.y, Lt.gid)
res['recal_by_line'] = {int(t): E.weak_calibration(x.p_cal, x.y, x.gid) for t, x in Lt.groupby('line')}
res['grid'] = grid
json.dump(res, open(BACKTESTS / 'nba_threes.json', 'w'), indent=1, default=float)
(BACKTESTS / 'preds').mkdir(exist_ok=True); Lt.round(4).to_csv(BACKTESTS / 'preds' / 'nba_threes_test.csv.gz', index=False)
c = res['model_vs_baseline']
print(f"held-out 2026-27 ({res['test_games']} games): model minus baseline {c['mean']:+.4f} [{c['lo']:+.4f}, {c['hi']:+.4f}]")
for t, v in res['by_line'].items():
    print(f"  {t}+ threes: p {v['mean_p']:.3f} rate {v['rate']:.3f} vs baseline {v['vs_baseline']['mean']:+.4f} [{v['vs_baseline']['lo']:+.4f}, {v['vs_baseline']['hi']:+.4f}] "
          f"slope {v['cal']['slope']:.2f} [{v['cal']['slope_lo']:.2f}, {v['cal']['slope_hi']:.2f}] int {v['cal']['intercept']:+.3f} ECE/floor {v['ece']['ratio']:.2f}")
r = res['recal_vs_raw']; print(f"recalibrated minus raw {r['mean']:+.5f} [{r['lo']:+.5f}, {r['hi']:+.5f}]")
for t, v in res['recal_by_line'].items(): print(f"  recal {t}+: slope {v['slope']:.2f} int {v['intercept']:+.3f}")
