import json, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
import sys; sys.path.insert(0, '.')
from build_data import tilt, GAMES
BETS = '/home/claude/bets/data'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8.5, 'axes.spines.top': False, 'axes.spines.right': False})
INK, MUTED, A, B = '#1f2937', '#6b7280', '#2563eb', '#d97706'
for G in GAMES:
    z = np.load(f"{BETS}/gamesims/{G['file']}"); sc = z['score']
    fav_home = G['fav'] == G['home']; hs = G['spread'] if fav_home else -G['spread']
    w, _ = tilt(sc, np.array([G['total'] / 2 - hs / 2, G['total'] / 2 + hs / 2]))
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.4), dpi=220)
    tot = sc.sum(1); bins = np.arange(0, 101, 3)
    ax[0].hist(tot, bins=bins, weights=w * 100, color=A, alpha=0.85, edgecolor='white', linewidth=0.4)
    ax[0].axvline(G['total'], color=INK, lw=1, ls='--'); ax[0].text(G['total'] + 1, ax[0].get_ylim()[1] * 0.92, f"market total {G['total']}", color=INK, fontsize=7.5)
    ax[0].set_title('Total points (share of simulations, %)', fontsize=9, color=INK, loc='left'); ax[0].set_xlim(5, 95)
    m = sc[:, 1] - sc[:, 0]; bins = np.arange(-40.5, 41, 1)
    ax[1].hist(m, bins=bins, weights=w * 100, color=B, alpha=0.85, edgecolor='white', linewidth=0.2)
    ax[1].axvline(hs, color=INK, lw=1, ls='--'); ax[1].axvline(0, color=MUTED, lw=0.6)
    ax[1].text(hs + 1, ax[1].get_ylim()[1] * 0.92, f"market: {G['fav']} −{G['spread']:g}", color=INK, fontsize=7.5)
    ax[1].set_title(f"{G['home']} winning margin (negative = {G['away']} wins)", fontsize=9, color=INK, loc='left'); ax[1].set_xlim(-35, 35)
    for a in ax: a.tick_params(colors=MUTED, labelsize=7.5); a.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter('%.0f'))
    fig.tight_layout(); fig.savefig(f"chart_{G['key'].replace('@','_')}.png"); plt.close(fig)
print('ok')
