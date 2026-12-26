"""NFL play-by-play game simulator. Usage: python nfl_gamesim.py HOME AWAY QB_JSON SEED DATA_DIR PROJ_CSV OUT_NPZ
MNF Dec 14 2026: PIT @ JAX, play-by-play game simulation (10,000 games), built from 2026 nflverse play-by-play.

Per play: pass or run (team neutral pass rate, adjusted for down/distance, score and clock); dropbacks can be sacks, scrambles,
interceptions, completions or incompletions; yards come from each offence's own 2026 yardage distributions, scaled by the opposing
defence (shrunk to league average), home field, the QB change (Mason Rudolph, PIT) and rain. Targets and carries go to players by
role shares (the anchored shares from this morning's v1.9 run), with each player's own catch rate and yards per catch/carry (shrunk).
4th downs, field goals (distance curve), punts, kickoffs, turnovers and the clock are simulated; ties go to a simple overtime.
"""
import json, sys, numpy as np, pandas as pd
rng = np.random.default_rng(int(sys.argv[4]))
import os
N = int(os.environ.get('NSIM', 10_000))
DATA_DIR, PROJ_CSV, OUT_NPZ = sys.argv[5], sys.argv[6], sys.argv[7]
MAXWEEK = int(os.environ.get('MAXWEEK', 99))   # backtests: only data from weeks before MAXWEEK
OPT = json.loads(os.environ.get('SIMOPTS', '{}'))  # switches for model variants being tested
P = pd.read_parquet(f'{DATA_DIR}/play_by_play_2026.parquet'); P = P[(P.season_type == 'REG') & (P.week < MAXWEEK)]
ST = pd.read_csv(f'{DATA_DIR}/stats_player_week_2026.csv', low_memory=False); ST = ST[(ST.season_type == 'REG') & (ST.week < MAXWEEK)]
sc = P[P.play_type.isin(['pass', 'run']) & (P.two_point_attempt != 1)].copy()
sc['drop'] = (sc.pass_attempt == 1) | (sc.qb_scramble == 1)
HOME, AWAY = sys.argv[1], sys.argv[2]; QBA = json.loads(sys.argv[3])
K = 300  # shrink (plays) for team rates

def shrink(x, n, lg, k): return (x * n + lg * k) / (n + k)
# ---------- league baselines
D = sc[sc['drop']]; R = sc[(sc.rush_attempt == 1) & (sc.qb_scramble != 1)]
att = D[(D.sack != 1) & (D.qb_scramble != 1)]
LG = dict(sack=D.sack.mean(), scr=(D.qb_scramble == 1).mean(), intr=att.interception.mean(), comp=att.complete_pass.mean(),
          ypc=att[att.complete_pass == 1].yards_gained.mean(), ypr=R.yards_gained.mean(), fum=R.fumble_lost.mean(), fumc=att[att.complete_pass == 1].fumble_lost.mean())
neutral = sc[(sc.down <= 3) & (sc.qtr <= 3) & (sc.score_differential.abs() <= 7)]
UNCAP = dict(p=OPT.get('uncap_p', 30), r=OPT.get('uncap_r', 20)) if OPT.get('uncap', True) else dict(p=0, r=0)
def team(t):
    o, d = sc[sc.posteam == t], sc[sc.defteam == t]
    oD, dD = o[o['drop']], d[d['drop']]; oa, da = att[att.posteam == t], att[att.defteam == t]
    oR, dR = R[R.posteam == t], R[R.defteam == t]
    T = dict(
        prate=neutral[neutral.posteam == t]['drop'].mean(),
        sack=shrink(oD.sack.mean(), len(oD), LG['sack'], K), dsack=shrink(dD.sack.mean(), len(dD), LG['sack'], K),
        scr=shrink((oD.qb_scramble == 1).mean(), len(oD), LG['scr'], K),
        intr=shrink(oa.interception.mean(), len(oa), LG['intr'], K), dint=shrink(da.interception.mean(), len(da), LG['intr'], K),
        comp=shrink(oa.complete_pass.mean(), len(oa), LG['comp'], K), dcomp=shrink(da.complete_pass.mean(), len(da), LG['comp'], K),
        ypc=shrink(oa[oa.complete_pass == 1].yards_gained.mean(), oa.complete_pass.sum(), LG['ypc'], 150),
        dypc=shrink(da[da.complete_pass == 1].yards_gained.mean(), da.complete_pass.sum(), LG['ypc'], 150),
        ypr=shrink(oR.yards_gained.mean(), len(oR), LG['ypr'], 200), dypr=shrink(dR.yards_gained.mean(), len(dR), LG['ypr'], 200),
        # Dec 25: sample yardage from plays that started far enough from the goal line not to be cut short; the sim
        # applies the goal-line cap itself. Sampling all plays capped them twice (yards per completion ran 10.4 vs 11.4).
        compY=oa[(oa.complete_pass == 1) & (oa.yardline_100 > UNCAP['p'])].yards_gained.values.astype(float),
        rushY=oR[oR.yardline_100 > UNCAP['r']].yards_gained.values.astype(float))
    return T
