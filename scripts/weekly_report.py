"""Weekly report: scoreboard by sport, prop type and price band, calibration, closing-line value, and what
changed in the model this week (from git history). Writes docs/reports/<date>.md.
    python scripts/weekly_report.py [--date 2026-12-27]"""
import sys, argparse, pathlib, subprocess, json
from datetime import date, timedelta
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import pandas as pd
from propmodel import scoreboard, predlog
from propmodel.config import LIMITS

ap = argparse.ArgumentParser(); ap.add_argument('--date', default=str(date.today())); a = ap.parse_args()
since = (pd.Timestamp(a.date) - timedelta(days=7)).strftime('%Y-%m-%d')
L = predlog.read(); wk = L[(L.game_date > since) & (L.game_date <= a.date)]
md = [f'# Weekly report · week ending {a.date}', '']
for sp in ('nba', 'nfl'):
    s = scoreboard.scoreboard(sport=sp)
    md += [f'## {sp.upper()}: model vs bet365 (all graded, priced props to date)', '',
           f"- Priced games graded: **{s.get('games', 0)} of {LIMITS['money_gate']['min_games']}** ({s.get('n_priced', 0)} props; the money gate needs {LIMITS['money_gate']['min_props']}+)",
           f"- Log loss (lower is better): model {s.get('model_logloss', float('nan')):.4f} · bet365 {s.get('market_logloss', float('nan')):.4f} · blend {s.get('blend_logloss', float('nan')):.4f}",
           f"- Verdict: {s.get('verdict', 'no priced props yet')}", '']
    if s.get('calibration'):
        md += ['| Blended chance | Props | Predicted | Actual |', '|---|---|---|---|'] + [f'| {b} | {n} | {p} | {y} |' for b, n, p, y in s['calibration']] + ['']
    c = scoreboard.clv_summary(sport=sp)
    md += [f"- Closing-line value: {c['priced_with_close']} props have a closing price; would-be bets {c['would_be_bets']}, "
           f"average CLV {c['mean_clv_bets'] if c['mean_clv_bets'] is not None else 'n/a'}, beating the close {c['share_bets_beating_close'] if c['share_bets_beating_close'] is not None else 'n/a'}", '']
B = scoreboard.by_band()
if not B.empty:
    md += ['## By prop type and price band', '', '| Sport | Prop | Band | Props | Model | bet365 | Blend | Bets | Bet ROI | Stopped |', '|---|---|---|---|---|---|---|---|---|---|']
    for r in B.itertuples():
        md.append(f'| {r.sport} | {r.market} | {r.band} | {r.props} | {r.model_logloss:.3f} | {r.market_logloss:.3f} | {r.blend_logloss:.3f} | {r.bets} | '
                  f"{'' if pd.isna(r.bet_roi) else f'{r.bet_roi:+.2f}'} | {'yes' if r.stopped else ''} |")
    md.append('')
md += ['## This week', '', f'- Predictions logged: {len(wk)}; graded: {int(wk.result.isin(["hit", "miss"]).sum())}; void: {int((wk.result == "void").sum())}', '']
st = ROOT / 'data' / 'blend_state.json'
if st.exists():
    j = json.load(open(st)); md += ['## Blend weights (model share W)', ''] + [f"- {k.upper()}: W {v['current']['W']:.2f}, refit {v['last_refit']}" for k, v in j.items()] + ['']
# game-clustered evaluation, lists against their own probabilities, closing line (docs/EVALUATION.md)
from propmodel import evalreport
md += ['## Evaluation (game-clustered; the sample that counts is games)', ''] + [evalreport.daily_text(sp) for sp in ('nba', 'nfl')] + ['']
lt = evalreport.lists_section(L)
if len(lt):
    md += ['| Sport | List | n | Hits | Expected | Percentile |', '|---|---|---|---|---|---|'] + [f'| {r.sport} | {r.list} | {r.n} | {r.hits} | {r.expected:.1f} | {r.pct:.0f} |' for r in lt.itertuples()] + ['']
log = subprocess.run(['git', '-C', str(ROOT), 'log', f'--since={since}', '--pretty=- %ad %s', '--date=short'], capture_output=True, text=True).stdout
md += ['## What changed in the model and why', '', log or '- no changes', '']
out = ROOT / 'docs' / 'reports' / f'{a.date}.md'; out.parent.mkdir(parents=True, exist_ok=True); out.write_text('\n'.join(md))
print(out); print('\n'.join(md[:30]))
