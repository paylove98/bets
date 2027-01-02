"""Why a pick is on the list: short, factual notes read off the model's own inputs (no extra opinions).
Every note is something the model already uses, so a note never argues for a bet the model does not like.
    reasons = NBAReasons(date); reasons.text(player, team, opp, market, threshold, proj_row)"""
import numpy as np, pandas as pd
from propmodel import nba_model as M, ranges as G
from propmodel.config import RAW

STAT = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'fg3': 'three_point_field_goals_made'}
WORD = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'fg3': 'threes'}


def _ordinal(n):
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


class NBAReasons:
    def __init__(self, date, season_file='player_box_2027.csv', prev_file='player_box_2026.csv', team_file='team_box_2027.csv'):
        b = pd.read_csv(RAW / 'nba' / season_file, low_memory=False); b = b[b.game_date < date].copy()
        b['key'] = b.athlete_display_name.map(M.norm); b['mins'] = pd.to_numeric(b.minutes, errors='coerce')
        self.b = b[b.mins > 0].sort_values('game_date')
        _, t = M.load(RAW / 'nba' / season_file, RAW / 'nba' / team_file)
        self.tabs = M.team_tables(t[t.game_date < date])
        self.rank = {s: {tm: i + 1 for i, tm in enumerate(sorted(self.tabs, key=lambda x: -self.tabs[x][s]))} for s in ('pts', 'reb', 'ast')}
        pb = pd.read_csv(RAW / 'nba' / prev_file, low_memory=False); pb = pb[pb.season_type == 2] if 'season_type' in pb else pb
        pb['key'] = pb.athlete_display_name.map(M.norm); pb['mins'] = pd.to_numeric(pb.minutes, errors='coerce'); self.prev = pb[pb.mins > 0]

    def notes(self, player, team, opp, market, threshold, p, spread=None):
        k = M.norm(player); g = self.b[(self.b.key == k) & (self.b.team_abbreviation == team)]; out = []
        # 1) minutes tonight vs his season average with this team
        if len(g) >= 3:
            avg = float(g.mins.mean()); d = float(p['min']) - avg
            if abs(d) >= 3: out.append(f"minutes {'up' if d > 0 else 'down'}: {p['min']:.0f} tonight vs {avg:.0f} average")
        # 2) the opponent, for this stat (double-doubles: rebounds and assists)
        # (the threes model uses neither the opponent nor pace, nor last season: no such notes for threes)
        if spread is not None and abs(spread) >= 9 and p.get('starter_rate', 0) >= 0.6 and float(p['min']) < float(g.mins.mean() if len(g) else 99) - 2:
            out.append(f"{abs(spread):g}-point spread: starters' minutes trimmed for blowout risk")
        for s in (() if market == 'fg3' else (('reb', 'ast') if market == 'dd' else (market,))):
            if opp in self.rank[s]:
                r = self.rank[s][opp]; f = self.tabs[opp][s]
                if f - 1 >= 0.03: out.append(f"{opp} allow the {_ordinal(r)}-most {WORD[s]} ({(f - 1) * 100:+.0f}%)")
                elif f - 1 <= -0.03: out.append(f"{opp} allow the {_ordinal(31 - r)}-fewest {WORD[s]} ({(f - 1) * 100:+.0f}%)")
        # 3) pace of the matchup
        pace = (self.tabs.get(opp, {'pace': 1})['pace'] + self.tabs.get(team, {'pace': 1})['pace']) / 2
        if market != 'fg3' and abs(pace - 1) >= 0.02: out.append(f"{'fast' if pace > 1 else 'slow'} game ({(pace - 1) * 100:+.0f}% pace)")
        # 4) last season's rate, which the model leans on (v8), when it differs from this season
        if market in ('pts', 'reb', 'ast') and len(g) >= 5:
            c = STAT[market]; q = self.prev[self.prev.key == k]
            if len(q) >= 20 and q.mins.sum() > 0 and g.mins.sum() > 0:
                now = 36 * g[c].sum() / g.mins.sum(); then = 36 * q[c].sum() / q.mins.sum()
                if now > 0 and abs(then / now - 1) >= 0.12:
                    out.append(f"last season {then:.1f} {WORD[market]} per 36 vs {now:.1f} now (pulls the projection {'up' if then > now else 'down'})")
        # 5) where the line sits against his middle
        if market in ('pts', 'reb', 'ast'):
            mid, lo, hi = G.middle_range(p, 'nba', market)
            try:
                m = float(str(mid).lstrip('<').rstrip('+'))
                gap = m - threshold
                if gap >= 1: out.append(f"middle {m:.0f} is {gap:.0f} above the line")
                elif gap <= -1: out.append(f"middle {m:.0f} is {-gap:.0f} below the line: needs an above-normal night")
            except ValueError:
                pass
        return out

    def text(self, *a):
        n = self.notes(*a)
        j = '; '.join(n[:4])
        return (j[:1].upper() + j[1:] + '.') if n else 'No single input stands out: the pick comes from the overall projection.'


