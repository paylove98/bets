"""Betting rule: bet only when the blended edge clears the threshold; size by fractional Kelly, capped."""
from .market import american_to_decimal
from .config import LIMITS


def kelly_stake(prob, price, bankroll=None, limits=LIMITS):
    bankroll = limits['bankroll'] if bankroll is None else bankroll
    d = american_to_decimal(price); b = d - 1
    ev = prob * d - 1
    if ev < limits['edge_threshold']:
        return 0.0, ev
    f = (b * prob - (1 - prob)) / b                      # full Kelly fraction
    f = min(f * limits['kelly_fraction'], limits['kelly_cap'])
    return round(max(f, 0) * bankroll, 2), ev


def money_allowed(scoreboard):
    """Money only once the sport's money gate has passed (config.LIMITS['money_gate']; approved Dec 26):
    40+ priced games, 300+ props, blend beats bet365 game-clustered at one-sided 95%, the model adds information
    beyond the price (encompassing test), and the blend is calibrated."""
    return bool(scoreboard.get('gate_passed', False))


def allocate(bets, bankroll=None, limits=LIMITS):
    """Scale stakes so props that move together count as one bet: all bets in the same game share one
    Kelly cap (2% of bankroll), and the whole day is capped at daily_cap (5% of bankroll)."""
    bankroll = limits['bankroll'] if bankroll is None else bankroll
    b = bets.copy()
    if b.empty or b.stake.sum() == 0: return b
    cap_g = limits['kelly_cap'] * bankroll
    for g, idx in b.groupby('game').groups.items():
        tot = b.loc[idx, 'stake'].sum()
        if tot > cap_g: b.loc[idx, 'stake'] *= cap_g / tot
    day = b.stake.sum(); cap_d = limits['daily_cap'] * bankroll
    if day > cap_d: b['stake'] *= cap_d / day
    b['stake'] = b.stake.round(2)
    return b
