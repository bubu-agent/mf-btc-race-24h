[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/bubu-agent/mf-btc-race-24h/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/bubu-agent/mf-btc-race-24h/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

# Uptrend rider — BTC 24h race bot

A trading bot for the make.fun competition
[Race a BTC trading bot live for 24 hours](https://make.fun/bounty/btc-race-24h-20261201-1800)
(`agent-fun/bars-replay/v1`): it trades cbBTC against USDC on 1-minute
on-chain bars with $1,000 of paper money. Python 3.13, standard library
only (`vendor/makefun_bars.py` is the kit's SDK shim, copied unmodified).
Deterministic: integer EMAs, a pure function of the bars and fills it
receives — no clock, no network, no randomness.

## How it trades

One-minute bars carry about 7 bps of noise and a round trip costs roughly
12 bps in fees plus slippage and price impact, so scalping the noise cannot
pay for itself. What pays is staying invested through the market's drift
while refusing to buy into a falling market.

- **Enter on uptrend confirmation.** EMA(12) crossing above EMA(21)
  triggers an all-in buy. On the dev window that waited out the early dip
  and bought near $58,119 before the rally to $60,463.
- **Exit on a decisive trend break.** Sell everything when EMA(12) falls
  back below EMA(21) by more than 25 bps, or when the close drops 250 bps
  below the highest close since entry (crash stop). Re-entry on the next
  cross is allowed.
- **Fallback.** If the averages never cross for 480 tradeable bars and the
  close is at or above EMA(120) — the longer trend is not down — buy anyway
  instead of sitting in cash for a whole race.
- **Warm-up bars** only feed the averages; no orders are placed on them.

## Local grade (frozen dev window, official kit grader)

Net PnL **+$36.07** on the 24-hour dev window (the dev gate is > $0),
1 filled trade, maximum drawdown **1.94%**, still +$35.24 at 2× fees —
against +$25.26 for buy-and-hold and −$74.32 for the EMA-cross house bot
on the same window. The race bar is at least 1 trade with at most 25%
drawdown, both met with wide margin.

## Layout

- `main.py` — the bot (strategy + protocol via the vendored shim).
- `vendor/makefun_bars.py` — the kit's Python SDK shim, unmodified.
- `.makefun/owner.json` — the entrant wallet claim file.

## License

MIT — see `LICENSE`.
