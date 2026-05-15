# Backtest Assumptions

This first backtest is a deterministic proxy for the full Elliott Wave system.

The full method has discretionary parts, especially manual wave counting, correction labeling, and judging wave personality. To make the test honest, the script only tests rules that can be defined from OHLCV data without hindsight beyond normal pivot confirmation.

## Tested Setup

Setup A: Wave 2 Pullback Into Wave 3.

Long proxy:

1. A confirmed swing low forms.
2. Price rallies into a confirmed swing high.
3. That swing high breaks the previous confirmed swing high, acting as the reflex-point break.
4. The Wave 1 distance is large enough versus ATR.
5. A limit buy is placed at the configured Wave 2 retracement, default 70.7%.
6. Stop is below the Wave 1 origin, with ATR buffer.
7. Target is a Fibonacci extension of Wave 1 from the entry, default 161.8%.

Current recommended mechanical defaults, based on the first BTCUSDT/ETHUSDT 1h test:

- Pivot depth: `8`
- Minimum swing: `0.75 ATR`
- Minimum Wave 1: `1.5 ATR`
- Reflex break buffer: `0.25 ATR`
- Wave 2 entry: `70.7%`
- Wave 3 target: `161.8%`
- Entry expiry: `48` bars
- Maximum hold: `168` bars

Optional BTC swing-high TP module:

- `swing_near`: TP1/TP2 are placed before the prior swing level by the configured offsets. With `$200/$300` offsets, long TP1 is `$300` below the reference high and TP2 is `$200` below it.
- `swing_offset`: TP1/TP2 are placed beyond the prior swing level by the configured offsets. With `$200/$300` offsets, long TP1 is `$200` above the reference high and TP2 is `$300` above it.
- `swing_reference=wave1` uses the Wave 1 high/low after the reflex break. `swing_reference=reflex` uses the older swing high/low that was broken.
- The fixed-dollar module is meant for BTCUSDT research. Convert to ATR or percent before applying it to ETH or lower-priced alts.

Short proxy is symmetric.

## Conservatism

- Fractal pivots are confirmed only after `pivot_depth` bars. A trade cannot be placed before the pivot is confirmed.
- If entry and stop are both touched in the same candle, the script assumes the stop happened first.
- Fees and slippage are deducted from R.
- Historical funding can be included when data is available.
- Only one open trade per symbol is allowed.

## What Is Not Yet Tested

- Setup B: Wave 4 into Wave 5.
- Setup C: extended fifth reversal.
- Setup D: failed fifth reversal.
- Setup E: diagonal break.
- Manual correction classification: zigzag, flat, irregular, triangle, complex.
- Human rejection of unclear alternate counts.
- Order book spread/depth filters for historical bars.

## Why This Still Matters

This proxy tests the main mechanical edge from the rulebook: a reflex-point break, a first five-wave-like thrust approximated by swings, a deeper 70.7% Wave 2 Fibonacci pullback, and a 161.8% Wave 3 continuation target with a structural invalidation stop.

If this mechanical core is poor, we tighten or reject it before adding more complex setups.
