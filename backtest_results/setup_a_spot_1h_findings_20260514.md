# Setup A Spot 1h Findings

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

## Result

Symbols: BTCUSDT and ETHUSDT

- Trades: 228
- Win rate: 27.19%
- Expectancy: +0.1457R
- Total net R: +33.21R
- Max drawdown: -36.01R
- Profit factor: 1.16
- Average win: +3.79R
- Average loss: -1.22R

By symbol:

- BTCUSDT: 113 trades, +0.0441R expectancy, +4.99R total, profit factor 1.05
- ETHUSDT: 115 trades, +0.2454R expectancy, +28.22R total, profit factor 1.29

By year:

- 2024: 103 trades, +0.0567R expectancy, +5.84R total
- 2025: 94 trades, +0.2327R expectancy, +21.88R total
- 2026 through 2026-05-14: 31 trades, +0.1771R expectancy, +5.49R total

## Decision

The 1h spot version is research-approved.

It is much better than 15m and 5m spot, and it stayed positive across 2024, 2025, and early 2026. ETHUSDT carried most of the edge, while BTCUSDT was only slightly positive after fees and slippage.

Do not increase size yet. The system still has a low win rate and meaningful drawdowns. Use paper trading or micro-size live trading only until walk-forward and forward samples confirm the edge.

## Comparison

- 1h spot BTC/ETH: +0.1457R expectancy, profit factor 1.16
- 15m spot BTC/ETH: -0.3033R expectancy, profit factor 0.73
- 5m spot BTC only: -0.8896R expectancy, profit factor 0.43
- 1h futures BTC/ETH: +0.0933R expectancy, profit factor 1.11

## Recommendation

- Use 1h as the minimum signal timeframe for spot.
- Use 15m or 5m only as an execution/trigger view after the 1h signal exists.
- Prefer ETHUSDT over BTCUSDT for the current spot profile until more symbols are tested.
- Retest with a walk-forward split before treating this as production-ready.

## Generated Files

- 1h spot trades: `backtest_results/setup_a_trades_20260514_065920.csv`
- 1h spot summary: `backtest_results/setup_a_summary_20260514_065920.md`
