# Setup A Spot 5m/15m Findings

Date: 2026-05-14
Market: Binance spot
Setup: Mechanical Setup A, Wave 2 pullback into Wave 3
Trade direction: long-only
Fees/slippage: 0.10% spot fee per side plus 0.02% slippage per side
Period: 2024-01-01 00:00 UTC to 2026-05-14 00:00 UTC

## Parameters

- Pivot depth: `8`
- ATR period: `14`
- Minimum swing: `0.75 ATR`
- Minimum Wave 1: `1.5 ATR`
- Reflex break buffer: `0.25 ATR`
- Wave 2 entry: `70.7%`
- Wave 3 target: `161.8%`
- Entry expiry: `48` bars
- Max hold: `168` bars

## 15m Spot Result

Symbols: BTCUSDT and ETHUSDT

- Trades: 913
- Win rate: 22.89%
- Expectancy: -0.3033R
- Total net R: -276.88R
- Max drawdown: -286.51R
- Profit factor: 0.73

By symbol:

- BTCUSDT: 441 trades, -0.3358R expectancy, -148.07R total
- ETHUSDT: 472 trades, -0.2729R expectancy, -128.80R total

Conclusion: 15m spot is not approved with the current rules.

## 5m Spot Result

Symbol completed: BTCUSDT

- Trades: 1342
- Win rate: 20.79%
- Expectancy: -0.8896R
- Total net R: -1193.91R
- Max drawdown: -1199.14R
- Profit factor: 0.43

ETHUSDT 5m status:

- Binance spot API/DNS failed repeatedly during the long ETHUSDT 5m fetch.
- A partial cache was saved, but the full ETHUSDT 5m backtest was not completed in this run.
- Given the completed BTCUSDT 5m result and the completed BTCUSDT/ETHUSDT 15m result, the current Setup A profile should already be considered unsuitable for 5m spot.

## Decision

Do not trade this mechanical system on 5m or 15m spot as-is.

Follow-up note: the same profile later tested positive on 1h spot BTCUSDT/ETHUSDT. Use 5m and 15m only as execution/trigger views after a 1h setup exists.

Why it fails:

- Spot fees are too large relative to lower-timeframe noise.
- The system produces many more trades, causing cost drag.
- The 70.7% pullback and 161.8% target profile that worked mildly on 1h futures does not survive the lower spot timeframes.

## Recommended Next Research

Before retesting spot lower timeframes, add filters:

- Use 15m only when 1h trend is strongly aligned.
- Require higher volume expansion on the reflex break.
- Increase minimum Wave 1 size from `1.5 ATR` to at least `2.5 ATR`.
- Reduce trade frequency with a session or volatility filter.
- Test maker-fee assumptions separately only if orders realistically fill as maker.
- Keep 5m as execution/trigger timeframe, not the main signal timeframe.

## Generated Files

- 15m trades: `backtest_results/setup_a_trades_20260514_055458.csv`
- 15m summary: `backtest_results/setup_a_summary_20260514_055458.md`
- 5m BTC trades: `backtest_results/setup_a_trades_20260514_065204.csv`
- 5m BTC summary: `backtest_results/setup_a_summary_20260514_065204.md`
