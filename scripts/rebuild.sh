#!/usr/bin/env bash
# One command rebuilds everything from scratch: download real data, re-grade the log,
# rerun the walk-forward backtest, refit the correction layer, print the scoreboard against bet365
# and write this week's report.
set -euo pipefail
cd "$(dirname "$0")/.."
pip install -q pandas numpy scipy pyarrow statsmodels 2>/dev/null || pip install -q --break-system-packages pandas numpy scipy pyarrow statsmodels
python3 - <<'PY'
import sys; sys.path.insert(0, '.')
import pandas as pd
from propmodel import data, predlog, scoreboard
nba = data.fetch_nba(); data.fetch_nba(2026); nfl = data.fetch_nfl()
g = pd.read_csv(nfl['games']); g = g[g.season == 2026]
print('graded', predlog.grade(nba_box=pd.read_csv(nba['box'], low_memory=False),
                              nfl_week=pd.read_csv(nfl['week'], low_memory=False), nfl_games=g))
for sp in ('nba', 'nfl'):
    s = scoreboard.scoreboard(sport=sp)
    print(sp, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items() if k != 'calibration'})
PY
curl -s -f -L -o data/raw/nba/team_box_2026.csv https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_team_boxscores/team_box_2026.csv
python3 scripts/backtest_nba.py full
python3 scripts/fit_correction.py nba_full_predictions.csv.gz
python3 scripts/weekly_report.py
python3 scripts/evaluate_all.py > /dev/null && echo "evaluation: docs/reports/$(date +%F)_evaluation.md"
