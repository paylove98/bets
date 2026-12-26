"""Evaluation, done the way forecasting and betting research says it should be done.
Reasons and sources: docs/EVALUATION.md.

Ground rules this module enforces
1. Score probabilities with strictly proper scores (log loss, Brier), never hit rate or units.
2. Props from one game are not independent (shared pace, script, minutes): every comparison and
   interval is clustered by GAME. The sample size that matters is the number of games, not props.
3. "Better than bet365" means the game-clustered interval of (model loss - bet365 loss) excludes zero,
   and the model adds information in a horse-race regression against the price (encompassing test).
4. Calibration is checked at three levels: mean (calibration-in-the-large), weak (intercept and
   slope of y on logit p) and moderate (reliability bins against a simulated perfect-calibration floor).
5. Tracked lists without real prices are judged by hits against the Poisson-binomial distribution of
   their own probabilities. Units at the "price to beat" are circular (the price comes from the model)
   and are not evidence of anything.
6. Feature tests are paired, clustered, logged in data/backtests/registry.csv and Holm-corrected for the number tried.
"""
import numpy as np, pandas as pd
from scipy import stats

EPS = 1e-6


def _p(p): return np.clip(np.asarray(p, float), EPS, 1 - EPS)
def logit(p): p = _p(p); return np.log(p / (1 - p))
def logloss_vec(p, y): p = _p(p); y = np.asarray(y, float); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def brier_vec(p, y): return (np.asarray(p, float) - np.asarray(y, float)) ** 2
LOSS = {'log': logloss_vec, 'brier': brier_vec}


# ---------- clustered inference ----------
def cluster_stats(d, clusters, B=4000, seed=0, alpha=0.05):
    """Mean of d with a cluster-robust standard error and a cluster bootstrap interval.
    p is two-sided from a t distribution with (clusters - 1) df; p_below0 = bootstrap share of means < 0."""
    df = pd.DataFrame({'d': np.asarray(d, float), 'c': np.asarray(clusters)}).dropna()
    g = df.groupby('c').d.agg(['sum', 'count']); s, n = g['sum'].values, g['count'].values; G = len(g)
    mean = s.sum() / n.sum()
    out = dict(mean=float(mean), n=int(n.sum()), clusters=int(G))
    if G < 2:
        return {**out, 'se': np.nan, 'lo': np.nan, 'hi': np.nan, 't': np.nan, 'p': np.nan, 'p_below0': np.nan, 'enough': False}
    se = np.sqrt(G / (G - 1) * np.sum((s - mean * n) ** 2)) / n.sum()
    rng = np.random.default_rng(seed); idx = rng.integers(0, G, (B, G))
    bm = s[idx].sum(1) / n[idx].sum(1)
    lo, hi = np.quantile(bm, [alpha / 2, 1 - alpha / 2]); t = mean / se if se > 0 else np.nan
    return {**out, 'se': float(se), 'lo': float(lo), 'hi': float(hi), 't': float(t), 'p': float(2 * stats.t.sf(abs(t), G - 1)) if se > 0 else np.nan,
            'p_below0': float((bm < 0).mean()), 'enough': G >= 30}


def compare(pa, pb, y, clusters, kind='log', **kw):
    """Paired comparison of two forecasters on the same outcomes. mean < 0 means A is better.
    (Diebold-Mariano logic on the loss differential, with game-clustered dependence.)"""
    d = LOSS[kind](pa, y) - LOSS[kind](pb, y)
    r = cluster_stats(d, clusters, **kw)
    r['loss_a'] = float(LOSS[kind](pa, y).mean()); r['loss_b'] = float(LOSS[kind](pb, y).mean())
    r['skill'] = 1 - r['loss_a'] / r['loss_b'] if r['loss_b'] > 0 else np.nan   # >0: A better, as a share of B's loss
    return r


