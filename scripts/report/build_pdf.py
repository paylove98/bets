"""Week 16 game simulation report (BUF @ DEN, WAS @ MIN) -> PDF."""
import json
import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, KeepTogether)

D = json.load(open('data.json'))
READS = {'BUF@DEN': 'Leans Under and BUF', 'WAS@MIN': 'Leans WAS +7'}
GAP = {g['meta']['key']: g['meta']['total'] - g['views']['model']['total_mean'] for g in D}
ESS = {g['meta']['key']: g['ess'] for g in D}
ST = pd.read_csv('/home/claude/bets/data/raw/nfl/stats_player_week_2026.csv', low_memory=False)
POS = ST.sort_values('week').groupby('player_display_name').position.last().to_dict()
PRED = pd.read_csv('game_pred2.csv')

INK = colors.HexColor('#1f2937'); MUTED = colors.HexColor('#6b7280'); RULE = colors.HexColor('#d1d5db')
BAND = colors.HexColor('#f3f4f6'); ACCENT = colors.HexColor('#1d4ed8'); SOFT = colors.HexColor('#eff6ff')
ss = getSampleStyleSheet()
H1 = ParagraphStyle('H1', parent=ss['Title'], fontName='Helvetica-Bold', fontSize=19, leading=23, textColor=INK, alignment=0, spaceAfter=4)
SUB = ParagraphStyle('SUB', parent=ss['Normal'], fontName='Helvetica', fontSize=9.5, leading=13, textColor=MUTED, spaceAfter=10)
H2 = ParagraphStyle('H2', parent=ss['Heading2'], fontName='Helvetica-Bold', fontSize=13.5, leading=17, textColor=INK, spaceBefore=6, spaceAfter=5)
H3 = ParagraphStyle('H3', parent=ss['Heading3'], fontName='Helvetica-Bold', fontSize=10.5, leading=13, textColor=ACCENT, spaceBefore=6, spaceAfter=3)
BODY = ParagraphStyle('BODY', parent=ss['Normal'], fontName='Helvetica', fontSize=8.8, leading=12, textColor=INK, spaceAfter=4)
SMALL = ParagraphStyle('SMALL', parent=BODY, fontSize=7.6, leading=10, textColor=MUTED)
CELL = ParagraphStyle('CELL', parent=BODY, fontSize=7.8, leading=9.6, spaceAfter=0)
CELLB = ParagraphStyle('CELLB', parent=CELL, fontName='Helvetica-Bold')

def p(t, s=BODY): return Paragraph(t, s)
def am(q):
    q = min(max(q, 1e-4), 1 - 1e-4); return int(round(-100 * q / (1 - q))) if q >= 0.5 else int(round(100 * (1 - q) / q))
def odds(x): return f'+{x}' if x > 0 else f'{x}'
def pct(x, d=0): return f'{100 * x:.{d}f}%'
def lab(n): return f"{n} ({POS.get(n, '')})" if POS.get(n) else n
def rng(st, d=0): return f"{st['p10']:.{d}f}–{st['p90']:.{d}f}"

def table(rows, widths, header=1, zebra=True, bold_first_col=False, align_right_from=1):
    t = Table(rows, colWidths=widths, repeatRows=header)
    sty = [('FONT', (0, 0), (-1, -1), 'Helvetica', 7.8), ('TEXTCOLOR', (0, 0), (-1, -1), INK),
           ('FONT', (0, 0), (-1, header - 1), 'Helvetica-Bold', 7.6), ('TEXTCOLOR', (0, 0), (-1, header - 1), MUTED),
           ('LINEBELOW', (0, header - 1), (-1, header - 1), 0.6, RULE), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
           ('TOPPADDING', (0, 0), (-1, -1), 1.8), ('BOTTOMPADDING', (0, 0), (-1, -1), 1.8),
           ('LEFTPADDING', (0, 0), (-1, -1), 4), ('RIGHTPADDING', (0, 0), (-1, -1), 4),
           ('ALIGN', (align_right_from, 0), (-1, -1), 'RIGHT')]
    if zebra:
        for r in range(header, len(rows)):
            if (r - header) % 2 == 1: sty.append(('BACKGROUND', (0, r), (-1, r), BAND))
    if bold_first_col: sty.append(('FONT', (0, header), (0, -1), 'Helvetica-Bold', 7.8))
    t.setStyle(TableStyle(sty)); t.hAlign = 'LEFT'; return t

