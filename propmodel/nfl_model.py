"""NFL v7 props model (rebuilt Dec 20 after the workspace reset; v1.9 lost).
Per-team simulation with correlated volume: team targets/carries from recent volume + game script (spread/total),
player shares by recency-weighted share (Dirichlet), catches Binomial, yards gamma per catch/carry,
TDs from implied team points split by red-zone shares. Real stats only (nflverse)."""
import numpy as np, pandas as pd, re
norm = lambda s: re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', str(s).lower()))
P = dict(dec=0.80, k_share=25.0, k_cr=30.0, k_ypr=25.0, k_ypc=60.0, k_opp=6.0, tgt_sd=6.5, car_sd=5.0,
         conc_t=30.0, conc_c=18.0, rec_shape=1.5, rush_k=0.35, spread_t=-0.30, spread_c=0.45, td_per_pt=0.105, share_total=0.97, renorm=True, rb_carries=False,
         script_t=3.0, script_c=2.5,
         snap_g=0.0,     # Jan 2 test: >0 scales target/carry shares by (last snap share / recent average)^g (nflverse snap counts)
         adot_g=0.0,     # Jan 2 test: >0 yards-per-catch prior = position prior x (player aDOT / position aDOT)^g
         pos_opp_t=0.0)  # Jan 2 test: >0 target shares x what the opponent allows to that position (k = pseudo-games)
SNAPS = {}   # (team, week, key) -> offense snap share; set by set_snaps()

def set_snaps(snap_csv):
    s = pd.read_csv(snap_csv); s = s[s.game_type == 'REG']
    SNAPS.clear(); SNAPS.update({(t, int(w), norm(n)): float(p) for t, w, n, p in zip(s.team, s.week, s.player, s.offense_pct)})
CR0 = {'WR': .63, 'TE': .72, 'RB': .78, 'FB': .75, 'QB': .6}
YPR0 = {'WR': 12.5, 'TE': 10.2, 'RB': 7.6, 'FB': 7.0, 'QB': 8.0}

def load(paths):
    f = pd.read_csv(paths['week'], low_memory=False)
    f = f[f.season_type == 'REG'].copy(); f['key'] = f.player_display_name.map(norm)
    pbp = pd.read_parquet(paths['pbp'], columns=['game_id', 'week', 'posteam', 'defteam', 'yardline_100', 'play_type',
                          'receiver_player_name', 'receiver_player_id', 'rusher_player_id', 'pass_attempt', 'rush_attempt', 'two_point_attempt', 'air_yards'])
    return f, pbp

def team_week(f):
    t = f.groupby(['team', 'week', 'opponent_team']).agg(tgt=('targets', 'sum'), rec=('receptions', 'sum'), ryd=('receiving_yards', 'sum'),
        car=('carries', 'sum'), rush=('rushing_yards', 'sum'), ptd=('receiving_tds', 'sum'), rtd=('rushing_tds', 'sum')).reset_index()
    return t

def wmean(x, w): return float((x * w).sum() / w.sum()) if w.sum() > 0 else np.nan

def team_inputs(f, tw, team, opp, before_week):
    h = tw[(tw.team == team) & (tw.week < before_week)].sort_values('week', ascending=False)
    w = P['dec'] ** np.arange(len(h))
    o = tw[(tw.opponent_team == opp) & (tw.week < before_week)]  # what opp allowed
    L = tw[tw.week < before_week]
    lg = dict(tgt=L.tgt.mean(), car=L.car.mean(), cr=L.rec.sum() / L.tgt.sum(), ypr=L.ryd.sum() / L.rec.sum(), ypc=L.rush.sum() / L.car.sum())
    n = len(o); s = n / (n + P['k_opp'])
    fac = dict(tgt=1 + s * (o.tgt.mean() / lg['tgt'] - 1), car=1 + s * (o.car.mean() / lg['car'] - 1),
               cr=1 + s * ((o.rec.sum() / o.tgt.sum()) / lg['cr'] - 1), ypr=1 + s * ((o.ryd.sum() / o.rec.sum()) / lg['ypr'] - 1),
               ypc=1 + s * ((o.rush.sum() / o.car.sum()) / lg['ypc'] - 1))
    ptd_share = h.ptd.sum() / max(1, (h.ptd.sum() + h.rtd.sum()))
    fac_pos = {}
    if P['pos_opp_t'] > 0:
        x = f[(f.week < before_week) & f.position.isin(['WR', 'TE', 'RB'])]
        lgs = x.groupby('position').targets.sum() / x.targets.sum()
        xo = x[x.opponent_team == opp]; ngm = xo.week.nunique(); sw = ngm / (ngm + P['pos_opp_t'])
        if len(xo) and xo.targets.sum() > 0:
            os_ = xo.groupby('position').targets.sum() / xo.targets.sum()
            fac_pos = {pp: 1 + sw * (float(os_.get(pp, 0)) / float(lgs[pp]) - 1) for pp in lgs.index}
    return dict(tgt=wmean(h.tgt, w), car=wmean(h.car, w), fac=fac, ptd_share=ptd_share, lg=lg, fac_pos=fac_pos)

