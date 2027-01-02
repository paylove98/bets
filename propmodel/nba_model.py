"""NBA player-prop model (v6, rebuilt Dec 18 2026 after a workspace reset).
Projection: minutes (recency-weighted, lineup redistribution) x per-minute rates (recency-weighted, shrunk)
x opponent allowance x pace; usage bump when scorers are out. Probabilities by simulation with a shared minutes shock
and negative-binomial counts. Real box scores only."""
import numpy as np, pandas as pd, re

norm = lambda s: re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', str(s).lower()))
P = dict(decay=0.95, min_decay=0.80, k_rate=80.0, k_opp=15.0, absorb=0.8, cap=40.0, usage=0.5,
         r_pts=14.0, r_reb=9.0, r_ast=7.0, min_sd=0.13, b2b=0.97, recent_games=3,
         use_opp=True, use_pace=True, use_usage=True, use_blowout=True, blowout_k=0.008,
         game_sd=0.10, team_sd=0.10,
         k_prior=150.0,      # Dec 31: shrink rates toward the player's OWN last-season rate (150 minutes of weight); rookies keep the league prior.
                             # Chosen on 2025-26 from (60, 150, 400); held-out 2026-27 after the correction layer: -0.0024 log loss [-0.0032, -0.0015], 403 games
         role_min=False,     # Dec 31 test, NOT kept: minutes from games in tonight's role (no better on either season)
         min_prior=0.0,      # Jan 2 test: >0 blends last season's minutes per game into base minutes (pseudo-games) for players with few games
         home_adv=0.0,       # Jan 2 test: >0 home players x(1+h) points, x(1+2h/3) reb/ast; away the reverse
         pos_opp=0.0)        # Jan 2 test: >0 redistributes the opponent factor by position group (guards/forwards/centres), k = pseudo-games
PRIOR = {}   # key -> last-season per-minute rates, set by set_prior(); empty = league prior for everyone
ARRIVALS = {}   # new team -> [(key, old team)]: traded players with no games for the new team yet (data/roster_moves.json)

def set_prior(prev_box):
    """Last-season per-minute rates for each player, shrunk toward the positional league rate (k_rate minutes)."""
    h = prev_box[prev_box.minutes > 0]
    if 'season_type' in h: h = h[h.season_type == 2]
    lg = {s: h[s].sum() / h.minutes.sum() for s in ['points', 'rebounds', 'assists']}
    PRIOR.clear()
    for key, g in h.groupby('key'):
        m = float(g.minutes.sum())
        PRIOR[key] = {s: (float(g[s].sum()) + P['k_rate'] * lg[s] * pos_mult(g, s)) / (m + P['k_rate']) for s in lg}
        PRIOR[key]['mpg'] = m / len(g)

GROUP = {'PG': 'G', 'SG': 'G', 'G': 'G', 'SF': 'F', 'PF': 'F', 'F': 'F', 'GF': 'F', 'C': 'C', 'FC': 'C', 'CF': 'C'}
_POS_CACHE = {}

def pos_tables(b, asof):
    """For each defence: how the production it allows is split across guards/forwards/centres, relative to the league
    split, shrunk to 1 with P['pos_opp'] pseudo-games. Multiplies the team-level opponent factor (team totals unchanged)."""
    ck = (asof, P['pos_opp'], len(b))
    if ck in _POS_CACHE: return _POS_CACHE[ck]
    h = b[(b.game_date < asof) & (b.minutes > 0)].copy()
    h['grp'] = h.athlete_position_abbreviation.map(GROUP).fillna('F')
    h['defense'] = h.opponent_team_abbreviation
    S = ['points', 'rebounds', 'assists']
    tot = h.groupby('defense')[S].sum(); grp = h.groupby(['defense', 'grp'])[S].sum(); ng = h.groupby('defense').game_id.nunique()
    lg = h.groupby('grp')[S].sum() / h[S].sum()
    out = {}
    for (d, gname), r in grp.iterrows():
        w = ng[d] / (ng[d] + P['pos_opp'])
        out[(d, gname)] = {k: 1 + w * ((r[c] / tot.loc[d, c]) / lg.loc[gname, c] - 1) for k, c in zip(['pts', 'reb', 'ast'], S)}
    if len(_POS_CACHE) > 400: _POS_CACHE.clear()
    _POS_CACHE[ck] = out
    return out
   # Dec 23 backtest: shared game factors 0.10 and absorb 0.8 beat the old model in both seasons

