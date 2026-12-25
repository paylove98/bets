"""Score game-sim backtest files: python scripts/score_gamesim.py data/backtests/gamesim_*.csv"""
import sys, glob, json, numpy as np, pandas as pd
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())
def imp(ml): ml = np.asarray(ml, float); return np.where(ml < 0, -ml / (-ml + 100), 100 / (ml + 100))
def score(R):
    y_home = (R.home_score > R.away_score).astype(float) + 0.5 * (R.home_score == R.away_score)
    tot = R.home_score + R.away_score; mar = R.home_score - R.away_score
    ph, pa = imp(R.ml_home), imp(R.ml_away); mkt = ph / (ph + pa)
    ov = (tot > R.total).astype(float); cv = (mar > R.spread).astype(float); keep_o = tot != R.total; keep_c = mar != R.spread
    return dict(games=len(R), total_bias=float((tot - R.sim_total).mean()), total_mae=float((tot - R.sim_total).abs().mean()),
                market_total_mae=float((tot - R.total).abs().mean()), margin_bias=float((mar - R.sim_margin).mean()),
                margin_mae=float((mar - R.sim_margin).abs().mean()), market_margin_mae=float((mar - R.spread).abs().mean()),
                team_pts_bias=float(((R.home_score - R.sim_home) + (R.away_score - R.sim_away)).mean() / 2),
                win_ll_model=ll(R.p_home, y_home), win_ll_market=ll(mkt, y_home),
                over_ll=ll(R.p_over[keep_o], ov[keep_o]), cover_ll=ll(R.p_cover[keep_c], cv[keep_c]), coin=float(np.log(2)))
for fn in sys.argv[1:]:
    R = pd.read_csv(fn); print(fn, json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in score(R).items()}))

def score_anchor(R):
    tot = R.home_score + R.away_score; mar = R.home_score - R.away_score
    o7 = (tot > R.total + 7).astype(float); u7 = (tot < R.total - 7).astype(float); h7 = (mar >= 7).astype(float); a7 = (mar <= -7).astype(float)
    base = lambda y: ll(np.full(len(y), y.mean()), y)
    return dict(alt_over7=(ll(R.a_p_over7, o7), base(o7)), alt_under7=(ll(R.a_p_under7, u7), base(u7)), home_by7=(ll(R.a_p_home_by7, h7), base(h7)),
                away_by7=(ll(R.a_p_away_by7, a7), base(a7)), win=(ll(R.a_p_home, (mar > 0).astype(float)), None),
                home_pts_in_80pct_band=float(((R.home_score >= R.a_home_p10) & (R.home_score <= R.a_home_p90)).mean()))

def score_players(P, weeks=None):
    if weeks: P = P[P.week.between(*weeks)]
    res = {}
    for view in ('share', 'raw', 'anch'):
        q = P[(P.view == view) & (P.kind == 'rec')]; r = P[(P.view == view) & (P.kind == 'rush')]
        lls = {}
        for c, y in [('rec3', q.y_rec >= 3), ('rec4', q.y_rec >= 4), ('rec5', q.y_rec >= 5), ('rec6', q.y_rec >= 6), ('ryd40', q.y_ryd >= 40), ('ryd60', q.y_ryd >= 60), ('ryd80', q.y_ryd >= 80)]:
            lls[c] = ll(q[c], y.astype(float))
        for c, y in [('ru50', r.y_rush >= 50), ('ru70', r.y_rush >= 70)]:
            lls[c] = ll(r[c], y.astype(float))
        qq = q[q.mu_rec >= 1]
        if q.empty: continue
        res[view] = dict(avg_ll=float(np.mean(list(lls.values()))), rec_bias=float((qq.y_rec - qq.mu_rec).mean()), ryd_bias=float((qq.y_ryd - qq.mu_ryd).mean()),
                         rush_bias=float((r[r.mu_car >= 3].y_rush - r[r.mu_car >= 3].mu_rush).mean()), **{k: round(v, 4) for k, v in lls.items()})
    return res

if __name__ == '__main__':
    import os
    for fn in sys.argv[1:]:
        R = pd.read_csv(fn)
        if 'a_p_over7' in R: print('  anchored:', json.dumps({k: (tuple(round(x, 4) if x is not None else None for x in v) if isinstance(v, tuple) else round(v, 4)) for k, v in score_anchor(R).items()}))
        pf = fn.replace('.csv', '_players.csv.gz')
        if os.path.exists(pf):
            P = pd.read_csv(pf)
            for wk in ((6, 15), (9, 15)): print(f'  players weeks {wk}:', json.dumps(score_players(P, wk)))
