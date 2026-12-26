"""Post-game grading of a saved NFL game simulation against the real box score.
    python scripts/postmortem_nfl.py DATE AWAY@HOME [--market-lines JSON]
Uses data/gamesims/<DATE>_<AWAY@HOME>.npz (20k simulated games) and the report's data.json lines.
Views: 'market' = simulations tilted so team means match the market's implied team totals; 'model' = raw.
Percentiles are mid-percentiles (P(X < actual) + P(X = actual)/2): 50 = right on the median.
One game is one observation: this report looks for data and process errors and records outcomes for the
running tallies; it does not judge the model (docs/EVALUATION.md)."""
import sys, json, argparse, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from propmodel import anchor, evaluate as E, nfl_model as M

ap = argparse.ArgumentParser(); ap.add_argument('date'); ap.add_argument('game'); ap.add_argument('--market-lines', default='{}')
ap.add_argument('--report', default='/home/claude/report/data.json'); a = ap.parse_args()
away, home = a.game.split('@')
z = np.load(ROOT / f'data/gamesims/{a.date}_{a.game}.npz'); nm = json.loads(str(z['names'])); sc = z['score']
REP = next(g for g in json.load(open(a.report)) if g['meta']['key'] == a.game); meta = REP['meta']
spread_line = meta['spread'] * (1 if meta['fav'] == home else -1)   # nflverse sign: >0 = home favoured
W = {'market': anchor.tilt(sc, anchor.implied_team_totals(spread_line, meta['total'])), 'model': np.full(len(sc), 1 / len(sc))}
pct = lambda x, v, w: float(100 * ((w * (x < v)).sum() + 0.5 * (w * (x == v)).sum()))
mean = lambda x, w: float((w * x).sum())

wk = pd.read_csv(ROOT / 'data/raw/nfl/stats_player_week_2026.csv', low_memory=False)
G = pd.read_csv(ROOT / 'data/raw/nfl/games.csv'); G = G[(G.season == 2026) & (G.away_team == away) & (G.home_team == home) & (G.gameday == a.date)]
if G.empty or pd.isna(G.home_score.iloc[0]): sys.exit('no final score yet')
week = int(G.week.iloc[0]); AS, HS = float(G.away_score.iloc[0]), float(G.home_score.iloc[0])
box = wk[(wk.week == week) & wk.team.isin([away, home])].copy(); box['key'] = box.player_display_name.map(M.norm)
pbp = pd.read_parquet(ROOT / 'data/raw/nfl/play_by_play_2026.parquet'); pbp = pbp[pbp.game_id == G.game_id.iloc[0]]


def team_actual(t):
    p = pbp[pbp.posteam == t]; b = box[box.team == t]; qb = b[b.attempts > 0].sort_values('attempts', ascending=False)
    q = qb.iloc[0] if len(qb) else None
    scr = p[p.qb_scramble == 1]
    return {'Pass attempts (throws)': q.attempts - 0 if q is not None else 0, 'Completions': q.completions if q is not None else 0,
            'Passing yards (gross)': q.passing_yards if q is not None else 0, 'Passing TDs': q.passing_tds if q is not None else 0,
            'Interceptions': q.passing_interceptions if q is not None else 0, 'Sacks': q.sacks_suffered if q is not None else 0,
            'Scrambles': len(scr), 'Team rushing yards': b.rushing_yards.sum(), 'Punts': int(p.punt_attempt.fillna(0).sum()),
            'FG made': int((p.field_goal_result == 'made').sum()), 'Fumbles lost': int(p.fumble_lost.fillna(0).sum()),
            'Touchdowns': int(((pbp.touchdown == 1) & (pbp.td_team == t)).sum()), 'First downs': int(p.first_down.fillna(0).sum())}


TSMAP = {'Pass attempts (throws)': 'att', 'Completions': 'cmp', 'Passing yards (gross)': 'pyd', 'Passing TDs': 'ptd', 'Interceptions': 'int', 'Sacks': 'sack',
         'Scrambles': 'scr', 'Punts': 'punt', 'FG made': 'fg', 'Fumbles lost': 'fum', 'Touchdowns': 'td', 'First downs': 'first'}
out = {'game': a.game, 'date': a.date, 'final': [AS, HS], 'team': [], 'players': [], 'props': [], 'tds': [], 'market_lines': [], 'missing': []}
for name, x, v in [(f'{away} points', sc[:, 0], AS), (f'{home} points', sc[:, 1], HS), ('Total points', sc.sum(1), AS + HS), (f'{home} margin', sc[:, 1] - sc[:, 0], HS - AS)]:
    out['team'].append(dict(stat=name, actual=v, **{f'{k}_mean': mean(x, w) for k, w in W.items()}, **{f'{k}_pct': pct(x, v, w) for k, w in W.items()}))
