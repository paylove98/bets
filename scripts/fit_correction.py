"""Fit the NBA correction layer from the walk-forward backtest predictions and test it on games it was not
trained on (train 2025-26, test 2026-27). Decisions use paired, game-clustered tests (docs/EVALUATION.md):
v1 (pooled per stat) is kept for a stat only if it beats the raw model with a one-sided 95% clustered bound;
v2 (adds the prop line) replaces v1 only if it beats v1 the same way. Live weights are refit on both seasons.
    python scripts/fit_correction.py [predictions file, default nba_full_predictions.csv.gz]"""
import sys, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from propmodel import correction as C, evaluate as E
from propmodel.config import BACKTESTS

f = BACKTESTS / (sys.argv[1] if len(sys.argv) > 1 else 'nba_full_predictions.csv.gz')
R = pd.read_csv(f); tr, te = R[R.season == '2025-26'], R[R.season == '2026-27']
gid = lambda d: (d.date + ' ' + np.where(d.team < d.opp, d.team + '-' + d.opp, d.opp + '-' + d.team))
W1, W2 = C.fit_all(tr, 1), C.fit_all(tr, 2); res, live = {}, {}
for st in C.STAT_LINES:
    T = []
    for t in C.STAT_LINES[st][1]:
        name = 'dd' if st == 'dd' else f'{st}{t}'
        y = (((te.points >= 10).astype(int) + (te.rebounds >= 10) + (te.assists >= 10)) >= 2) if st == 'dd' else (te[C.STAT_LINES[st][0]] >= t)
        T.append(pd.DataFrame({'p': te[name].values, 'min': te['min'].values, 'pos': te['pos'].values, 't': t, 'y': y.astype(int).values, 'g': gid(te).values}))
    T = pd.concat(T, ignore_index=True)
    p1, p2 = C.apply(T, 'p', W1[st], st), C.apply(T, 'p', W2[st], st)
    v1 = E.compare(p1, T.p, T.y, T.g); v2 = E.compare(p2, p1, T.y, T.g)
    ok = lambda c: c['mean'] + 1.645 * c['se'] < 0
    res[st] = dict(props=len(T), games=v1['clusters'], raw=round(v1['loss_b'], 5), v1=round(v1['loss_a'], 5), v2=round(v2['loss_a'], 5),
                   v1_minus_raw=[round(v1['mean'], 5), round(v1['lo'], 5), round(v1['hi'], 5)], v2_minus_v1=[round(v2['mean'], 5), round(v2['lo'], 5), round(v2['hi'], 5)],
                   keep='v2' if ok(v1) and ok(v2) else ('v1' if ok(v1) else 'none'))
full1, full2 = C.fit_all(R, 1), C.fit_all(R, 2)
for st, r in res.items():
    if r['keep'] == 'v2': live[st] = full2[st]
    elif r['keep'] == 'v1': live[st] = full1[st]
json.dump(dict(source=f.name, heldout=res, weights_live=live, weights_heldout_test={st: (W2[st] if res[st]['keep'] == 'v2' else W1[st]) for st in res},
               note='trained on 2025-26, tested on 2026-27 (game-clustered paired tests); live weights refit on both seasons; v2 = threshold-aware'),
          open(BACKTESTS / 'nba_correction.json', 'w'), indent=1)
for st, r in res.items(): print(st, r)
