"""Three-pointers made (NBA). Added Dec 26.
    threes made = attempts x make rate, simulated:
    attempts ~ negative binomial around (attempts per minute x projected minutes x minute noise)
    make rate ~ beta around the player's shrunk 3P%
Attempts per minute and 3P% are exponentially weighted over the player's games (decay per game), shrunk to the
league rate for his position (attempts) and the league 3P% (makes). Minutes come from the main NBA model, so injuries
and lineups flow through. Settings were chosen on 2025-26 and tested on 2026-27 (scripts/backtest_threes.py)."""
import numpy as np, pandas as pd

# chosen on 2025-26 from 24 settings; held-out 2026-27 (370 games): beats the player-history baseline by 0.023 log loss
# per prop [-0.027, -0.019], calibrated at 2+ to 4+; a per-line recalibration fitted on 2025-26 helps a little more
# (data/backtests/nba_threes.json, applied by recalibrate()).
P3 = dict(decay=0.97, k_rate=30.0, k_pct=500.0, r=8.0, min_sd=0.18, conc_cap=600.0)
LINES = (1, 2, 3, 4, 5, 6)


def prep(b):
    """b: box scores (one or more seasons). Keeps games actually played."""
    d = b.copy()
    d['mins'] = pd.to_numeric(d.minutes, errors='coerce')
    d = d[d.mins > 0].copy()
    d['fga3'] = d.three_point_field_goals_attempted.astype(float); d['fgm3'] = d.three_point_field_goals_made.astype(float)
    d['pos1'] = d.athlete_position_abbreviation.astype(str).str[:1]
    return d.sort_values(['key', 'game_date']).reset_index(drop=True)


def league(d):
    rate = (d.groupby('pos1').fga3.sum() / d.groupby('pos1').mins.sum()).to_dict()
    return dict(rate=rate, pct=float(d.fgm3.sum() / d.fga3.sum()), all_rate=float(d.fga3.sum() / d.mins.sum()))


def pregame_state(d, decay):
    """For every played game, the player's exponentially weighted totals from his EARLIER games only."""
    k = d.key.values; a = d.fga3.values; m = d.fgm3.values; mn = d.mins.values
    A = np.zeros(len(d)); Mk = np.zeros(len(d)); Mi = np.zeros(len(d)); G = np.zeros(len(d))
    sa = sm = si = sg = 0.0; last = None
    for i in range(len(d)):
        if k[i] != last: sa = sm = si = sg = 0.0; last = k[i]
        A[i], Mk[i], Mi[i], G[i] = sa, sm, si, sg
        sa = decay * sa + a[i]; sm = decay * sm + m[i]; si = decay * si + mn[i]; sg = decay * sg + 1
    return pd.DataFrame({'key': d.key.values, 'date': d.game_date.values, 'ew_a': A, 'ew_m': Mk, 'ew_min': Mi, 'ew_g': G, 'pos1': d.pos1.values})


def latest_state(d, decay, before):
    """State after each player's last game before `before` (for a live run)."""
    x = d[d.game_date < before]
    rows = []
    for key, g in x.groupby('key'):
        w = decay ** np.arange(len(g))[::-1]
        rows.append(dict(key=key, ew_a=float((w * g.fga3).sum()), ew_m=float((w * g.fgm3).sum()), ew_min=float((w * g.mins).sum()), ew_g=float(w.sum()), pos1=g.pos1.iloc[-1]))
    return pd.DataFrame(rows)


def rates(S, L, s=P3):
    lr = S.pos1.map(L['rate']).fillna(L['all_rate']).values
    rate = (S.ew_a.values + s['k_rate'] * lr) / (S.ew_min.values + s['k_rate'])
    pct = (S.ew_m.values + s['k_pct'] * L['pct']) / (S.ew_a.values + s['k_pct'])
    conc = np.minimum(S.ew_a.values + s['k_pct'], s['conc_cap'])
    return rate, pct, conc


def probs(rate, pct, conc, minutes, s=P3, n=3000, seed=3, lines=LINES):
    """P(threes made >= k) for each player (rows) and line k."""
    rng = np.random.default_rng(seed); out = np.zeros((len(rate), len(lines)))
    for lo in range(0, len(rate), 2000):
        sl = slice(lo, lo + 2000); k = len(rate[sl])
        mf = np.clip(np.exp(rng.normal(0, s['min_sd'], (k, n))), 0.3, 1.6)
        lam = np.maximum(rate[sl, None] * np.asarray(minutes, float)[sl, None] * mf, 1e-3)
        att = rng.poisson(rng.gamma(s['r'], lam / s['r']))
        p = rng.beta(pct[sl, None] * conc[sl, None], (1 - pct[sl, None]) * conc[sl, None], (k, n))
        made = rng.binomial(att, p)
        for j, t in enumerate(lines): out[sl, j] = (made >= t).mean(1)
    return out


def recalibrate(P, weights, lines=LINES):
    """Per-line intercept + slope on logit, fitted on 2025-26. Lines without weights are left as they are."""
    out = P.copy()
    for j, t in enumerate(lines):
        w = weights.get(str(t)) or weights.get(t)
        if w is None: continue
        z = np.log(np.clip(P[:, j], 1e-6, 1 - 1e-6) / (1 - np.clip(P[:, j], 1e-6, 1 - 1e-6)))
        out[:, j] = 1 / (1 + np.exp(-(w[0] + w[1] * z)))
    return out