TM = {t: team(t) for t in (HOME, AWAY)}
SCRY = D[D.qb_scramble == 1].yards_gained.values.astype(float); SACKY = D[D.sack == 1].yards_gained.values.astype(float)
KO = P[(P.drive_start_transition == 'KICKOFF') & P.play_type.isin(['pass', 'run', 'punt', 'field_goal'])].groupby(['game_id', 'drive']).yardline_100.first().dropna().values  # first scrimmage play after a kickoff (mean ~70)
pu = P[(P.play_type == 'punt') & P.kick_distance.notna()]
# ---------- 4th-down go rates (Dec 26, switch 'go4'): the fixed rule went for it on 4th-and-1 55% of the time and
# almost never on 4th-and-2 to 5; real 2026 teams go 80-95% on 4th-and-1 from midfield in and 55-65% on 4th-and-3
# between the 33 and 50. Table by distance x field position from quarters 1-3 of earlier weeks, shrunk to the
# distance row's rate with 5 plays. The late-game trailing rule is kept on top.
USE_GO4 = OPT.get('go4', False)
TGB, YLB = np.array([1, 2, 3, 5, 10]), np.array([33, 40, 50, 60, 70])
if USE_GO4:
    _f4 = P[(P.down == 4) & P.play_type.isin(['pass', 'run', 'punt', 'field_goal']) & (P.qtr <= 3)].dropna(subset=['ydstogo', 'yardline_100'])
    _ti = np.searchsorted(TGB, _f4.ydstogo.values, side='left'); _yi = np.searchsorted(YLB, _f4.yardline_100.values, side='left')
    _go = _f4.play_type.isin(['pass', 'run']).values.astype(float)
    GO = np.zeros((6, 6))
    for a_ in range(6):
        row = _go[_ti == a_]; rr = row.mean() if len(row) else 0.1
        for b_ in range(6):
            c = _go[(_ti == a_) & (_yi == b_)]; GO[a_, b_] = (c.sum() + 5 * rr) / (len(c) + 5)
