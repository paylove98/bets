"""Full evaluation of everything the system has predicted, with the methods in docs/EVALUATION.md.
    python scripts/evaluate_all.py [--date YYYY-MM-DD]
Writes docs/reports/<date>_evaluation.md and data/backtests/evaluation_<date>.json."""
import sys, json, argparse, pathlib, glob
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from propmodel import predlog, evaluate as E, evalreport as R

MK = [('pts15', 'points', 15), ('pts20', 'points', 20), ('pts25', 'points', 25), ('reb8', 'rebounds', 8), ('reb10', 'rebounds', 10),
      ('ast5', 'assists', 5), ('ast7', 'assists', 7), ('dd', None, None)]


def nba_long(df):
    """Backtest predictions -> one row per player-game-line with outcome and a game id for clustering."""
    df = df.copy(); df['gid'] = df.date + ' ' + np.where(df.team < df.opp, df.team + '-' + df.opp, df.opp + '-' + df.team)
    parts = []
    for c, col, t in MK:
        if c not in df: continue
        y = ((df.points >= 10).astype(int) + (df.rebounds >= 10) + (df.assists >= 10) >= 2) if c == 'dd' else (df[col] >= t)
        parts.append(pd.DataFrame({'key': df.key, 'date': df.date, 'gid': df.gid, 'line': c, 'p': df[c].values, 'y': y.astype(int).values}))
    return pd.concat(parts, ignore_index=True)


def nba_backtest_section():
    f = ROOT / 'data/backtests/nba_full_predictions.csv.gz'
    if not f.exists(): return {}
    df = pd.read_csv(f); L = nba_long(df)
    base = nba_long(df.assign(**{c: df['base_' + c] for c, _, _ in MK if 'base_' + c in df}))
    out = dict(rows=len(L), games=int(L.gid.nunique()), nights=int(L.date.nunique()), lines={})
    for c, x in L.groupby('line'):
        b = base[base.line == c]
        out['lines'][c] = dict(n=len(x), mean_p=float(x.p.mean()), rate=float(x.y.mean()),
                               cal=E.weak_calibration(x.p, x.y, x.gid), ece=E.ece_vs_floor(x.p.values, x.y.values, sims=100),
                               murphy=E.murphy(x.p.values, x.y.values),
                               vs_history=E.compare(x.p.values, b.p.values, x.y.values, x.gid.values))
    out['all_vs_history'] = E.compare(L.p.values, base.p.values, L.y.values, L.gid.values)
    return out


def nba_configs_section(current='full'):
    """Paired, game-clustered comparison of every saved config against the current one, Holm-corrected."""
    files = sorted(glob.glob(str(ROOT / 'data/backtests/preds/nba_*.csv.gz')))
    if not any(f.endswith(f'nba_{current}.csv.gz') for f in files): return {}
    cur = nba_long(pd.read_csv(ROOT / f'data/backtests/preds/nba_{current}.csv.gz'))
    rows = []
    for f in files:
        name = pathlib.Path(f).name[4:-7]
        if name == current: continue
        alt = nba_long(pd.read_csv(f))
        m = cur.merge(alt, on=['key', 'date', 'line'], suffixes=('_c', '_a'))   # paired: same player-games only
        r = E.compare(m.p_a, m.p_c, m.y_c, m.gid_c)
        rows.append(dict(config=name, n=r['n'], games=r['clusters'], alt_minus_current=r['mean'], lo=r['lo'], hi=r['hi'], p=r['p']))
    if not rows: return {}
    t = pd.DataFrame(rows); t['holm_p'] = E.holm(t.p.fillna(1).values)
    t['verdict'] = np.where((t.hi < 0) & (t.holm_p < 0.05), 'alt better (keep it)', np.where((t.lo > 0) & (t.holm_p < 0.05), 'current better', 'no detectable difference'))
    return t.to_dict('records')