def load(box_path, team_path):
    b = pd.read_csv(box_path, low_memory=False)
    t = pd.read_csv(team_path, low_memory=False)
    b = b[b.minutes.notna() & (b.minutes > 0)].copy()
    b['team'] = b.team_abbreviation; b['opp'] = b.opponent_team_abbreviation
    b['key'] = b.athlete_display_name.map(norm)
    t['poss'] = t.field_goals_attempted - t.offensive_rebounds + t.turnovers + 0.44 * t.free_throws_attempted
    return b, t

def team_tables(t):
    """Per team: pace, and allowance factors for pts/reb/ast (opponent stats vs league)."""
    o = t[['game_id', 'team_abbreviation', 'team_score', 'total_rebounds', 'assists', 'poss']].rename(
        columns={'team_abbreviation': 'opp', 'team_score': 'opp_pts', 'total_rebounds': 'opp_reb', 'assists': 'opp_ast', 'poss': 'opp_poss'})
    m = t.merge(o, on='game_id'); m = m[m.team_abbreviation != m.opp]
    m['pace'] = (m.poss + m.opp_poss) / 2
    g = m.groupby('team_abbreviation').agg(n=('game_id', 'count'), pace=('pace', 'mean'),
        a_pts=('opp_pts', 'sum'), a_reb=('opp_reb', 'sum'), a_ast=('opp_ast', 'sum'), a_poss=('opp_poss', 'sum'))
    lg_pace = m.pace.mean()
    L = {s: m[f'opp_{s}'].sum() / m.opp_poss.sum() for s in ['pts', 'reb', 'ast']}
    out = {}
    for tm, r in g.iterrows():
        w = r.n / (r.n + P['k_opp'])
        f = {s: 1 + w * ((r[f'a_{s}'] / r.a_poss) / L[s] - 1) for s in ['pts', 'reb', 'ast']}
        f['pace'] = 1 + w * (r.pace / lg_pace - 1)
        out[tm] = f
    return out

def player_base(b, team, asof):
    """Recency-weighted minutes and per-minute rates for players of `team` from games before `asof`."""
    h = b[(b.game_date < asof)]
    tg = h[h.team == team].sort_values('game_date')
    gids = tg.drop_duplicates('game_id').game_id.tolist()[::-1]  # most recent first
    rec = set(gids[:P['recent_games']])
    lg = {s: h[s].sum() / h.minutes.sum() for s in ['points', 'rebounds', 'assists']}
    rows = []
    for key, g in tg.groupby('key'):
        g = g.sort_values('game_date', ascending=False)
        k = np.arange(len(g))
        wm = P['min_decay'] ** k; wr = P['decay'] ** k
        mins = float((wm * g.minutes).sum() / wm.sum())
        # team games missed lately pull minutes expectation only via the lineup step, not here
        totm = float((wr * g.minutes).sum())
        rate = {}
        for s in ['points', 'rebounds', 'assists']:
            obs = float((wr * g[s]).sum())
            # positional prior: player's own season rate shrunk to league
            if P['k_prior'] > 0 and key in PRIOR:
                rate[s] = (obs + P['k_prior'] * PRIOR[key][s]) / (totm + P['k_prior'])
            else:
                rate[s] = (obs + P['k_rate'] * lg[s] * pos_mult(g, s)) / (totm + P['k_rate'])
        st = g.starter == True; role = {}
        for lab, msk in (('start', st), ('bench', ~st)):
            gm = g[msk]; w = P['min_decay'] ** np.arange(len(gm))
            role[f'{lab}_min'] = float((w * gm.minutes).sum() / w.sum()) if len(gm) else np.nan; role[f'n_{lab}'] = int(len(gm))
        rows.append(dict(**role, key=key, name=g.athlete_display_name.iloc[0], team=team, pos=g.athlete_position_abbreviation.iloc[0],
                         base_min=mins, gp=len(g), recent=bool(set(g.game_id) & rec), last=g.game_date.iloc[0],
                         starter_rate=float(g.starter.head(5).mean()), **{f'r_{s}': v for s, v in rate.items()}))
    return pd.DataFrame(rows)

