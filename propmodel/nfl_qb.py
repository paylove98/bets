"""Quarterback adjustment for the game simulator: today's starter's completion %, yards per completion,
interception and sack rates versus his team's season rates, shrunk toward the team (or toward a
backup-QB prior when he has thrown less than 30% of the team's passes)."""
import pandas as pd


def short(n):
    p = str(n).split()
    return p[0][0] + '.' + p[-1] if len(p) > 1 else str(n)


def qb_adjust(pbp, stats, team, qb_name, k=150):
    P = pbp[(pbp.season_type == 'REG') & pbp.passer_player_name.notna() & (pbp.posteam == team)]
    drop = P[(P.pass_attempt == 1) | (P.sack == 1)]; att = P[(P.pass_attempt == 1) & (P.sack != 1)]
    T = dict(comp=att.complete_pass.mean(), ypc=att[att.complete_pass == 1].yards_gained.mean(), intr=att.interception.mean(), sack=drop.sack.mean())
    s = short(qb_name); q = att[att.passer_player_name == s]; qd = drop[drop.passer_player_name == s]
    share = len(q) / max(1, len(att))
    prior = dict(T) if share >= 0.3 else dict(comp=T['comp'] * 0.97, ypc=T['ypc'] * 0.95, intr=T['intr'] * 1.2, sack=T['sack'] * 1.05)
    n = len(q)
    Q = dict(comp=(q.complete_pass.sum() + k * prior['comp']) / (n + k),
             ypc=(q[q.complete_pass == 1].yards_gained.sum() + 100 * prior['ypc']) / (q.complete_pass.sum() + 100),
             intr=(q.interception.sum() + k * prior['intr']) / (n + k), sack=(qd.sack.sum() + k * prior['sack']) / (len(qd) + k))
    # a team with no interceptions (or sacks) yet would give 0/0; treat that as 'no adjustment' (Dec 25 fix:
    # a NaN interception factor made every completion fail in the game sim)
    r = {kk: (round(float(Q[kk] / T[kk]), 3) if T[kk] and T[kk] == T[kk] and Q[kk] == Q[kk] else 1.0) for kk in Q}
    disp = stats[(stats.team == team) & (stats.position == 'QB')]
    disp = disp[disp.player_display_name.map(short) == s].player_display_name
    r['_share'] = round(share, 2); r['_disp'] = disp.iloc[0] if len(disp) else qb_name
    return r