def nfl_gamesim_section():
    steps = [('base', 'NaN interception fix'), ('diag', '+ field goals to 57 yds'), ('normp', '+ player factors normalised'), ('uncap', '+ yardage not cut at goal line (v7.3)'),
             ('uncap_pr03', 'v7.3 + pass-rate shift'), ('uncap_pen', 'v7.3 + penalties'), ('uncap_nonormp', 'v7.3 without player-factor normalisation')]
    D = {k: pd.read_csv(ROOT / f'data/backtests/gamesim_{k}_6-15.csv') for k, _ in steps if (ROOT / f'data/backtests/gamesim_{k}_6-15.csv').exists()}
    if 'uncap' not in D: return {}
    def probs(R):
        tot = R.home_score + R.away_score; mar = R.home_score - R.away_score
        ph = np.where(R.ml_home < 0, -R.ml_home / (-R.ml_home + 100), 100 / (R.ml_home + 100)); pa = np.where(R.ml_away < 0, -R.ml_away / (-R.ml_away + 100), 100 / (R.ml_away + 100))
        return dict(y_win=(mar > 0).astype(float) + 0.5 * (mar == 0), mkt=ph / (ph + pa), y_over=(tot > R.total).astype(float), keep_o=(tot != R.total).values,
                    y_cov=(mar > R.spread).astype(float), keep_c=(mar != R.spread).values, abs_tot=(tot - R.sim_total).abs(), abs_mkt_tot=(tot - R.total).abs(),
                    abs_mar=(mar - R.sim_margin).abs(), abs_mkt_mar=(mar - R.spread).abs())
    out = {'steps': [], 'vs_market': {}, 'vs_coin': {}}
    keys = [k for k, _ in steps if k in D]
    for i, k in enumerate(keys):
        if i == 0: continue
        prev = 'uncap' if k.startswith('uncap_') else keys[i - 1]
        A, B = D[k], D[prev]; P = probs(A); gid = A.game_id.values
        res = dict(step=dict(steps)[k], vs=prev)
        res['win'] = E.compare(A.p_home, B.p_home, P['y_win'], gid)
        res['over'] = E.compare(A.p_over[P['keep_o']], B.p_over[P['keep_o']], P['y_over'][P['keep_o']], gid[P['keep_o']])
        res['total_abs_err'] = E.cluster_stats(P['abs_tot'] - probs(B)['abs_tot'], gid)
        out['steps'].append(res)
    A = D['uncap']; P = probs(A); gid = A.game_id.values
    out['vs_market']['win'] = E.compare(A.p_home, P['mkt'], P['y_win'], gid)
    out['vs_market']['total_abs_err'] = E.cluster_stats(P['abs_tot'] - P['abs_mkt_tot'], gid)
    out['vs_market']['margin_abs_err'] = E.cluster_stats(P['abs_mar'] - P['abs_mkt_mar'], gid)
    ko, kc = P['keep_o'], P['keep_c']
    out['vs_coin']['over'] = E.compare(A.p_over[ko], np.full(ko.sum(), 0.5), P['y_over'][ko], gid[ko])
    out['vs_coin']['cover'] = E.compare(A.p_cover[kc], np.full(kc.sum(), 0.5), P['y_cov'][kc], gid[kc])
    out['vs_coin']['anchored_win_vs_market'] = E.compare(A.a_p_home, P['mkt'], P['y_win'], gid) if 'a_p_home' in A else None
    # player props: share model vs game sim (raw) vs anchored, paired by player-game, clustered by game
    pf = ROOT / 'data/backtests/gamesim_uncap_6-15_players.csv.gz'
    if pf.exists():
        Pp = pd.read_csv(pf); Pp = Pp[Pp.week.between(9, 15)]
        pr = []
        for view in ('share', 'raw', 'anch'):
            q = Pp[(Pp.view == view) & (Pp.kind == 'rec')]
            for c, th, col in [('rec3', 3, 'y_rec'), ('rec4', 4, 'y_rec'), ('rec5', 5, 'y_rec'), ('rec6', 6, 'y_rec'), ('ryd40', 40, 'y_ryd'), ('ryd60', 60, 'y_ryd'), ('ryd80', 80, 'y_ryd')]:
                pr.append(pd.DataFrame({'view': view, 'game_id': q.game_id, 'name': q.name, 'line': c, 'p': q[c], 'y': (q[col] >= th).astype(int)}))
        pr = pd.concat(pr); w = pr.pivot_table(index=['game_id', 'name', 'line'], columns='view', values='p').dropna().reset_index()
        w = w.merge(pr[pr.view == 'share'][['game_id', 'name', 'line', 'y']], on=['game_id', 'name', 'line'])
        out['player_props'] = {f'{a}_vs_share': E.compare(w[a], w['share'], w.y, w.game_id) for a in ('raw', 'anch')}
        out['player_props']['share_cal'] = E.weak_calibration(w.share, w.y, w.game_id)
    return out


