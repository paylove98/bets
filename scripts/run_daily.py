"""Daily NBA run: grade -> refit (weekly) -> predict -> log -> picks.

    python scripts/run_daily.py --date 2026-12-23 --lineups data/lineups/2026-12-23_nba.json \
        --spreads '{"ATL":-2.5,...}' [--prices data/prices/2026-12-23_nba_b365.txt] [--no-fetch]

Lineups: RotoWire expected lineups saved as JSON (see data/lineups). Prices: bet365 ladder snapshot,
one line per player and market: P|Player|TEAM|20:+150,25:+400 (P points, R rebounds, A assists, DD double-double).
"""
import sys, json, argparse, pathlib
from datetime import datetime, timezone
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from propmodel import nba_model as M, predlog, scoreboard, market, staking, data
from propmodel.config import DATA, BLEND, LIMITS

STATE = DATA / 'blend_state.json'
RW = {'NYK': 'NY', 'WAS': 'WSH', 'GSW': 'GS', 'UTA': 'UTAH', 'NOP': 'NO', 'SAS': 'SA'}
MK = {'P': 'pts', 'R': 'reb', 'A': 'ast', 'DD': 'dd'}


def blend_params(sport):
    st = json.load(open(STATE)) if STATE.exists() else {}
    return st.get(sport, {}).get('current', BLEND[sport])


def weekly_refit(sport, today):
    st = json.load(open(STATE)) if STATE.exists() else {}
    cur = st.get(sport, {'current': BLEND[sport], 'last_refit': '2000-01-01', 'history': []})
    if (pd.Timestamp(today) - pd.Timestamp(cur['last_refit'])).days < 7:
        return cur['current'], 'not due'
    L = predlog.read(); g = L[(L.sport == sport) & L.result.isin(['hit', 'miss']) & L.implied.notna()]
    if len(g) < 100:
        return cur['current'], f'only {len(g)} graded priced props'
    fit = market.fit_blend(g.model_p, g.implied, (g.result == 'hit').astype(int), prior=cur['current'])
    cur['history'].append(dict(date=today, **fit)); cur['current'] = {k: fit[k] for k in ('A', 'B', 'W')}; cur['last_refit'] = today
    st[sport] = cur; json.dump(st, open(STATE, 'w'), indent=1)
    return cur['current'], f'refit on {fit["n"]} props'


def project(date, lineups, spreads, b, t):
    tabs = M.team_tables(t[t.game_date < date])
    prev = (pd.Timestamp(date) - pd.Timedelta(days=1)).strftime('%Y-%m-%d'); pp = set(b[b.game_date == prev].team)
    rows = []
    for gi, g in enumerate(lineups):
        tm = [RW.get(x, x) for x in g['teams']]
        for i, side in enumerate(g['lists']):
            team, opp = tm[i], tm[1 - i]
            st = [x[0] for x in side[:5]]; out = [x[0] for x in side if x[1] in ('Out', 'Doubt', 'OFS')]
            q = {M.norm(x[0]) for x in side if x[1] == 'Ques'}
            a = M.project_team(b, team, opp, date, tabs, out=out, starters=st, b2b=team in pp, spread=spreads.get(team))
            a = M.sim_probs(a, n=20000)
            a['game'] = f'{tm[0]} @ {tm[1]}'; a['gi'] = gi; a['ques'] = a.key.isin(q); a['b2b'] = team in pp
            rows.append(a)
    return pd.concat(rows, ignore_index=True)


