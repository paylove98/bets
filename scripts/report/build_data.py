"""Turn the 20,000-game simulations into report numbers. Market anchoring: the simulated games are re-weighted
(exponential tilting on each team's points) so the weighted average points match the market-implied team totals;
every other stat is re-weighted with the same weights, so box scores stay internally consistent."""
import json, numpy as np, pandas as pd
from scipy.optimize import minimize
BETS = '/home/claude/bets/data'
ST = pd.read_csv(f'{BETS}/raw/nfl/stats_player_week_2026.csv', low_memory=False); ST = ST[ST.season_type == 'REG']
GAMES = [dict(key='BUF@DEN', file='2026-12-25_BUF@DEN.npz', away='BUF', home='DEN', away_name='Buffalo Bills', home_name='Denver Broncos',
              when='Friday Dec 25, 4:30 PM ET', venue='Empower Field at Mile High (outdoors)', fav='BUF', spread=3.0, total=52.5, ml=(-177, 149),
              qb=('Josh Allen', 'Bo Nix')),
         dict(key='WAS@MIN', file='2026-12-26_WAS@MIN.npz', away='WAS', home='MIN', away_name='Washington Commanders', home_name='Minnesota Vikings',
              when='Saturday Dec 26, 8:00 PM ET', venue='U.S. Bank Stadium (dome)', fav='MIN', spread=7.0, total=42.5, ml=(260, -320),
              qb=('Jayden Daniels', 'Kirk Cousins'))]

def wq(x, w, q):
    o = np.argsort(x); x, w = x[o], w[o]; c = np.cumsum(w) / w.sum(); return float(np.interp(q, c, x))
def wmean(x, w): return float(np.sum(x * w) / w.sum())
def am(p):  # fair American odds
    p = min(max(p, 1e-4), 1 - 1e-4); return int(round(-100 * p / (1 - p))) if p >= 0.5 else int(round(100 * (1 - p) / p))
def fair_line(x, w):
    best = None
    for L in np.arange(np.floor(x.min()) + 0.5, np.ceil(x.max()) + 0.5, 1.0):
        po = wmean((x > L).astype(float), w); d = abs(po - 0.5)
        if best is None or d < best[0]: best = (d, L, po)
    return best[1], best[2]
def tilt(score, targets):
    s = score - score.mean(0)
    def f(l):
        e = s @ l; e -= e.max(); w = np.exp(e); w /= w.sum()
        return np.sum(((w[:, None] * score).sum(0) - targets) ** 2)
    l = minimize(f, np.zeros(2), method='Nelder-Mead', options=dict(xatol=1e-7, fatol=1e-10, maxiter=4000)).x
    e = s @ l; e -= e.max(); w = np.exp(e); w /= w.sum(); return w, l

def kicker(team):
    k = ST[(ST.team == team) & (ST.position == 'K')]
    col = 'fg_made' if 'fg_made' in k else None
    return k.groupby('player_display_name')[col].sum().idxmax() if col and len(k) else f'{team} kicker'