def keybox(items, widths):
    """Row of headline numbers."""
    top = [p(f'<font size=7.4 color="#6b7280">{k}</font>', CELL) for k, _ in items]
    bot = [p(f'<font size=11.5><b>{v}</b></font>', CELL) for _, v in items]
    t = Table([top, bot], colWidths=widths)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), SOFT), ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#bfdbfe')),
                           ('LINEBEFORE', (1, 0), (-1, -1), 0.5, colors.HexColor('#bfdbfe')), ('TOPPADDING', (0, 0), (-1, -1), 4),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('LEFTPADDING', (0, 0), (-1, -1), 6)]))
    return t

INFO = {
    'BUF@DEN': dict(
        weather='53°F at kickoff, wind 3–5 mph, dry (no weather adjustment applied).',
        market='Bills −3 (opened −3.5), total 52.5 (opened 49.5, moved up 3), moneyline BUF −177 / DEN +149.',
        injuries=('<b>BUF out:</b> TE Keleki Latu, DE Landon Jackson, DE Zane Durant, DT Greg Gaines. <b>Questionable:</b> DE Greg Rousseau. '
                  '<b>DEN out:</b> LB Alex Singleton, LB Jonathon Cooper. <b>Questionable:</b> DT Malcolm Roach (illness), RT Mike McGlinchey. '
                  'No offensive skill player on either side is in doubt. RB J.K. Dobbins is no longer with Denver (now JAX) and is excluded.'),
        angles=('Buffalo 12-2, Denver 11-3; the No. 1 seed in the AFC is at stake. Denver is 6-0 straight up and 6-0 against the spread at home. '
                'Most public bets are on Buffalo, yet the spread moved half a point toward Denver. The total rose three points after Denver scored 30+ last week. '
                'Buffalo’s offence leans on James Cook (20 carries a game over the last six); Denver’s passing game runs through Pat Bryant and Jaylen Waddle, '
                'with rookie Jonah Coleman as the lead back.')),
    'WAS@MIN': dict(
        weather='Indoors (U.S. Bank Stadium dome).',
        market='Vikings −7, total 42.5 (bet365 42.5; some books 41.5), moneyline WAS +260 / MIN −320.',
        injuries=('<b>WAS out:</b> WR Treylon Burks, DE Charles Omenihu, S Quan Martin; WR Terry McLaurin on injured reserve. '
                  '<b>Questionable:</b> LB Frankie Luvu. WR Stefon Diggs (knee/foot) practised on a limited basis and has no game designation, so he plays. '
                  'QB Jayden Daniels practised fully (left elbow, right finger). <b>MIN out:</b> TE Josh Oliver, LB Kyle Van Noy. <b>Questionable:</b> CB James Pierre.'),
        angles=('Minnesota 10-4 with one of the league’s best scoring defences; Washington 6-7-1 after a 22-21 loss in Atlanta in which Daniels threw two interceptions. '
                'Minnesota’s backfield split (Jordan Mason / Aaron Jones) has been the most stable usage pattern on the slate; Justin Jefferson has averaged 13 targets a game over the last six. '
                'Antonio Williams’ role grows with Burks out and McLaurin on injured reserve.')),
}

doc = SimpleDocTemplate('/home/claude/report/NFL_Week16_Simulation_Report.pdf', pagesize=letter, leftMargin=0.6 * inch, rightMargin=0.6 * inch,
                        topMargin=0.55 * inch, bottomMargin=0.55 * inch, title='NFL Week 16 Game Simulations: BUF @ DEN and WAS @ MIN', author='Simulation report')
W = letter[0] - 1.2 * inch
S = []

