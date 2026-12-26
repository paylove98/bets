"""Evaluation report on everything logged: priced props vs bet365, tracked lists, closing line.
Used by the daily runs (short text) and scripts/evaluate_all.py (full report). Methods: docs/EVALUATION.md."""
import numpy as np, pandas as pd
from . import predlog, evaluate as E

# Proposed money gate (NOT active: the active gate is still LIMITS in config.py until the user approves a change)
GATE = dict(min_games=40, min_props=300, alpha=0.05, slope_range=(0.8, 1.25), max_abs_intercept=0.2)


def priced(log=None, sport=None):
    L = predlog.read() if log is None else log
    g = L[L.result.isin(['hit', 'miss']) & L.implied.notna()].copy()
    if sport: g = g[g.sport == sport]
    for c in ('model_p', 'implied', 'market_p', 'blend_p'): g[c] = pd.to_numeric(g[c], errors='coerce')
    g = g[(g.implied > 0.02) & (g.implied < 0.98)].dropna(subset=['model_p', 'implied', 'market_p', 'blend_p'])
    g['y'] = (g.result == 'hit').astype(int); g['gid'] = g.game_date + ' ' + g.game
    return g


def priced_section(sport, log=None):
    g = priced(log, sport)
    if g.empty: return dict(sport=sport, props=0, games=0)
    out = dict(sport=sport, props=len(g), games=int(g.gid.nunique()))
    out['blend_vs_bet365'] = E.compare(g.blend_p, g.market_p, g.y, g.gid)
    out['model_vs_bet365'] = E.compare(g.model_p, g.market_p, g.y, g.gid)
    out['per_game'] = g.assign(d=E.logloss_vec(g.blend_p, g.y) - E.logloss_vec(g.market_p, g.y)).groupby('gid').agg(props=('d', 'size'), blend_minus_bet365=('d', 'mean')).round(4).reset_index().to_dict('records')
    try: out['encompassing'] = E.encompassing(g.y, g.implied, g.model_p, g.gid)
    except Exception as e: out['encompassing'] = {'error': str(e)}
    out['calibration'] = {k: E.weak_calibration(g[k], g.y, g.gid) for k in ('model_p', 'market_p', 'blend_p')}
    out['ece_floor'] = {k: E.ece_vs_floor(g[k], g.y, sims=300) for k in ('model_p', 'blend_p')}
    out['games_needed'] = E.games_needed(out['blend_vs_bet365'])
    out['gate'] = gate_check(out)
    return out


def gate_check(s):
    """Proposed gate. Every condition must hold."""
    c = s['blend_vs_bet365']; enc = s.get('encompassing', {}); cal = s['calibration']['blend_p']
    testable = s['games'] >= 30   # cluster-robust intervals need about 30+ clusters; below that the tests don't count
    one_sided_ok = testable and c.get('se') and not np.isnan(c['se']) and (c['mean'] + 1.645 * c['se'] < 0)
    checks = {
        f"{GATE['min_games']}+ priced games": s['games'] >= GATE['min_games'],
        f"{GATE['min_props']}+ priced props": s['props'] >= GATE['min_props'],
        'blend beats bet365 (game-clustered, one-sided 95%)': bool(one_sided_ok),
        'model adds information to the price (encompassing b_mod > 0, 95%)': bool(testable and enc.get('b_mod_lo', -1) > 0),
        'blend calibrated (slope 0.8-1.25, |intercept| < 0.2)': bool(GATE['slope_range'][0] <= cal['slope'] <= GATE['slope_range'][1] and abs(cal['intercept']) < GATE['max_abs_intercept']),
    }
    return dict(checks=checks, passed=all(checks.values()))


def lists_section(log=None, sport=None, dates=None):
    L = predlog.read() if log is None else log
    g = L[L.result.isin(['hit', 'miss']) & (L.list != 'ladder')].copy()
    if sport: g = g[g.sport == sport]
    if dates: g = g[g.game_date.isin(dates)]
    g['model_p'] = pd.to_numeric(g.model_p); g['y'] = (g.result == 'hit').astype(int)
    rows = []
    for (sp, lst), x in g.groupby(['sport', 'list']):
        rows.append(dict(sport=sp, list=lst, **E.list_test(x.model_p.values, x.y.sum())))
    if len(g):
        for sp, x in g.groupby('sport'): rows.append(dict(sport=sp, list='ALL', **E.list_test(x.model_p.values, x.y.sum())))
    return pd.DataFrame(rows)


def clv_section(log=None):
    L = predlog.read() if log is None else log
    d = L[L.clv.notna()].copy()
    if d.empty: return {}
    d['model_p'] = pd.to_numeric(d.model_p); d['game'] = d.game_date + ' ' + d.game
    return E.clv_eval(d)


def fmt_ci(c, scale=1.0, nd=4):
    if c.get('se') is None or np.isnan(c.get('se', np.nan)): return f"{c['mean']*scale:+.{nd}f} (one game: no interval)"
    return f"{c['mean']*scale:+.{nd}f} [{c['lo']*scale:+.{nd}f}, {c['hi']*scale:+.{nd}f}]"


def daily_text(sport, log=None):
    """Short, honest status line for the daily run output."""
    s = priced_section(sport, log)
    if not s.get('props'): return f'{sport.upper()} evaluation: no priced props graded yet.'
    c = s['blend_vs_bet365']; enc = s.get('encompassing', {})
    lines = [f"{sport.upper()} evaluation: {s['props']} priced props from {s['games']} games (the sample that counts is games).",
             f"  blend minus bet365 log loss {fmt_ci(c)} (negative = better)" + ('' if c.get('enough') else f"; under 30 games, so the interval is not trustworthy"),
             f"  model's weight against the price (encompassing): {enc.get('w', float('nan')):.2f}, b_mod {enc.get('b_mod', float('nan')):+.2f} [{enc.get('b_mod_lo', float('nan')):+.2f}, {enc.get('b_mod_hi', float('nan')):+.2f}]",
             f"  proposed gate: {sum(s['gate']['checks'].values())} of {len(s['gate']['checks'])} conditions met; " + ('PASSED' if s['gate']['passed'] else 'not passed')]
    if s['games'] >= 10 and not np.isnan(s['games_needed']):
        lines.append(f"  at the current difference, about {max(30, int(s['games_needed']))} games would be needed to confirm it")
    else:
        lines.append(f"  too few games to estimate how many more are needed; the proposed gate asks for {GATE['min_games']}")
    return '\n'.join(lines)
