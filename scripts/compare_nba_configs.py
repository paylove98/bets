"""Paired, game-clustered comparison of NBA backtest configs against the current model ('full'), the way the live
pipeline uses them: raw model AND after the correction layer (fitted on 2025-26 for each config, scored on 2026-27).
    python scripts/compare_nba_configs.py cfg [cfg ...]
Selection between variants happens on 2025-26; the decision is the corrected comparison on 2026-27 (docs/EVALUATION.md)."""
import sys, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from propmodel import correction as C, evaluate as E
from propmodel.config import BACKTESTS

pos = pd.read_csv(BACKTESTS / 'nba_full_predictions.csv.gz', usecols=['key', 'date', 'pos']).drop_duplicates(['key', 'date'])
LIVE_VERSION = {'pts': 2, 'reb': 2, 'ast': 2, 'dd': 1}


def load(name):
    R = pd.read_csv(BACKTESTS / 'preds' / f'nba_{name}.csv.gz').merge(pos, on=['key', 'date'], how='left')
    R['gid'] = R.date + ' ' + np.where(R.team < R.opp, R.team + '-' + R.opp, R.opp + '-' + R.team)
    return R


def long(R, W=None):
    """One row per player-game-line; with W, probabilities are passed through the correction layer."""
    parts = []
    for st, (col, lines, _) in C.STAT_LINES.items():
        for t in lines:
            name = 'dd' if st == 'dd' else f'{st}{t}'
            y = (((R.points >= 10).astype(int) + (R.rebounds >= 10) + (R.assists >= 10)) >= 2) if st == 'dd' else (R[col] >= t)
            T = pd.DataFrame({'key': R.key.values, 'date': R.date.values, 'gid': R.gid.values, 'season': R.season.values, 'st': st, 't': t,
                              'p': R[name].clip(0.001, 0.999).values, 'min': R['min'].values, 'pos': R['pos'].values, 'y': y.astype(int).values})
            if W is not None: T['p'] = C.apply(T, 'p', W[st], st)
            parts.append(T)
    return pd.concat(parts, ignore_index=True)


def corrected_test(R):
    tr = R[R.season == '2025-26']
    W = {st: C.fit_all(tr, v)[st] for st, v in LIVE_VERSION.items()}
    return long(R[R.season == '2026-27'], W)


base = load('full'); Lb = long(base); Cb = corrected_test(base)
out = {}
for name in sys.argv[1:]:
    R = load(name); L = long(R); Cn = corrected_test(R)
    m = L.merge(Lb[['key', 'date', 'st', 't', 'p']], on=['key', 'date', 'st', 't'], suffixes=('', '_b'))
    mc = Cn.merge(Cb[['key', 'date', 'st', 't', 'p']], on=['key', 'date', 'st', 't'], suffixes=('', '_b'))
    r = {}
    for s in ('2025-26', '2026-27'):
        x = m[m.season == s]; r[f'raw_{s}'] = E.compare(x.p, x.p_b, x.y, x.gid)
    r['corrected_2026-27'] = E.compare(mc.p, mc.p_b, mc.y, mc.gid)
    r['corrected_by_stat'] = {st: E.compare(x.p, x.p_b, x.y, x.gid) for st, x in mc.groupby('st')}
    mins = R.merge(base[['key', 'date', 'min']], on=['key', 'date'], suffixes=('', '_b'))
    r['min_mae'] = {s: [float((x['min'] - x.act_min).abs().mean()), float((x['min_b'] - x.act_min).abs().mean())] for s, x in mins.groupby('season')}
    out[name] = r
    fm = lambda c: f"{c['mean']:+.5f} [{c['lo']:+.5f}, {c['hi']:+.5f}] p={c['p']:.4f}"
    print(f"{name} minus full | raw 2025-26 {fm(r['raw_2025-26'])} | raw 2026-27 {fm(r['raw_2026-27'])} | CORRECTED 2026-27 {fm(r['corrected_2026-27'])} ({r['corrected_2026-27']['clusters']} games)")
    print('   by stat (corrected 2026-27):', {st: round(c['mean'], 5) for st, c in r['corrected_by_stat'].items()}, '| minutes MAE (cfg, full):', {s: np.round(v, 2).tolist() for s, v in r['min_mae'].items()})
json.dump(out, open(BACKTESTS / 'nba_config_compare_dec31.json', 'w'), indent=1, default=float)
