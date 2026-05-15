# Reflex RSI And Volume Confirmation Findings

Date: 2026-05-14
Purpose: Test the requested rule that the reflex point and start of the wave count must be confirmed by RSI and volume before entry.

## Rule Interpreted

For Setup A, price must not be enough by itself.

Entry confirmation now requires:

- Longs: RSI(14) above its MA(14) at the reflex/Wave 1 confirmation point.
- Shorts: RSI(14) below its MA(14) at the reflex/Wave 1 confirmation point.
- Strong RSI mode: margin of at least 3 points.
- Volume confirmation: confirmation-candle volume at least equal to the 20-bar average.
- Strong volume mode: confirmation-candle volume at least 1.2x the 20-bar average.

## Futures 1h Results

High-win-rate baseline before RSI/volume:

- Target mode: 50% TP1 at `0.25 x Wave 1`, runner to `1.618 x Wave 1`, breakeven after TP1.
- Trades: 483
- Win rate: 67.70%
- Expectancy: +0.0559R
- Profit factor: 1.16

RSI margin >= 0 and volume ratio >= 1.0:

- Trades: 412
- Win rate: 65.78%
- Expectancy: +0.0328R
- Profit factor: 1.09

RSI margin >= 3, no volume threshold:

- Trades: 391
- Win rate: 65.98%
- Expectancy: +0.0524R
- Profit factor: 1.14

RSI margin >= 3 and volume ratio >= 1.0:

- Trades: 376
- Win rate: 65.16%
- Expectancy: +0.0369R
- Profit factor: 1.10

RSI margin >= 3 and volume ratio >= 1.2:

- Trades: 357
- Win rate: 64.71%
- Expectancy: +0.0415R
- Profit factor: 1.11

Interpretation: RSI/volume confirmation keeps the futures system positive and above 60% win rate, but it does not improve the raw numbers versus the TP1-runner baseline. The value is quality control: it prevents labeling weak price breaks as tradable Wave 1 starts.

## Spot 1h Results

The same confirmation rules did not rescue the spot TP1-runner profile:

- RSI margin >= 0 and volume ratio >= 1.0: 217 trades, 59.91% win rate, -0.0894R expectancy.
- RSI margin >= 3: 220 trades, 60.91% win rate, -0.0714R expectancy.
- RSI margin >= 3 and volume ratio >= 1.0: 200 trades, 61.50% win rate, -0.0601R expectancy.
- RSI margin >= 3 and volume ratio >= 1.2: 184 trades, 60.87% win rate, -0.0425R expectancy.

Interpretation: for spot, this module can raise win rate above 60%, but expectancy is still negative because spot costs and small TP1 gains overpower the runner. Spot needs either a stronger session filter, lower fees, or a different target design.

## Recommendation

Adopt the RSI-volume confirmation as a mandatory entry-quality rule, but do not over-tighten it:

- Minimum futures rule: RSI confirms direction and volume ratio >= 1.0.
- Strong futures rule: RSI margin >= 3; volume ratio >= 1.0 or visible volume expansion.
- Avoid requiring volume ratio >= 1.2 on every trade; it can remove good continuation trades.
- Keep spot in research mode. Do not live-size spot until a full integrated filter shows positive expectancy.

Best current futures profile:

`70.7% Wave 2 entry + RSI confirms reflex break + volume normal or better + 50% TP1 at 0.25 Wave 1 + breakeven runner to 1.618 Wave 1`.
