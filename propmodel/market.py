"""bet365 prices -> probabilities, the market baseline, and the model/market blend.

One-sided "X+" props (bet365 ladders) have no opposite price, so the vig cannot be removed pairwise.
The market baseline for those is a calibration of bet365's implied probability fitted on graded props:
    market_p = sigmoid(A + B * logit(implied))
Two-sided markets (spread, total, moneyline) use the standard no-vig split.
Blend: final = sigmoid(W * logit(model) + (1 - W) * logit(market_p)).
"""
import numpy as np

EPS = 1e-4


def logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + np.exp(-np.asarray(x, float)))


def american_to_decimal(a):
    a = float(str(a).replace("'", '').replace('+', ''))
    return 1 + a / 100 if a > 0 else 1 + 100 / abs(a)


def decimal_to_american(d):
    return f'+{round((d - 1) * 100)}' if d >= 2 else f'-{round(100 / (d - 1))}'


def implied(a):
    return 1 / american_to_decimal(a)


def no_vig_pair(a, b):
    pa, pb = implied(a), implied(b)
    return pa / (pa + pb)


def market_prob(imp, A, B):
    return sigmoid(A + B * logit(imp))


def blend(model_p, imp, A, B, W):
    return sigmoid(W * logit(model_p) + (1 - W) * logit(market_prob(imp, A, B)))


def edge(prob, price):
    """Expected profit per $1 staked."""
    return prob * american_to_decimal(price) - 1


def price_to_beat(model_p, A, B, W, margin=0.05):
    """Shortest bet365 price at which the blended edge reaches `margin`."""
    for d in np.arange(1.05, 80, 0.005):
        if blend(model_p, 1 / d, A, B, W) * d >= 1 + margin:
            return decimal_to_american(d)
    return None


def log_loss(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS); y = np.asarray(y, float)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def brier(p, y):
    return float(((np.asarray(p, float) - np.asarray(y, float)) ** 2).mean())


def fit_blend(model_p, imp, y, prior=None, sd=(0.15, 0.15, 0.10)):
    """Fit A, B (market calibration) and W (model weight) by maximum likelihood with a Gaussian prior
    around the current values, so a small sample cannot swing the weights."""
    from scipy.optimize import minimize
    m, i, y = logit(model_p), logit(imp), np.asarray(y, float)
    prior = prior or dict(A=0.0, B=1.0, W=0.3)
    p0 = np.array([prior['A'], prior['B'], prior['W']]); s0 = np.array(sd)

    def nll(x):
        A, B, W = x
        p = np.clip(sigmoid(W * m + (1 - W) * (A + B * i)), EPS, 1 - EPS)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p)).sum() + 0.5 * (((x - p0) / s0) ** 2).sum()
    r = minimize(nll, p0, bounds=[(-2, 2), (0.3, 2.0), (0.0, 1.0)])
    return dict(A=float(r.x[0]), B=float(r.x[1]), W=float(r.x[2]), n=int(len(y)))
