"""Dec 31 test: does the opponent's three-point attempts allowed improve the threes model?
Opponent factor = opponent's recency-weighted 3PA allowed per game (earlier games only), shrunk to the league with
k pseudo-games, divided by the league. k is chosen on 2025-26 from (10, 30); the chosen setting is scored once on
2026-27 against the current threes model, paired and clustered by game, after each gets its own per-line
recalibration fitted on 2025-26 (the live pipeline applies one).
    python scripts/test_threes_opp.py"""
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

# team 3PA per game, then what each defence allowed (the other team's attempts), season by season
tg = d.groupby(['game_date', 'game_id', 'team_abbreviation', 'opponent_team_abbreviation']).fga3.sum().reset_index()
tg['season'] = np.where(tg.game_date < '2026-07-01', '2025-26', '2026-27')
allowed = tg.rename(columns={'opponent_team_abbreviation': 'defense'})[['season', 'game_date', 'defense', 'fga3']].sort_values(['season', 'defense', 'game_date'])
lg_pg = {s: float(x.fga3.mean()) for s, x in allowed.groupby('season')}


def opp_table(k, decay=0.97):
    out = []
    for (s, dfn), g in allowed.groupby(['season', 'defense']):
        ew = eg = 0.0
        for dt, a in zip(g.game_date, g.fga3):
            out.append((s, dfn, dt, ((ew + k * lg_pg[s]) / (eg + k)) / lg_pg[s]))   # state BEFORE this game
            ew = decay * ew + a; eg = decay * eg + 1
    return pd.DataFrame(out, columns=['season', 'opp', 'date', 'f_opp'])


S = T.pregame_state(d, T.P3['decay'])


def run(rows, k=None, seed=3):
    X = rows.merge(S, on=['key', 'date'], how='left')
    rate, pct, conc = T.rates(X, L, T.P3)
    if k is not None:
        X = X.merge(opp_table(k), on=['season', 'opp', 'date'], how='left'); rate = rate * X.f_opp.fillna(1.0).values
    P = T.probs(rate, pct, conc, X['min'].values, T.P3, n=1500, seed=seed, lines=LN)
    return X, P


def long(X, P):
    return pd.concat([pd.DataFrame({'gid': X.gid.values, 'line': t, 'p': P[:, j], 'y': (X.fgm3.values >= t).astype(int)}) for j, t in enumerate(LN)], ignore_index=True)


def recal_fit(Lg):
    return {int(t): sm.GLM(x.y, sm.add_constant(E.logit(x.p)), family=sm.families.Binomial()).fit().params.tolist() for t, x in Lg.groupby('line')}


def recal_apply(Lg, W):
    return np.array([1 / (1 + np.exp(-(W[int(t)][0] + W[int(t)][1] * E.logit(p)))) for t, p in zip(Lg.line, Lg.p)])


train, test = R[R.season == '2025-26'].reset_index(drop=True), R[R.season == '2026-27'].reset_index(drop=True)
res = {'train': {}}
for k in (10.0, 30.0):
    X, P = run(train, k); Lg = long(X, P); res['train'][k] = float(E.logloss_vec(Lg.p, Lg.y).mean())
X, P = run(train, None); Lg = long(X, P); res['train']['current'] = float(E.logloss_vec(Lg.p, Lg.y).mean())
k = min((10.0, 30.0), key=lambda v: res['train'][v]); res['chosen_k'] = k
print('2025-26 log loss', res['train'], 'chosen k', k, flush=True)

# fit each model's recalibration on 2025-26, score both once on 2026-27 (same random seed: paired noise)
Lc0 = long(*run(train, None)); Wc = recal_fit(Lc0)
Lo0 = long(*run(train, k)); Wo = recal_fit(Lo0)
Lc = long(*run(test, None)); Lo = long(*run(test, k))
pc, po = recal_apply(Lc, Wc), recal_apply(Lo, Wo)
res['test_games'] = int(test.gid.nunique())
res['opp_minus_current'] = E.compare(po, pc, Lc.y, Lc.gid)
res['by_line'] = {int(t): E.compare(po[m], pc[m], Lc.y[m], Lc.gid[m]) for t in LN for m in [(Lc.line == t).values]}
json.dump(res, open(BACKTESTS / 'nba_threes_opp.json', 'w'), indent=1, default=float)
c = res['opp_minus_current']
print(f"held-out 2026-27 ({res['test_games']} games): opponent factor minus current {c['mean']:+.5f} [{c['lo']:+.5f}, {c['hi']:+.5f}]")
for t, v in res['by_line'].items(): print(f"  {t}+: {v['mean']:+.5f} [{v['lo']:+.5f}, {v['hi']:+.5f}]")
