"""One three-pointers pick per NBA game (tracked list 'threes_per_game').
    python scripts/threes_today.py --date YYYY-MM-DD
Needs that day's main run (data/projections/<date>_nba.csv) for minutes, lineups and injuries.
Rule (same as the one-per-game list): players projected for 22+ minutes and not questionable; lines 2+, 3+, 4+ threes;
model chance 30-62%; the player's season hit rate on that line within 10 points of the model; the most likely one wins."""
import sys, json, argparse, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'scripts'))
import numpy as np, pandas as pd
from propmodel import ranges, threes as T, nba_model as M, predlog, market
from propmodel.config import RAW, DATA, BACKTESTS
from run_daily import blend_params

ap = argparse.ArgumentParser(); ap.add_argument('--date', required=True); a = ap.parse_args()
b = pd.concat([pd.read_csv(RAW / f'nba/player_box_{s}.csv', low_memory=False) for s in (2026, 2027)], ignore_index=True)
b = b[b.season_type == 2]; b['key'] = b.athlete_display_name.map(M.norm)
d = T.prep(b); d = d[d.game_date < a.date]
L = T.league(d); S = T.latest_state(d, T.P3['decay'], a.date)
R = pd.read_csv(DATA / f'projections/{a.date}_nba.csv')
X = R[['key', 'name', 'team', 'game', 'gi', 'min', 'ques']].merge(S, on='key', how='left')
X['pos1'] = X.pos1.fillna('F'); X[['ew_a', 'ew_m', 'ew_min', 'ew_g']] = X[['ew_a', 'ew_m', 'ew_min', 'ew_g']].fillna(0)
rate, pct, conc = T.rates(X, L)
P = T.recalibrate(T.probs(rate, pct, conc, X['min'].values, n=20000), json.load(open(BACKTESTS / 'nba_threes.json'))['recal_weights'])
for j, t in enumerate(T.LINES): X[f'fg3_{t}'] = P[:, j]
X['mu_3pa'] = rate * X['min']; X['pct3'] = pct; X['mu_3pm'] = X.mu_3pa * X.pct3
X = ranges.add_columns(X, 'threes'); X.to_csv(DATA / f'projections/{a.date}_nba_threes.csv', index=False)
A, B, W = (blend_params('nba')[k] for k in ('A', 'B', 'W'))
cur = d[d.game_date >= '2026-10-01']
rows, out = [], []
for gi, g in X.groupby('gi'):
    g = g[(g['min'] >= 22) & (~g.ques)]; cands = []
    for _, r in g.iterrows():
        hist = cur[cur.key == r.key]
        if hist.empty: continue
        for t in (2, 3, 4):
            pm = r[f'fg3_{t}']
            if not 0.30 <= pm <= 0.62: continue
            hr = (hist.fgm3 >= t).mean()
            if abs(pm - hr) <= 0.10: cands.append((pm, t, r, hist))
    if not cands: continue
    pm, t, r, hist = max(cands, key=lambda c: c[0])
    ptb = market.price_to_beat(pm, A, B, W)
    rows.append(dict(sport='nba', game_date=a.date, game=r.game, player=r['name'], team=r.team, market='fg3', threshold=t, model_p=float(pm),
                     price_to_beat=ptb, list='threes_per_game', model_version='nba-threes-v1'))
    out.append(dict(game=r.game, player=r['name'], team=r.team, line=t, p=pm, price_to_beat=ptb, mu_3pa=r.mu_3pa, mu_3pm=r.mu_3pm, pct3=r.pct3, minutes=r['min'],
                    middle=ranges.fmt(r, 'threes', 'fg3', 'made'),
                    record=f"{int((hist.fgm3 >= t).sum())} of {len(hist)} games, {int((hist.fgm3.tail(10) >= t).sum())} of his last 10",
                    season_avg=f"{hist.fgm3.mean():.1f} made on {hist.fga3.mean():.1f} tries"))
L0 = predlog.read()
drop = (L0.sport == 'nba') & (L0.game_date == a.date) & (L0.result == 'pending') & (L0.list == 'threes_per_game')
if drop.any(): L0[~drop].to_csv(predlog.PRED_LOG, index=False)
print('logged', predlog.append(rows))
O = pd.DataFrame(out); O.to_csv(DATA / f'picks/{a.date}_nba_threes.csv', index=False)
print(O.round(3).to_string(index=False))
