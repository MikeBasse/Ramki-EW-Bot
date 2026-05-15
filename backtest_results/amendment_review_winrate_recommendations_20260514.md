# Amendment Review And Win-Rate Recommendations

Date: 2026-05-14
Source reviewed: `C:\Users\micha_norgxbw\Downloads\Ramki_EW_v4_1_Amendment.docx`

## What The Amendment Proposed

The amendment proposed two changes:

1. Replace fixed BTC take-profit distances with percentage-based swing-high targets:
   - TP1: prior swing high x `0.995`, meaning 0.5% below the swing high.
   - TP2: prior swing high x `0.997`, meaning 0.3% below the swing high.
2. Add a Tuesday-only 4H RSI confirmation:
   - On Tuesday, RSI(14) must be at least 3 points above its MA(14).
   - Monday and Wednesday keep the simpler RSI > MA rule.

The amendment reports 60% win rate, profit factor 2.10, and +13.21% over 20 BTCUSDT futures trades. That result is encouraging but small-sample.

## What Matched Our Backtests

The amendment's strongest idea is not the exact TP percentage. The strongest idea is:

- Take some profit structurally before resistance.
- Require higher-timeframe confirmation from 4H RSI.
- Avoid weaker timing windows.

That matches our own evidence.

## What Did Not Work In Our Mechanical Test

The exact percentage TP rule did not improve our current mechanical Setup A profile.

1h spot BTCUSDT/ETHUSDT with `swing_percent_near`:

- Trades: 291
- Win rate: 40.89%
- Expectancy: -0.0480R
- Profit factor: 0.93

1h futures BTCUSDT/ETHUSDT with `swing_percent_near`:

- Trades: 493
- Win rate: 37.32%
- Expectancy: -0.0416R
- Profit factor: 0.94

Conclusion: do not replace the main `1.618 x Wave 1` runner with the amendment's percentage TP rule.

## Best Win-Rate Tweak Found

The best practical win-rate improvement was:

- TP1: take 50% at `0.25 x Wave 1` from entry.
- After TP1, move the remaining 50% stop to breakeven.
- Runner: keep the remaining 50% target at `1.618 x Wave 1`.

1h futures BTCUSDT/ETHUSDT:

- Trades: 483
- Win rate: 67.70%
- Expectancy: +0.0559R
- Total net R: +26.99R
- Max drawdown: -10.89R
- Profit factor: 1.16

This is the first tested version that gets above 60% win rate while staying positive.

The same tweak did not work by itself on 1h spot:

- Trades: 270
- Win rate: 62.59%
- Expectancy: -0.0629R
- Profit factor: 0.85

Spot needs an extra filter.

## Best Confirmation Filters

Preliminary filter analysis on the high-win-rate module:

1h futures, TP1 + breakeven runner:

- Base: 483 trades, 67.70% win rate, +0.0559R expectancy.
- 4H RSI margin >= 3: 150 trades, 68.67% win rate, +0.0723R expectancy.
- No Thursday/Friday: 351 trades, 66.95% win rate, +0.0680R expectancy.
- Wednesday/Saturday/Tuesday with RSI margin >= -5: 164 trades, 70.12% win rate, +0.1211R expectancy.
- RSI margin >= 3 and no Thursday/Friday/Saturday: 92 trades, 70.65% win rate, +0.1185R expectancy.

1h spot, TP1 + breakeven runner:

- Base: 270 trades, 62.59% win rate, -0.0629R expectancy.
- 4H RSI margin >= 3: 102 trades, 67.65% win rate, +0.0816R expectancy.
- Wednesday/Saturday/Tuesday with RSI margin >= -5: 108 trades, 71.30% win rate, +0.0751R expectancy.
- RSI margin >= 3 and no Thursday/Friday/Saturday: 64 trades, 73.44% win rate, +0.2114R expectancy.

These filters were evaluated on existing trades as a pre-entry filter analysis. A full integrated backtest may differ slightly because skipped trades can free the system to take later trades.

## Honest Recommendation

Do not try to make every trade exit quickly just to reach a high win rate. That made expectancy worse.

Recommended v4.2 research profile:

1. Keep the `70.7%` Wave 2 entry.
2. Keep the `1.618 x Wave 1` runner.
3. Add TP1:
   - Close 50% at `0.25 x Wave 1`.
   - Move the rest to breakeven after TP1.
4. Add 4H RSI confirmation:
   - Standard: 4H RSI(14) above MA(14).
   - Stronger win-rate mode: RSI margin >= 3.
5. Avoid weak sessions:
   - For futures: first test either no Thursday/Friday or RSI margin >= 3 with no Thursday/Friday/Saturday.
   - For spot: require RSI margin >= 3 and avoid Thursday/Friday/Saturday until a full integrated test says otherwise.
6. Keep percentage swing-high TP as optional manual management only, not the default system target.

## Decision

The best next tweak is not the amendment's exact TP rule.

The best next tweak is:

`70.7% entry + 50% TP1 at 0.25 Wave 1 + breakeven runner to 1.618 Wave 1 + 4H RSI filter`.

That is the strongest path found so far for raising win rate while keeping positive expectancy.
