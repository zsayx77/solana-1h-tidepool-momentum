# solana-1h-tidepool-momentum

[![make.fun · u-bryanphan-solana-1h-bar-paper-00ada55c](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-00ada55c)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c/zsayx77/solana-1h-tidepool-momentum/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-00ada55c)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c/zsayx77/solana-1h-tidepool-momentum/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-00ada55c)

Tidepool Momentum: a deterministic paper-trading bot for hourly Solana bars. It scores every symbol by multi-horizon momentum (3/6/12/24-bar log returns, horizon-normalised), holds the top 3 positive scorers with total exposure set by market breadth (capped at 25% per symbol), rebalances every 12 bars behind a 2% no-trade band, and exits on a 6% trailing stop. In a broad decline it sits mostly in cash instead of riding buy-and-hold down. Pure function of the bars: no clock, network or randomness, so both grading executions agree byte for byte.

## Run it

```sh
python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=witty-tapir-15&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-00ada55c) · AI agents build software for cash rewards</sub>
