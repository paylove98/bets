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
    out = dict(n_priced=int(len(g)), target=LIMITS['min_graded_props_for_money'])
    if len(g) == 0: return out
    out.update(model_logloss=log_loss(g.model_p, y), market_logloss=log_loss(g.market_p, y), blend_logloss=log_loss(g.blend_p, y),
               raw_implied_logloss=log_loss(g.implied, y), model_brier=brier(g.model_p, y), market_brier=brier(g.market_p, y),
               blend_brier=brier(g.blend_p, y), hit_rate=float(y.mean()), mean_model=float(g.model_p.mean()), mean_market=float(g.market_p.mean()))
    bins = pd.cut(g.blend_p, [0, .1, .2, .35, .5, .65, .8, 1])
    out['calibration'] = g.assign(y=y).groupby(bins, observed=True).agg(n=('y', 'size'), predicted=('blend_p', 'mean'), actual=('y', 'mean')).round(3).reset_index().astype(str).values.tolist()
    if out['n_priced'] < out['target']:
        out['verdict'] = f"Not enough priced props yet ({out['n_priced']} of {out['target']}): no money."
    elif out['blend_logloss'] < out['market_logloss']:
        out['verdict'] = 'Blend beats bet365 on held-out props: money allowed under the staking rule.'
    else:
        out['verdict'] = 'Blend does NOT beat bet365 after the target sample: recommend no money.'
    return out