def parse_prices(path):
    out = []
    for line in open(path):
        if not line.strip(): continue
        mk, name, team, lad = line.strip().split('|')
        for c in lad.split(','):
            th, od = c.split(':'); out.append(dict(market=MK[mk], player=name, team=RW.get(team, team), threshold=int(th or 1), price=od))
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True); ap.add_argument('--lineups', required=True); ap.add_argument('--spreads', default='{}')
    ap.add_argument('--prices'); ap.add_argument('--price-time'); ap.add_argument('--no-fetch', action='store_true')
    a = ap.parse_args()
    paths = data.nba_paths() if a.no_fetch else data.fetch_nba()
    b, t = M.load(paths['box'], paths['team'])
    n = predlog.grade(nba_box=pd.read_csv(paths['box'], low_memory=False)); print('graded', n)
    params, note = weekly_refit('nba', a.date); print('blend', params, note)
    A, B, W = params['A'], params['B'], params['W']
    R = project(a.date, json.load(open(a.lineups)), json.loads(a.spreads), b, t)
    projdir = DATA / 'projections'; projdir.mkdir(exist_ok=True)
    R.drop(columns=[c for c in R.columns if c.startswith('r_')]).to_csv(projdir / f'{a.date}_nba.csv', index=False)
    h = b[b.game_date < a.date]
    created = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    rows = []
    # 1) every priced bet365 rung, when a snapshot exists
    if a.prices:
        P = parse_prices(a.prices); P['key'] = P.player.map(M.norm)
        for _, p in P.iterrows():
            r = R[R.key == p.key]
            if r.empty: continue
            r = r.iloc[0]; mp = float(r['dd'] if p.market == 'dd' else r.get(f'{p.market}{p.threshold}', np.nan))
            if np.isnan(mp): continue
            imp = market.implied(p.price); bp = float(market.blend(mp, imp, A, B, W))
            stake, ev = staking.kelly_stake(bp, p.price)
            rows.append(dict(sport='nba', game_date=a.date, game=r.game, player=r['name'], team=r.team, market=p.market, threshold=p.threshold,
                             model_p=mp, price=p.price, price_time=a.price_time or created, implied=imp, market_p=float(market.market_prob(imp, A, B)),
                             blend_p=bp, edge=ev, stake=stake, list='ladder', model_version='nba-v6'))
    # 2) tracked lists: best plus-money-zone prop per game + most likely double-double per game (price to beat)
    for gi, gg in R.groupby('gi'):
        gg = gg[(gg['min'] >= 22) & (~gg.ques)]; cands = []
        for _, r in gg.iterrows():
            for s, col, ths in [('pts', 'points', [20, 25, 30]), ('reb', 'rebounds', [10, 13]), ('ast', 'assists', [7, 10])]:
                for th in ths:
                    pm = r[f'{s}{th}']
                    if not 0.30 <= pm <= 0.62: continue
                    hist = h[h.key == r.key]
                    if hist.empty: continue
                    gap = pm - (hist[col] >= th).mean()
                    cands.append((gap, r, s, th, pm))
        # pick the most likely prop where the model and the player's history agree (|gap| <= 0.10);
        # big gaps between model and history have mostly lost, so they are skipped
        ok = [c for c in cands if abs(c[0]) <= 0.10]
        if ok:
            gap, r, s, th, pm = max(ok, key=lambda c: c[4])
            rows.append(dict(sport='nba', game_date=a.date, game=r.game, player=r['name'], team=r.team, market=s, threshold=th, model_p=pm,
                             price_to_beat=market.price_to_beat(pm, A, B, W), list='one_per_game', model_version='nba-v6'))
        d = gg.sort_values('dd', ascending=False).head(1)
        for _, r in d.iterrows():
            rows.append(dict(sport='nba', game_date=a.date, game=r.game, player=r['name'], team=r.team, market='dd', threshold=1, model_p=r.dd,
                             price_to_beat=market.price_to_beat(r.dd, A, B, W), list='dd_per_game', model_version='nba-v6'))
    L0 = predlog.read()
    drop = (L0.sport == 'nba') & (L0.game_date == a.date) & (L0.result == 'pending') & L0.list.isin(['one_per_game', 'dd_per_game'])
    if drop.any():   # re-running before tip-off replaces today's tracked lists (never graded rows)
        L0[~drop].to_csv(predlog.PRED_LOG, index=False)
    added = predlog.append(rows, created_at=created); print('logged', added, 'predictions at', created)
    sb = scoreboard.scoreboard(sport='nba')
    print('scoreboard', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in sb.items() if k != 'calibration'})
    money = staking.money_allowed(sb); print('money allowed:', money)
    L = predlog.read(); today = L[(L.game_date == a.date) & (L.sport == 'nba')]
    bets = today[(today.stake > 0)] if money else today.iloc[0:0]
    picks = today[today.list.isin(['one_per_game', 'dd_per_game'])]
    outdir = DATA / 'picks'; outdir.mkdir(exist_ok=True)
    picks.to_csv(outdir / f'{a.date}_nba_tracked.csv', index=False); bets.to_csv(outdir / f'{a.date}_nba_bets.csv', index=False)
    print(f'{len(picks)} tracked picks, {len(bets)} bets')


if __name__ == '__main__':
    main()
