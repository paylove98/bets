"""Injury-news re-run (NBA). Compare a freshly fetched lineup file with the one used for today's run; if any
player's status changed, re-run the day with the new lineups and show which tracked picks changed.
    python scripts/rerun_on_news.py --date 2026-12-23 --new data/lineups/2026-12-23_nba_1830.json
Lineups come from RotoWire (fetched by Claude with WebFetch, since the workspace shell can't reach the site)."""
import sys, json, argparse, pathlib, subprocess, shutil
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import pandas as pd
from propmodel.config import DATA


def statuses(lineups):
    out = {}
    for g in lineups:
        for team, lst in zip(g['teams'], g['lists']):
            for row in lst:
                out[(team, row[0])] = row[1] or 'Start' if lst.index(row) < 5 else row[1] or 'Bench'
    return out


ap = argparse.ArgumentParser(); ap.add_argument('--date', required=True); ap.add_argument('--new', required=True)
ap.add_argument('--started', default='', help='games already under way (left alone), e.g. "DET @ ATL"'); a = ap.parse_args()
args = json.load(open(DATA / 'picks' / f'{a.date}_nba_runargs.json'))
old, new = statuses(json.load(open(args['lineups']))), statuses(json.load(open(a.new)))
changes = [(k, old.get(k, '-'), v) for k, v in new.items() if old.get(k, '-') != v] + [(k, v, '-') for k, v in old.items() if k not in new]
if not changes:
    print('no lineup changes: nothing to re-run'); sys.exit(0)
print('lineup changes:'); [print(f'  {p} ({t}): {o} -> {n}') for (t, p), o, n in changes]
before = pd.read_csv(DATA / 'picks' / f'{a.date}_nba_tracked.csv')
cmd = [sys.executable, str(ROOT / 'scripts' / 'run_daily.py'), '--date', a.date, '--lineups', a.new, '--spreads', args['spreads'], '--no-fetch']
if args.get('prices'): cmd += ['--prices'] + args['prices']
if args.get('price_time'): cmd += ['--price-time', args['price_time']]
if a.started: cmd += ['--started', a.started]
subprocess.run(cmd, check=True)
after = pd.read_csv(DATA / 'picks' / f'{a.date}_nba_tracked.csv')
k = ['list', 'game', 'player', 'market', 'threshold']
print('tracked picks now:')
for r in after.itertuples():
    tag = '' if ((before.list == r.list) & (before.player == r.player) & (before.threshold == r.threshold)).any() else '  <- new'
    print(f'  {r.list:13s} {r.game:10s} {r.player} ({r.team}) {r.market} {r.threshold}+ {r.model_p:.0%}{tag}')
