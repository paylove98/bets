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
from propmodel.config import NBA_SEASON
from propmodel import evalreport, ranges, nba_model as M, predlog, scoreboard, market, staking, data, correction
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


PLAY_P = {'Prob': 0.85, 'Ques': 0.5, 'GTD': 0.5, 'Doubt': 0.15}   # chance a listed player suits up
K_SCEN = 8


def project(date, lineups, spreads, b, t, seed=11):
    """Project every player. Questionable players are handled with weighted lineup scenarios: each of
    K_SCEN scenarios samples who plays (Prob 85%, Ques 50%, Doubt 15%), both teams are projected and the
    whole game is simulated together (shared pace and team scoring factors); each player's chances are
    averaged over the scenarios in which he plays."""
    tabs = M.team_tables(t[t.game_date < date]); rng = np.random.default_rng(seed)
    prev = (pd.Timestamp(date) - pd.Timedelta(days=1)).strftime('%Y-%m-%d'); pp = set(b[b.game_date == prev].team)
    out_rows = []
    for gi, g in enumerate(lineups):
        tm = [RW.get(x, x) for x in g['teams']]
        sides = []
        for i, side in enumerate(g['lists']):
            st = [x[0] for x in side[:5]]
            sure_out = [x[0] for x in side if x[1] in ('Out', 'OFS')]
            maybe = {x[0]: PLAY_P[x[1]] for x in side if x[1] in PLAY_P}
            sides.append((tm[i], tm[1 - i], st, sure_out, maybe))
        n_scen = K_SCEN if any(s[4] for s in sides) else 1
        acc = []
        for k in range(n_scen):
            parts = []
            for team, opp, st, sure_out, maybe in sides:
                outs = list(sure_out) + [p for p, q in maybe.items() if (rng.random() > q if n_scen > 1 else q < 0.5)]
                a = M.project_team(b, team, opp, date, tabs, out=outs, starters=[x for x in st if x not in outs], b2b=team in pp, spread=spreads.get(team))
                a['ques'] = a.key.isin({M.norm(p) for p, q in maybe.items() if q < 0.85}); parts.append(a)
            a = pd.concat(parts, ignore_index=True)
            probs, _ = M.sim_game(a, n=max(4000, 20000 // n_scen), seed=seed + 31 * gi + k)
            acc.append(a.drop(columns=[c for c in a.columns if c.startswith('r_')]).merge(probs, on='key'))
        AC = pd.concat(acc, ignore_index=True)
        num = AC.select_dtypes('number').columns
        R = AC.groupby('key', as_index=False).agg({**{c: 'mean' for c in num}, 'name': 'first', 'team': 'first', 'pos': 'first', 'ques': 'max'})
        R['scenarios_played'] = AC.groupby('key').size().reindex(R.key).values; R['scenarios'] = n_scen
        R['game'] = f'{tm[0]} @ {tm[1]}'; R['gi'] = gi; R['b2b'] = R.team.isin(pp)
        out_rows.append(R)
    return pd.concat(out_rows, ignore_index=True)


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
    ap.add_argument('--prices', nargs='+'); ap.add_argument('--price-time'); ap.add_argument('--no-fetch', action='store_true')
    ap.add_argument('--started', default='', help='games already under way, e.g. "DET @ ATL,CHA @ ORL": their logged predictions are left alone')
    a = ap.parse_args()
    (DATA / 'picks').mkdir(parents=True, exist_ok=True)   # saved so a news re-run can repeat this run with new lineups
    json.dump({k: v for k, v in vars(a).items()}, open(DATA / 'picks' / f'{a.date}_nba_runargs.json', 'w'), indent=1)
    paths = data.nba_paths() if a.no_fetch else data.fetch_nba()
    b, t = M.load(paths['box'], paths['team'])
    # last season's rates are the prior for every returning player (Dec 31 test, docs/EVALUATION.md)
    prev = data.nba_paths(NBA_SEASON - 1)['box']
    if not prev.exists(): data.fetch_nba(NBA_SEASON - 1)
    pb = pd.read_csv(prev, low_memory=False); pb['key'] = pb.athlete_display_name.map(M.norm); M.set_prior(pb); print('last-season priors', len(M.PRIOR))
    n = predlog.grade(nba_box=pd.read_csv(paths['box'], low_memory=False)); print('graded', n)
    params, note = weekly_refit('nba', a.date); print('blend', params, note)
    A, B, W = params['A'], params['B'], params['W']
    lineups = json.load(open(a.lineups))
    # trades the box scores don't show yet (data/roster_moves.json): out for the old team until he plays for the new one
    mv = DATA / 'roster_moves.json'
    if mv.exists():
        for m in json.load(open(mv))['moves']:
            if a.date < m['date']: continue
            k = M.norm(m['player']); mine = b[(b.key == k) & (b.game_date < a.date)]
            if len(mine) and mine.sort_values('game_date').team_abbreviation.iloc[-1] != m['from']: continue   # already played for the new team
            for g in lineups:
                for tm, lst in zip(g['teams'], g['lists']):
                    if RW.get(tm, tm) == m['from'] and all(M.norm(x[0]) != k for x in lst):
                        lst.append([m['player'], 'Out', f"traded to {m['to']} {m['date']}"]); print('roster move applied:', m['player'], 'out for', m['from'])
            # no games yet for the new team: carry his history over, so the new team's projection includes him
            if len(mine) and (mine.team == m['to']).sum() == 0:
                M.ARRIVALS.setdefault(m['to'], []).append((k, m['from'])); print('roster move applied:', m['player'], 'projected for', m['to'], 'from his', m['from'], 'history')
    R = project(a.date, lineups, json.loads(a.spreads), b, t)
    cw = DATA / 'backtests' / 'nba_correction.json'
    if cw.exists():   # correction layer (kept because it improved held-out log loss; see docs/BACKTEST.md)
        R = correction.correct_frame(R, json.load(open(cw))['weights_live'])
    projdir = DATA / 'projections'; projdir.mkdir(exist_ok=True)
    R = ranges.add_columns(R, 'nba'); R.to_csv(projdir / f'{a.date}_nba.csv', index=False)   # middle + 8-in-10 range
    h = b[b.game_date < a.date]
    created = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    rows = []
    # 1) every priced bet365 rung, when a snapshot exists
    stopped = scoreboard.stopped_bands()
    if a.prices:
        P = pd.concat([parse_prices(x) for x in a.prices], ignore_index=True); P['key'] = P.player.map(M.norm)
        for _, p in P.iterrows():
            r = R[R.key == p.key]
            if r.empty: continue
            r = r.iloc[0]; mp = float(r['dd'] if p.market == 'dd' else r.get(f'{p.market}{p.threshold}', np.nan))
            if np.isnan(mp): continue
            imp = market.implied(p.price); bp = float(market.blend(mp, imp, A, B, W))
            stake, ev = staking.kelly_stake(bp, p.price)
            if ('nba', p.market, scoreboard._band(p.price)) in stopped: stake = 0.0
            rows.append(dict(sport='nba', game_date=a.date, game=r.game, player=r['name'], team=r.team, market=p.market, threshold=p.threshold,
                             model_p=mp, price=p.price, price_time=a.price_time or created, implied=imp, market_p=float(market.market_prob(imp, A, B)),
                             blend_p=bp, edge=ev, stake=stake, list='ladder', model_version='nba-v7'))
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
                             price_to_beat=market.price_to_beat(pm, A, B, W), list='one_per_game', model_version='nba-v7'))
        # sleeper (25-42%) and long shot (10-22%): plus-money props where the model and the player's history
        # agree; one each per game, never the same player as the main pick
        used = {rows[-1]['player']} if ok else set()
        wide = []
        for _, r in gg.iterrows():
            hist = h[h.key == r.key]
            if hist.empty: continue
            for s, col, ths in [('pts', 'points', [20, 25, 30, 35]), ('reb', 'rebounds', [8, 10, 12, 13, 15]), ('ast', 'assists', [5, 7, 9, 10, 12])]:
                for th in ths:
                    pm = r.get(f'{s}{th}', np.nan)
                    if np.isnan(pm): continue
                    wide.append((pm - (hist[col] >= th).mean(), r, s, th, pm))
        for lst, lo, hi in [('sleeper', 0.25, 0.42), ('long_shot', 0.10, 0.22)]:
            c = [x for x in wide if lo <= x[4] <= hi and abs(x[0]) <= 0.10 and x[1]['name'] not in used]
            if c:
                gap, r, s, th, pm = max(c, key=lambda x: x[4]); used.add(r['name'])
                rows.append(dict(sport='nba', game_date=a.date, game=r.game, player=r['name'], team=r.team, market=s, threshold=th, model_p=pm,
                                 price_to_beat=market.price_to_beat(pm, A, B, W), list=lst, model_version='nba-v7'))
        d = gg.sort_values('dd', ascending=False).head(1)
        for _, r in d.iterrows():
            rows.append(dict(sport='nba', game_date=a.date, game=r.game, player=r['name'], team=r.team, market='dd', threshold=1, model_p=r.dd,
                             price_to_beat=market.price_to_beat(r.dd, A, B, W), list='dd_per_game', model_version='nba-v7'))
    started = [g.strip() for g in a.started.split(',') if g.strip()]
    rows = [r for r in rows if r['game'] not in started]   # never add or change a prediction once a game has started
    L0 = predlog.read()
    drop = ((L0.sport == 'nba') & (L0.game_date == a.date) & (L0.result == 'pending') & ~L0.game.isin(started)
            & L0.list.isin(['one_per_game', 'dd_per_game', 'sleeper', 'long_shot', 'ladder']))
    if drop.any():   # a re-run before tip-off replaces that game's pending predictions with the newer ones
        L0[~drop].to_csv(predlog.PRED_LOG, index=False)
    added = predlog.append(rows, created_at=created); print('logged', added, 'predictions at', created)
    sb = scoreboard.scoreboard(sport='nba')
    print('scoreboard', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in sb.items() if k != 'calibration'})
    print(evalreport.daily_text('nba'))   # game-clustered evaluation (docs/EVALUATION.md)
    money = staking.money_allowed(sb); print('money allowed:', money)
    ga = scoreboard.gap_audit('nba', a.date)
    if len(ga):
        ga.to_csv(DATA / 'picks' / f'{a.date}_nba_gap_audit.csv', index=False)
        print(f'gap audit: {len(ga)} priced rungs where my model and bet365 differ by 20+ points (check for a data error before trusting):')
        print(ga.head(10).round(2).to_string(index=False))
    L = predlog.read(); today = L[(L.game_date == a.date) & (L.sport == 'nba')]
    bets = staking.allocate(today[(today.stake > 0)]) if money else today.iloc[0:0]
    picks = today[today.list.isin(['one_per_game', 'dd_per_game', 'sleeper', 'long_shot'])]
    outdir = DATA / 'picks'; outdir.mkdir(exist_ok=True)
    picks.to_csv(outdir / f'{a.date}_nba_tracked.csv', index=False); bets.to_csv(outdir / f'{a.date}_nba_bets.csv', index=False)
    print(f'{len(picks)} tracked picks, {len(bets)} bets')


if __name__ == '__main__':
    main()
