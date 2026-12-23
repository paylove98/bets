"""Fit the NBA correction layer from the walk-forward backtest predictions and test it on games it was not
trained on (train 2025-26, test 2026-27). Saves data/backtests/nba_correction.json with keep=True only if it
improved held-out log loss for the stat; live weights are refit on both seasons.
    python scripts/fit_correction.py [predictions file, default nba_full_predictions.csv.gz]"""
import sys, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from propmodel import correction as C
from propmodel.market import log_loss
from propmodel.config import BACKTESTS

f = BACKTESTS / (sys.argv[1] if len(sys.argv) > 1 else 'nba_full_predictions.csv.gz')
R = pd.read_csv(f); tr, te = R[R.season == '2025-26'], R[R.season == '2026-27']
W, Wall, res = C.fit_all(tr), C.fit_all(R), {}
for st in C.STAT_LINES:
    T = C._stack(te, st); p = C.apply(T, 'p', np.array(W[st]))
    res[st] = dict(raw=round(log_loss(T.p, T.y), 4), corrected=round(log_loss(p, T.y), 4), props=len(T))
    res[st]['keep'] = res[st]['corrected'] < res[st]['raw']
live = {st: w for st, w in Wall.items() if res[st]['keep']}
json.dump(dict(source=f.name, heldout=res, weights_live=live, weights_heldout_test=W,
               note='trained on 2025-26, tested on 2026-27; live weights refit on both seasons; only stats that improved are applied'),
          open(BACKTESTS / 'nba_correction.json', 'w'), indent=1)
for st, r in res.items(): print(f"{st}: raw {r['raw']} -> corrected {r['corrected']} ({r['props']} props) {'keep' if r['keep'] else 'drop'}")