PNET = (pu.kick_distance.fillna(0) - pu.return_yards.fillna(0)).values; PFROM = pu.yardline_100.values
# ---------- penalties (Dec 25: the sim had none; real teams get ~1.9 first downs a game from defensive penalties
# and lose ~24 yards to offensive ones). Rates and yardage come from the same play-by-play.
_pen = P[(P.penalty == 1) & P.play_type.isin(['pass', 'run', 'no_play'])]
_dp = _pen[_pen.penalty_team == _pen.defteam]; _op = _pen[_pen.penalty_team == _pen.posteam]
_nplays = len(sc) + int((P.play_type == 'no_play').sum())
DPEN = dict(p=len(_dp) / _nplays, yds=_dp.penalty_yards.fillna(5).values.astype(float), auto=_dp.first_down_penalty.fillna(0).values.astype(bool))
OPEN = dict(p=len(_op) / _nplays, yds=_op.penalty_yards.fillna(10).values.astype(float))
USE_PEN = OPT.get('pen', False); PR_SHIFT = OPT.get('prate_shift', 0.0); FG_MAX = OPT.get('fg_max_yl', 40)   # Dec 25 backtest: 57-yard range matched real FG attempts (2.07 vs 2.10 a game) and improved held-out totals
# ---------- adjustments
QB = {AWAY: {k: (v if v == v else 1.0) for k, v in QBA['away'].items()}, HOME: {k: (v if v == v else 1.0) for k, v in QBA['home'].items()}}
RAIN = dict(comp=1.0, ypc=1.0, fum=1.0, prate=0.0, fg=0.0)
HFA = {HOME: 1.02, AWAY: 0.98}
def matchup(o, d):
    a, b = TM[o], TM[d]
    m = dict(prate=a['prate'] + RAIN['prate'],
             sack=a['sack'] * b['dsack'] / LG['sack'] * QB[o]['sack'], scr=a['scr'],
             intr=a['intr'] * b['dint'] / LG['intr'] * QB[o]['intr'],
             comp=min(0.8, a['comp'] * b['dcomp'] / LG['comp'] * QB[o]['comp'] * RAIN['comp']),
             yc=(b['dypc'] / LG['ypc']) * QB[o]['ypc'] * RAIN['ypc'] * HFA[o],  # multiplies the offence's own completion yards
             yr=(b['dypr'] / LG['ypr']) * HFA[o], fum=LG['fum'] * RAIN['fum'], fumc=LG['fumc'] * RAIN['fum'])
    return m
M = {AWAY: matchup(AWAY, HOME), HOME: matchup(HOME, AWAY)}
# ---------- player roles (targets / carries from this morning's anchored v1.9 run; Dobbins (JAX) added, Hunter (JAX) added)
PJ = pd.read_csv(PROJ_CSV)
ROLES = {}
def qb_designed(name):
    """The QB's designed runs per game this season (scrambles are simulated separately). Dec 25: replaces a
    flat 2.0 per game, which under-counted running QBs."""
    ids = ST[ST.player_display_name == name].player_id.dropna().unique()
    if not len(ids) or 'rusher_player_id' not in sc: return 2.0
    games = sc[sc.passer_player_id.isin(ids)].game_id.nunique()
    runs = sc[sc.rusher_player_id.isin(ids) & (sc.rush_attempt == 1) & (sc.qb_scramble != 1)]
    return float(np.clip(len(runs) / games, 0.5, 12)) if games >= 3 else 2.0
for t in (HOME, AWAY):
    pj = PJ[PJ.team == t]
    tg = {r['name']: r.mu_tgt for _, r in pj.iterrows() if r.mu_tgt >= 0.3}
    ca = {r['name']: r.mu_car for _, r in pj.iterrows() if r.mu_car >= 0.3}
    qn = QBA['qbname_' + ('home' if t == HOME else 'away')]
    ca[qn] = qb_designed(qn)
    ROLES[t] = dict(tgt=tg, car=ca)
def pstats(name, team):
    g = ST[ST.player_display_name == name]
    tg, rc, ry, ca, ru = (g[c].fillna(0).sum() for c in ('targets', 'receptions', 'receiving_yards', 'carries', 'rushing_yards'))
    return tg, rc, ry, ca, ru
PL = {}
for t in (AWAY, HOME):
    o = att[att.posteam == t]; tcr = o.complete_pass.mean(); typ = o[o.complete_pass == 1].yards_gained.mean(); trr = R[R.posteam == t].yards_gained.mean()
    names_t = list(ROLES[t]['tgt']); w_t = np.array([ROLES[t]['tgt'][n] for n in names_t]); cr, yr = [], []
    for n in names_t:
        tg, rc, ry, _, _ = pstats(n, t)
        cr.append(shrink(rc / tg if tg else tcr, tg, tcr, 30) / tcr); yr.append(shrink(ry / rc if rc else typ, rc, typ, 25) / typ)
    names_c = list(ROLES[t]['car']); w_c = np.array([ROLES[t]['car'][n] for n in names_c]); yc = []
    for n in names_c:
        _, _, _, ca, ru = pstats(n, t); yc.append(shrink(ru / ca if ca else trr, ca, trr, 60) / trr)
    cr, yr, yc = np.array(cr), np.array(yr), np.array(yc)
    if OPT.get('normp', True):
        # Dec 25: player factors redistribute the team's efficiency, they must not change it. Without this the
        # target-weighted factors averaged below 1 and yards per completion ran 8% low (10.4 vs 11.4).
        wt = w_t / w_t.sum(); cr = cr / np.sum(wt * cr); yr = yr / (np.sum(wt * cr * yr) / np.sum(wt * cr))
        wc = w_c / w_c.sum(); yc = yc / np.sum(wc * yc)
    PL[t] = dict(tn=names_t, tcum=np.cumsum(w_t / w_t.sum()), cr=cr, yr=yr, cn=names_c, ccum=np.cumsum(w_c / w_c.sum()), yc=yc)
