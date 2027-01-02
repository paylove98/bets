"""Paired, game-clustered comparison of NFL walk-forward backtest configs against 'base'.
    python scripts/compare_nfl_configs.py cfg [cfg ...]"""
import sys, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import pandas as pd
from propmodel import evaluate as E
from propmodel.config import BACKTESTS

MK = {'rec': ('y_rec', range(2, 10)), 'ryd': ('y_ryd', range(20, 130, 10)), 'ru': ('y_rush', range(20, 130, 10))}
base = pd.read_csv(BACKTESTS / 'preds' / 'nfl_base.csv.gz')
out = {}
for name in sys.argv[1:]:
    a = pd.read_csv(BACKTESTS / 'preds' / f'nfl_{name}.csv.gz')
    m = a.merge(base, on=['game', 'team', 'key', 'week'], suffixes=('', '_b'))
    parts = []
    for mk, (y, lines) in MK.items():
        for t in lines:
            c = f'{mk}{t}'
            parts.append(pd.DataFrame({'mk': mk, 'g': m.game, 'p': m[c].clip(.002, .998), 'pb': m[c + '_b'].clip(.002, .998), 'y': (m[y] >= t).astype(int)}))
    D = pd.concat(parts, ignore_index=True)
    r = {'all': E.compare(D.p, D.pb, D.y, D.g)}
    r.update({mk: E.compare(x.p, x.pb, x.y, x.g) for mk, x in D.groupby('mk')})
    out[name] = r
    fm = lambda c: f"{c['mean']:+.5f} [{c['lo']:+.5f}, {c['hi']:+.5f}] p={c['p']:.4f}"
    print(f"{name} minus base ({r['all']['clusters']} games): all {fm(r['all'])} | catches {fm(r['rec'])} | rec yds {fm(r['ryd'])} | rush yds {fm(r['ru'])}")
json.dump(out, open(BACKTESTS / 'nfl_config_compare_jan2.json', 'w'), indent=1, default=float)
