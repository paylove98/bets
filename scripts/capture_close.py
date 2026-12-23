"""Attach closing bet365 prices (captured ~30 min before start) to the day's logged predictions.
    python scripts/capture_close.py --sport nba --date 2026-12-23 --prices data/prices/2026-12-23_nba_b365_close_DET-ATL.txt"""
import sys, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from propmodel import predlog, scoreboard
from run_daily import parse_prices
ap = argparse.ArgumentParser(); ap.add_argument('--sport', required=True); ap.add_argument('--date', required=True)
ap.add_argument('--prices', nargs='+', required=True); ap.add_argument('--time')
a = ap.parse_args()
import pandas as pd
snap = pd.concat([parse_prices(p) for p in a.prices], ignore_index=True)
print('closing prices attached:', predlog.attach_close(snap, a.sport, a.date, a.time))
print(scoreboard.clv_summary(sport=a.sport))
