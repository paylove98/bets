"""Dec 31 test: does the player's own hit rate this season add information to the NFL prop model?
Same idea as the NBA correction layer (propmodel/correction.py), which won its held-out test.
Rows: walk-forward backtest predictions (scripts/backtest_nfl.py cfg:<tag>), weeks 9 to the last completed week.
History feature: the player's hit rate at that line in EARLIER weeks this season, shrunk to the league rate at that line
with 4 pseudo-games. Per market (catches, receiving yards, rushing yards) two logistic layers are fitted on the
first half of the weeks and scored once on the second half, paired and clustered by game:
    recal   : a + b*logit(model)                      (does a plain recalibration help?)
    history : a + b*logit(model) + c*logit(history)   (does the player's history add anything beyond that?)
    python scripts/test_nfl_correction.py [tag]"""
import sys, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd, statsmodels.api as sm
from propmodel import evaluate as E, nfl_model as M, data
from propmodel.config import BACKTESTS

tag = sys.argv[1] if len(sys.argv) > 1 else 'base'
R = pd.read_csv(BACKTESTS / 'preds' / f'nfl_{tag}.csv.gz')
f, _ = M.load(data.nfl_paths()); f = f[['key', 'week', 'receptions', 'receiving_yards', 'rushing_yards']].copy()
f[['receptions', 'receiving_yards', 'rushing_yards']] = f[['receptions', 'receiving_yards', 'rushing_yards']].fillna(0)
f = f.groupby(['key', 'week'], as_index=False).sum()
MK = {'rec': ('receptions', 'y_rec', range(2, 10)), 'ryd': ('receiving_yards', 'y_ryd', range(20, 130, 10)), 'ru': ('rushing_yards', 'y_rush', range(20, 130, 10))}
weeks = sorted(R.week.unique()); half = weeks[len(weeks) // 2]
K = 4.0
rows = []
for mk, (col, ycol, lines) in MK.items():
    for t in lines:
        c = f'{mk}{t}'
        if c not in R: continue
        hit = f.assign(h=(f[col] >= t).astype(float))
        lg = float(hit[hit.week < weeks[0]].h.mean())                       # league rate from weeks before the test window
        # earlier-week hits and games for every (player, week)
        hist = []
        for w in weeks:
            x = hit[hit.week < w].groupby('key').h.agg(['sum', 'size']).reset_index(); x['week'] = w; hist.append(x)
        hist = pd.concat(hist)
        x = R[['game', 'key', 'week', c, ycol]].rename(columns={c: 'p'}).merge(hist, on=['key', 'week'], how='left').fillna({'sum': 0, 'size': 0})
        x['h'] = (x['sum'] + K * lg) / (x['size'] + K); x['y'] = (x[ycol] >= t).astype(int)
        x['mk'] = mk; x['line'] = t
        rows.append(x[['game', 'week', 'mk', 'line', 'p', 'h', 'y']])
D = pd.concat(rows, ignore_index=True); D['p'] = D.p.clip(0.002, 0.998); D['h'] = D.h.clip(0.002, 0.998)
tr, te = D[D.week < half].copy(), D[D.week >= half].copy()
res = dict(tag=tag, fit_weeks=f'{weeks[0]}-{half - 1}', test_weeks=f'{half}-{weeks[-1]}', test_games=int(te.game.nunique()), by_market={})
te['p_recal'] = np.nan; te['p_hist'] = np.nan
for mk in MK:
    a, b = tr[tr.mk == mk], te.mk == mk
    X1 = sm.add_constant(pd.DataFrame({'lp': E.logit(a.p.values)}, index=a.index)); m1 = sm.GLM(a.y, X1, family=sm.families.Binomial()).fit()
    X2 = sm.add_constant(pd.DataFrame({'lp': E.logit(a.p.values), 'lh': E.logit(a.h.values)}, index=a.index)); m2 = sm.GLM(a.y, X2, family=sm.families.Binomial()).fit()
    xb = te[b]
    t1 = sm.add_constant(pd.DataFrame({'lp': E.logit(xb.p.values)}, index=xb.index), has_constant='add')
    t2 = sm.add_constant(pd.DataFrame({'lp': E.logit(xb.p.values), 'lh': E.logit(xb.h.values)}, index=xb.index), has_constant='add')
    te.loc[b, 'p_recal'] = m1.predict(t1); te.loc[b, 'p_hist'] = m2.predict(t2)
    x = te[b]
    res['by_market'][mk] = dict(rows=int(b.sum()), weights_recal=m1.params.tolist(), weights_hist=m2.params.tolist(),
                                raw_cal=E.weak_calibration(x.p, x.y, x.game),
                                recal_vs_raw=E.compare(x.p_recal, x.p, x.y, x.game), hist_vs_raw=E.compare(x.p_hist, x.p, x.y, x.game),
                                hist_vs_recal=E.compare(x.p_hist, x.p_recal, x.y, x.game))
res['all'] = dict(recal_vs_raw=E.compare(te.p_recal, te.p, te.y, te.game), hist_vs_raw=E.compare(te.p_hist, te.p, te.y, te.game),
                  hist_vs_recal=E.compare(te.p_hist, te.p_recal, te.y, te.game))
# the tail where the long-shot list lives: model chance 15-30%
tail = te[(te.p >= 0.15) & (te.p <= 0.30)]
res['tail_15_30'] = dict(rows=len(tail), mean_p=float(tail.p.mean()), rate=float(tail.y.mean()), hist_vs_raw=E.compare(tail.p_hist, tail.p, tail.y, tail.game))
json.dump(res, open(BACKTESTS / f'nfl_correction_{tag}.json', 'w'), indent=1, default=float)
fm = lambda c: f"{c['mean']:+.5f} [{c['lo']:+.5f}, {c['hi']:+.5f}]"
print(f"NFL {tag}: fit weeks {res['fit_weeks']}, scored once on weeks {res['test_weeks']} ({res['test_games']} games)")
for mk, v in res['by_market'].items():
    c = v['raw_cal']
    print(f"  {mk}: raw slope {c['slope']:.2f} int {c['intercept']:+.2f} | recal-raw {fm(v['recal_vs_raw'])} | hist-raw {fm(v['hist_vs_raw'])} | hist-recal {fm(v['hist_vs_recal'])} | w {np.round(v['weights_hist'], 2).tolist()}")
for k, v in res['all'].items(): print(f"  all {k}: {fm(v)}")
t = res['tail_15_30']; print(f"  model 15-30% band: {t['rows']} rows, model {t['mean_p']:.3f} vs actual {t['rate']:.3f}; hist-raw {fm(t['hist_vs_raw'])}")
