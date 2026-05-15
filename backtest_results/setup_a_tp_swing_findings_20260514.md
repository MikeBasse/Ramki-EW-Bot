# Setup A Fixed Swing TP Findings

Date: 2026-05-14
Market: Binance USD-M futures
Symbol: BTCUSDT
Interval: 1h
Period: 2024-01-01 00:00 UTC to 2026-05-14 00:00 UTC

## Request Tested

TP1 and TP2 around `$200-$300` from previous swing highs were added as an optional backtest mode.

Because "previous swing high" can mean two different things after a Wave 2 pullback, the test checked both:

- Reflex reference: the older swing high that price broke before forming Wave 1.
- Wave 1 reference: the most recent swing high made before the Wave 2 pullback.

The test also checked both target styles:

- Near-side: front-run the prior swing high by `$300` and `$200`.
- Breakout-side: target `$200` and `$300` beyond the prior swing high.

Short trades use the symmetric swing-low version.

## Results

Original BTC Fibonacci target, for comparison:

- Mode: `fib_extension`
- Trades: 184
- Win rate: 23.91%
- Expectancy: +0.0590R
- Total net R: +10.86R
- Max drawdown: -22.36R
- Profit factor: 1.07

Reflex reference, breakout-side `$200/$300`:

- Mode: `swing_offset`, `swing_reference=reflex`
- Trades: 258
- Win rate: 49.61%
- Expectancy: -0.0575R
- Total net R: -14.85R
- Max drawdown: -32.75R
- Profit factor: 0.89

Reflex reference, near-side `$300/$200`:

- Mode: `swing_near`, `swing_reference=reflex`
- Trades: 232
- Win rate: 58.19%
- Expectancy: -0.0582R
- Total net R: -13.50R
- Max drawdown: -28.51R
- Profit factor: 0.86

Wave 1 reference, near-side `$300/$200`:

- Mode: `swing_near`, `swing_reference=wave1`
- Trades: 246
- Win rate: 36.99%
- Expectancy: -0.0195R
- Total net R: -4.79R
- Max drawdown: -28.99R
- Profit factor: 0.97

Wave 1 reference, breakout-side `$200/$300`:

- Mode: `swing_offset`, `swing_reference=wave1`
- Trades: 232
- Win rate: 32.33%
- Expectancy: +0.0016R
- Total net R: +0.37R
- Max drawdown: -26.02R
- Profit factor: 1.00

## Decision

Do not replace the Fibonacci target with the fixed `$200-$300` TP module yet.

The fixed TP module raises win rate in some forms, but it caps the large Wave 3 winners that gave the original system its positive expectancy. The best fixed-dollar version was roughly breakeven after costs and funding.

Best current use:

- Use `$200-$300` around the Wave 1 swing high as discretionary TP1/TP2 levels only when the chart is choppy or Wave 3 personality is weak.
- Keep the 161.8% Fibonacci target as the default mechanical target.
- Next research step: test TP1/TP2 partials with a runner left for the 161.8% Fibonacci target.