OUT = []
for G in GAMES:
    z = np.load(f"{BETS}/gamesims/{G['file']}"); names = json.loads(str(z['names'])); sc = z['score']; N = len(sc)
    fav_home = G['fav'] == G['home']; home_spread = G['spread'] if fav_home else -G['spread']   # expected home margin
    tgt = np.array([G['total'] / 2 - home_spread / 2, G['total'] / 2 + home_spread / 2])
    w_m, lam = tilt(sc, tgt); w_r = np.full(N, 1 / N); ess = 1 / np.sum(w_m ** 2)
    g = dict(meta={k: v for k, v in G.items() if k != 'file'}, n=N, ess=round(float(ess)), market_team_totals=[round(float(x), 2) for x in tgt], views={})
    for view, w in (('market', w_m), ('model', w_r)):
        V = {}; margin = sc[:, 1] - sc[:, 0]; tot = sc.sum(1)
        V['score'] = {side: dict(mean=wmean(sc[:, i], w), p10=wq(sc[:, i], w, .1), p50=wq(sc[:, i], w, .5), p90=wq(sc[:, i], w, .9)) for i, side in enumerate(('away', 'home'))}
        V['home_win'] = wmean((margin > 0).astype(float), w)
        fav_margin = margin if fav_home else -margin
        V['fav_cover'] = wmean((fav_margin > G['spread']).astype(float), w); V['push'] = wmean((fav_margin == G['spread']).astype(float), w)
        V['total_mean'] = wmean(tot, w); V['total_p10'] = wq(tot, w, .1); V['total_p90'] = wq(tot, w, .9)
        V['p_over'] = wmean((tot > G['total']).astype(float), w)
        L, po = fair_line(tot, w); V['fair_total'] = (L, po)
        L, po = fair_line(fav_margin.astype(float), w); V['fair_spread_fav'] = (L, po)
        V['team_totals'] = {side: fair_line(sc[:, i], w) for i, side in enumerate(('away', 'home'))}
        # exact scores
        keys = pd.Series([f'{int(a)}-{int(h)}' for a, h in sc]); es = pd.Series(w).groupby(keys).sum().sort_values(ascending=False).head(8)
        V['exact'] = [(k, float(v)) for k, v in es.items()]
        # margin buckets
        V['margin_buckets'] = {b: wmean(m.astype(float), w) for b, m in [('home by 15+', margin >= 15), ('home by 8-14', (margin >= 8) & (margin <= 14)), ('home by 1-7', (margin >= 1) & (margin <= 7)),
                                                                          ('away by 1-7', (margin <= -1) & (margin >= -7)), ('away by 8-14', (margin <= -8) & (margin >= -14)), ('away by 15+', margin <= -15)]}
        teams = {}
        for i, side in enumerate(('away', 'home')):
            t = G[side]; T = {k[3:]: z[k][:, i] for k in z.files if k.startswith('TS_')}
            st = lambda x: dict(mean=wmean(x, w), p10=wq(x, w, .1), p50=wq(x, w, .5), p90=wq(x, w, .9))
            team = dict(plays=st(T['plays']), first=st(T['first']), pass_net=st(T['pyd'] + T['sacky']), rush=st(T['rushyd'] + T['scry']),
                        yards=st(T['pyd'] + T['sacky'] + T['rushyd'] + T['scry']), turnovers=st(T['int'] + T['fum']), sacks_allowed=st(T['sack']),
                        top=st(T['top'] / 60), punts=st(T['punt']), fg=st(T['fg']), fga=st(T['fga']), td=st(T['td']))
            qbn = G['qb'][i]; P = f'P{i}'
            cn, tn = names[side]['car'], names[side]['tgt']
            car = {n: z[f'{P}_car'][:, j] for j, n in enumerate(cn)}; uyd = {n: z[f'{P}_uyd'][:, j] for j, n in enumerate(cn)}; utd = {n: z[f'{P}_utd'][:, j] for j, n in enumerate(cn)}
            tg = {n: z[f'{P}_tgt'][:, j] for j, n in enumerate(tn)}; rec = {n: z[f'{P}_rec'][:, j] for j, n in enumerate(tn)}
            ryd = {n: z[f'{P}_ryd'][:, j] for j, n in enumerate(tn)}; rtd = {n: z[f'{P}_rtd'][:, j] for j, n in enumerate(tn)}
            qb_car = car.get(qbn, 0) + T['scr']; qb_yd = uyd.get(qbn, 0) + T['scry']; qb_td = utd.get(qbn, 0)
            passing = dict(name=qbn, cmp=st(T['cmp']), att=st(T['att']), yds=st(T['pyd']), td=st(T['ptd']), int=st(T['int']), sacks=st(T['sack']),
                           rush_att=st(qb_car), rush_yds=st(qb_yd), rush_td=st(qb_td))
            rushing = []
            for n in cn:
                if n == qbn: continue
                if wmean(car[n], w) < 0.6: continue
                rushing.append(dict(name=n, car=st(car[n]), yds=st(uyd[n]), td=st(utd[n])))
            rushing.sort(key=lambda r: -r['car']['mean'])
            receiving = []
            for n in tn:
                if wmean(tg[n], w) < 1.5: continue
                receiving.append(dict(name=n, tgt=st(tg[n]), rec=st(rec[n]), yds=st(ryd[n]), td=st(rtd[n])))
            receiving.sort(key=lambda r: -r['yds']['mean'])
            # props
            props = []
            def add(player, mk, x):
                L, po = fair_line(x.astype(float), w); props.append(dict(player=player, market=mk, line=L, p_over=po, over=am(po), under=am(1 - po), mean=wmean(x, w)))
            add(qbn, 'Passing yards', T['pyd']); add(qbn, 'Completions', T['cmp']); add(qbn, 'Pass attempts', T['att'])
            for L in (1.5, 2.5):
                po = wmean((T['ptd'] > L).astype(float), w); props.append(dict(player=qbn, market='Passing TDs', line=L, p_over=po, over=am(po), under=am(1 - po), mean=wmean(T['ptd'], w)))
            add(qbn, 'Interceptions', T['int']); add(qbn, 'Rushing yards', qb_yd); add(qbn, 'Rush attempts', qb_car)
            for r in rushing[:3]:
                if r['car']['mean'] >= 5: add(r['name'], 'Rushing yards', uyd[r['name']]); add(r['name'], 'Rush attempts', car[r['name']])
            for r in receiving:
                if r['rec']['mean'] >= 2.0: add(r['name'], 'Receptions', rec[r['name']]); add(r['name'], 'Receiving yards', ryd[r['name']])
            tds = []
            allp = set(cn) | set(tn)
            for n in allp:
                x = (utd.get(n, 0) + rtd.get(n, 0)) if n != qbn else qb_td
                p = wmean((np.asarray(x) > 0).astype(float), w) if not np.isscalar(x) else 0
                if p >= 0.05: tds.append(dict(player=n, p=p, odds=am(p)))
            tds.sort(key=lambda r: -r['p'])
            # correlations for same-game pricing
            ser = {f'{qbn} pass yds': T['pyd'], f"{G[side]} points": sc[:, i]}
            if receiving: ser[f"{receiving[0]['name']} rec yds"] = ryd[receiving[0]['name']]
            if rushing: ser[f"{rushing[0]['name']} rush yds"] = uyd[rushing[0]['name']]
            teams[side] = dict(team=team, passing=passing, rushing=rushing, receiving=receiving, props=props, tds=tds, kicker=kicker(t), series=list(ser))
            teams[side]['_ser'] = ser
        # correlation matrix (weighted) across both teams' key series + total
        ser = {**teams['away'].pop('_ser'), **teams['home'].pop('_ser'), 'Total points': tot.astype(float)}
        X = np.column_stack([np.asarray(v, float) for v in ser.values()]); mu = (X * w[:, None]).sum(0); C = ((X - mu).T * w) @ (X - mu); d = np.sqrt(np.diag(C))
        V['corr'] = dict(labels=list(ser), m=(C / np.outer(d, d)).round(2).tolist())
        V['teams'] = teams; g['views'][view] = V
    OUT.append(g)
json.dump(OUT, open('/home/claude/report/data.json', 'w'), default=float, indent=1)
for g in OUT:
    print(g['meta']['key'], 'ESS', g['ess'], 'targets', g['market_team_totals'])
    for v in ('model', 'market'):
        V = g['views'][v]; print(' ', v, 'score %.1f-%.1f' % (V['score']['away']['mean'], V['score']['home']['mean']), 'home win %.3f' % V['home_win'], 'fav cover %.3f push %.3f' % (V['fav_cover'], V['push']), 'total %.1f p_over %.3f' % (V['total_mean'], V['p_over']), 'fair total', V['fair_total'], 'fair spread', V['fair_spread_fav'])