class NFLReasons:
    """Notes for NFL picks from the props model's inputs: target share, the opponent's allowances, game script, QB."""
    def __init__(self, date):
        from propmodel import nfl_model as N, data
        self.N = N
        self.f, _ = N.load(data.nfl_paths()); self.tw = N.team_week(self.f)
        g = pd.read_csv(data.nfl_paths()['games']); g = g[g.gameday == date]
        self.week = int(g.week.iloc[0]) if len(g) else int(self.f.week.max()) + 1

    def notes(self, p, R, market, threshold):
        out = []; team = p['team']; game = p.name[0] if isinstance(p.name, tuple) else p['game']
        away, home = [x.strip() for x in str(game).split('@')]; opp = home if team == away else away
        mates = R[R.team == team] if 'team' in R else R
        if market in ('rec', 'ryd') and mates.mu_tgt.sum() > 0:
            sh = p['mu_tgt'] / mates.mu_tgt.sum(); rk = int((mates.mu_tgt > p['mu_tgt']).sum()) + 1
            out.append(f"{sh * 100:.0f}% of {team}'s projected targets ({_ordinal(rk)} on the team)")
        ti = self.N.team_inputs(self.f, self.tw, team, opp, self.week)['fac']
        for k, word in (('tgt', 'targets') if market in ('rec', 'ryd') else ('car', 'carries'), ('cr', 'catch rate') if market == 'rec' else ('ypr', 'yards per catch') if market == 'ryd' else ('ypc', 'yards per carry'),):
            if k in ti and abs(ti[k] - 1) >= 0.05:
                out.append(f"{opp} allow {(ti[k] - 1) * 100:+.0f}% {word} vs average")
        sp = p.get('spread', np.nan)
        if pd.notna(sp) and abs(sp) >= 6 and market in ('rec', 'ryd', 'rush'):
            fav = sp > 0
            out.append(f"{team} {'favoured' if fav else 'underdog'} by {abs(sp):g}: expect {'fewer passes, more runs' if fav else 'more passes'}")
        if str(p.get('qb_backup', False)).strip().lower() in ('true', '1'): out.append(f"backup QB {p.get('qb', '')} starts")
        col = {'rec': 'rec', 'ryd': 'ryd', 'rush': 'rush'}.get(market)
        if col and threshold is not None and f'{col}_mid' in p:
            try:
                m = float(str(p[f'{col}_mid']).lstrip('<').rstrip('+')); gap = m - threshold
                unit = ('catch' if abs(gap) < 1.5 else 'catches') if col == 'rec' else 'yds'
                if gap >= 1: out.append(f"middle {m:.0f} is {gap:.0f} {unit} above the line")
                elif gap <= -1: out.append(f"middle {m:.0f} is {-gap:.0f} {unit} below the line: needs a big game")
            except ValueError:
                pass
        return out

    def text(self, *a):
        n = self.notes(*a); j = '; '.join(n[:4])
        return (j[:1].upper() + j[1:] + '.') if n else 'No single input stands out.'