def footer(c, d):
    c.saveState(); c.setFont('Helvetica', 7); c.setFillColor(MUTED)
    c.drawString(0.6 * inch, 0.35 * inch, 'NFL Week 16 game simulations · 20,000 simulated games per matchup · prepared Dec 25, 2026')
    c.drawRightString(letter[0] - 0.6 * inch, 0.35 * inch, f'Page {d.page}'); c.restoreState()

# ------------------------------------------------------------------ page 1: summary
S += [p('NFL Week 16 Game Simulations', H1),
      p('Buffalo Bills @ Denver Broncos (Fri Dec 25, 4:30 PM ET) and Washington Commanders @ Minnesota Vikings (Sat Dec 26, 8:00 PM ET) · '
        '20,000 play-by-play simulations of each game · engine v7.3 (updated Dec 25, 1:00 PM ET after a 145-game backtest) · inputs (official Week 16 injury reports, market lines, weather) as of Dec 25, 11:50 AM ET', SUB)]
S.append(p('Headline numbers (market-anchored)', H3))
rows = [['Game', 'Projected score', 'Win chance', 'Favourite covers', 'Push', 'Fair spread', 'Fair total', 'Over market total']]
for g in D:
    V = g['views']['market']; m = g['meta']; fav = m['fav']; dog = m['home'] if fav == m['away'] else m['away']
    fs, fsp = V['fair_spread_fav']; ft, ftp = V['fair_total']
    hw = V['home_win']
    rows.append([f"{m['away']} @ {m['home']}", f"{m['away']} {V['score']['away']['mean']:.1f} – {m['home']} {V['score']['home']['mean']:.1f}",
                 f"{m['home']} {pct(hw)} / {m['away']} {pct(1 - hw)}", f"{fav} −{m['spread']:g}: {pct(V['fav_cover'])}", pct(V['push']),
                 f"{fav} −{fs:g}", f"{ft:g}", f"{m['total']:g}: {pct(V['p_over'])}"])
S.append(table(rows, [x * inch for x in [0.7, 1.4, 1.3, 1.05, 0.45, 0.75, 0.65, 1.0]], align_right_from=1))
S.append(Spacer(1, 6))
S.append(p('Model on its own (before anchoring to the market)', H3))
rows = [['Game', 'Model score', 'Model total', 'Market total', 'Model fair spread', 'Market spread', 'Read']]
reads = READS
for g in D:
    V = g['views']['model']; m = g['meta']; fs, _ = V['fair_spread_fav']
    rows.append([f"{m['away']} @ {m['home']}", f"{m['away']} {V['score']['away']['mean']:.1f} – {m['home']} {V['score']['home']['mean']:.1f}", f"{V['total_mean']:.1f}",
                 f"{m['total']:g}", f"{m['fav']} −{fs:g}", f"{m['fav']} −{m['spread']:g}", reads[m['key']]])
S.append(table(rows, [x * inch for x in [0.7, 1.35, 0.75, 0.75, 1.0, 0.85, 1.9]], align_right_from=1))
S.append(p(f"On its own the simulation scores {GAP['BUF@DEN']:.1f} points under the market total in BUF @ DEN and {GAP['WAS@MIN']:.1f} under in WAS @ MIN. "
           "This engine (v7.3) was rebuilt today and backtested on 145 games from weeks 6-15 using only data available before each game: its totals are now unbiased "
           "(+0.4 points), so the BUF @ DEN Under lean is a real model opinion, not a known shortfall. Every line and box score in the rest of this report is "
           "market-anchored: the 20,000 simulated games are re-weighted so each team's average points match the market-implied team totals (BUF 27.75, DEN 24.75, "
           "WAS 17.75, MIN 24.75), and every other stat moves with those same weights, so the box scores stay internally consistent.", SMALL))
S.append(p('Why these two games', H3))
S.append(p('All 15 remaining Week 16 games were scored for predictability: how settled each starting quarterback is (share of dropbacks and starts over the last six games), '
           'how stable each team’s target and carry shares have been week to week, roof (indoors scores better), and how much of each offence’s volume belongs to players '
           'on this week’s injury report (weighted by their share of targets and carries). Higher is more predictable. GB @ CHI was excluded because it kicks off before this report could be used.', BODY))
