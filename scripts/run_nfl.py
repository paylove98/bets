"""Daily NFL run: grade -> refit (weekly) -> project every player -> simulate each game 10,000 times
-> log tracked lists with prices to beat (and priced bet365 rungs when a snapshot exists).

    python scripts/run_nfl.py --date 2026-12-24 [--out "Saquon Barkley,Joe Milton III"] [--ques "Will Shipley"]
        [--qb "PHI=Tanner McKee"] [--prices data/prices/2026-12-24_nfl_b365.txt] [--no-fetch]
"""
import sys, json, argparse, pathlib, subprocess
from datetime import datetime, timezone
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from propmodel import evalreport, ranges, nfl_model as M, nfl_qb, predlog, scoreboard, market, staking, data
from propmodel.config import DATA
from run_daily import blend_params, weekly_refit   # same blend state file as the NBA run

MKS = {'RC': 'rec', 'RY': 'ryd', 'RU': 'rush', 'TD': 'td'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True); ap.add_argument('--out', default=''); ap.add_argument('--ques', default='')
    ap.add_argument('--play', default='', help='questionable but confirmed active: use only after inactives are posted (90 min before kickoff). Dec 26: Chase Brown (CIN) was passed here on practice reports and was then inactive')
    ap.add_argument('--qb', default=''); ap.add_argument('--prices'); ap.add_argument('--price-time'); ap.add_argument('--no-fetch', action='store_true')
    ap.add_argument('--sims', type=int, default=10000); ap.add_argument('--games', default='', help='only these games, e.g. "BUF@DEN,WAS@MIN"')
    a = ap.parse_args()
    paths = data.nfl_paths() if a.no_fetch else data.fetch_nfl()
    f, pbp = M.load(paths); tw = M.team_week(f)
    games = pd.read_csv(paths['games']); games = games[(games.season == 2026)]
    print('graded', predlog.grade(nfl_week=pd.read_csv(paths['week'], low_memory=False), nfl_games=games))
    params, note = weekly_refit('nfl', a.date); print('blend', params, note); A, B, W = params['A'], params['B'], params['W']
    G = games[games.gameday == a.date].sort_values('gametime')
    if a.games: G = G[(G.away_team + '@' + G.home_team).isin([x.strip() for x in a.games.split(',')])]
    week = int(G.week.iloc[0])
    inj = pd.read_csv(paths['inj'], low_memory=False); inj = inj[inj.week == week]
    outk = set(inj[inj.report_status.isin(['Out', 'Doubtful'])].full_name.map(M.norm)) | {M.norm(x) for x in a.out.split(',') if x.strip()}
    qk = set(inj[inj.report_status == 'Questionable'].full_name.map(M.norm)) | {M.norm(x) for x in a.ques.split(',') if x.strip()}
    qk -= {M.norm(x) for x in a.play.split(',') if x.strip()}
    ros = pd.read_csv(paths['roster'], low_memory=False); ros = ros[ros.week == ros[ros.week <= week].week.max()]
    # (player, team) pairs: a player cut or traded keeps his old team's history, so eligibility must be checked
    # against his current team (Dec 25: J.K. Dobbins, now JAX, was still being projected for DEN)
    actk = set(zip(ros[ros.status == 'ACT'].full_name.map(M.norm), ros[ros.status == 'ACT'].team))
    devk = set(zip(ros[ros.status == 'DEV'].full_name.map(M.norm), ros[ros.status == 'DEV'].team))   # practice squad: eligible if elevated in one of the last 2 games
    qb_over = dict(x.split('=') for x in a.qb.split(',') if '=' in x)
    pbp_full = pd.read_parquet(paths['pbp'])
    rows, sims, gsum = [], {}, []
    K = 6
    for gi, x in G.reset_index(drop=True).iterrows():
        gm = f'{x.away_team} @ {x.home_team}'; qbs = {}; prep = {}
        for team, opp, home in [(x.away_team, x.home_team, 0), (x.home_team, x.away_team, 1)]:
            sp = x.spread_line if home else -x.spread_line; imp = x.total_line / 2 + sp / 2
            ti = M.team_inputs(f, tw, team, opp, week); pl = M.player_table(f, pbp, team, week, outk)
            recent = sorted(f[(f.team == team) & (f.week < week)].week.unique(), reverse=True)[:6]
            on_team = pl.key.map(lambda k: (k, team) in actk); on_ps = pl.key.map(lambda k: (k, team) in devk)
            elig = on_team | (on_ps & pl['last'].isin(recent[:2]))
            pl = pl[pl['last'].isin(recent) & elig & ~pl.out & (pl.pos != 'QB')].reset_index(drop=True)
            top_qb = f[(f.team == team) & (f.week >= week - 3) & (f.attempts > 0)].groupby('player_display_name').attempts.sum().sort_values(ascending=False)
            qb_name = qb_over.get(team, top_qb.index[0] if len(top_qb) else '')
            # backup = the usual starter (most attempts, last 3 weeks) is out, or --qb names someone else.
            # Jan 2 fix: naming the usual starter with --qb used to flag him as a backup (catch rate x0.96, yards x0.94).
            qb_out = len(top_qb) > 0 and (M.norm(top_qb.index[0]) in outk or (team in qb_over and M.norm(qb_over[team]) != M.norm(top_qb.index[0])))
            qbs[team] = nfl_qb.qb_adjust(pbp_full, f, team, qb_name)
            prep[team] = (opp, home, sp, imp, ti, pl, qb_name, qb_out)
        # weighted scenarios for questionable players (50% each); both teams share one game-script draw per simulated game
        has_q = any(prep[t][5].key.isin(qk).any() for t in prep)
        nsc = K if has_q else 1; n_each = 20000 // nsc; acc = []
        srng = np.random.default_rng(500 + gi)
        for k in range(nsc):
            script = srng.normal(0, 1, n_each)
            for team, (opp, home, sp, imp, ti, pl, qb_name, qb_out) in prep.items():
                keep = pl[~pl.key.isin(qk) | (srng.random(len(pl)) < 0.5) if nsc > 1 else np.ones(len(pl), bool)].reset_index(drop=True)
                s = M.simulate(keep, ti, sp, imp, n=n_each, seed=gi * 100 + k * 2 + home, qb_backup=qb_out, script=script, side=1 if home else -1)
                for i, r in keep.iterrows():
                    d = dict(game=gm, time=x.gametime, team=team, name=r['name'], key=r.key, pos=r.pos, ques=r.key in qk,
                             mu_tgt=s['tgt'][:, i].mean(), mu_rec=s['rec'][:, i].mean(), mu_ryd=s['ryd'][:, i].mean(), mu_car=s['car'][:, i].mean(),
                             mu_rush=s['rush'][:, i].mean(), p_td=(s['td'][:, i] > 0).mean(), qb=qb_name, qb_backup=qb_out, spread=sp, imp=imp)
                    for t in range(1, 13): d[f'rec{t}'] = (s['rec'][:, i] >= t).mean()
                    for t in range(10, 200, 10): d[f'ryd{t}'] = (s['ryd'][:, i] >= t).mean()
                    for t in range(10, 200, 10): d[f'ru{t}'] = (s['rush'][:, i] >= t).mean()
                    acc.append(d)
        AC = pd.DataFrame(acc); num = [c for c in AC.columns if AC[c].dtype.kind in 'fi' and c not in ('spread', 'imp')]
        Rg = AC.groupby('key', as_index=False).agg({**{c: 'mean' for c in num}, **{c: 'first' for c in ['game', 'time', 'team', 'name', 'pos', 'ques', 'qb', 'qb_backup', 'spread', 'imp']}})
        Rg['scenarios'] = nsc
        rows.extend(Rg.to_dict('records'))
        # game simulation (10,000 games) for score, totals and team stats
        projdir = DATA / 'projections'; projdir.mkdir(exist_ok=True)
        pd.DataFrame(rows).to_csv(projdir / f'{a.date}_nfl.csv', index=False)
        qarg = dict(away={k: qbs[x.away_team][k] for k in ('comp', 'ypc', 'intr', 'sack')}, home={k: qbs[x.home_team][k] for k in ('comp', 'ypc', 'intr', 'sack')},
                    qbname_away=qbs[x.away_team]['_disp'], qbname_home=qbs[x.home_team]['_disp'])
        out = DATA / 'gamesims' / f'{a.date}_{x.away_team}@{x.home_team}.npz'; out.parent.mkdir(exist_ok=True)
        subprocess.run([sys.executable, str(ROOT / 'propmodel' / 'nfl_gamesim.py'), x.home_team, x.away_team, json.dumps(qarg), str(1000 + gi),
                        str(paths['week'].parent), str(projdir / f'{a.date}_nfl.csv'), str(out)], check=True, capture_output=True,
                       env={**__import__('os').environ, 'NSIM': str(a.sims)})
        z = np.load(out); sc = z['score']
        gsum.append(dict(game=gm, time=x.gametime, away=float(sc[:, 0].mean()), home=float(sc[:, 1].mean()), home_win=float((sc[:, 1] > sc[:, 0]).mean()),
                         total=float(sc.sum(1).mean()), home_margin_line=float(x.spread_line), line_total=float(x.total_line),
                         p_over=float((sc.sum(1) > x.total_line).mean()), qbs={k: v['_disp'] for k, v in qbs.items()}))
    R = ranges.add_columns(pd.DataFrame(rows), 'nfl'); R.to_csv(DATA / 'projections' / f'{a.date}_nfl.csv', index=False)   # middle + 8-in-10 range
    json.dump(gsum, open(DATA / 'gamesims' / f'{a.date}_summary.json', 'w'), indent=1)
    created = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'); logrows = []
    hist = f[f.week < week]

    def last5(key, col):
        return hist[hist.player_display_name.map(M.norm) == key].sort_values('week')[col].fillna(0).astype(int).tail(5).tolist()

    def add(r, mk, th, pm, lst):
        logrows.append(dict(sport='nfl', game_date=a.date, game=r.game, tip=str(r.time), player=r['name'], team=r.team, market=mk, threshold=int(th),
                            model_p=float(pm), price_to_beat=market.price_to_beat(pm, A, B, W), list=lst, model_version='nfl-v7.2'))
    for gm, g in R.groupby('game', sort=False):
        g = g[~g.ques]; callers = set(g.sort_values('mu_rec', ascending=False).head(2).key)
        likely_td = g.sort_values('p_td', ascending=False).head(1)
        for _, r in g.sort_values('mu_rec', ascending=False).head(2).iterrows():
            t = max([t for t in range(1, 13) if r[f'rec{t}'] >= 0.55] or [1]); add(r, 'rec', t, r[f'rec{t}'], 'receptions_call')
        cs = [(r[f'rec{t}'], r, t) for _, r in g[~g.key.isin(callers)].iterrows() for t in range(4, 10)
              if .30 <= r[f'rec{t}'] <= .50 and sum(v >= t for v in last5(r.key, 'receptions')) >= 2]
        if cs: p, r, t = max(cs, key=lambda c: c[0]); add(r, 'rec', t, p, 'receptions_sleeper')
        ls = []
        for _, r in g.iterrows():
            for col, mk in [('ryd', 'ryd'), ('ru', 'rush')]:
                for t in range(40, 200, 10):
                    p = r[f'{col}{t}']
                    if .14 <= p <= .24: ls.append((p, r, mk, t))
        for p, r, mk, t in sorted(ls, key=lambda c: -c[0])[:2]: add(r, mk, t, p, 'long_shot')
        ts = g[g.pos.isin(['WR', 'TE']) & g.p_td.between(.15, .30) & ~g.key.isin(set(likely_td.key))].sort_values('p_td', ascending=False).head(1)
        for _, r in ts.iterrows(): add(r, 'td', 1, r.p_td, 'td_sleeper')
        for _, r in likely_td.iterrows(): add(r, 'td', 1, r.p_td, 'td_most_likely')
    if a.prices:   # every priced bet365 rung
        for line in open(a.prices):
            if not line.strip(): continue
            mk, name, team, lad = line.strip().split('|'); r = R[R.key == M.norm(name)]
            if r.empty: continue
            r = r.iloc[0]
            for c in lad.split(','):
                th, od = c.split(':'); th = int(th or 1); m = MKS[mk]
                pm = r.p_td if m == 'td' else r.get({'rec': f'rec{th}', 'ryd': f'ryd{th}', 'rush': f'ru{th}'}[m], np.nan)
                if pd.isna(pm): continue
                imp = market.implied(od); bp = float(market.blend(pm, imp, A, B, W)); stake, ev = staking.kelly_stake(bp, od)
                logrows.append(dict(sport='nfl', game_date=a.date, game=r.game, player=r['name'], team=r.team, market=m, threshold=th, model_p=float(pm),
                                    price=od, price_time=a.price_time or created, implied=imp, market_p=float(market.market_prob(imp, A, B)), blend_p=bp,
                                    edge=ev, stake=stake, list='ladder', model_version='nfl-v7.2'))
    L0 = predlog.read()
    run_games = set(G.away_team + ' @ ' + G.home_team)
    drop = (L0.sport == 'nfl') & (L0.game_date == a.date) & (L0.result == 'pending') & L0.game.isin(run_games)   # a re-run before kickoff replaces those games' pending predictions
    if drop.any(): L0[~drop].to_csv(predlog.PRED_LOG, index=False)
    print('logged', predlog.append(logrows, created_at=created), 'at', created)
    sb = scoreboard.scoreboard(sport='nfl'); print('scoreboard', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in sb.items() if k != 'calibration'})
    print(evalreport.daily_text('nfl'))   # game-clustered evaluation (docs/EVALUATION.md)
    print('money allowed:', staking.money_allowed(sb))
    ga = scoreboard.gap_audit('nfl', a.date)
    if len(ga):
        ga.to_csv(DATA / 'picks' / f'{a.date}_nfl_gap_audit.csv', index=False)
        print(f'gap audit: {len(ga)} priced rungs where my model and bet365 differ by 20+ points (check for a data error before trusting):')
        print(ga.head(10).round(2).to_string(index=False))
    L = predlog.read(); today = L[(L.sport == 'nfl') & (L.game_date == a.date)]
    (DATA / 'picks').mkdir(exist_ok=True); today.to_csv(DATA / 'picks' / f'{a.date}_nfl.csv', index=False)
    for gsm in gsum: print('GAME', json.dumps({k: (round(v, 2) if isinstance(v, float) else v) for k, v in gsm.items()}))


if __name__ == '__main__':
    main()