# ---------- simulation state
T2I = {AWAY: 0, HOME: 1}; OFF = np.zeros(N, int)  # 0 = PIT has the ball
recv_first = rng.random(N) < 0.5  # who receives the opening kickoff
OFF[:] = np.where(recv_first, 0, 1)
# Dec 26 switch 'game_sd': one shared scoring-environment factor per simulated game (weather, officiating, pace of
# play) on yards per play for both teams. v7.3's totals were too narrow: simulated total SD 11.8 against 14.5 real
# spread around its own mean (13.3 around the market line) over 145 held-out games, so its over/under chances were
# overconfident. Mean 1, so team means barely move.
GAME_SD = OPT.get('game_sd', 0.0)
GF = np.exp(rng.normal(0, GAME_SD, N) - GAME_SD ** 2 / 2) if GAME_SD > 0 else np.ones(N)
yl = rng.choice(KO, N).astype(float); down = np.ones(N, int); togo = np.full(N, 10.0)
clock = np.full(N, 3600.0); score = np.zeros((N, 2)); done = np.zeros(N, bool); half2 = np.zeros(N, bool)
nP = {t: len(PL[t]['tn']) for t in (AWAY, HOME)}; nC = {t: len(PL[t]['cn']) for t in (AWAY, HOME)}
S = {t: {k: np.zeros((N, nP[t])) for k in ('tgt', 'rec', 'ryd', 'rtd')} for t in (AWAY, HOME)}
for t in (AWAY, HOME): S[t].update({k: np.zeros((N, nC[t])) for k in ('car', 'uyd', 'utd')})
TS = {k: np.zeros((N, 2)) for k in ('att', 'cmp', 'pyd', 'ptd', 'int', 'sack', 'sacky', 'scr', 'scry', 'rushyd', 'plays', 'fum', 'fg', 'fga', 'punt', 'td', 'top', 'first')}
def kick_to(i_mask, receiving):  # kickoff: receiving side gets ball
    n = i_mask.sum(); OFF[i_mask] = receiving[i_mask]; yl[i_mask] = rng.choice(KO, n); down[i_mask] = 1; togo[i_mask] = 10
def change(i_mask, newyl):
    OFF[i_mask] = 1 - OFF[i_mask]; yl[i_mask] = np.clip(newyl[i_mask], 1, 99); down[i_mask] = 1; togo[i_mask] = np.minimum(10, yl[i_mask])