def pos_mult(g, s):
    p = str(g.athlete_position_abbreviation.iloc[0])
    return {'points': {'G': 1.0, 'F': 0.97, 'C': 0.95}, 'rebounds': {'G': 0.65, 'F': 1.05, 'C': 1.55},
            'assists': {'G': 1.55, 'F': 0.8, 'C': 0.7}}[s].get(p[:1] if p else 'F', 1.0)

def project_team(b, team, opp, asof, tabs, out=(), active=None, starters=(), b2b=False, spread=None, home=None):
    """out: names ruled out; active: if given, the exact set of names who play (backtest); starters: confirmed starters."""
    d = player_base(b, team, asof)
    for k, frm in ARRIVALS.get(team, []):   # a traded player's rates and minutes come from his old team until he plays for the new one
        if d.empty or k not in set(d.key):
            x = player_base(b, frm, asof); x = x[x.key == k].copy()
            if len(x): x['team'] = team; x['recent'] = True; d = pd.concat([d, x], ignore_index=True)
    if d.empty: return d
    outk = {norm(n) for n in out}; stk = {norm(n) for n in starters}
    if active is not None:
        ak = {norm(n) for n in active}
        d['plays'] = d.key.isin(ak)
    else:
        d['plays'] = (d.recent | d.key.isin(stk)) & ~d.key.isin(outk)
    # full-strength reference (rotation that has been playing lately) for the usage bump
    ref = d[d.recent & (d.base_min >= 8)]
    ref_pts = float((ref.base_min * ref.r_points).sum())
    a = d[d.plays].copy()
    if P['role_min'] and len(stk) >= 5:
        # starting tonight: his minutes when he starts (if he has 2+ starts), else the old 24-minute floor
        m1 = a.key.isin(stk) & (a.n_start >= 2)
        a.loc[m1, 'base_min'] = a.loc[m1, 'start_min']
        # a regular starter coming off the bench tonight: his bench minutes (2+ bench games), else 80% of his usual
        reg = ~a.key.isin(stk) & (a.starter_rate >= 0.6)
        a.loc[reg & (a.n_bench >= 2), 'base_min'] = a.loc[reg & (a.n_bench >= 2), 'bench_min']
        a.loc[reg & (a.n_bench < 2), 'base_min'] *= 0.8
    a.loc[a.key.isin(stk), 'base_min'] = np.maximum(a.loc[a.key.isin(stk), 'base_min'], 24.0)
    resid = 240.0 - a.base_min.sum()
    if resid > 0:
        w = a.base_min.clip(lower=0) ** 1.5; w = w / w.sum()
        a['min'] = np.minimum(a.base_min + P['absorb'] * resid * w, P['cap'])
    else:
        a['min'] = a.base_min * (240.0 / a.base_min.sum()) ** 0.6
    if P['min_prior'] > 0 and PRIOR:
        pm = a.key.map(lambda k: PRIOR.get(k, {}).get('mpg', np.nan)); m = pm.notna() & (a.gp < 15)
        K = P['min_prior']
        a.loc[m, 'min'] = np.minimum((a.loc[m, 'gp'] * a.loc[m, 'min'] + K * pm[m]) / (a.loc[m, 'gp'] + K), P['cap'])
    if b2b: a['min'] *= P['b2b']
    if spread is not None and P['use_blowout']:
        st_mask = a.key.isin(stk)
        a.loc[st_mask, 'min'] *= 1 - P['blowout_k'] * max(0, abs(spread) - 6)
    cur_pts = float((a['min'] * a.r_points).sum())
    bump = (ref_pts / cur_pts) if cur_pts > 0 else 1.0
    bump = 1 + P['usage'] * (np.clip(bump, 0.85, 1.35) - 1) if P['use_usage'] else 1.0
    f = tabs.get(opp, {'pts': 1, 'reb': 1, 'ast': 1, 'pace': 1}) if P['use_opp'] else {'pts': 1, 'reb': 1, 'ast': 1, 'pace': 1}
    fp = tabs.get(team, {'pace': 1})['pace']
    pace = (tabs.get(opp, {'pace': 1})['pace'] + fp) / 2 if P['use_pace'] else 1.0
    a['mu_pts'] = a['min'] * a.r_points * f['pts'] * pace * bump
    a['mu_reb'] = a['min'] * a.r_rebounds * f['reb'] * pace
    a['mu_ast'] = a['min'] * a.r_assists * f['ast'] * pace * (1 + 0.5 * (bump - 1))
    if P['pos_opp'] > 0 and P['use_opp']:
        pt = pos_tables(b, asof); grp = a.pos.map(GROUP).fillna('F')
        for st in ('pts', 'reb', 'ast'):
            a[f'mu_{st}'] = a[f'mu_{st}'] * np.array([pt.get((opp, g_), {}).get(st, 1.0) for g_ in grp])
    if P['home_adv'] > 0 and home is not None:
        sg = 1 if home else -1; h = P['home_adv']
        a['mu_pts'] *= 1 + sg * h; a['mu_reb'] *= 1 + sg * h * 2 / 3; a['mu_ast'] *= 1 + sg * h * 2 / 3
    a['opp'] = opp
    return a