def player_table(f, pbp, team, before_week, out_keys):
    h = f[(f.team == team) & (f.week < before_week)]
    tws = h.groupby('week').agg(T=('targets', 'sum'), C=('carries', 'sum'))
    weeks = sorted(tws.index, reverse=True); recent = set(weeks[:3])
    rz = pbp[(pbp.posteam == team) & (pbp.week < before_week) & (pbp.yardline_100 <= 20) & (pbp.two_point_attempt != 1)]
    rz_t = rz[rz.pass_attempt == 1].groupby('receiver_player_id').size(); rz_c = rz[rz.rush_attempt == 1].groupby('rusher_player_id').size()
    rzT = max(1, int((rz.pass_attempt == 1).sum())); rzC = max(1, int((rz.rush_attempt == 1).sum()))
    adot, adot_pos = {}, {}
    if P['adot_g'] > 0 and 'air_yards' in pbp:
        pa = pbp[(pbp.week < before_week) & (pbp.pass_attempt == 1) & pbp.receiver_player_id.notna() & pbp.air_yards.notna() & (pbp.two_point_attempt != 1)]
        posmap = f.drop_duplicates('player_id').set_index('player_id').position
        pa = pa.assign(pos=pa.receiver_player_id.map(posmap))
        adot_pos = pa.groupby('pos').air_yards.mean().to_dict()
        mine = pa[pa.posteam == team].groupby('receiver_player_id').air_yards.agg(['sum', 'size'])
        adot = {i: (r['sum'], r['size']) for i, r in mine.iterrows()}
    rows = []
    for (pid, key), g in h.groupby(['player_id', 'key']):
        pos = g.position.iloc[0]
        if pos not in ('WR', 'TE', 'RB', 'FB', 'QB'): continue
        g = g.sort_values('week', ascending=False)
        wk = g.week.values; w = P['dec'] ** np.array([weeks.index(x) for x in wk])
        T = tws.loc[wk, 'T'].values; C = tws.loc[wk, 'C'].values
        tgt = (w * g.targets.fillna(0).values).sum(); car = (w * g.carries.fillna(0).values).sum()
        sh_t = (tgt + P['k_share'] * 0.02) / ((w * T).sum() + P['k_share'])
        sh_c = (car + P['k_share'] * 0.02) / ((w * C).sum() + P['k_share'])
        R = g.receptions.fillna(0).sum(); Tt = g.targets.fillna(0).sum(); Y = g.receiving_yards.fillna(0).sum()
        cr = (R + P['k_cr'] * CR0.get(pos, .65)) / (Tt + P['k_cr'])
        y0 = YPR0.get(pos, 10)
        if P['adot_g'] > 0 and pos in adot_pos and adot_pos[pos] > 0:
            sA, nA = adot.get(pid, (0.0, 0)); ad = (sA + 30 * adot_pos[pos]) / (nA + 30)
            y0 = y0 * float(np.clip(ad / adot_pos[pos], 0.4, 2.5)) ** P['adot_g']
        ypr = (Y + P['k_ypr'] * y0) / (R + P['k_ypr'])
        Cc = g.carries.fillna(0).sum(); RY = g.rushing_yards.fillna(0).sum()
        ypc = (RY + P['k_ypc'] * 4.2) / (Cc + P['k_ypc'])
        if P['snap_g'] > 0 and SNAPS:
            sv = [(i, SNAPS[(team, int(x), key)]) for i, x in enumerate(weeks) if (team, int(x), key) in SNAPS]
            if len(sv) >= 3:
                ws = P['dec'] ** np.array([i for i, _ in sv]); vv = np.array([v for _, v in sv]); s_ew = float((ws * vv).sum() / ws.sum())
                if s_ew >= 0.10:
                    fs = float(np.clip((vv[0] / s_ew) ** P['snap_g'], 0.67, 1.5)); sh_t *= fs; sh_c *= fs
        n_rz = len(set(wk))
        rows.append(dict(pid=pid, key=key, name=g.player_display_name.iloc[0], team=team, pos=pos, sh_t=sh_t, sh_c=sh_c, cr=cr, ypr=ypr, ypc=ypc,
                         rz_t=(rz_t.get(pid, 0) + 1) / (rzT + 10), rz_c=(rz_c.get(pid, 0) + 0.5) / (rzC + 10),
                         recent=bool(set(wk) & recent), last=int(wk[0]), gp=len(g), out=key in out_keys))
    return pd.DataFrame(rows)

