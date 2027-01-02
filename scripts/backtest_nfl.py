"""Walk-forward NFL backtest (weeks 9 to the last completed week), players who recorded a stat that week.
Usage: python scripts/backtest_nfl.py [share_total]"""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from propmodel import nfl_model as M, data
from propmodel.market import log_loss
from propmodel.config import BACKTESTS
TAG = None
if len(sys.argv) > 1 and sys.argv[1].startswith('cfg:'):
    # Dec 31: named settings, e.g. cfg:rush059 or cfg:base; per-row predictions saved for paired, game-clustered tests
    TAG = sys.argv[1][4:]
    M.P.update({'base': {}, 'rush059': {'rush_k': 0.59}, 'snap05': {'snap_g': 0.5}, 'adot05': {'adot_g': 0.5}, 'posopp6': {'pos_opp_t': 6.0}}[TAG])
    if M.P['snap_g'] > 0:
        from propmodel.config import RAW; M.set_snaps(RAW / 'nfl/extra/snap_counts_2026.csv')
else:
    if len(sys.argv) > 1: M.P['share_total'] = float(sys.argv[1])
    if len(sys.argv) > 2: M.P['renorm'] = sys.argv[2] != 'old'; M.P['rb_carries'] = sys.argv[2] == 'rbcar'
paths = data.nfl_paths(); f, pbp = M.load(paths); tw = M.team_week(f)
g = pd.read_csv(paths['games']); last = int(f.week.max()); g = g[(g.season == 2026) & g.week.between(9, last)]
rows = []
for _, x in g.iterrows():
    for team, opp, home in [(x.home_team, x.away_team, 1), (x.away_team, x.home_team, 0)]:
        act = f[(f.team == team) & (f.week == x.week)]
        if act.empty: continue
        sp = x.spread_line if home else -x.spread_line; imp = x.total_line / 2 + sp / 2
        ti = M.team_inputs(f, tw, team, opp, x.week); pl = M.player_table(f, pbp, team, x.week, set())
        pl = pl[pl.key.isin(set(act.key)) & (pl.pos != 'QB')].reset_index(drop=True)
        if pl.empty: continue
        s = M.simulate(pl, ti, sp, imp, n=4000); a = act.drop_duplicates('key').set_index('key')
        for i, r in pl.iterrows():
            y = a.loc[r.key]
            d = dict(game=x.game_id, team=team, key=r.key, week=x.week, mu_rec=s['rec'][:, i].mean(), mu_ryd=s['ryd'][:, i].mean(), y_rec=y.receptions, y_ryd=y.receiving_yards,
                     y_rush=y.rushing_yards, y_td=int((y.receiving_tds + y.rushing_tds) > 0), p_td=(s['td'][:, i] > 0).mean())
            for t in ([3, 4, 5, 6] if TAG is None else range(2, 10)): d[f'rec{t}'] = (s['rec'][:, i] >= t).mean()
            for t in ([40, 60, 80] if TAG is None else range(20, 130, 10)): d[f'ryd{t}'] = (s['ryd'][:, i] >= t).mean()
            for t in ([50, 70] if TAG is None else range(20, 130, 10)): d[f'ru{t}'] = (s['rush'][:, i] >= t).mean()
            rows.append(d)
R = pd.DataFrame(rows); q = R[R.mu_rec >= 1]
if TAG is not None:
    (BACKTESTS / 'preds').mkdir(parents=True, exist_ok=True); R.round(4).to_csv(BACKTESTS / 'preds' / f'nfl_{TAG}.csv.gz', index=False)
res = dict(weeks=f'9-{last}', players=len(R), rec_mae=float((q.mu_rec - q.y_rec).abs().mean()), rec_bias=float((q.y_rec - q.mu_rec).mean()),
           ryd_mae=float((q.mu_ryd - q.y_ryd).abs().mean()), ryd_bias=float((q.y_ryd - q.mu_ryd).mean()))
for c, y in [('rec3', R.y_rec >= 3), ('rec4', R.y_rec >= 4), ('rec5', R.y_rec >= 5), ('rec6', R.y_rec >= 6), ('ryd40', R.y_ryd >= 40), ('ryd60', R.y_ryd >= 60),
             ('ryd80', R.y_ryd >= 80), ('ru50', R.y_rush >= 50), ('ru70', R.y_rush >= 70), ('p_td', R.y_td == 1)]:
    y = y.astype(int); res[c] = dict(logloss=log_loss(R[c], y), flat=log_loss(np.full(len(y), y.mean()), y), pred=float(R[c].mean()), actual=float(y.mean()))
res['avg_logloss'] = float(np.mean([v['logloss'] for k, v in res.items() if isinstance(v, dict)]))
BACKTESTS.mkdir(parents=True, exist_ok=True)
if TAG is not None: json.dump(res, open(BACKTESTS / f'nfl_cfg_{TAG}.json', 'w'), indent=1)
else: json.dump(res, open(BACKTESTS / f"nfl_share{M.P['share_total']}_{'rbcar' if M.P['rb_carries'] else 'renorm' if M.P['renorm'] else 'old'}.json", 'w'), indent=1)
print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in res.items() if not isinstance(v, dict)}))
print({k: (round(v['logloss'], 4), round(v['pred'], 3), round(v['actual'], 3)) for k, v in res.items() if isinstance(v, dict)})