for side, t in ((0, away), (1, home)):
    act = team_actual(t)
    for stat, v in act.items():
        x = (z['TS_rushyd'][:, side] + z['TS_scry'][:, side]) if stat == 'Team rushing yards' else z[f'TS_{TSMAP[stat]}'][:, side]
        out['team'].append(dict(stat=f'{t} {stat}', actual=float(v), **{f'{k}_mean': mean(x, w) for k, w in W.items()}, **{f'{k}_pct': pct(x, v, w) for k, w in W.items()}))
    # players
    sd = 'away' if side == 0 else 'home'; qbname = meta['qb'][side]
    for kind, stats in (('tgt', [('tgt', 'targets'), ('rec', 'receptions'), ('ryd', 'receiving_yards'), ('rtd', 'receiving_tds')]),
                        ('car', [('car', 'carries'), ('uyd', 'rushing_yards'), ('utd', 'rushing_tds')])):
        for i, n in enumerate(nm[sd][kind]):
            r = box[box.key == M.norm(n)]; actual_row = r.iloc[0] if len(r) else None
            for s, col in stats:
                x = z[f'P{side}_{s}'][:, i].astype(float)
                if n == qbname and s in ('car', 'uyd'): x = x + z[f'TS_{"scr" if s == "car" else "scry"}'][:, side]
                v = float(actual_row[col]) if actual_row is not None else 0.0
                out['players'].append(dict(team=t, player=n, stat=s, actual=v, played=actual_row is not None, **{f'{k}_mean': mean(x, w) for k, w in W.items()}, **{f'{k}_pct': pct(x, v, w) for k, w in W.items()}))
    simmed = {M.norm(n) for n in nm[sd]['tgt'] + nm[sd]['car']} | {M.norm(qbname)}
    for r in box[(box.team == t) & ((box.targets > 0) | (box.carries > 0))].itertuples():
        if r.key not in simmed: out['missing'].append(dict(team=t, player=r.player_display_name, targets=r.targets, carries=r.carries, rec_yds=r.receiving_yards, rush_yds=r.rushing_yards))

# report props (fair lines) and TD chances, both views
ACT = {'Passing yards': 'passing_yards', 'Completions': 'completions', 'Pass attempts': 'attempts', 'Passing TDs': 'passing_tds', 'Interceptions': 'passing_interceptions',
       'Rushing yards': 'rushing_yards', 'Rush attempts': 'carries', 'Receptions': 'receptions', 'Receiving yards': 'receiving_yards'}
for view in ('market', 'model'):
    for s, t in (('away', away), ('home', home)):
        T = REP['views'][view]['teams'][s]
        for p in T['props']:
            r = box[box.key == M.norm(p['player'])]
            if r.empty: continue
            v = float(r.iloc[0][ACT[p['market']]]); y = int(v > p['line'])
            out['props'].append(dict(view=view, team=t, player=p['player'], market=p['market'], line=p['line'], p_over=p['p_over'], actual=v, over=y,
                                     logloss=float(E.logloss_vec([p['p_over']], [y])[0])))
        for d in T['tds']:
            r = box[box.key == M.norm(d['player'])]
            sc_td = int(len(r) and (r.iloc[0].rushing_tds + r.iloc[0].receiving_tds) > 0)
            out['tds'].append(dict(view=view, team=t, player=d['player'], p=d['p'], scored=sc_td, played=bool(len(r))))
# real market lines found after the fact (optional), priced from the simulated distributions
for item in json.loads(a.market_lines).get('lines', []):
    side = 0 if item['team'] == away else 1; sd = 'away' if side == 0 else 'home'; kind, s = {'rec_yds': ('tgt', 'ryd'), 'rec': ('tgt', 'rec'), 'rush_yds': ('car', 'uyd')}[item['market']]
    i = nm[sd][kind].index(item['player']); x = z[f'P{side}_{s}'][:, i].astype(float)
    r = box[box.key == M.norm(item['player'])]; v = float(r.iloc[0][{'rec_yds': 'receiving_yards', 'rec': 'receptions', 'rush_yds': 'rushing_yards'}[item['market']]]) if len(r) else 0.0
    y = int(v > item['line'])
    out['market_lines'].append(dict(**item, actual=v, over=y, **{f'{k}_p_over': float((w * (x > item['line'])).sum()) for k, w in W.items()}))

json.dump(out, open(ROOT / f'data/gamesims/{a.date}_{a.game}_postmortem.json', 'w'), indent=1, default=float)
print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in out.items()}))
