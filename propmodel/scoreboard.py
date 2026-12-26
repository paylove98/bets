"""Is the model beating bet365? Scored only on graded props that carry a real bet365 price
captured before the game."""
import numpy as np, pandas as pd
from .market import log_loss, brier
from .config import LIMITS
from . import predlog


def scoreboard(log=None, sport=None):
    log = predlog.read() if log is None else log
    g = log[log.result.isin(['hit', 'miss']) & log.implied.notna()]
    if sport: g = g[g.sport == sport]
    g = g[(g.implied > 0.02) & (g.implied < 0.98)]
    y = (g.result == 'hit').astype(int).values
    out = dict(n_priced=int(len(g)), target=LIMITS['money_gate']['min_props'], games=int((g.game_date + ' ' + g.game).nunique()),
               target_games=LIMITS['money_gate']['min_games'], gate_passed=False)
    if len(g) == 0: return out
    out.update(model_logloss=log_loss(g.model_p, y), market_logloss=log_loss(g.market_p, y), blend_logloss=log_loss(g.blend_p, y),
               raw_implied_logloss=log_loss(g.implied, y), model_brier=brier(g.model_p, y), market_brier=brier(g.market_p, y),
               blend_brier=brier(g.blend_p, y), hit_rate=float(y.mean()), mean_model=float(g.model_p.mean()), mean_market=float(g.market_p.mean()))
    bins = pd.cut(g.blend_p, [0, .1, .2, .35, .5, .65, .8, 1])
    out['calibration'] = g.assign(y=y).groupby(bins, observed=True).agg(n=('y', 'size'), predicted=('blend_p', 'mean'), actual=('y', 'mean')).round(3).reset_index().astype(str).values.tolist()
    # money gate (Dec 26): game-clustered tests in evalreport.gate_check
    if sport:
        from . import evalreport
        gc = evalreport.priced_section(sport, log)['gate']
        out['gate_passed'] = bool(gc['passed']); out['gate_checks'] = gc['checks']
    if out['games'] < out['target_games']:
        out['verdict'] = f"Not enough priced games yet ({out['games']} of {out['target_games']}; {out['n_priced']} props): no money."
    elif out['gate_passed']:
        out['verdict'] = 'Money gate passed: blend beats bet365 game-clustered, the model adds information, blend calibrated.'
    else:
        out['verdict'] = 'Money gate NOT passed: ' + ', '.join(k for k, v in out.get('gate_checks', {}).items() if not v) + '. No money.'
    return out


BANDS = [(-1e9, 100, 'favourite'), (100, 300, '+100 to +300'), (300, 900, '+301 to +900'), (900, 1e9, '+901 or longer')]


def _band(price):
    a = float(str(price).replace("'", '').replace('+', ''))
    v = a if a > 0 else -10000 / abs(a) if a != 0 else 0
    for lo, hi, name in BANDS:
        if lo < v <= hi or (name == 'favourite' and a < 0): return name
    return 'favourite'


def by_band(log=None):
    """Results by sport, prop type and price band on graded priced props. 'bets' are the props the
    betting rule would have taken (blended edge >= threshold); a band is stopped once it has
    band_stop_after graded bets and is still losing."""
    log = predlog.read() if log is None else log
    g = log[log.result.isin(['hit', 'miss']) & log.price.notna()].copy()
    if g.empty: return pd.DataFrame()
    g['y'] = (g.result == 'hit').astype(int); g['band'] = g.price.map(_band)
    from .market import american_to_decimal
    g['dec'] = g.price.map(american_to_decimal); g['bet'] = g.edge >= LIMITS['edge_threshold']
    g['profit'] = np.where(g.y == 1, g.dec - 1, -1.0)
    rows = []
    for (sp, mk, bd), x in g.groupby(['sport', 'market', 'band']):
        bt = x[x.bet]
        rows.append(dict(sport=sp, market=mk, band=bd, props=len(x), model_logloss=log_loss(x.model_p, x.y), market_logloss=log_loss(x.market_p, x.y),
                         blend_logloss=log_loss(x.blend_p, x.y), bets=len(bt), bet_roi=float(bt.profit.mean()) if len(bt) else np.nan,
                         clv_bets=float(bt.clv.mean()) if len(bt) and bt.clv.notna().any() else np.nan,
                         stopped=bool(len(bt) >= LIMITS['band_stop_after'] and bt.profit.mean() < 0)))
    return pd.DataFrame(rows)


def stopped_bands(log=None):
    t = by_band(log)
    return set() if t.empty else {(r.sport, r.market, r.band) for r in t.itertuples() if r.stopped}


def clv_summary(log=None, sport=None):
    log = predlog.read() if log is None else log
    g = log[log.clv.notna()]
    if sport: g = g[g.sport == sport]
    bets = g[g.edge >= LIMITS['edge_threshold']]
    return dict(priced_with_close=int(len(g)), mean_clv_all=float(g.clv.mean()) if len(g) else None,
                would_be_bets=int(len(bets)), mean_clv_bets=float(bets.clv.mean()) if len(bets) else None,
                share_bets_beating_close=float((bets.clv > 0).mean()) if len(bets) else None)


def gap_audit(sport, game_date, min_gap=0.20):
    """Priced rungs where the model and bet365's implied chance differ by more than min_gap. Big gaps have
    mostly been model errors (a missing player, a role change, a stale minutes or share estimate), so
    they are listed to be checked before anyone trusts them, never treated as bets on their own."""
    L = predlog.read()
    t = L[(L.sport == sport) & (L.game_date == game_date) & (L.list == 'ladder')].copy()
    if t.empty: return t
    for c in ('model_p', 'implied'): t[c] = pd.to_numeric(t[c], errors='coerce')
    t['gap'] = t.model_p - t.implied
    return t[t.gap.abs() >= min_gap].sort_values('gap', key=abs, ascending=False)[['game', 'player', 'team', 'market', 'threshold', 'price', 'model_p', 'implied', 'gap']]
