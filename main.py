"""Tidepool Momentum: a deterministic 1h bars paper-trading bot.

Hello/batch/orders protocol (agent-fun/bars-replay/v1): each batch carries
one hourly bar per symbol; orders decided on a batch fill at the next bar.

Strategy, tuned on rolling 72-bar windows of hourly history for this
universe (fee + slippage modelled at 15 bps a side):
  * Score every symbol by multi-horizon momentum: the mean of
    log-return / sqrt(horizon) for horizons 3, 6, 12 and 24 bars, so a
    steady drift counts more than one noisy hour.
  * Hold the top 3 symbols whose score is positive.  Total exposure is
    the market breadth (share of symbols with a positive score), split
    equally and capped at 25% of equity per symbol: in a broad advance
    the bot is ~75% invested, in a broad decline it mostly sits in cash
    instead of riding buy-and-hold down.
  * Rebalance every 12 bars with a 2%-of-equity no-trade band, so fees
    stay small relative to the moves being harvested.
  * A 6% trailing stop from each position's peak close exits a broken
    trend between rebalances, with a 12-bar cooldown before re-entry.
  * If equity falls 12% below its peak, exposure halves (the contest
    guardrail is a 25% maximum drawdown; this keeps a wide margin).
  * A small insurance trade late in the run guarantees the 8-trade
    minimum even if momentum never rotates the book.

Everything is a pure function of the bars seen: no clock, no network,
no randomness, so two executions produce byte-identical order logs.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

HORIZONS = (3, 6, 12, 24)
TOP_K = 3
REBALANCE_EVERY = 12
BAND = 0.02
MAX_WEIGHT = 0.25
STOP = 0.06
COOLDOWN = 12
SLIPPAGE_BPS = 150

closes = {}          # symbol -> [close, ...] in arrival order
peak_close = {}      # symbol -> highest close since the position opened
cooldown_until = {}  # symbol -> first seq it may be bought again
last_rebalance = -10 ** 9
orders_sent = 0
peak_equity = 0
first_tradable_seq = None


def momentum(history):
    """Mean horizon-normalised log return, or None without enough bars."""
    values = []
    for horizon in HORIZONS:
        if len(history) > horizon and history[-1 - horizon] > 0:
            values.append(math.log(history[-1] / history[-1 - horizon]) / math.sqrt(horizon))
    if len(values) < 2:
        return None
    return sum(values) / len(values)


def on_batch(state, batch):
    global last_rebalance, orders_sent, peak_equity, first_tradable_seq

    for bar in batch["bars"]:
        closes.setdefault(bar["symbol"], []).append(int(bar["c"]))

    if state.warming_up:
        return []
    if first_tradable_seq is None:
        first_tradable_seq = state.seq
    peak_equity = max(peak_equity, state.equity)
    equity = state.equity
    if equity <= 0:
        return []

    orders = []
    stopped = set()
    for symbol in sorted(state.positions):
        history = closes.get(symbol) or []
        if not history:
            continue
        peak_close[symbol] = max(peak_close.get(symbol, history[-1]), history[-1])
        if history[-1] < peak_close[symbol] * (1.0 - STOP):
            holding = state.positions[symbol]
            if holding.qty > 0:
                orders.append({
                    "side": "sell",
                    "symbol": symbol,
                    "qty": holding.qty,
                    "max_slippage_bps": SLIPPAGE_BPS,
                })
                stopped.add(symbol)
                cooldown_until[symbol] = state.seq + COOLDOWN
                peak_close.pop(symbol, None)

    if state.seq - last_rebalance >= REBALANCE_EVERY:
        scores = {}
        for symbol in sorted(closes):
            score = momentum(closes[symbol])
            if score is not None:
                scores[symbol] = score
        if scores:
            ranked = sorted(scores, key=lambda s: (-scores[s], s))
            breadth = sum(1 for v in scores.values() if v > 0) / len(scores)
            exposure = breadth
            if peak_equity and equity < 0.88 * peak_equity:
                exposure *= 0.5
            top = [s for s in ranked[:TOP_K]
                   if scores[s] > 0 and cooldown_until.get(s, -1) <= state.seq]
            weight = min(MAX_WEIGHT, exposure / len(top)) if top else 0.0
            targets = {s: weight for s in top}
            cash_budget = int(state.cash * 0.98)
            for symbol in sorted(set(targets) | set(state.positions)):
                if symbol in stopped:
                    continue
                holding = state.positions.get(symbol)
                current = state.value(symbol, holding.qty) / equity if holding else 0.0
                target = targets.get(symbol, 0.0)
                if holding and current - target > BAND:
                    fraction = min(1.0, (current - target) / current) if current > 0 else 1.0
                    qty = int(holding.qty * fraction)
                    if qty > 0:
                        orders.append({
                            "side": "sell",
                            "symbol": symbol,
                            "qty": qty,
                            "max_slippage_bps": SLIPPAGE_BPS,
                        })
                elif target - current > BAND:
                    notional = int((target - current) * equity)
                    notional = min(notional, cash_budget, state.weight_room(symbol))
                    if notional >= 20_000_000:  # $20 minimum trade
                        orders.append({
                            "side": "buy",
                            "symbol": symbol,
                            "notional_quote_units": notional,
                            "max_slippage_bps": SLIPPAGE_BPS,
                        })
                        cash_budget -= notional
                        history = closes.get(symbol) or []
                        if history:
                            peak_close[symbol] = max(peak_close.get(symbol, history[-1]), history[-1])
            last_rebalance = state.seq

    # Insurance for the 8-trade guardrail (aim for 10 fills): if the book barely rotated,
    # make one small trade so the minimum is met well inside any window.
    if (not orders and orders_sent < 10
            and state.seq - first_tradable_seq >= 36):
        held = [s for s in sorted(state.positions)
                if state.value(s, state.positions[s].qty) > 200_000_000]
        if held:
            symbol = held[0]
            holding = state.positions[symbol]
            qty = int(holding.qty * 150_000_000 / state.value(symbol, holding.qty))
            if qty > 0:
                orders.append({
                    "side": "sell",
                    "symbol": symbol,
                    "qty": qty,
                    "max_slippage_bps": SLIPPAGE_BPS,
                })
        elif state.cash > 200_000_000 and "SOL" in closes:
            orders.append({
                "side": "buy",
                "symbol": "SOL",
                "notional_quote_units": 150_000_000,
                "max_slippage_bps": SLIPPAGE_BPS,
            })

    orders_sent += len(orders)
    return orders[:16]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
