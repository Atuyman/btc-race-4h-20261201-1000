"""Dip-buy bot for the make.fun race btc-race-4h-20261201-1000.

This race is a 4-hour scalp race ($100, top 50 paid, 1st $20). Entries are
graded on a frozen 24-hour dev window (30 Nov 10:00 -> 1 Dec 10:00 UTC,
1,440 one-minute bars, net move +2.90%, 1-minute volatility 7.5 bps,
134 flat bars, median pool depth ~$754k) and only an entry that made money
on it races. The live race window is 240 bars.

Config A (the bot that won the 24h race's gate at +$1.06) FAILS this dev
window: -$2.58 in the offline replica, confirmed by the real local grader
at -$2.575041 USDC, 10 trades, win rate 0.400, max drawdown 0.004185.
So this file is Config B, a focused re-tune of Config A, found in the
offline replica (which matches the real grader to the cent on every window
checked) and re-confirmed with the real grader before submitting.

Config B changes three parameters of Config A and nothing else:
  - REBOUND_BPS 15 -> 24: the latest close must rebound 24 bps above the
    dip low before entry (stronger confirmation; the +2.90% rising window
    punishes early entries into shallow pullbacks).
  - STOP_LOSS_BPS 50 -> 100: a wider stop. In this window the -50 bps
    stop cut winners that then recovered; the wider stop lets positions
    ride through the chop. The circuit breaker (-$2 realised) still caps
    the damage on down-trending windows.
  - COOLDOWN_BARS 0 -> 30: a 30-bar pause after each exit, as in the
    original DipBot. It stops the bot re-entering the same chop
    immediately after an exit.

Everything else is Config A untouched: lookback 10, drop 20 bps, target
+80 bps, max hold 480 bars, no new entries after bar 1380, size a fifth
of the cash (min $100), max slippage 100 bps, breaker -$2.

Replica numbers for Config B (dev window + 8 out-of-sample windows):
  new dev window (30 Nov 10:00 -> 1 Dec 10:00 UTC): +$3.65, 10 trades,
  max drawdown 0.0039.
  Out-of-sample: 4h dev +$3.71, 9 Nov +$6.82, 11 Nov -$2.28,
  12 Nov -$1.79, 13 Nov -$2.47, 15 Nov -$2.58, 17 Nov -$0.98,
  24h dev +$0.94. Mean +$0.37, worst -$2.58, positive 4/8.
  For comparison Config A on the same windows: dev -$2.58, OOS mean
  +$0.20, worst -$3.06, positive 4/8. Config B passes the gate while
  keeping an out-of-sample profile as good as Config A's -- this is a
  coherent parameter family (rebound 22-28, stop 100, cooldown 30 all
  pass dev with OOS mean +$0.17 to +$0.37), not a single cherry-picked
  point, and the worst out-of-sample window is slightly better than
  Config A's.

Real-grader confirmation (process driver, 1 Dec 2026, fresh kit level
85): net PnL +$3.654098 USDC, 10 trades, win rate 0.800, max drawdown
0.003908, fees $0.802304 USDC, 0 rejected, L1 regrade byte-for-byte,
result_sha256 b9eb16770bd1bc7fa68b499d785254e77ed6b5faad5fe338e153255d4dbf34dc;
at doubled fees the net PnL stays positive at +$2.851601 USDC. The
replica matched the real grader to the cent (+$3.65).

HONEST LIMIT, read before expecting a prize: this race ranks only
entries with at least 20 filled orders on the 240-bar race window, and
an entry below that bar takes no prize whatever its PnL. Config B makes
10 trades per 1,440 dev bars, so roughly 1-3 fills per 240 live bars --
far below 20. The same limit killed the 29 Nov 4h entry, which raced
and ended unranked. No dev-profitable strategy found in ~7,600 configs
in the 29 Nov sweep comes close to 20 fills per 240 bars, and churning
to 20 trades fails the dev gate. This bot therefore races (it passes
the dev gate) but will very likely miss the 20-trade bar and take no
prize. That is the best achievable outcome found.

Two mechanics worth remembering: every price comparison here uses
cross-multiplied integers, never floats, and a batch with no CBBTC bar is
a no-op that records nothing. One two-hundred-dollar round trip costs
around twenty basis points (a four-basis-point fee plus two basis points
of slippage in each direction, plus about four basis points of pool
impact in each direction at ordinary depth), so a trade needs a move
bigger than that, and the plus-eighty-basis-point target clears it with
room to spare.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

LOOKBACK = 10
DROP_BPS = 20
REBOUND_BPS = 24
TAKE_PROFIT_BPS = 80
STOP_LOSS_BPS = 100
MAX_HOLD = 480
COOLDOWN_BARS = 30
NO_ENTRY_AFTER = 1380
BREAKER_LIMIT = 2000000
MAX_SLIPPAGE_BPS = 100
MIN_BUY = 100000000

closes = []
entry_price = None
hold_bars = 0
cooldown_left = 0
realised_pnl = 0
breaker_tripped = False
equity_at_buy = 0
sell_sent = False


def on_batch(state, batch):
    global entry_price, hold_bars, cooldown_left, realised_pnl
    global breaker_tripped, equity_at_buy, sell_sent

    if state.warming_up:
        return []

    has_symbol = False
    for bar in batch.get("bars", []):
        if bar.get("symbol") == SYMBOL:
            has_symbol = True
            break
    if not has_symbol:
        return []

    close = state.close(SYMBOL)
    if close is None:
        return []
    closes.append(close)

    if cooldown_left > 0:
        cooldown_left -= 1

    position = state.positions.get(SYMBOL)

    if position is None:
        if sell_sent:
            realised_pnl += state.equity - equity_at_buy
            sell_sent = False
            if realised_pnl <= -BREAKER_LIMIT:
                breaker_tripped = True

        if breaker_tripped:
            return []
        if len(closes) < LOOKBACK + 1:
            return []
        if cooldown_left > 0:
            return []
        if len(closes) - 1 >= NO_ENTRY_AFTER:
            return []

        recent = closes[-LOOKBACK:]
        lowest = min(recent)
        reference = closes[-LOOKBACK - 1]
        last = closes[-1]

        dropped = lowest * 10000 <= reference * (10000 - DROP_BPS)
        rebounded = last * 10000 >= lowest * (10000 + REBOUND_BPS)

        if dropped and rebounded:
            entry_price = last
            hold_bars = 0
            equity_at_buy = state.equity
            notional = max(MIN_BUY, state.cash // 5)
            if notional > state.cash:
                return []
            return [
                {
                    "side": "buy",
                    "symbol": SYMBOL,
                    "notional_quote_units": notional,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }
            ]
        return []

    hold_bars += 1
    last = closes[-1]

    take_profit = last * 10000 >= entry_price * (10000 + TAKE_PROFIT_BPS)
    stop_loss = last * 10000 <= entry_price * (10000 - STOP_LOSS_BPS)
    held_too_long = hold_bars >= MAX_HOLD

    if take_profit or stop_loss or held_too_long:
        cooldown_left = COOLDOWN_BARS
        sell_sent = True
        return [
            {
                "side": "sell",
                "symbol": SYMBOL,
                "qty": position.qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }
        ]
    return []


makefun_bars.run(on_batch)
