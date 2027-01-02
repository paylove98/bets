"""Walk-forward backtest for the NBA model. Each night is predicted using only games before it, with the
players who actually played (a stand-in for the lineup lock), then scored on standard prop lines.
Feature rule: a feature stays only if turning it off makes held-out log loss worse."""
import numpy as np, pandas as pd
from . import nba_model as M
from .market import log_loss, brier

LINES = [('pts', 'points', 15), ('pts', 'points', 20), ('pts', 'points', 25), ('reb', 'rebounds', 8), ('reb', 'rebounds', 10),
         ('ast', 'assists', 5), ('ast', 'assists', 7), ('dd', None, None)]


def sim_fast(a, n=3000, seed=7):
    """Vectorised simulation for the lines above, with the shared game/team factors of nba_model.sim_game."""
    rng = np.random.default_rng(seed); k = len(a)
    g = np.clip(rng.normal(1, M.P['game_sd'], n), 0.7, 1.3)
    teams = list(dict.fromkeys(a.team)); tf = {t: np.clip(rng.normal(1, M.P['team_sd'], n), 0.7, 1.3) for t in teams}
    T = np.stack([tf[t] for t in a.team])
    m = np.clip(rng.normal(1, M.P['min_sd'], (k, n)), 0.3, 1.5) * g[None, :]
    def nb(mu, r):
        return rng.poisson(rng.gamma(r, (np.maximum(mu, 0.05)[:, None] * m) / r))
    pts = nb(a.mu_pts.values * 1.0, M.P['r_pts']) if M.P['team_sd'] == 0 else rng.poisson(rng.gamma(M.P['r_pts'], (np.maximum(a.mu_pts.values, 0.05)[:, None] * m * T) / M.P['r_pts']))
    reb, ast = nb(a.mu_reb.values, M.P['r_reb']), nb(a.mu_ast.values, M.P['r_ast'])
    out = {}
    for s, _, t in LINES:
        if s == 'dd':
            out['dd'] = (((pts >= 10).astype(int) + (reb >= 10) + (ast >= 10)) >= 2).mean(1)
        else:
            out[f'{s}{t}'] = ({'pts': pts, 'reb': reb, 'ast': ast}[s] >= t).mean(1)
    return pd.DataFrame(out, index=a.index)


def run(b, t, start, end, settings=None, n=3000):
    old = dict(M.P); M.P.update(settings or {})
    try:
        dates = sorted(d for d in b.game_date.unique() if start <= d <= end)
        rows = []
        for d in dates:
            tabs = M.team_tables(t[t.game_date < d]); day = b[b.game_date == d]
            prev = (pd.Timestamp(d) - pd.Timedelta(days=1)).strftime('%Y-%m-%d'); pp = set(b[b.game_date == prev].team)
            for gid, g in day.groupby('game_id'):
                teams = g.team.unique()
                if len(teams) != 2: continue
                both = []
                for tm in teams:
                    opp = [x for x in teams if x != tm][0]; act = g[g.team == tm]
                    a = M.project_team(b, tm, opp, d, tabs, active=act.athlete_display_name.tolist(),
                                       starters=act[act.starter == True].athlete_display_name.tolist(), b2b=tm in pp,
                                       home=(act.home_away.iloc[0] == 'home') if 'home_away' in act else None)
                    if a.empty: continue
                    both.append(a.merge(act[['key', 'points', 'rebounds', 'assists', 'minutes']].rename(columns={'minutes': 'act_min'}), on='key'))
                if not both: continue
                a = pd.concat(both, ignore_index=True); a = a.join(sim_fast(a, n=n)); a['date'] = d; rows.append(a)
        return pd.concat(rows, ignore_index=True)
    finally:
        M.P.clear(); M.P.update(old)


def baseline_probs(b, R, k=10):
    """Naive benchmark: each player's own hit rate on the line in his earlier games, shrunk to the league
    rate with k pseudo-games. The model must beat this to be worth anything."""
    h = b[b.minutes.notna() & (b.minutes > 0)].sort_values('game_date').copy()
    ind = {}
    for s_, col, t in LINES:
        name = 'dd' if s_ == 'dd' else f'{s_}{t}'
        h[name] = (((h.points >= 10).astype(int) + (h.rebounds >= 10) + (h.assists >= 10)) >= 2).astype(int) if s_ == 'dd' else (h[col] >= t).astype(int)
        ind[name] = h[name].mean()
    g = h.groupby('key')
    out = h[['key', 'game_date']].copy()
    n_prev = g.cumcount()
    for name, lg in ind.items():
        prev = g[name].cumsum() - h[name]
        out['base_' + name] = (prev + k * lg) / (n_prev + k)
    out = out.rename(columns={'game_date': 'date'}).drop_duplicates(['key', 'date'])
    return R.merge(out, on=['key', 'date'], how='left')


def score(R, min_minutes=0):
    q = R[R.act_min >= min_minutes]
    res = {}
    for s, col, t in LINES:
        if s == 'dd':
            y = ((q.points >= 10).astype(int) + (q.rebounds >= 10) + (q.assists >= 10) >= 2).astype(int); p = q.dd; name = 'dd'
        else:
            y = (q[col] >= t).astype(int); p = q[f'{s}{t}']; name = f'{s}{t}'
        res[name] = dict(logloss=log_loss(p, y), flat=log_loss(np.full(len(y), y.mean()), y), brier=brier(p, y),
                         pred=float(p.mean()), actual=float(y.mean()))
        if 'base_' + name in q: res[name]['player_history'] = log_loss(q['base_' + name], y)
    res['_total_logloss'] = float(np.mean([v['logloss'] for k, v in res.items() if not k.startswith('_')]))
    res['_pts_mae'] = float((q.mu_pts - q.points).abs().mean()); res['_reb_mae'] = float((q.mu_reb - q.rebounds).abs().mean())
    res['_ast_mae'] = float((q.mu_ast - q.assists).abs().mean()); res['_nights'] = int(q.date.nunique()); res['_players'] = int(len(q))
    return res