def holm(pvals):
    p = np.asarray(pvals, float); m = len(p); o = np.argsort(p); adj = np.empty(m)
    run = 0.0
    for k, i in enumerate(o):
        run = max(run, min(1.0, (m - k) * p[i])); adj[i] = run
    return adj


# ---------- calibration and discrimination ----------
def wilson(k, n, z=1.96):
    if n == 0: return (np.nan, np.nan)
    ph = k / n; den = 1 + z * z / n; c = (ph + z * z / (2 * n)) / den; h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def reliability(p, y, bins=10):
    """Quantile bins: n, mean forecast, observed rate with a Wilson 95% interval, and whether the forecast sits inside it."""
    df = pd.DataFrame({'p': np.asarray(p, float), 'y': np.asarray(y, float)})
    df['bin'] = pd.qcut(df.p.rank(method='first'), min(bins, max(1, len(df) // 15)), labels=False)
    rows = []
    for b, x in df.groupby('bin'):
        lo, hi = wilson(x.y.sum(), len(x))
        rows.append(dict(n=len(x), forecast=x.p.mean(), observed=x.y.mean(), lo=lo, hi=hi, inside=bool(lo <= x.p.mean() <= hi)))
    return pd.DataFrame(rows)


def ece(p, y, bins=10):
    t = reliability(p, y, bins); return float((t.n * (t.forecast - t.observed).abs()).sum() / t.n.sum())


def ece_vs_floor(p, y, bins=10, sims=500, seed=1):
    """ECE compared with what a PERFECTLY calibrated forecaster would show at this sample size
    (outcomes simulated from p itself). ratio ~1 or below = no detectable miscalibration."""
    p = np.asarray(p, float); e = ece(p, y, bins); rng = np.random.default_rng(seed)
    null = np.array([ece(p, rng.random(len(p)) < p, bins) for _ in range(sims)])
    return dict(ece=e, floor_median=float(np.median(null)), ratio=float(e / np.median(null)) if np.median(null) > 0 else np.nan,
                p_value=float((null >= e).mean()))


def spiegelhalter(p, y):
    p = _p(p); y = np.asarray(y, float)
    z = np.sum((y - p) * (1 - 2 * p)) / np.sqrt(np.sum((1 - 2 * p) ** 2 * p * (1 - p)))
    return dict(z=float(z), p=float(2 * stats.norm.sf(abs(z))))


def _glm(y, X, clusters=None, offset=None):
    import statsmodels.api as sm
    m = sm.GLM(np.asarray(y, float), X, family=sm.families.Binomial(), offset=offset)
    if clusters is not None and len(pd.unique(clusters)) >= 2:
        return m.fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(np.asarray(clusters))[0]})
    return m.fit()


def weak_calibration(p, y, clusters=None):
    """Calibration intercept (target 0; >0 = forecasts too low on average) and slope (target 1;
    <1 = forecasts too extreme, >1 = too timid). Van Calster et al. hierarchy."""
    import statsmodels.api as sm
    lp = logit(p)
    a = _glm(y, np.ones((len(lp), 1)), clusters, offset=lp)
    b = _glm(y, sm.add_constant(lp), clusters)
    return dict(intercept=float(a.params[0]), intercept_se=float(a.bse[0]), slope=float(b.params[1]), slope_se=float(b.bse[1]),
                slope_lo=float(b.params[1] - 1.96 * b.bse[1]), slope_hi=float(b.params[1] + 1.96 * b.bse[1]))


def murphy(p, y, bins=10):
    """Brier = reliability - resolution + uncertainty (Murphy 1973), on quantile bins."""
    t = reliability(p, y, bins); N = t.n.sum(); ybar = float(np.average(t.observed, weights=t.n))
    rel = float((t.n * (t.forecast - t.observed) ** 2).sum() / N); res = float((t.n * (t.observed - ybar) ** 2).sum() / N)
    return dict(brier=float(brier_vec(p, y).mean()), reliability=rel, resolution=res, uncertainty=ybar * (1 - ybar))


def auc(p, y):
    y = np.asarray(y, int); r = stats.rankdata(p); n1 = y.sum(); n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else np.nan


# ---------- does the model know something the price doesn't? ----------
def encompassing(y, implied, model_p, clusters=None):
    """Horse race (Benter 1994; Model Edge or Miscalibration, 2026):
    logit P(hit) = a + b_mkt * logit(bet365 implied) + b_mod * logit(model).
    b_mod > 0 with its clustered interval above zero = the model carries information bet365's price lacks.
    w = b_mod / (b_mod + b_mkt) is the weight the data would give the model in a blend."""
    import statsmodels.api as sm
    X = sm.add_constant(np.column_stack([logit(implied), logit(model_p)]))
    r = _glm(y, X, clusters)
    bm, bmod = float(r.params[1]), float(r.params[2]); se = float(r.bse[2])
    return dict(a=float(r.params[0]), b_mkt=bm, b_mod=bmod, b_mod_se=se, b_mod_lo=bmod - 1.96 * se, b_mod_hi=bmod + 1.96 * se,
                p_mod=float(r.pvalues[2]), w=bmod / (bm + bmod) if (bm + bmod) != 0 else np.nan)


# ---------- lists without real prices ----------
def poisson_binomial(ps):
    pmf = np.zeros(len(ps) + 1); pmf[0] = 1.0
    for p in ps: pmf[1:] = pmf[1:] * (1 - p) + pmf[:-1] * p; pmf[0] *= (1 - p)
    return pmf


def list_test(ps, hits):
    """Hits against what the list's own probabilities imply. pct = mid-p percentile of the result
    (50 = exactly as expected); p2 = two-sided p-value. Small lists can't tell luck from skill."""
    ps = np.asarray(ps, float); pmf = poisson_binomial(ps); k = int(hits)
    below, at = pmf[:k].sum(), pmf[k]; pct = below + at / 2
    return dict(n=len(ps), hits=k, expected=float(ps.sum()), sd=float(np.sqrt((ps * (1 - ps)).sum())), pct=float(100 * pct),
                p2=float(min(1.0, 2 * min(below + at, 1 - below))))


# ---------- sample size ----------
def games_needed(cs, alpha=0.05, power=0.8):
    """Games needed for a one-sided test at alpha to detect the CURRENT mean difference with the given power,
    from cluster_stats output (assumes future games look like the ones so far)."""
    if not cs.get('se') or np.isnan(cs['se']) or cs['mean'] == 0: return np.nan
    sd_game = cs['se'] * np.sqrt(cs['clusters'])
    z = stats.norm.ppf(1 - alpha) + stats.norm.ppf(power)
    return float(np.ceil((z * sd_game / abs(cs['mean'])) ** 2))


# ---------- closing line ----------
def clv_eval(df):
    """df: rows with price, close_price, model_p, game (cluster). Returns mean CLV with a clustered interval and
    whether the model's disagreement with the opening price predicted the move to the close:
    (logit close - logit open) = c * (logit model - logit open); c > 0 = the market moved toward the model."""
    from .market import implied
    import statsmodels.api as sm
    d = df.dropna(subset=['close_price']).copy()
    if d.empty: return {}
    d['io'] = d.price.map(implied); d['ic'] = d.close_price.map(implied)
    out = dict(rungs=len(d), moved=int((d.io != d.ic).sum()), clv=cluster_stats(d.clv.astype(float), d.game))
    mv = np.asarray(logit(d.ic) - logit(d.io)); dis = np.asarray(logit(d.model_p) - logit(d.io))
    r = sm.OLS(mv, dis).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(d.game)[0]}) if d.game.nunique() >= 2 else sm.OLS(mv, dis).fit()
    out.update(move_coef=float(np.asarray(r.params)[0]), move_se=float(np.asarray(r.bse)[0]))
    return out