def simulate(pl, ti, spread_for, implied_pts, n=20000, seed=11, qb_backup=False, script=None, side=0):
    """pl: active players of one team; spread_for: points the team is favoured by (negative = underdog)."""
    rng = np.random.default_rng(seed)
    fac = ti['fac']
    mu_t = ti['tgt'] * fac['tgt'] ** 0.5 + P['spread_t'] * spread_for
    mu_c = ti['car'] * fac['car'] ** 0.5 + P['spread_c'] * spread_for
    # whole-game link: `script` is one standard-normal draw per simulated game shared by both teams
    # (positive = this side is winning: fewer targets, more carries); total spread of volume is unchanged
    if script is not None and side != 0:
        kt, kc = P['script_t'], P['script_c']
        Tn = np.maximum(12, np.round(mu_t - side * kt * script + rng.normal(0, np.sqrt(max(P['tgt_sd'] ** 2 - kt ** 2, 1)), n))).astype(int)
        Cn = np.maximum(8, np.round(mu_c + side * kc * script + rng.normal(0, np.sqrt(max(P['car_sd'] ** 2 - kc ** 2, 1)), n))).astype(int)
    else:
        Tn = np.maximum(12, np.round(rng.normal(mu_t, P['tgt_sd'], n))).astype(int)
        Cn = np.maximum(8, np.round(rng.normal(mu_c, P['car_sd'], n))).astype(int)
    st = pl.sh_t.values.copy(); sc = pl.sh_c.values.copy()
    if P['pos_opp_t'] > 0 and ti.get('fac_pos') and 'pos' in pl:
        st = st * pl.pos.map(ti['fac_pos']).fillna(1.0).values
    # renormalise the active players' shares (an injured starter's share goes to the players who are left;
    # before Dec 23 2026 it went to an unallocated 'other' bucket, which made projections run low)
    if P['renorm']:
        st = st / st.sum() * P['share_total']
        rb = pl.pos.isin(['RB', 'FB']).values if 'pos' in pl else np.zeros(len(pl), bool)
        if P['rb_carries'] and rb.any():
            # Dec 24: a missing back's carries go to the running backs who are left, not spread across
            # receivers and tight ends in proportion to their occasional carries
            keep = min(sc[~rb].sum(), 0.15); sc[~rb] = sc[~rb] * (keep / sc[~rb].sum() if sc[~rb].sum() > 0 else 0)
            sc[rb] = (sc[rb] / sc[rb].sum() if sc[rb].sum() > 0 else np.full(rb.sum(), 1 / rb.sum())) * (P['share_total'] - keep)
        else:
            sc = sc / sc.sum() * P['share_total']
    else:   # pre-Dec 23 behaviour, kept for the backtest comparison
        st = st if st.sum() < 0.97 else st / st.sum() * 0.99; sc = sc if sc.sum() < 0.97 else sc / sc.sum() * 0.99
    # Dirichlet shares with an "other" bucket
    at = np.append(st, 1 - st.sum()) * P['conc_t']; ac = np.append(sc, max(1 - sc.sum(), 1e-3)) * P['conc_c']
    Sh_t = rng.dirichlet(np.maximum(at, 1e-3), n)[:, :-1]; Sh_c = rng.dirichlet(np.maximum(ac, 1e-3), n)[:, :-1]
    tg = rng.binomial(Tn[:, None], np.clip(Sh_t, 0, 1)); ca = rng.binomial(Cn[:, None], np.clip(Sh_c, 0, 1))
    qf = (0.96, 0.94) if qb_backup else (1, 1)
    cr = np.clip(pl.cr.values * fac['cr'] ** 0.5 * qf[0], 0.2, 0.95)
    rec = rng.binomial(tg, cr)
    ypr = pl.ypr.values * fac['ypr'] ** 0.5 * qf[1]
    yds = rng.gamma(np.maximum(rec, 1e-9) * P['rec_shape'], ypr / P['rec_shape']) * (rec > 0)
    ypc = pl.ypc.values * fac['ypc'] ** 0.5
    k = np.maximum(ca * P['rush_k'], 1e-9)
    ryd = rng.gamma(k, ypc / P['rush_k']) * (ca > 0) - rng.binomial(ca, 0.12) * 1.5
    # TDs
    tds = implied_pts * P['td_per_pt']
    lam_p = tds * ti['ptd_share'] * (0.5 * pl.rz_t.values / pl.rz_t.values.sum() * st.sum() + 0.5 * st)
    lam_r = tds * (1 - ti['ptd_share']) * (0.5 * pl.rz_c.values / max(pl.rz_c.values.sum(), 1e-9) * sc.sum() + 0.5 * sc)
    # tie TD chance to the player's own volume in each sim
    vt = tg / np.maximum(tg.mean(0), 1e-9); vc = ca / np.maximum(ca.mean(0), 1e-9)
    td = rng.poisson(lam_p * vt + lam_r * vc)
    return dict(tgt=tg, rec=rec, ryd=yds, car=ca, rush=ryd, td=td)
