"""'My projection' text for the NFL tab's pick rows: the middle (median) and the 8-in-10 range from the simulation.
    python scripts/report/nfl_sheet_rows.py DATE 'ORDER_JSON' > rows.json   (ORDER_JSON: games in bet365 order)
Rows come out in the sheet's order: game (bet365 order), then list (calls, sleepers, long shots, TD sleeper, most likely TD)."""
import sys, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import pandas as pd
from propmodel import ranges as G
from propmodel.reasons import NFLReasons
date, order = sys.argv[1], json.loads(sys.argv[2])
t = pd.read_csv(ROOT / f'data/picks/{date}_nfl.csv'); R = pd.read_csv(ROOT / f'data/projections/{date}_nfl.csv').set_index(['game', 'name'])
t['o'] = t.game.map(order.index); t['lo'] = t.list.map({'receptions_call': 0, 'receptions_sleeper': 1, 'long_shot': 2, 'td_sleeper': 3, 'td_most_likely': 4})
t = t.sort_values(['o', 'lo', 'model_p'], ascending=[True, True, False])
RS = NFLReasons(date); Rf = R.reset_index()
out = []
for _, r in t.iterrows():
    p = R.loc[(r.game, r.player)]
    recv = f"Middle {G.fmt(p, 'nfl', 'rec', 'catches')}, {G.fmt(p, 'nfl', 'ryd', 'yds')} on {p.mu_tgt:.0f} targets"
    rush = f"Middle {G.fmt(p, 'nfl', 'rush', 'rush yds')} on {p.mu_car:.0f} carries"
    if r.market in ('rec', 'ryd'): txt = recv
    elif r.market == 'rush': txt = rush
    else: txt = (rush if p.mu_car >= 5 else recv) + f"; TD chance {p.p_td * 100:.0f}%"
    mates = Rf[Rf.game == r.game]
    why = RS.text(p, mates, r.market if r.market != 'td' else ('rush' if p.mu_car >= 5 else 'rec'), r.threshold if r.market != 'td' else None)
    out.append(dict(player=r.player, list=r.list, text=txt, why=why))
print(json.dumps(out, ensure_ascii=False))
