"""Walk-forward backtest of the NFL play-by-play game simulator. Every 2026 game from FIRST_WEEK on is simulated
using only data from earlier weeks (players: those who recorded a stat in that game, i.e. the real active list;
QB: the one who threw most that day). Compares simulated points, totals, margins and win chances with the
results and the closing lines.
    python scripts/backtest_gamesim.py TAG [FIRST_WEEK LAST_WEEK] [SIMOPTS_JSON]"""
import sys, os, json, pathlib, subprocess, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from propmodel import nfl_model as M, nfl_qb, data, anchor
from propmodel.config import BACKTESTS

tag = sys.argv[1] if len(sys.argv) > 1 else 'base'
w0, w1 = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (6, 15)
opts = sys.argv[4] if len(sys.argv) > 4 else '{}'
NSIM = int(os.environ.get('BT_NSIM', 2000))
paths = data.nfl_paths(); f, pbp = M.load(paths); tw = M.team_week(f); pbp_full = pd.read_parquet(paths['pbp'])
G = pd.read_csv(paths['games']); G = G[(G.season == 2026) & G.week.between(w0, w1) & G.home_score.notna()]
out = []; prow = []; tmp = pathlib.Path(tempfile.mkdtemp())
for _, x in G.iterrows():
    W = int(x.week); rows = []; qarg = {}; SH = {}
    for team, opp, home in [(x.away_team, x.home_team, 0), (x.home_team, x.away_team, 1)]:
        act = f[(f.team == team) & (f.week == W)]
        sp = x.spread_line if home else -x.spread_line; imp = x.total_line / 2 + sp / 2
        ti = M.team_inputs(f, tw, team, opp, W); pl = M.player_table(f, pbp, team, W, set())
        pl = pl[pl.key.isin(set(act.key)) & (pl.pos != 'QB')].reset_index(drop=True)
        if pl.empty: break
        s = M.simulate(pl, ti, sp, imp, n=800, seed=W); SH[team] = (pl, s)
        for i, r in pl.iterrows(): rows.append(dict(team=team, name=r['name'], mu_tgt=s['tgt'][:, i].mean(), mu_car=s['car'][:, i].mean()))
        qbs = act[act.position == 'QB'].sort_values('attempts', ascending=False)
        qn = qbs.player_display_name.iloc[0] if len(qbs) else ''
        q = nfl_qb.qb_adjust(pbp_full[pbp_full.week < W], f[f.week < W], team, qn)
        side = 'home' if home else 'away'; qarg[side] = {k: q[k] for k in ('comp', 'ypc', 'intr', 'sack')}; qarg['qbname_' + side] = q['_disp'] if q['_disp'] else qn
    else:
        pj = tmp / f'{x.game_id}.csv'; pd.DataFrame(rows).to_csv(pj, index=False); npz = tmp / f'{x.game_id}.npz'
        r = subprocess.run([sys.executable, str(ROOT / 'propmodel' / 'nfl_gamesim.py'), x.home_team, x.away_team, json.dumps(qarg), str(W * 100 + _ % 97),
                            str(paths['week'].parent), str(pj), str(npz)], capture_output=True, text=True,
                           env={**os.environ, 'NSIM': str(NSIM), 'MAXWEEK': str(W), 'SIMOPTS': opts})
        if r.returncode: print('FAIL', x.game_id, r.stderr[-300:]); continue
        z = np.load(npz); sc = z['score']; tot = sc.sum(1); mar = sc[:, 1] - sc[:, 0]
        out.append(dict(week=W, game_id=x.game_id, home=x.home_team, away=x.away_team, sim_home=sc[:, 1].mean(), sim_away=sc[:, 0].mean(),
                        sim_total=tot.mean(), sim_margin=mar.mean(), p_home=(mar > 0).mean() + 0.5 * (mar == 0).mean(),
                        p_over=(tot > x.total_line).mean(), p_cover=(mar > x.spread_line).mean() / max(1e-9, 1 - (mar == x.spread_line).mean()),
                        sim_yds_home=(z['TS_pyd'][:, 1] + z['TS_rushyd'][:, 1] + z['TS_scry'][:, 1] + z['TS_sacky'][:, 1]).mean(),
                        sim_yds_away=(z['TS_pyd'][:, 0] + z['TS_rushyd'][:, 0] + z['TS_scry'][:, 0] + z['TS_sacky'][:, 0]).mean(),
                        sim_drop_home=(z['TS_att'][:, 1] + z['TS_sack'][:, 1] + z['TS_scr'][:, 1]).mean(), sim_drop_away=(z['TS_att'][:, 0] + z['TS_sack'][:, 0] + z['TS_scr'][:, 0]).mean(),
                        sim_run_home=(z['TS_plays'][:, 1] - z['TS_att'][:, 1] - z['TS_sack'][:, 1] - z['TS_scr'][:, 1]).mean(), sim_run_away=(z['TS_plays'][:, 0] - z['TS_att'][:, 0] - z['TS_sack'][:, 0] - z['TS_scr'][:, 0]).mean(),
                        sim_cmp=z['TS_cmp'].mean(), sim_att=z['TS_att'].mean(), sim_pyd=z['TS_pyd'].mean(), sim_sack=z['TS_sack'].mean(), sim_scr=z['TS_scr'].mean(), sim_scry=z['TS_scry'].mean(), sim_rushyd=z['TS_rushyd'].mean(), sim_int=z['TS_int'].mean(), sim_fum=z['TS_fum'].mean(), sim_td=z['TS_td'].mean(), sim_fg=z['TS_fg'].mean(), sim_fga=z['TS_fga'].mean(), sim_punt=z['TS_punt'].mean(), sim_to=(z['TS_int'] + z['TS_fum']).mean(), sim_first=z['TS_first'].mean(),
                        sim_plays=z['TS_plays'].sum(1).mean(), sim_margin_sd=mar.std(), sim_total_sd=tot.std(), sim_pts_corr=np.corrcoef(sc[:, 0], sc[:, 1])[0, 1], home_score=x.home_score, away_score=x.away_score, spread=x.spread_line, total=x.total_line,
                        ml_home=x.home_moneyline, ml_away=x.away_moneyline))
        wm = anchor.tilt(sc, anchor.implied_team_totals(x.spread_line, x.total_line)); wr = np.full(len(sc), 1 / len(sc))
        out[-1].update(dict(a_p_home=float((wm * ((mar > 0) + 0.5 * (mar == 0))).sum()),
                            a_p_over=float((wm * (tot > x.total_line)).sum()), a_p_cover=float((wm * (mar > x.spread_line)).sum() / max(1e-9, 1 - (wm * (mar == x.spread_line)).sum())),
                            a_p_over7=float((wm * (tot > x.total_line + 7)).sum()), a_p_under7=float((wm * (tot < x.total_line - 7)).sum()),
                            a_p_home_by7=float((wm * (mar >= 7)).sum()), a_p_away_by7=float((wm * (mar <= -7)).sum()),
                            a_home_p10=float(np.interp(.1, np.cumsum(wm[np.argsort(sc[:, 1])]), np.sort(sc[:, 1]))),
                            a_home_p90=float(np.interp(.9, np.cumsum(wm[np.argsort(sc[:, 1])]), np.sort(sc[:, 1])))))
        nm = json.loads(str(z['names']))
        for i, side in enumerate(('away', 'home')):
            team = x.away_team if side == 'away' else x.home_team; act = f[(f.team == team) & (f.week == W)].drop_duplicates('player_display_name').set_index('player_display_name')
            for j, n in enumerate(nm[side]['tgt']):
                if n not in act.index: continue
                rec, ryd = z[f'P{i}_rec'][:, j], z[f'P{i}_ryd'][:, j]
                pl_, s_ = SH[team]; k_ = pl_.index[pl_.name == n]
                if len(k_):
                    k_ = k_[0]; d = dict(week=W, game_id=x.game_id, team=team, name=n, view='share', kind='rec', mu_rec=float(s_['rec'][:, k_].mean()), mu_ryd=float(s_['ryd'][:, k_].mean()),
                                         y_rec=float(act.loc[n].receptions), y_ryd=float(act.loc[n].receiving_yards))
                    for t in (3, 4, 5, 6): d[f'rec{t}'] = float((s_['rec'][:, k_] >= t).mean())
                    for t in (40, 60, 80): d[f'ryd{t}'] = float((s_['ryd'][:, k_] >= t).mean())
                    prow.append(d)
                for view, w in (('raw', wr), ('anch', wm)):
                    d = dict(week=W, game_id=x.game_id, team=team, name=n, view=view, kind='rec', mu_rec=float((w * rec).sum()), mu_ryd=float((w * ryd).sum()),
                             y_rec=float(act.loc[n].receptions), y_ryd=float(act.loc[n].receiving_yards))
                    for t in (3, 4, 5, 6): d[f'rec{t}'] = float((w * (rec >= t)).sum())
                    for t in (40, 60, 80): d[f'ryd{t}'] = float((w * (ryd >= t)).sum())
                    prow.append(d)
            for j, n in enumerate(nm[side]['car']):
                if n not in act.index: continue
                car, uyd = z[f'P{i}_car'][:, j], z[f'P{i}_uyd'][:, j]
                pl_, s_ = SH[team]; k_ = pl_.index[pl_.name == n]
                if len(k_):
                    k_ = k_[0]; d = dict(week=W, game_id=x.game_id, team=team, name=n, view='share', kind='rush', mu_car=float(s_['car'][:, k_].mean()), mu_rush=float(s_['rush'][:, k_].mean()),
                                         y_car=float(act.loc[n].carries), y_rush=float(act.loc[n].rushing_yards))
                    for t in (50, 70): d[f'ru{t}'] = float((s_['rush'][:, k_] >= t).mean())
                    prow.append(d)
                for view, w in (('raw', wr), ('anch', wm)):
                    d = dict(week=W, game_id=x.game_id, team=team, name=n, view=view, kind='rush', mu_car=float((w * car).sum()), mu_rush=float((w * uyd).sum()),
                             y_car=float(act.loc[n].carries), y_rush=float(act.loc[n].rushing_yards))
                    for t in (50, 70): d[f'ru{t}'] = float((w * (uyd >= t)).sum())
                    prow.append(d)
        print(W, x.away_team, '@', x.home_team, f"sim {out[-1]['sim_away']:.1f}-{out[-1]['sim_home']:.1f} actual {x.away_score:.0f}-{x.home_score:.0f}", flush=True)
R = pd.DataFrame(out); R.to_csv(BACKTESTS / f'gamesim_{tag}_{w0}-{w1}.csv', index=False)
pd.DataFrame(prow).to_csv(BACKTESTS / f'gamesim_{tag}_{w0}-{w1}_players.csv.gz', index=False)
print('saved', len(R))
