"""Correction layer: learns the model's repeated misses from graded outcomes (by prop line, probability
level, minutes and position) and adjusts the probability. It is used only if it improves log loss on
games it was not trained on."""
import numpy as np, pandas as pd
from scipy.optimize import minimize
from .market import logit, sigmoid, log_loss


# v2 (Dec 26): the prop line itself enters the correction (t and z*t), so one stat's correction can bend
# differently at 15 and 25 points. On the held-out 2026-27 season it beat the pooled v1 by 0.00046 log loss
# per prop, game-clustered t = -4.3 (docs/EVALUATION.md). Weight vectors of length 6 are v1, length 8 are v2.
MID = {'pts': 20, 'reb': 9, 'ast': 6, 'dd': 1}; SCALE = {'pts': 5, 'reb': 1, 'ast': 1, 'dd': 1}


def features(df, pcol, stat=None, version=1):
    z = logit(df[pcol].values)
    pos = df['pos'].astype(str).str[:1]
    cols = [np.ones(len(df)), z, z ** 2 / 10, (df['min'].values - 28) / 10, (pos == 'G').astype(float), (pos == 'C').astype(float)]
    if version == 2:
        lines = STAT_LINES[stat][1]   # no extrapolation: lines outside the trained ones use the nearest trained line's shape
        tt = (np.clip(df['t'].values, min(lines), max(lines)) - MID[stat]) / SCALE[stat]; cols += [tt, z * tt]
    return np.column_stack(cols)


def fit(df, pcol, y, l2=1.0, stat=None, version=1):
    X = features(df, pcol, stat, version); y = np.asarray(y, float)
    w0 = np.array([0, 1, 0, 0, 0, 0] + ([0, 0] if version == 2 else []), float)
    def nll(w):
        p = np.clip(sigmoid(X @ w), 1e-6, 1 - 1e-6)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p)).sum() + l2 * ((w - w0) ** 2).sum()
    return minimize(nll, w0, method='L-BFGS-B').x


def apply(df, pcol, w, stat=None):
    w = np.asarray(w, float)
    return sigmoid(features(df, pcol, stat, 2 if len(w) == 8 else 1) @ w)


STAT_LINES = {'pts': ('points', [15, 20, 25], (10, 30)), 'reb': ('rebounds', [8, 10], (6, 12)), 'ast': ('assists', [5, 7], (3, 9)), 'dd': (None, [1], (1, 1))}


def _stack(R, stat):
    col, lines, _ = STAT_LINES[stat]; parts = []
    for t in lines:
        name = 'dd' if stat == 'dd' else f'{stat}{t}'
        y = (((R.points >= 10).astype(int) + (R.rebounds >= 10) + (R.assists >= 10)) >= 2).astype(int) if stat == 'dd' else (R[col] >= t).astype(int)
        parts.append(pd.DataFrame({'p': R[name].values, 'min': R['min'].values, 'pos': R['pos'].values, 'y': y.values, 't': t}))
    return pd.concat(parts, ignore_index=True)


def fit_all(R, version=1):
    """One correction per stat (pooled over its lines; v2 also uses the line). Returns {stat: weights}."""
    return {st: fit(_stack(R, st), 'p', _stack(R, st).y, stat=st, version=version).tolist() for st in STAT_LINES}


def correct_frame(df, weights):
    """Apply the correction to every probability column of a projection frame whose line lies inside the
    range the correction was trained on (pts 10-30, reb 6-12, ast 3-9, dd). Raw values kept as *_raw."""
    out = df.copy()
    for st, w in weights.items():
        lo, hi = STAT_LINES[st][2]
        cols = ['dd'] if st == 'dd' else [f'{st}{t}' for t in range(lo, hi + 1) if f'{st}{t}' in out]
        for c in cols:
            if c not in out: continue
            out[c + '_raw'] = out[c]
            t = 1 if st == 'dd' else int(c[len(st):])
            out[c] = apply(pd.DataFrame({'p': out[c].values, 'min': out['min'].values, 'pos': out['pos'].values, 't': t}), 'p', np.array(w), stat=st)
    return out
