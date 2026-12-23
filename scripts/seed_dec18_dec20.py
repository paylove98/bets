"""One-time: load the two pre-game bet365 snapshots captured before this repo existed into the prediction log.
Both were predicted before tip-off (Dec 18 ~4:20 PM ET, NY @ WSH; Dec 20 ~9:20 AM ET, JAX @ HOU)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd
from propmodel import predlog, market
from propmodel.config import DATA, BLEND
rows = []
E = pd.read_csv(DATA / 'archive' / '2026-12-18_nba_NY-WSH_model_vs_b365.csv')
for _, r in E.iterrows():
    th = int(r.prop.split('+')[0]); mk = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast'}[r.prop.split('+ ')[1]]
    A, B, W = BLEND['nba']['A'], BLEND['nba']['B'], BLEND['nba']['W']
    rows.append(dict(created_at='2026-12-18T21:20:00Z', sport='nba', game_date='2026-12-18', game='NY @ WSH', tip='7:00 PM', player=r['name'], team=r.team,
                     market=mk, threshold=th, model_p=r.mine, price=str(r.price), price_time='2026-12-18T21:20:00Z', implied=r.imp,
                     market_p=float(market.market_prob(r.imp, A, B)), blend_p=r.final, edge=r.ev, list='ladder', model_version='nba-v6'))
E = pd.read_csv(DATA / 'archive' / '2026-12-20_nfl_JAX-HOU_model_vs_b365.csv')
for _, r in E.iterrows():
    mk = {'RC': 'rec', 'RY': 'ryd', 'RU': 'rush', 'TD': 'td'}[r.mk]
    A, B, W = BLEND['nfl']['A'], BLEND['nfl']['B'], BLEND['nfl']['W']
    rows.append(dict(created_at='2026-12-20T14:20:00Z', sport='nfl', game_date='2026-12-20', game='JAX @ HOU', tip='1:00 PM', player=r['name'], team=r.team,
                     market=mk, threshold=int(r.th), model_p=r.mine, price=str(r.price), price_time='2026-12-20T14:20:00Z', implied=r.imp,
                     market_p=float(market.market_prob(r.imp, A, B)), blend_p=r.final, edge=r.ev, list='ladder', model_version='nfl-v7'))
print('added', predlog.append(rows))