fgp = lambda d: 1 / (1 + np.exp(-(6.5 + RAIN['fg'] - 0.11 * d)))
for it in range(400):
    act = ~done
    if not act.any(): break
    # halftime
    ht = act & ~half2 & (clock <= 1800)
    if ht.any():
        half2[ht] = True; clock[ht] = 1800; kick_to(ht, np.where(recv_first, 1, 0))
    # end of regulation
    end = act & (clock <= 0)
    if end.any():
        done[end] = True; continue_mask = None
    act = ~done
    if not act.any(): break
    idx = np.where(act)[0]; o = OFF[idx]; diff = score[idx, o] - score[idx, 1 - o]
    q4 = clock[idx] <= 900; late = clock[idx] <= 300; h2min = (~half2[idx] & (clock[idx] - 1800 <= 120)) | (clock[idx] <= 120)
    # ---- 4th down decisions
    fourth = down[idx] == 4
    fg_range = yl[idx] <= FG_MAX
    if USE_GO4:
        pgo = GO[np.searchsorted(TGB, togo[idx], side='left'), np.searchsorted(YLB, yl[idx], side='left')]
        go = fourth & ((rng.random(len(idx)) < pgo) | (q4 & (diff < 0) & (late | (diff < -8))))
    else:
        go = fourth & (((togo[idx] <= 1) & (yl[idx] <= 60) & (rng.random(len(idx)) < 0.55)) | ((togo[idx] <= 3) & (yl[idx] <= 40) & (yl[idx] > 33)) |
                       (q4 & (diff < 0) & (late | (diff < -8))))
    kick_fg = fourth & ~go & fg_range
    punt = fourth & ~go & ~fg_range
    # end-of-half FG attempt
    kick_fg |= (h2min & (clock[idx] % 1800 <= 20) & fg_range & ~fourth & (diff >= -3))
    punt &= ~kick_fg
    # FG
    if kick_fg.any():
        j = idx[kick_fg]; d = yl[j] + 17; made = rng.random(len(j)) < fgp(d)
        TS['fga'][j, OFF[j]] += 1; TS['fg'][j[made], OFF[j[made]]] += 1; score[j[made], OFF[j[made]]] += 3; clock[j] -= 5
        jm = j[made]; kick_to(np.isin(np.arange(N), jm), 1 - OFF)
        jx = j[~made]; mm = np.zeros(N, bool); mm[jx] = True; change(mm, 100 - (yl + 7))
    if punt.any():
        j = idx[punt]; k = rng.integers(0, len(PNET), len(j)); net = PNET[k] * (1 + 0.01 * (yl[j] - PFROM[k]) / 10)
        new = yl[j] - net; tb = new <= 0; new = np.where(tb, 80, 100 - new); TS['punt'][j, OFF[j]] += 1; clock[j] -= 6
        mm = np.zeros(N, bool); mm[j] = True; tmp = yl.copy(); tmp[j] = new; change(mm, tmp)
    run_play = ~(kick_fg | punt)
    j = idx[run_play]
    if len(j) == 0: continue
    o = OFF[j]; d2 = score[j, o] - score[j, 1 - o]; q4j = clock[j] <= 900; latej = clock[j] <= 300; h2 = (~half2[j] & (clock[j] - 1800 <= 120)) | (clock[j] <= 120)
    base = np.where(o == 0, M[AWAY]['prate'], M[HOME]['prate'])
    adj = np.where((down[j] == 3) & (togo[j] >= 5), 0.85 - base, 0) + np.where((down[j] >= 3) & (togo[j] <= 2), -0.15, 0) + np.where((down[j] == 2) & (togo[j] >= 8), 0.08, 0) \
        + np.where(down[j] == 1, -0.04, 0) + np.where(half2[j] & (d2 <= -9), 0.15, 0) + np.where(half2[j] & (d2 >= 9), -0.15, 0) \
        + np.where(latej & (d2 < 0), 0.25, 0) + np.where(latej & (d2 > 0), -0.3, 0) + np.where(h2 & (d2 <= 3), 0.2, 0)
    ispass = rng.random(len(j)) < np.clip(base + adj + PR_SHIFT, 0.15, 0.95)
    if USE_PEN:
        u = rng.random(len(j)); is_dpen = u < DPEN['p']; is_open = (~is_dpen) & (u < DPEN['p'] + OPEN['p'])
    else:
        is_dpen = np.zeros(len(j), bool); is_open = np.zeros(len(j), bool)
    pen = is_dpen | is_open
    gain = np.zeros(len(j)); stop = np.zeros(len(j), bool); tov = np.zeros(len(j), bool); tsec = np.full(len(j), 36.0)
    for side, t in ((0, AWAY), (1, HOME)):
        m = M[t]; mine = (o == side)
        # ---------------- pass plays
        pp = np.where(ispass & mine & ~pen)[0]
        if len(pp):
            u = rng.random(len(pp)); sack = u < m['sack']; scr = (~sack) & (u < m['sack'] + m['scr']); thr = ~(sack | scr)
            g = np.zeros(len(pp))
            g[sack] = rng.choice(SACKY, sack.sum()); g[scr] = rng.choice(SCRY, scr.sum()) * m['yr']
            TS['sack'][j[pp[sack]], side] += 1; TS['sacky'][j[pp[sack]], side] += g[sack]; TS['scr'][j[pp[scr]], side] += 1; TS['scry'][j[pp[scr]], side] += g[scr]
            ti = np.where(thr)[0]
            if len(ti):
                r = np.searchsorted(PL[t]['tcum'], rng.random(len(ti))); r = np.minimum(r, nP[t] - 1)
                intc = rng.random(len(ti)) < m['intr']
                cpr = np.clip(m['comp'] / (1 - m['intr']) * PL[t]['cr'][r], 0.05, 0.95)
                comp = (~intc) & (rng.random(len(ti)) < cpr)
                yds = rng.choice(TM[t]['compY'], len(ti)) * m['yc'] * PL[t]['yr'][r] * GF[j[pp[ti]]]
                rows = j[pp[ti]]
                np.add.at(S[t]['tgt'], (rows, r), 1); TS['att'][rows, side] += 1
                g[ti] = np.where(comp, yds, 0); TS['int'][rows[intc], side] += 1; TS['cmp'][rows[comp], side] += 1
                fl = comp & (rng.random(len(ti)) < m['fumc']); TS['fum'][rows[fl], side] += 1
                tov[pp[ti]] = intc | fl; stop[pp[ti]] = ~comp
                tsec[pp[ti]] = np.where(comp, 34, 6)
                PL[t].setdefault('_last', None)
                # receiving stats are added after TD/yard clipping below via stash
                PL[t]['_rows'], PL[t]['_r'], PL[t]['_comp'], PL[t]['_pos'] = rows, r, comp, pp[ti]
            else:
                PL[t]['_rows'] = np.array([], int); PL[t]['_r'] = np.array([], int); PL[t]['_comp'] = np.array([], bool); PL[t]['_pos'] = np.array([], int)
            gain[pp] = g; tsec[pp[sack]] = 32; tsec[pp[scr]] = 30
        else:
            PL[t]['_rows'] = np.array([], int); PL[t]['_r'] = np.array([], int); PL[t]['_comp'] = np.array([], bool); PL[t]['_pos'] = np.array([], int)
        # ---------------- run plays
        rp = np.where(~ispass & mine & ~pen)[0]
        if len(rp):
            r = np.minimum(np.searchsorted(PL[t]['ccum'], rng.random(len(rp))), nC[t] - 1)
            g = rng.choice(TM[t]['rushY'], len(rp)) * m['yr'] * PL[t]['yc'][r] * GF[j[rp]]
            fl = rng.random(len(rp)) < m['fum']; TS['fum'][j[rp][fl], side] += 1; tov[rp] = fl; gain[rp] = g; tsec[rp] = 38
            PL[t]['_rrows'], PL[t]['_rr'], PL[t]['_rpos'] = j[rp], r, rp
        else:
            PL[t]['_rrows'] = np.array([], int); PL[t]['_rr'] = np.array([], int); PL[t]['_rpos'] = np.array([], int)
    if pen.any():
        k = rng.integers(0, len(DPEN['yds']), len(j)); dy = DPEN['yds'][k]; dauto = DPEN['auto'][k] & is_dpen
        gain = np.where(is_dpen, np.minimum(dy, yl[j] - 1), gain)            # never a touchdown from the flag itself
        oy = OPEN['yds'][rng.integers(0, len(OPEN['yds']), len(j))]
        gain = np.where(is_open, -np.minimum(oy, (100 - yl[j]) / 2), gain)   # half the distance to the own goal
        tsec = np.where(pen, 8.0, tsec)
    else:
        dauto = np.zeros(len(j), bool)
    gain = np.round(gain)
    td = (gain >= yl[j]) & ~tov; gain = np.where(td, yl[j], gain); gain = np.maximum(gain, -(99 - yl[j]))  # no safeties beyond own goal
    safety = (yl[j] - gain >= 100) & ~tov
    # stash player stats with clipped gains
    for side, t in ((0, AWAY), (1, HOME)):
        rows, r, comp, pos = PL[t]['_rows'], PL[t]['_r'], PL[t]['_comp'], PL[t]['_pos']
        if len(rows):
            np.add.at(S[t]['rec'], (rows[comp], r[comp]), 1); np.add.at(S[t]['ryd'], (rows[comp], r[comp]), gain[pos][comp])
            tdc = comp & td[pos]; np.add.at(S[t]['rtd'], (rows[tdc], r[tdc]), 1)
            TS['pyd'][rows[comp], side] += gain[pos][comp]; TS['ptd'][rows[tdc], side] += 1
        rows, r, pos = PL[t]['_rrows'], PL[t]['_rr'], PL[t]['_rpos']
        if len(rows):
            np.add.at(S[t]['car'], (rows, r), 1); np.add.at(S[t]['uyd'], (rows, r), gain[pos]); np.add.at(S[t]['utd'], (rows[td[pos]], r[td[pos]]), 1)
            TS['rushyd'][rows, side] += gain[pos]
    # scramble TDs credited to QB rushing; scramble/sack yardage already in team stats (scramble yards -> rushing)
    scr_rows = None
    TS['plays'][j, o] += 1
    # hurry-up / clock management
    tsec = np.where(h2 | (latej & (d2 < 0)), np.minimum(tsec, 16), tsec); tsec = np.where(latej & (d2 > 0) & ~stop, 42, tsec)
    clock[j] -= tsec + rng.normal(0, 3, len(j)); TS['top'][j, o] += tsec
    # outcomes
    newyl = yl[j] - gain
    first = ((gain >= togo[j]) | dauto) & ~td & ~tov
    TS['first'][j[first], o[first]] += 1
    # touchdowns
    if td.any():
        jt = j[td]; ot = OFF[jt]; xp = rng.random(len(jt)) < 0.945
        score[jt, ot] += 6 + xp; TS['td'][jt, ot] += 1
        mm = np.zeros(N, bool); mm[jt] = True; kick_to(mm, 1 - OFF)
    if safety.any():
        js = j[safety]; score[js, 1 - OFF[js]] += 2; mm = np.zeros(N, bool); mm[js] = True; OFF[js] = 1 - OFF[js]; yl[js] = 60; down[js] = 1; togo[js] = 10
    # turnovers
    if tov.any():
        jv = j[tov]; TS['fum'][jv, OFF[jv]] += 0  # counted via int/fumble masks
        mm = np.zeros(N, bool); mm[jv] = True; tmp = yl.copy(); tmp[jv] = 100 - (yl[jv] - gain[tov]) + rng.integers(-8, 12, len(jv)) * 0; change(mm, tmp)
    rest = ~(td | safety | tov); jr = j[rest]
    yl[jr] = newyl[rest]
    f = first[rest]; down[jr[f]] = 1; togo[jr[f]] = np.minimum(10, yl[jr[f]])
    nf = ~f; down[jr[nf]] += 1; togo[jr[nf]] = togo[jr[nf]] - gain[rest][nf]
    rep = nf & is_open[rest]; down[jr[rep]] -= 1   # offensive penalty: replay the down, further back
    # turnover on downs
    tod = (down > 4) & ~done
    if tod.any(): change(tod, 100 - yl)
# overtime: tied games
tie = score[:, 0] == score[:, 1]
pj = 0.57  # home side wins OT slightly more often (stronger offence at home)
w = np.where(rng.random(N) < pj, 1, 0); pts = np.where(rng.random(N) < 0.62, 3, 6)
score[tie, w[tie]] += pts[tie]
PLAYERS = {f'P{side}_{k}': S[t][k] for side, t in ((0, AWAY), (1, HOME)) for k in S[t]}
np.savez_compressed(OUT_NPZ, score=score, **{f'TS_{k}': v for k, v in TS.items()}, **PLAYERS,
                    names=json.dumps({'away': {'tgt': PL[AWAY]['tn'], 'car': PL[AWAY]['cn']}, 'home': {'tgt': PL[HOME]['tn'], 'car': PL[HOME]['cn']}}))
print('iterations', it, 'unfinished', (~done).sum(), 'ties', tie.sum())