def nb(rng, mu, r, size):
    lam = rng.gamma(r, mu / r, size=size)
    return rng.poisson(lam)

def sim_probs(a, n=20000, seed=7):
    rng = np.random.default_rng(seed); res = []
    for _, x in a.iterrows():
        m = np.clip(rng.normal(1, P['min_sd'], n), 0.3, 1.5)
        pts = nb(rng, max(x.mu_pts, 0.05) * m, P['r_pts'], n)
        reb = nb(rng, max(x.mu_reb, 0.05) * m, P['r_reb'], n)
        ast = nb(rng, max(x.mu_ast, 0.05) * m, P['r_ast'], n)
        dd = ((pts >= 10).astype(int) + (reb >= 10) + (ast >= 10)) >= 2
        r = dict(key=x.key)
        for t in range(5, 51): r[f'pts{t}'] = (pts >= t).mean()
        for t in range(2, 21): r[f'reb{t}'] = (reb >= t).mean()
        for t in range(2, 16): r[f'ast{t}'] = (ast >= t).mean()
        r['dd'] = dd.mean(); r['td'] = (((pts >= 10).astype(int) + (reb >= 10) + (ast >= 10)) >= 3).mean()
        res.append(r)
    return a.merge(pd.DataFrame(res), on='key')


def sim_game(a, n=20000, seed=7, pts_th=range(5, 51), reb_th=range(2, 21), ast_th=range(2, 16)):
    """Simulate every player in one game together. Each simulated game draws one pace factor shared by
    both teams (sd game_sd) and one scoring factor per team (sd team_sd), so teammates' and opponents'
    stats move together; marginal probabilities stay close to sim_probs when the sds are small."""
    rng = np.random.default_rng(seed); k = len(a)
    g = np.clip(rng.normal(1, P['game_sd'], n), 0.7, 1.3)
    teams = list(dict.fromkeys(a.team)); tf = {t: np.clip(rng.normal(1, P['team_sd'], n), 0.7, 1.3) for t in teams}
    T = np.stack([tf[t] for t in a.team])                       # players x n
    m = np.clip(rng.normal(1, P['min_sd'], (k, n)), 0.3, 1.5)
    def nb(mu, r, extra):
        return rng.poisson(rng.gamma(r, (np.maximum(mu, 0.05)[:, None] * m * extra) / r))
    pts = nb(a.mu_pts.values, P['r_pts'], g[None, :] * T)
    reb = nb(a.mu_reb.values, P['r_reb'], g[None, :])
    ast = nb(a.mu_ast.values, P['r_ast'], g[None, :] * np.sqrt(T))
    out = {'key': a.key.values}
    for t in pts_th: out[f'pts{t}'] = (pts >= t).mean(1)
    for t in reb_th: out[f'reb{t}'] = (reb >= t).mean(1)
    for t in ast_th: out[f'ast{t}'] = (ast >= t).mean(1)
    dd = ((pts >= 10).astype(int) + (reb >= 10) + (ast >= 10)) >= 2
    out['dd'] = dd.mean(1); out['td'] = (((pts >= 10).astype(int) + (reb >= 10) + (ast >= 10)) >= 3).mean(1)
    return pd.DataFrame(out), dict(pts=pts, reb=reb, ast=ast)