def md(rep, date):
    L = [f'# Evaluation report, {date}', '', 'Methods and sources: docs/EVALUATION.md. Negative differences = the first forecaster is better. '
         'Intervals are 95%, clustered by game. With fewer than 30 games an interval is shown but should not be trusted.', '']
    for sp in ('nba', 'nfl'):
        s = rep['priced'].get(sp, {})
        if not s.get('props'): continue
        c = s['blend_vs_bet365']; m = s['model_vs_bet365']; enc = s['encompassing']
        L += [f'## {sp.upper()}: priced props against bet365', f"- {s['props']} props from **{s['games']} games**.",
              f"- Blend minus bet365 log loss: {R.fmt_ci(c)}; model alone minus bet365: {R.fmt_ci(m)}.",
              f"- Per game: " + '; '.join(f"{x['gid']} {x['blend_minus_bet365']:+.4f} ({x['props']} props)" for x in s['per_game']),
              f"- Horse race against the price: b_mkt {enc.get('b_mkt', np.nan):.2f}, b_model {enc.get('b_mod', np.nan):+.2f} [{enc.get('b_mod_lo', np.nan):+.2f}, {enc.get('b_mod_hi', np.nan):+.2f}], implied model weight {enc.get('w', np.nan):.2f}.",
              '- Calibration slope (1 = right; <1 too extreme): ' + ', '.join(f"{k.split('_')[0]} {v['slope']:.2f} [{v['slope_lo']:.2f}, {v['slope_hi']:.2f}]" for k, v in s['calibration'].items()),
              '- Proposed gate: ' + '; '.join(f"{k}: {'yes' if v else 'no'}" for k, v in s['gate']['checks'].items()), '']
    lt = pd.DataFrame(rep['lists'])
    if len(lt):
        L += ['## Tracked lists (no real prices): hits against their own probabilities', '| sport | list | n | hits | expected | percentile | two-sided p |', '|---|---|---|---|---|---|---|']
        L += [f"| {r.sport} | {r.list} | {r.n} | {r.hits} | {r.expected:.1f} | {r.pct:.0f} | {r.p2:.2f} |" for r in lt.itertuples()]
        L += ['', 'Units at the price to beat are not reported: that price is built from the model\'s own probability, so the units only restate it.', '']
    c = rep.get('clv') or {}
    if c:
        L += ['## Closing line', f"- {c['rungs']} rungs with an opening and closing price, {c['moved']} moved. Mean CLV {R.fmt_ci(c['clv'], 100, 2)}%.",
              f"- Did the price move toward the model? coefficient {c['move_coef']:+.3f} (se {c['move_se']:.3f}); >0 = yes.", '']
    b = rep.get('nba_backtest') or {}
    if b:
        L += [f"## NBA walk-forward backtest ({b['nights']} nights, {b['games']} games, {b['rows']:,} player-lines)",
              f"- Model vs player-history baseline: {R.fmt_ci(b['all_vs_history'])}.", '| line | mean p | rate | cal. intercept | cal. slope [95%] | ECE / perfect-calibration floor | resolution |', '|---|---|---|---|---|---|---|']
        for k, v in b['lines'].items():
            L.append(f"| {k} | {v['mean_p']:.3f} | {v['rate']:.3f} | {v['cal']['intercept']:+.3f} | {v['cal']['slope']:.2f} [{v['cal']['slope_lo']:.2f}, {v['cal']['slope_hi']:.2f}] | {v['ece']['ratio']:.2f} (p {v['ece']['p_value']:.2f}) | {v['murphy']['resolution']:.4f} |")
        L.append('')
    cf = rep.get('nba_configs') or []
    if cf:
        L += ['## NBA feature tests, paired and Holm-corrected', '| config | games | alt minus current | 95% | Holm p | verdict |', '|---|---|---|---|---|---|']
        L += [f"| {r['config']} | {r['games']} | {r['alt_minus_current']:+.5f} | [{r['lo']:+.5f}, {r['hi']:+.5f}] | {r['holm_p']:.2f} | {r['verdict']} |" for r in cf]
        L.append('')
    n = rep.get('nfl_gamesim') or {}
    if n:
        L += ['## NFL game simulator (145 held-out games, weeks 6-15)', '| step | vs | win log loss diff | over log loss diff | total abs error diff (pts) |', '|---|---|---|---|---|']
        for s in n['steps']:
            L.append(f"| {s['step']} | {s['vs']} | {R.fmt_ci(s['win'])} | {R.fmt_ci(s['over'])} | {R.fmt_ci(s['total_abs_err'], 1, 2)} |")
        vm, vc = n['vs_market'], n['vs_coin']
        L += ['', f"- v7.3 vs market, win log loss: {R.fmt_ci(vm['win'])}; total abs error: {R.fmt_ci(vm['total_abs_err'], 1, 2)} pts; margin abs error: {R.fmt_ci(vm['margin_abs_err'], 1, 2)} pts.",
              f"- v7.3 over/under against a coin flip at the market total: {R.fmt_ci(vc['over'])}; spread cover vs coin flip: {R.fmt_ci(vc['cover'])}. Positive = worse than 50/50."]
        if n.get('player_props'):
            pp = n['player_props']
            L += [f"- Player props (weeks 9-15): game sim minus share model {R.fmt_ci(pp['raw_vs_share'])}; anchored sim minus share model {R.fmt_ci(pp['anch_vs_share'])}; share model calibration slope {pp['share_cal']['slope']:.2f} [{pp['share_cal']['slope_lo']:.2f}, {pp['share_cal']['slope_hi']:.2f}]."]
        L.append('')
    return '\n'.join(L)


def clean(o):
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)): return None if np.isnan(o) else float(o)
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, np.bool_): return bool(o)
    return o


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--date', default=pd.Timestamp.now(tz='America/Toronto').strftime('%Y-%m-%d'))
    ap.add_argument('--skip-backtests', action='store_true'); a = ap.parse_args()
    log = predlog.read()
    rep = dict(priced={sp: R.priced_section(sp, log) for sp in ('nba', 'nfl')}, lists=R.lists_section(log).to_dict('records'), clv=R.clv_section(log))
    if not a.skip_backtests:
        rep['nba_backtest'] = nba_backtest_section(); rep['nba_configs'] = nba_configs_section(); rep['nfl_gamesim'] = nfl_gamesim_section()
    text = md(rep, a.date)
    json.dump(clean(rep), open(ROOT / f'data/backtests/evaluation_{a.date}.json', 'w'), indent=1)
    (ROOT / 'docs/reports').mkdir(parents=True, exist_ok=True)
    open(ROOT / f'docs/reports/{a.date}_evaluation.md', 'w').write(text)
    print(text)
