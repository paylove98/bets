"""Dec 31 test: shrink the threes model toward the player's OWN last-season attempt rate and 3P% instead of the
league (the same idea that won for points/rebounds/assists today). Two weightings are compared on 2025-26 (prior from
2024-25); the better one is scored once on 2026-27 (prior from 2025-26) against the current threes model, paired and
clustered by game, each with its own per-line recalibration fitted on 2025-26.
    python scripts/test_threes_prior.py"""
import sys, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd, statsmodels.api as sm
from propmodel import threes as T, evaluate as E, nba_model as M
from propmodel.config import RAW, BACKTESTS

b = pd.concat([pd.read_csv(RAW / f'nba/player_box_{s}.csv', low_memory=False) for s in (2026, 2027)], ignore_index=True)
b = b[b.season_type == 2]; b['key'] = b.athlete_display_name.map(M.norm)
d = T.prep(b)
R = pd.read_csv(BACKTESTS / 'nba_full_predictions.csv.gz', usecols=['key', 'date', 'team', 'opp', 'min', 'act_min', 'season'])
R = R.merge(d[['key', 'game_date', 'fgm3']].rename(columns={'game_date': 'date'}), on=['key', 'date'], how='inner')
R['gid'] = R.date + ' ' + np.where(R.team < R.opp, R.team + '-' + R.opp, R.opp + '-' + R.team)
L = T.league(d[d.game_date < '2026-07-01'])
LN = (1, 2, 3, 4)


def priors(season_file, Lg):
    pb = pd.read_csv(season_file, low_memory=False); pb = pb[pb.season_type == 2]; pb['key'] = pb.athlete_display_name.map(M.norm)
    q = T.prep(pb); g = q.groupby('key').agg(att=('fga3', 'sum'), made=('fgm3', 'sum'), mins=('mins', 'sum'), pos1=('pos1', 'last')).reset_index()
    lr = g.pos1.map(Lg['rate']).fillna(Lg['all_rate'])
    g['pr_rate'] = (g.att + T.P3['k_rate'] * lr) / (g.mins + T.P3['k_rate']); g['pr_pct'] = (g.made + T.P3['k_pct'] * Lg['pct']) / (g.att + T.P3['k_pct'])
    return g[['key', 'pr_rate', 'pr_pct']]

PRI = {'2025-26': priors(RAW / 'nba/player_box_2025.csv', L), '2026-27': priors(RAW / 'nba/player_box_2026.csv', L)}
S = T.pregame_state(d, T.P3['decay'])


def run(rows, season, kr=None, kp=None, seed=3):
    X = rows.merge(S, on=['key', 'date'], how='left')
    rate, pct, conc = T.rates(X, L, T.P3)
    if kr is not None:
        X = X.merge(PRI[season], on='key', how='left'); has = X.pr_rate.notna().values
        r2 = (X.ew_a.values + kr * X.pr_rate.values) / (X.ew_min.values + kr); p2 = (X.ew_m.values + kp * X.pr_pct.values) / (X.ew_a.values + kp)
        rate = np.where(has, r2, rate); pct = np.where(has, p2, pct)
    P = T.probs(rate, pct, conc, X['min'].values, T.P3, n=1500, seed=seed, lines=LN)
    return X, P


def long(X, P):
    return pd.concat([pd.DataFrame({'gid': X.gid.values, 'line': t, 'p': P[:, j], 'y': (X.fgm3.values >= t).astype(int)}) for j, t in enumerate(LN)], ignore_index=True)


def recal_fit(Lg):
    return {int(t): sm.GLM(x.y, sm.add_constant(E.logit(x.p)), family=sm.families.Binomial()).fit().params.tolist() for t, x in Lg.groupby('line')}


def recal_apply(Lg, W):
    return np.array([1 / (1 + np.exp(-(W[int(t)][0] + W[int(t)][1] * E.logit(p)))) for t, p in zip(Lg.line, Lg.p)])


train, test = R[R.season == '2025-26'].reset_index(drop=True), R[R.season == '2026-27'].reset_index(drop=True)
VAR = {'A': (150.0, 500.0), 'B': (60.0, 250.0)}
res = {'train': {}}
for v, (kr, kp) in VAR.items():
    Lg = long(*run(train, '2025-26', kr, kp)); res['train'][v] = float(E.logloss_vec(Lg.p, Lg.y).mean())
Lg = long(*run(train, '2025-26')); res['train']['current'] = float(E.logloss_vec(Lg.p, Lg.y).mean())
v = min(VAR, key=lambda k: res['train'][k]); kr, kp = VAR[v]; res['chosen'] = dict(variant=v, k_rate_prior=kr, k_pct_prior=kp)
print('2025-26 log loss', res['train'], 'chosen', v, flush=True)
Wc = recal_fit(long(*run(train, '2025-26'))); Wn = recal_fit(long(*run(train, '2025-26', kr, kp)))
Lc = long(*run(test, '2026-27')); Ln = long(*run(test, '2026-27', kr, kp))
pc, pn = recal_apply(Lc, Wc), recal_apply(Ln, Wn)
res['test_games'] = int(test.gid.nunique()); res['recal_weights_new'] = Wn
res['prior_minus_current'] = E.compare(pn, pc, Lc.y, Lc.gid)
res['by_line'] = {int(t): E.compare(pn[m], pc[m], Lc.y[m], Lc.gid[m]) for t in LN for m in [(Lc.line == t).values]}
json.dump(res, open(BACKTESTS / 'nba_threes_prior.json', 'w'), indent=1, default=float)
c = res['prior_minus_current']
print(f"held-out 2026-27 ({res['test_games']} games): own-prior minus current {c['mean']:+.5f} [{c['lo']:+.5f}, {c['hi']:+.5f}] p={c['p']:.4f}")
for t, x in res['by_line'].items(): print(f"  {t}+: {x['mean']:+.5f} [{x['lo']:+.5f}, {x['hi']:+.5f}]")