rows = [['Rank', 'Game', 'Kickoff (ET)', 'Stability', 'Injury load', 'Final', 'Main uncertainty']]
for i, r in enumerate(PRED.itertuples(), 1):
    note = (r.notes if isinstance(r.notes, str) and r.notes else '—')
    note = note.replace('Did Not Participate In Practice', 'DNP').replace('(Did,', '(DNP,').replace('(Limited,', '(limited,')
    if len(note) > 120: note = note[:118].rsplit(';', 1)[0] + '; …'
    rows.append([str(i), r.game, r.when, f'{r.base:.2f}', f'{r.inj_unc:.2f}', f'{r.adj:.2f}', p(note, CELL)])
t = table(rows, [x * inch for x in [0.4, 0.8, 0.95, 0.6, 0.7, 0.5, 3.35]], align_right_from=3)
t.setStyle(TableStyle([('BACKGROUND', (0, 1), (-1, 2), SOFT), ('FONT', (0, 1), (-1, 2), 'Helvetica-Bold', 7.8), ('ALIGN', (6, 0), (6, -1), 'LEFT')]))
S.append(t)
S.append(PageBreak())

# ------------------------------------------------------------------ per game
for g in D:
    m = g['meta']; V = g['views']['market']; info = INFO[m['key']]
    S.append(p(f"{m['away_name']} @ {m['home_name']}", H2))
    S.append(p(f"{m['when']} · {m['venue']} · 20,000 simulations (effective sample after market anchoring: {g['ess']:,})", SUB))
    fs, fsp = V['fair_spread_fav']; ft, ftp = V['fair_total']
    S.append(keybox([(f"Projected score", f"{m['away']} {V['score']['away']['mean']:.1f} – {m['home']} {V['score']['home']['mean']:.1f}"),
                     (f"{m['home']} win chance", pct(V['home_win'])), (f"{m['fav']} −{m['spread']:g} covers", f"{pct(V['fav_cover'])} (push {pct(V['push'])})"),
                     ("Over " + f"{m['total']:g}", pct(V['p_over'])), ('Fair spread / total', f"{m['fav']} −{fs:g} / {ft:g}")],
                    [x * inch for x in [1.95, 1.15, 1.55, 0.9, 1.75]]))
    S.append(Spacer(1, 6))
    S.append(p(f"<b>Market:</b> {info['market']} <b>Weather:</b> {info['weather']}", BODY))
    S.append(p(f"<b>Injuries:</b> {info['injuries']}", BODY))
    S.append(p(f"<b>Angles:</b> {info['angles']}", BODY))
    S.append(Image(f"chart_{m['key'].replace('@', '_')}.png", width=W, height=W * 2.4 / 7.2))
    # score outlook table
    S.append(p('Score outlook', H3))
    sa, sh = V['score']['away'], V['score']['home']
    tta, ttap = V['team_totals']['away']; tth, tthp = V['team_totals']['home']
    rows = [['', 'Average', 'Median', '10th–90th pct', 'Fair team total', 'Over chance', 'Fair over / under']]
    for side, s_, L, po in (('away', sa, tta, ttap), ('home', sh, tth, tthp)):
        rows.append([m[side], f"{s_['mean']:.1f}", f"{s_['p50']:.0f}", f"{s_['p10']:.0f}–{s_['p90']:.0f}", f"{L:g}", pct(po), f"{odds(am(po))} / {odds(am(1 - po))}"])
    rows.append(['Total', f"{V['total_mean']:.1f}", '', f"{V['total_p10']:.0f}–{V['total_p90']:.0f}", f"{ft:g}", pct(ftp), f"{odds(am(ftp))} / {odds(am(1 - ftp))}"])
    hw = V['home_win']
    rows.append(['Moneyline (fair)', f"{m['away']} {odds(am(1 - hw))}", '', f"{m['home']} {odds(am(hw))}", '', '', f"market {odds(m['ml'][0])} / {odds(m['ml'][1])}"])
    S.append(table(rows, [x * inch for x in [1.1, 0.95, 0.6, 1.05, 1.0, 0.8, 1.6]], bold_first_col=True))
    mb = V['margin_buckets']; ex = V['exact']
    rows = [['Winning margin', 'Chance', '', 'Most likely exact scores', 'Chance']]
    names_m = [(f"{m['home']} by 15+", mb['home by 15+']), (f"{m['home']} by 8–14", mb['home by 8-14']), (f"{m['home']} by 1–7", mb['home by 1-7']),
               (f"{m['away']} by 1–7", mb['away by 1-7']), (f"{m['away']} by 8–14", mb['away by 8-14']), (f"{m['away']} by 15+", mb['away by 15+'])]
    for i in range(6):
        k, v = names_m[i]; a, h = ex[i][0].split('-')
        rows.append([k, pct(v, 1), '', f"{m['away']} {a} – {m['home']} {h}", pct(ex[i][1], 1)])
    S.append(Spacer(1, 4)); S.append(table(rows, [x * inch for x in [1.4, 0.7, 0.4, 2.0, 0.7]], align_right_from=1))
    S.append(PageBreak())
    # box score
    S.append(p(f"Projected box score: {m['away']} @ {m['home']}", H2))
    S.append(p('Averages across the market-anchored simulations; ranges are the 10th to 90th percentile (8 in 10 simulated games land inside).', SUB))
    ta, th = V['teams']['away']['team'], V['teams']['home']['team']
    def tr(label, k, d=1): return [label, f"{ta[k]['mean']:.{d}f}", rng(ta[k]), f"{th[k]['mean']:.{d}f}", rng(th[k])]
    rows = [['Team stats', m['away'], 'range', m['home'], 'range'],
            tr('Offensive plays', 'plays', 0), tr('First downs (by gain)', 'first', 1), tr('Total yards', 'yards', 0), tr('Net passing yards', 'pass_net', 0),
            tr('Rushing yards (incl. QB scrambles)', 'rush', 0), tr('Touchdowns', 'td', 2), tr('Field goals made', 'fg', 2), tr('Turnovers', 'turnovers', 2),
            tr('Sacks allowed', 'sacks_allowed', 2), tr('Punts', 'punts', 1), tr('Time of possession (min)', 'top', 1)]
    S.append(table(rows, [x * inch for x in [2.3, 0.9, 0.9, 0.9, 0.9]], bold_first_col=False))
    for side in ('away', 'home'):
        T = V['teams'][side]; q = T['passing']
        S.append(p(f"{m[side+'_name']}", H3))
        rows = [['Passing', 'Cmp / Att', 'Yards (middle)', '8-in-10 range', 'TD', 'INT', 'Sacks']]
        rows.append([lab(q['name']), f"{q['cmp']['mean']:.1f} / {q['att']['mean']:.1f}", f"{q['yds']['p50']:.0f}", rng(q['yds']), f"{q['td']['mean']:.2f}", f"{q['int']['mean']:.2f}", f"{q['sacks']['mean']:.1f}"])
        S.append(table(rows, [x * inch for x in [2.1, 0.95, 0.65, 0.85, 0.5, 0.5, 0.55]]))
        rows = [['Rushing', 'Carries', 'Yards (middle)', '8-in-10 range', 'TD']]
        rows.append([lab(q['name']) + ' (incl. scrambles)', f"{q['rush_att']['mean']:.1f}", f"{q['rush_yds']['p50']:.0f}", rng(q['rush_yds']), f"{q['rush_td']['mean']:.2f}"])
        for r in T['rushing']:
            if r['car']['mean'] < 0.9: continue
            rows.append([lab(r['name']), f"{r['car']['mean']:.1f}", f"{r['yds']['p50']:.0f}", rng(r['yds']), f"{r['td']['mean']:.2f}"])
        S.append(Spacer(1, 3)); S.append(table(rows, [x * inch for x in [2.6, 0.75, 0.65, 0.85, 0.5]]))
        rows = [['Receiving', 'Targets', 'Rec (middle)', 'range', 'Yards (middle)', 'range', 'TD']]
        for r in T['receiving'][:8]:
            rows.append([lab(r['name']), f"{r['tgt']['mean']:.1f}", f"{r['rec']['p50']:.0f}", rng(r['rec']), f"{r['yds']['p50']:.0f}", rng(r['yds']), f"{r['td']['mean']:.2f}"])
        S.append(Spacer(1, 3)); S.append(table(rows, [x * inch for x in [2.1, 0.65, 0.5, 0.6, 0.55, 0.7, 0.5]]))
        S.append(p(f"Kicker: {T['kicker']} · field goals {T['team']['fg']['mean']:.2f} made on {T['team']['fga']['mean']:.2f} attempts.", SMALL))
    S.append(PageBreak())
    # props
    S.append(p(f"Fair prop lines: {m['away']} @ {m['home']}", H2))
    S.append(p('Line = the half-point closest to a 50/50 split in the market-anchored simulations. Prices are fair (no margin): add the house margin before posting. '
               'Over chance is the share of simulated games above the line.', SUB))
    for side in ('away', 'home'):
        T = V['teams'][side]
        rows = [['Player', 'Market', 'Line', 'Average', 'Over chance', 'Fair over', 'Fair under']]
        for x in T['props']:
            rows.append([lab(x['player']), x['market'], f"{x['line']:g}", f"{x['mean']:.1f}", pct(x['p_over']), odds(x['over']), odds(x['under'])])
        S.append(KeepTogether([p(m[side + '_name'], H3), table(rows, [x * inch for x in [2.0, 1.3, 0.55, 0.65, 0.8, 0.7, 0.7]], align_right_from=2)]))
    S.append(PageBreak())
    S.append(p(f"Touchdowns and same-game correlations: {m['away']} @ {m['home']}", H2))
    S.append(p('Anytime touchdown (rushing or receiving)', H3))
    rows = [['Player', 'Chance', 'Fair price', '', 'Player', 'Chance', 'Fair price']]
    A_, H_ = V['teams']['away']['tds'][:9], V['teams']['home']['tds'][:9]
    for i in range(max(len(A_), len(H_))):
        a = A_[i] if i < len(A_) else None; h = H_[i] if i < len(H_) else None
        rows.append([lab(a['player']) if a else '', pct(a['p']) if a else '', odds(a['odds']) if a else '', '',
                     lab(h['player']) if h else '', pct(h['p']) if h else '', odds(h['odds']) if h else ''])
    t = table(rows, [x * inch for x in [1.9, 0.6, 0.7, 0.2, 1.9, 0.6, 0.7]]); t.setStyle(TableStyle([('ALIGN', (4, 0), (4, -1), 'LEFT')])); S.append(t)
    S.append(p('Same-game correlations', H3))
    S.append(p('How results move together across the simulations (1 = always together, 0 = unrelated, negative = opposite). Use these when pricing same-game combinations.', SMALL))
    C = V['corr']; labs = C['labels']
    short = [l.replace(' pass yds', ' pass').replace(' rec yds', ' rec').replace(' rush yds', ' rush').replace('Total points', 'Total') for l in labs]
    rows = [[''] + [p(f'<font size=6.6>{s}</font>', CELL) for s in short]]
    for i, l in enumerate(short):
        rows.append([p(f'<font size=7>{l}</font>', CELL)] + [('' if j == i else f"{C['m'][i][j]:+.2f}") for j in range(len(short))])
    n = len(short); cw = (W - 1.55 * inch) / n
    t = Table(rows, colWidths=[1.55 * inch] + [cw] * n)
    sty = [('FONT', (0, 0), (-1, -1), 'Helvetica', 7), ('ALIGN', (1, 1), (-1, -1), 'CENTER'), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
           ('LINEBELOW', (0, 0), (-1, 0), 0.6, RULE), ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]
    for i in range(n):
        for j in range(n):
            if i == j: continue
            v = C['m'][i][j]
            if abs(v) >= 0.3: sty.append(('BACKGROUND', (j + 1, i + 1), (j + 1, i + 1), colors.HexColor('#dbeafe' if v > 0 else '#fee2e2')))
    t.setStyle(TableStyle(sty)); S.append(t)
    S.append(PageBreak())

