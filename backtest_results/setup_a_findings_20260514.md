# Setup A Backtest Findings

Date: 2026-05-14
Market: Binance USD-M futures
Symbols: BTCUSDT, ETHUSDT
Interval: 1h
Period: 2024-01-01 00:00 UTC to 2026-05-14 00:00 UTC

## What Was Tested

This tested only the mechanical proxy for Setup A: Wave 2 Pullback Into Wave 3.

The proxy used confirmed fractal swings, a reflex-point break, a Fibonacci pullback limit entry, structural stop below/above Wave 1 origin, and a Fibonacci Wave 3 target. It included taker-style fee assumptions, slippage assumptions, and historical funding from Binance where available.

It did not test discretionary Elliott Wave labeling, correction classification, diagonal breaks, failed fifths, or extended fifth reversals.

## Baseline Result

Baseline parameters:

- Pivot depth: 5
- Pullback entry: 61.8%
- Target: 161.8% of Wave 1 from entry
- Max hold: 168 bars
- Funding included: yes

Result:

- Trades: 474
- Win rate: 25.53%
- Expectancy: -0.0534R
- Total net R: -25.32R
- Max drawdown: -57.45R
- Profit factor: 0.93

Conclusion: the plain mechanical version should not be traded live.

## Improved Variant

Best targeted-sweep variant:

- Pivot depth: 8
- Minimum swing: 0.75 ATR
- Minimum Wave 1: 1.5 ATR
- Reflex break buffer: 0.25 ATR
- Pullback entry: 70.7%
- Target: 161.8% of Wave 1 from entry
- Entry expiry: 48 bars
- Max hold: 168 bars
- Funding included: yes

System default status:

- As of 2026-05-14, this improved variant is now the default mechanical Fibonacci profile in `backtest_elliott_setup_a.py` and `fibonacci_profile_recommended.json`.
- The original 50% and 61.8% retracement levels remain in the rulebook as discretionary/manual context levels, not the default scanner entry.

Overall result:

- Trades: 378
- Win rate: 24.34%
- Expectancy: +0.0933R
- Total net R: +35.26R
- Max drawdown: -32.59R
- Profit factor: 1.11
- Average win: +3.79R
- Average loss: -1.10R

By symbol:

- BTCUSDT: 184 trades, +0.0590R expectancy, +10.86R total
- ETHUSDT: 194 trades, +0.1258R expectancy, +24.40R total

By direction:

- Long: 195 trades, +0.1589R expectancy, +30.99R total, profit factor 1.19
- Short: 183 trades, +0.0233R expectancy, +4.27R total, profit factor 1.03

By year:

- 2024: 164 trades, -3.74R total, -0.0228R expectancy
- 2025: 161 trades, +36.36R total, +0.2258R expectancy
- 2026 through 2026-05-14: 53 trades, +2.64R total, +0.0498R expectancy

## Interpretation

The improved version is not a smooth system. It wins infrequently and depends on large continuation winners. The median trade is still a loser, so discipline around the stop is essential.

The useful signal is that the deeper 70.7% pullback performed better than the earlier 61.8% entry in this futures test. This makes sense for leveraged futures because a deeper entry improves reward/risk and reduces the damage from noise.

The long side was materially better than the short side. Shorts should be treated as research-only until a bearish higher-timeframe regime filter is added.

## Next Improvements

1. Add a higher-timeframe regime filter before allowing shorts.
2. Add a trend-strength filter so Setup A trades are taken only when the higher-degree move is already directional.
3. Test Setup C, the extended fifth reversal, separately. It is likely to have a different payoff profile.
4. Add walk-forward validation: tune on 2024-2025, test untouched on 2026.
5. Add a symbol expansion test on liquid Binance futures only, then compare whether the edge persists outside BTC and ETH.

## Generated Files

- Trades, baseline: `backtest_results/setup_a_trades_20260514_025747.csv`
- Summary, baseline: `backtest_results/setup_a_summary_20260514_025747.md`
- Sweep results: `backtest_results/setup_a_sweep_all_20260514_031114.csv`
- Sweep top results: `backtest_results/setup_a_sweep_top_20260514_031114.csv`
- Trades, improved variant: `backtest_results/setup_a_trades_20260514_031126.csv`
- Summary, improved variant: `backtest_results/setup_a_summary_20260514_031126.md`
