"""Middle (median) and 8-in-10 range (10th to 90th percentile) from the simulated exceedance ladders that the
projections already store (columns like rec5 = P(5+ catches), ryd60 = P(60+ yards), pts20 = P(20+ points)).
Added Dec 26 at the user's request: every simulated projection is shown as its range plus the middle number.
The middle is the median (half the simulated games above it, half below), which for skewed stats such as
yards sits below the average and is the better guide to a prop line."""
import numpy as np, pandas as pd

LADDERS = {
    'nfl': {'rec': ('rec', range(1, 13), 1), 'ryd': ('ryd', range(10, 200, 10), 10), 'rush': ('ru', range(10, 200, 10), 10)},
    'nba': {'pts': ('pts', range(5, 51), 1), 'reb': ('reb', range(2, 21), 1), 'ast': ('ast', range(2, 16), 1)},
    'threes': {'fg3': ('fg3_', range(1, 7), 1)},
}
Q = (0.1, 0.5, 0.9)


def _ladder(row, prefix, ks):
    pts = [(0, 1.0)] + [(k, float(row[f'{prefix}{k}'])) for k in ks if f'{prefix}{k}' in row and pd.notna(row[f'{prefix}{k}'])]
    k = np.array([p[0] for p in pts], float); s = np.minimum.accumulate(np.array([p[1] for p in pts]))   # keep it non-increasing
    return k, s


def quantile(row, prefix, ks, q, step):
    """q-quantile from P(X >= k). Counts (step 1): smallest x with P(X <= x) >= q. Yards (step 10): linear between rungs.
    Returns a number, or a string like '190+' / '<5' when the answer is off the end of the stored ladder."""
    k, s = _ladder(row, prefix, ks); target = 1 - q
    j = np.where(s <= target)[0]
    if len(j) == 0: return f'{int(k[-1])}+'
    j = j[0]
    if step == 1:
        if j == 1 and k[1] > 1: return f'<{int(k[1])}'          # ladder starts above 1 (NBA points start at 5)
        return int(k[j] - 1) if k[j] - k[j - 1] == 1 else int(k[j - 1])
    if j == 1: return f'<{int(k[1])}'   # below the first yards rung: the ladder can't see the spike at 0 (no catch, no carry)
    s1, s2 = s[j - 1], s[j]
    return int(round(k[j - 1] + (s1 - target) / max(s1 - s2, 1e-9) * (k[j] - k[j - 1])))


def middle_range(row, sport, stat):
    prefix, ks, step = LADDERS[sport][stat]
    lo, mid, hi = (quantile(row, prefix, ks, q, step) for q in Q)
    return mid, lo, hi


def _show(v):
    return f'≤{int(v[1:]) - 1}' if isinstance(v, str) and v.startswith('<') else str(v)


def fmt(row, sport, stat, unit=''):
    """'20 pts (12–33)': the middle, then the 8-in-10 range."""
    mid, lo, hi = middle_range(row, sport, stat)
    u = f' {unit}' if unit else ''
    return f'{_show(mid)}{u} ({_show(lo)}–{_show(hi)})'


def add_columns(R, sport):
    """Adds <stat>_p10, <stat>_mid, <stat>_p90 columns (as numbers or 'x+' strings) to a projections frame."""
    R = R.copy()
    for stat in LADDERS[sport]:
        vals = [middle_range(r, sport, stat) for _, r in R.iterrows()]
        R[f'{stat}_mid'] = [v[0] for v in vals]; R[f'{stat}_p10'] = [v[1] for v in vals]; R[f'{stat}_p90'] = [v[2] for v in vals]
    return R
