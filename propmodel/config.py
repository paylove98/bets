"""Settings for the prop-model project. The user's limits from the build prompt live here."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
RAW = DATA / 'raw'
LINEUPS = DATA / 'lineups'
PRICES = DATA / 'prices'
PRED_LOG = DATA / 'predictions' / 'predictions.csv'
BACKTESTS = DATA / 'backtests'

LIMITS = dict(
    # Money gate (approved by the user Dec 26, replaces "500 priced props and blend log loss below bet365's").
    # Per sport, every condition must hold; tests are game-clustered (docs/EVALUATION.md).
    money_gate=dict(min_games=40, min_props=300, min_games_for_tests=30, one_sided_z=1.645,
                    slope_range=(0.8, 1.25), max_abs_intercept=0.2),
    min_backtest_nights=60,           # walk-forward backtest length
    edge_threshold=0.05,              # bet only when blended edge (expected profit per $1) clears this
    kelly_fraction=0.25,              # fractional Kelly
    kelly_cap=0.02,                   # never more than 2% of bankroll on one prop (or one game's props together)
    daily_cap=0.05,                   # at most 5% of bankroll at risk per day
    band_stop_after=150,              # stop picking in a prop-type/price band still losing after this many graded would-be bets
    bankroll=10.00,
)

# Market calibration + blend, refit weekly from graded priced props (market.fit_blend).
# Starting values come from 2,444 NBA and 1,275 NFL graded bet365 props (Dec 14 2026).
BLEND = dict(
    nba=dict(A=-0.1769, B=1.0452, W=0.40),
    nfl=dict(A=-0.2553, B=0.8076, W=0.35),
)

SOURCES = dict(
    nba_box='https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores/player_box_{season}.csv',
    nba_team='https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_team_boxscores/team_box_{season}.csv',
    nba_sched='https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_schedules/nba_schedule_{season}.parquet',
    nfl_week='https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_{season}.csv',
    nfl_pbp='https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{season}.parquet',
    nfl_inj='https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_{season}.csv',
    nfl_roster='https://github.com/nflverse/nflverse-data/releases/download/weekly_rosters/roster_weekly_{season}.csv',
    nfl_games='https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv',
)
NBA_SEASON = 2027   # sportsdataverse labels the 2026-27 season 2027
NFL_SEASON = 2026
