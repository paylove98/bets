"""Rows for the NBA tab's pick blocks (one per game, sleepers/long shots, double-doubles) from a day's tracked file.
    python scripts/report/nba_sheet_rows.py DATE TIMES_JSON [NOTES_JSON] > rows.json"""
import sys, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import pandas as pd
from propmodel import nba_model as M, ranges as G
from propmodel.reasons import NBAReasons
date, T = sys.argv[1], json.loads(sys.argv[2]); note = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
t = pd.read_csv(ROOT / f'data/picks/{date}_nba_tracked.csv'); R = pd.read_csv(ROOT / f'data/projections/{date}_nba.csv').set_index('key')
b = pd.read_csv(ROOT / 'data/raw/nba/player_box_2027.csv', low_memory=False); b = b[b.game_date < date]
b['key'] = b.athlete_display_name.map(M.norm); b['mins'] = pd.to_numeric(b.minutes, errors='coerce'); b = b[b.mins > 0].sort_values('game_date')
col = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists'}; lab = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists'}
order = list(T)
RS = NBAReasons(date)
ra = ROOT / f'data/picks/{date}_nba_runargs.json'
SP = (json.load(open(ra)).get('spreads') or {}) if ra.exists() else {}
if isinstance(SP, str): SP = json.loads(SP)
def opp_of(game, team):
    a, h = [x.strip() for x in game.split('@')]
    return h if team == a else a
def why(r, market=None, thr=None):
    return RS.text(r.player, r.team, opp_of(r.game, r.team), market or r.market, thr if thr is not None else r.threshold, R.loc[M.norm(r.player)], SP.get(r.team))
def rec(r):
    g = b[b.key == M.norm(r.player)]
    s = ((g.points >= 10).astype(int) + (g.rebounds >= 10).astype(int) + (g.assists >= 10).astype(int) >= 2) if r.market == 'dd' else g[col[r.market]] >= r.threshold
    p = R.loc[M.norm(r.player)]
    return (f"Middle {G.fmt(p, 'nba', 'pts', 'pts')}, {G.fmt(p, 'nba', 'reb', 'reb')}, {G.fmt(p, 'nba', 'ast', 'ast')} in {p['min']:.0f} min. "
            f"{int(s.sum())} of {len(s)} games, {int(s.tail(10).sum())} of his last 10." + note.get(r.player, ''))
prop = lambda r: 'Double-double' if r.market == 'dd' else f"{int(r.threshold)}+ {lab[r.market]}"
beat = lambda x: "'" + (str(x) if str(x).startswith('-') else '+' + str(x).lstrip('+'))
row = lambda *a: list(a) + [None] * (11 - len(a))
rowy = lambda why_, *a: list(a) + [why_] + [None] * (10 - len(a))
out = {}
for L, k, lbl in [('one_per_game', 'opg', 'track'), ('dd_per_game', 'dd', None)]:
    x = t[t.list == L].copy(); x['o'] = x.game.map(order.index); x = x.sort_values('o')
    out[k] = [rowy(why(r), f"{T[r.game]} {r.game}", f"{r.player} ({r.team})", prop(r), f"{round(r.model_p * 100)}%", beat(r.price_to_beat), lbl, rec(r)) for r in x.itertuples()]
out['sl'] = []
for g in order:
    for L, nm in [('sleeper', 'Sleeper'), ('long_shot', 'Long shot')]:
        r = next(t[(t.list == L) & (t.game == g)].itertuples(), None)
        if r is None: continue
        out['sl'].append(rowy(why(r), f"{T[g]} {g}", f"{r.player} ({r.team})", prop(r), f"{round(r.model_p * 100)}%", beat(r.price_to_beat), nm, rec(r)))
th = ROOT / f'data/picks/{date}_nba_threes.csv'
if th.exists():
    x = pd.read_csv(th); x['o'] = x.game.map(order.index); x = x.sort_values('o')
    out['th'] = [rowy(why(r, 'fg3', r.line), f"{T[r.game]} {r.game}", f"{r.player} ({r.team})", f"{int(r.line)}+ threes", f"{round(r.p * 100)}%", beat(r.price_to_beat), 'Threes',
                     f"Middle {r.middle}, on about {r.mu_3pa:.0f} tries ({r.pct3 * 100:.0f}%) in {r.minutes:.0f} min. {r.record}. Season {r.season_avg}." + note.get(r.player, '')) for r in x.itertuples()]
print(json.dumps(out, ensure_ascii=False))
