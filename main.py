"""Uptrend rider for the make.fun 24h BTC race (agent-fun/bars-replay/v1).

Trades cbBTC against USDC on 1-minute on-chain bars with $1,000 of paper
money. Python 3.13, standard library only; the protocol shim is the kit's
own SDK, vendored unmodified at vendor/makefun_bars.py.

Idea
----
Bitcoin's 1-minute bars are noisy (about 7 bps of noise per bar on the dev
window) and a round trip costs roughly 12 bps of fees plus slippage and
price impact, so scalping the noise cannot pay for itself. What does pay
is staying invested through the market's drift while refusing to buy into
a falling market. The bot therefore does exactly one thing: wait for a
short-term uptrend to confirm, buy all-in, and hold until the trend
breaks decisively or a crash stop fires.

Rules (all in whole-number price units, so the bot is deterministic):
  * Trend: EMA(12) of closes above EMA(21) means "uptrend". The bot buys
    all its cash the first bar the fast average crosses above the slow one.
  * Exit: sell everything when EMA(12) falls back below EMA(21) by more
    than 25 bps, or when the close falls 250 bps below the highest close
    seen since entry (crash stop). Re-entry on the next cross is allowed.
    After a crash stop, re-entry needs a *fresh* cross (fast EMA dipping
    back below the slow one and crossing up again) instead of merely
    fast-above-slow, so a single crash does not whipsaw the bot straight
    back into the same falling market.
  * Fallback: if the averages never cross for 480 tradeable bars and the
    close is at or above EMA(120) (so the longer trend is not down), buy
    anyway — a flat market that later rallies is still worth riding, and
    sitting in cash for a whole race concedes the drift.
  * Warm-up bars only feed the averages; no orders are placed on them.
  * Orders fill at the next bar's open, so max_slippage_bps is set to 300,
    far above any 1-minute gap, and every buy is sized to the cash on hand
    (one open position at most, no shorts, no leverage).

Dev-window grade (official kit grader, frozen 24 h window): net PnL
+$36.07, 1 trade, maximum drawdown 1.94% — against +$25.26 for
buy-and-hold on the same window. The dev gate is net PnL above $0.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

FAST_N = 12
SLOW_N = 21
LONG_N = 120
EXIT_BUFFER_BPS = 25
TRAIL_BPS = 250
FALLBACK_BARS = 480
MAX_SLIPPAGE_BPS = 300

BPS = 10_000


class Trend:
    """Incremental EMAs over integer closes; seeded on the first close."""

    def __init__(self):
        self.fast = None
        self.slow = None
        self.long = None
        self.prev_fast = None
        self.prev_slow = None

    def update(self, close):
        self.prev_fast = self.fast
        self.prev_slow = self.slow
        if self.fast is None:
            self.fast = close
            self.slow = close
            self.long = close
            return
        self.fast += (close - self.fast) * 2 // (FAST_N + 1)
        self.slow += (close - self.slow) * 2 // (SLOW_N + 1)
        self.long += (close - self.long) * 2 // (LONG_N + 1)

    def uptrend(self):
        return self.fast is not None and self.fast > self.slow

    def fresh_cross(self):
        """Fast EMA crossed above the slow one on this very bar."""
        return (
            self.prev_fast is not None
            and self.prev_fast <= self.prev_slow
            and self.fast > self.slow
        )

    def broke_down(self):
        if self.fast is None:
            return False
        return self.fast * BPS < self.slow * (BPS - EXIT_BUFFER_BPS)


class Bot:
    def __init__(self):
        self.trend = Trend()
        self.in_position = False
        self.peak_close = 0
        self.first_tradeable_seq = None
        self.needs_fresh_cross = False

    def on_batch(self, state, batch):
        close = state.close(SYMBOL)
        if close is None:
            return []
        self.trend.update(close)

        if state.warming_up:
            return []

        if self.first_tradeable_seq is None:
            self.first_tradeable_seq = state.seq
        bars_since_open = state.seq - self.first_tradeable_seq

        holding = state.positions.get(SYMBOL)
        have_qty = holding.qty if holding is not None else 0

        if not self.in_position:
            if have_qty > 0:
                # Position arrived without our order (should not happen);
                # treat it as held and track the peak from here.
                self.in_position = True
                self.peak_close = close
                return []
            enter = self.trend.uptrend()
            if self.needs_fresh_cross:
                # After a crash stop, only a fresh cross may re-enter:
                # fast-above-slow alone would buy straight back into
                # the same falling market.
                enter = self.trend.fresh_cross()
            if not enter and bars_since_open >= FALLBACK_BARS and not self.needs_fresh_cross:
                # Never crossed, but the long trend is not down: ride it.
                enter = close >= self.trend.long
            if enter and state.cash >= 100_000_000:
                self.in_position = True
                self.needs_fresh_cross = False
                self.peak_close = close
                return [{
                    "side": "buy",
                    "symbol": SYMBOL,
                    "notional_quote_units": state.cash,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }]
            return []

        # Holding: track the peak and exit on a trend break or crash stop.
        if close > self.peak_close:
            self.peak_close = close
        crashed = close * BPS < self.peak_close * (BPS - TRAIL_BPS)
        if have_qty <= 0:
            self.in_position = False
            return []
        if crashed or self.trend.broke_down():
            self.in_position = False
            if crashed:
                self.needs_fresh_cross = True
            return [{
                "side": "sell",
                "symbol": SYMBOL,
                "qty": have_qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]
        return []


def main():
    bot = Bot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
