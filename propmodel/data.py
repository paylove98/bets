"""Download raw data (real stats only). Raw files are re-downloadable, so they are not committed."""
import subprocess
from .config import RAW, SOURCES, NBA_SEASON, NFL_SEASON


def _get(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + '.part')
    subprocess.run(['curl', '-s', '-f', '-L', '-o', str(tmp), url], check=True)
    tmp.replace(dest)
    return dest


def nba_paths(season=NBA_SEASON):
    d = RAW / 'nba'
    return dict(box=d / f'player_box_{season}.csv', team=d / f'team_box_{season}.csv', sched=d / f'schedule_{season}.parquet')


def nfl_paths(season=NFL_SEASON):
    d = RAW / 'nfl'
    return dict(week=d / f'stats_player_week_{season}.csv', pbp=d / f'play_by_play_{season}.parquet', inj=d / f'injuries_{season}.csv',
                roster=d / f'roster_weekly_{season}.csv', games=d / 'games.csv')


def fetch_nba(season=NBA_SEASON):
    p = nba_paths(season)
    _get(SOURCES['nba_box'].format(season=season), p['box'])
    _get(SOURCES['nba_team'].format(season=season), p['team'])
    _get(SOURCES['nba_sched'].format(season=season), p['sched'])
    return p


def fetch_nfl(season=NFL_SEASON):
    p = nfl_paths(season)
    for k, src in [('week', 'nfl_week'), ('pbp', 'nfl_pbp'), ('inj', 'nfl_inj'), ('roster', 'nfl_roster'), ('games', 'nfl_games')]:
        _get(SOURCES[src].format(season=season), p[k])
    return p
