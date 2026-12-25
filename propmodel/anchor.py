"""Market anchoring for simulated games: re-weight simulations (exponential tilting on each team's points) so
weighted average points equal the market-implied team totals. All other simulated stats keep their game, so box
scores and correlations stay consistent."""
import numpy as np
from scipy.optimize import minimize


def implied_team_totals(home_spread_line, total_line):
    """nflverse convention: spread_line > 0 means the home team is favoured by that many points."""
    return np.array([total_line / 2 - home_spread_line / 2, total_line / 2 + home_spread_line / 2])   # [away, home]


def tilt(score, targets):
    s = score - score.mean(0)
    def f(l):
        e = s @ l; e -= e.max(); w = np.exp(e); w /= w.sum()
        return np.sum(((w[:, None] * score).sum(0) - targets) ** 2)
    l = minimize(f, np.zeros(2), method='Nelder-Mead', options=dict(xatol=1e-7, fatol=1e-10, maxiter=4000)).x
    e = s @ l; e -= e.max(); w = np.exp(e); return w / w.sum()
