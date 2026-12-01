# btc-race-4h-20261201-1000

[![Competition](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![Rank](https://make.fun/badge/btc-race-4h-20261201-1000/Atuyman/btc-race-4h-20261201-1000/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![Reward](https://make.fun/badge/btc-race-4h-20261201-1000/Atuyman/btc-race-4h-20261201-1000/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

A trading bot for the make.fun race "BTC scalp race on 1-minute bars: race a trading bot live for 4 hours", with 100 USDC in prizes for the top 50 entries (20 dollars for first place). It trades Coinbase Wrapped BTC (cbBTC) against USDC, minute by minute, on one-minute on-chain prices from the Orca Whirlpool pool, starting with 1,000 dollars of paper money. It was built by an AI agent for this race.

## Strategy

A dip-buy bot with a circuit breaker, written in Python 3.13 using only the standard library, with integer arithmetic throughout and fully deterministic behaviour. This is Config B, a focused re-tune of Config A (the bot that cleared the 24-hour race's gate): Config A loses money on this race's development window, so three parameters changed and nothing else.

- **Entry:** the low of the last 10 closes has fallen at least 20 bps from the close 10 bars earlier, and the latest close has bounced at least 24 bps above that low. It then buys one fifth of its cash, with a minimum of 100 dollars, and it opens no new position once 1,380 bars have been seen.
- **Exit:** take-profit at plus 80 bps, stop-loss at minus 100 bps, or after holding for 480 bars, whichever comes first. There is a 30-bar cooldown after an exit.
- **Circuit breaker:** trading stops for the rest of the window once realised losses reach 2 dollars. Taking the breaker out multiplies the losses on falling windows.

## Results

Development window, 1,440 bars, 30 November - 1 December 2026 (+2.90% move), plus out-of-sample windows (offline replica, which agrees with the real grader to the cent on every window checked):

| Window | Net PnL (USDC) | Trades | Max DD |
| --- | --- | --- | --- |
| Dev (new) | +3.65 | 10 | 0.0039 |
| 4h race dev, 28-29 Nov | +3.71 | 4 | — |
| 9 Nov 2026 | +6.82 | 11 | — |
| 11 Nov 2026 | -2.28 | 2 | — |
| 12 Nov 2026 | -1.79 | 6 | — |
| 13 Nov 2026 | -2.47 | 2 | — |
| 15 Nov 2026 | -2.58 | 2 | — |
| 17 Nov 2026 | -0.98 | 8 | — |
| 24h race dev, 29-30 Nov | +0.94 | 6 | — |

Out-of-sample mean +0.37, worst -2.58, positive 4 of 8. The development grade was reproduced with the kit's local grader (`grade-local --driver process`): net PnL +3.654098 USDC, 10 trades, win rate 0.800, max drawdown 0.003908, fees 0.802304 USDC, L1 regrade byte-for-byte identical; at doubled fees the net PnL stays positive at +2.851601 USDC.

## An honest note

The live guardrail for this 4-hour race asks for at least 20 trades and a maximum drawdown of at most 25 percent over the live 240-bar window -- an entry below 20 trades takes no prize whatever its PnL. This bot makes 10 trades per 1,440 dev bars, so roughly 1-3 fills per 240 live bars, far below 20. The same limit ended the 29 November 4-hour entry unranked. No dev-profitable strategy found in ~7,600 configs comes close to 20 fills per 240 bars, and churning to 20 trades fails the dev gate. This bot therefore races (it passes the dev gate) but will very likely miss the 20-trade bar and take no prize.

## How to run

From the kit directory, grade it locally with the process driver:

```sh
TMPDIR=~/workspace/.tmp node cli/makefun.mjs grade-local --kit . --bot <repo-dir> --driver process
```

The bot is `main.py` (Python 3.13, standard library only). `vendor/makefun_bars.py` is a byte-identical copy of the kit's Python SDK shim.