# ------------------------------------------------------------------ method
S.append(p('Method, assumptions and limits', H2))
for txt in [
    '<b>Simulation.</b> Each game is played out snap by snap 20,000 times: run or pass (each team’s neutral pass rate adjusted for down, distance, score and clock), sacks, scrambles, '
    'interceptions, completions with yardage drawn from each offence’s own 2026 completions and runs, scaled by the opposing defence (shrunk toward league average) and home field; '
    'fourth-down decisions, field goals by distance, punts, kickoffs, fumbles, the clock and overtime. Targets and carries go to players by role shares estimated from the last six games, '
    'with injured or departed players removed and their volume shared among the players who are left; each player keeps his own catch rate and yards per catch and carry (shrunk toward team averages). '
    'Quarterback designed runs use each passer’s own 2026 rate.',
    '<b>Market anchoring.</b> The raw simulations were re-weighted (exponential tilting) so the weighted average points equal the market-implied team totals from the spread and total. '
    f"The effective sample stays large ({ESS['BUF@DEN']:,} of 20,000 for BUF @ DEN; {ESS['WAS@MIN']:,} for WAS @ MIN), so the tails remain well populated. Because every simulated game keeps its full box score, "
    'player lines, team totals and correlations stay consistent with each other. In the 145-game backtest the anchored win chances scored 0.596 log loss against 0.594 for the '
    'closing moneylines, and anchored alternate margins (win by 7+) beat base rates clearly.',
    '<b>Backtest (v7.3, weeks 6-15, 145 games).</b> Total points bias +0.4, total error 11.2 points (closing total 10.3), margin error 9.4 (closing spread 9.1), raw win log loss 0.610 '
    '(closing moneyline 0.594). Fixes made today: a zero-interception bug that wiped out some teams’ passing, field-goal range out to 57 yards, player efficiency factors that redistribute '
    'rather than change team efficiency, and yardage sampled from plays not already cut short by the goal line (it had been capped twice, costing about 4 points a game).',
    '<b>Inputs.</b> nflverse 2026 play-by-play, weekly player stats, weekly rosters and the official Week 16 injury reports (through Thursday’s practices); market prices from public sportsbook '
    'coverage on Dec 24–25; Denver kickoff forecast. Data checks made today: J.K. Dobbins (now with Jacksonville) was removed from Denver’s projection, and each quarterback’s designed-run rate was taken from his own play-by-play.',
    '<b>What the model does not see.</b> In-game injuries, ejections and weather changes; coaching changes in play-calling for this specific game; defensive and special-teams touchdowns (about 0.5 points a team). '
    'The simulator still calls slightly too many passes (35 attempts a team-game against 32 for real), so running-back volume is a lower-confidence line, most of all Denver’s: the model has Denver at about 21 carries against its recent 28 a game.',
    '<b>Fair prices.</b> All odds in this report are fair (no margin). A line set at the simulated median should draw roughly balanced action only if the market agrees with the model; where '
    'the raw model and the market disagree (the BUF @ DEN total here), expect sharper money on the Under side of the anchored line.',
]:
    S.append(p(txt, BODY))
S.append(p('Sources', H3))
for src in ['nflverse data releases (play-by-play, player stats, rosters, injuries), 2026 season', 'Sports Illustrated betting coverage, Bills vs Broncos and Commanders vs Vikings odds (Dec 22–25, 2026)',
            'Action Network, Covers, OddsTrader and Handicappers Hideaway, Bills vs Broncos lines and weather (Dec 24–25, 2026)',
            'Fantasy Alarm, statz.ai and Commanders/Vikings official injury reports, Commanders vs Vikings (Dec 23–25, 2026)']:
    S.append(p('• ' + src, SMALL))

doc.build(S, onFirstPage=footer, onLaterPages=footer)
print('built')
