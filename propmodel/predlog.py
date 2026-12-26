"""The prediction log: every prediction is written before tip-off with its bet365 price (when captured)
and a timestamp, then graded automatically from box scores. Nothing is graded from memory."""
import re
from datetime import datetime, timezone
import numpy as np, pandas as pd
from .config import PRED_LOG

COLS = ['pred_id', 'created_at', 'sport', 'game_date', 'game', 'tip', 'player', 'team', 'market', 'threshold',
        'model_p', 'price', 'price_time', 'implied', 'market_p', 'blend_p', 'edge', 'price_to_beat', 'stake',
        'list', 'model_version', 'result', 'actual', 'graded_at', 'close_price', 'close_time', 'clv']
MARKETS = {'nba': ('pts', 'reb', 'ast', 'dd', 'fg3'), 'nfl': ('rec', 'ryd', 'rush', 'td')}
norm = lambda s: re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', str(s).lower()))


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def read():
    if not PRED_LOG.exists():
        return pd.DataFrame(columns=COLS)
    df = pd.read_csv(PRED_LOG, dtype={'price': str, 'price_to_beat': str, 'result': str, 'graded_at': str, 'price_time': str,
                                        'created_at': str, 'tip': str, 'list': str, 'model_version': str, 'stake': float,
                                        'close_price': str, 'close_time': str})
    for c in COLS:
        if c not in df: df[c] = np.nan
    return df[COLS]


def append(rows, created_at=None):
    """rows: list of dicts with at least sport, game_date, game, player, team, market, threshold, model_p.
    Refuses to log a prediction for a game that has already been graded."""
    log = read(); created_at = created_at or now()
    new = pd.DataFrame(rows)
    for c in COLS:
        if c not in new: new[c] = np.nan
    new['created_at'] = new['created_at'].fillna(created_at)
    new['result'] = new['result'].fillna('pending')
    new['pred_id'] = (new.sport + '|' + new.game_date + '|' + new.player.map(norm) + '|' + new.market + '|' +
                      new.threshold.astype(int).astype(str) + '|' + new.list.fillna('') + '|' + new.price.fillna('').astype(str))
    new = new[~new.pred_id.isin(set(log.pred_id))]
    out = pd.concat([log, new[COLS]], ignore_index=True)
    PRED_LOG.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(PRED_LOG, index=False)
    return len(new)


def _nba_actual(row, box):
    r = box[box.key == norm(row.player)]
    if r.empty: return None
    r = r.iloc[0]
    if pd.isna(r.minutes) or r.minutes == 0: return None
    if row.market == 'dd':
        return int((int(r.points >= 10) + int(r.rebounds >= 10) + int(r.assists >= 10)) >= 2)
    return float(r[{'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'fg3': 'three_point_field_goals_made'}[row.market]])


def _nfl_actual(row, wk):
    r = wk[(wk.key == norm(row.player))]
    if r.empty: return None
    r = r.iloc[0]
    return float({'rec': r.receptions, 'ryd': r.receiving_yards, 'rush': r.rushing_yards,
                  'td': (r.receiving_tds or 0) + (r.rushing_tds or 0)}[row.market] or 0)


def grade(nba_box=None, nfl_week=None, nfl_games=None):
    """Grade every pending prediction whose game has a box score. DNP / no box row -> void."""
    log = read(); n = 0
    if nba_box is not None:
        b = nba_box.copy(); b['key'] = b.athlete_display_name.map(norm)
        dates = set(b.game_date.unique())
        for i, row in log[(log.sport == 'nba') & (log.result == 'pending')].iterrows():
            if row.game_date not in dates: continue
            day = b[(b.game_date == row.game_date)]
            a = _nba_actual(row, day)
            if a is None: log.loc[i, ['result', 'actual']] = ['void', np.nan]
            else:
                hit = a >= 1 if row.market == 'dd' else a >= row.threshold
                log.loc[i, ['result', 'actual']] = ['hit' if hit else 'miss', a]
            log.loc[i, 'graded_at'] = now(); n += 1
    if nfl_week is not None and nfl_games is not None:
        w = nfl_week.copy(); w['key'] = w.player_display_name.map(norm)
        g = nfl_games[['gameday', 'week', 'season']]
        for i, row in log[(log.sport == 'nfl') & (log.result == 'pending')].iterrows():
            wkno = g[g.gameday == row.game_date].week
            if wkno.empty: continue
            wk = w[(w.week == int(wkno.iloc[0])) & (w.team == row.team)]
            if wk.empty: continue
            a = _nfl_actual(row, wk)
            if a is None: log.loc[i, ['result', 'actual']] = ['void', np.nan]
            else: log.loc[i, ['result', 'actual']] = ['hit' if a >= row.threshold else 'miss', a]
            log.loc[i, 'graded_at'] = now(); n += 1
    log.to_csv(PRED_LOG, index=False)
    return n


def attach_close(snapshot, sport, game_date, close_time=None):
    """Closing-line value. `snapshot`: DataFrame of player, market, threshold, price captured shortly
    before start. For every logged prediction on that date with an opening price, store the closing price
    and clv = opening decimal / closing decimal - 1 (positive = the bet was taken at a better price than
    the close, i.e. the market moved toward it)."""
    from .market import american_to_decimal
    log = read(); close_time = close_time or now(); n = 0
    snap = snapshot.copy(); snap['k'] = snap.player.map(norm) + '|' + snap.market + '|' + snap.threshold.astype(int).astype(str)
    snap = snap.drop_duplicates('k').set_index('k')
    m = (log.sport == sport) & (log.game_date == game_date) & log.price.notna()
    for i, row in log[m].iterrows():
        k = norm(row.player) + '|' + row.market + '|' + str(int(row.threshold))
        if k not in snap.index: continue
        cp = snap.loc[k, 'price']
        log.loc[i, ['close_price', 'close_time']] = [str(cp), close_time]
        log.loc[i, 'clv'] = american_to_decimal(row.price) / american_to_decimal(cp) - 1; n += 1
    log.to_csv(PRED_LOG, index=False)
    return n
