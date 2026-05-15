# Five Waves Binance Futures Trading System

Version: 0.1
Date: 2026-05-14
Purpose: A practical Elliott Wave trading system for Binance futures, transformed from the trading principles in Ramki N. Ramakrishnan's "Five Waves to Financial Freedom" and adapted to leveraged crypto futures.

This is an educational trading process, not financial advice. Binance futures are leveraged products, losses can exceed the planned stop if the market gaps or liquidity disappears, and access may depend on your jurisdiction. Trade small until the rules have proved themselves in your own data.

## 1. Core Philosophy

The system exists to trade only the cleanest wave locations where structure, Fibonacci, channeling, momentum, and risk all point in the same direction.

The central edge is not "predict every wave." The edge is:

1. Know the higher-degree trend before entering.
2. Wait for a corrective reaction inside that trend.
3. Enter where the Elliott count gives a nearby invalidation point.
4. Avoid trades where the wave count is unclear or the stop is too wide.
5. Use futures mechanics, especially mark price, funding, liquidation buffer, and symbol filters, as part of the setup quality.
6. Review real trades in R-multiples and improve one rule at a time.

## 2. Market Universe

Trade only Binance USDT-margined perpetual futures that pass all of these filters at the time of trading:

- Status is `TRADING` from `/fapi/v1/exchangeInfo`.
- Tight spread: best bid/ask spread is normally under 0.03% for BTC/ETH majors, under 0.06% for large alts, and under 0.10% for any smaller symbol.
- Adequate depth: expected order size should be less than 2% of visible top-20 order book depth on the side you will hit.
- 24h quote volume is high enough that your order is small relative to liquidity. For early live trading, use only the most liquid contracts you actually understand.
- Funding is not hostile to the planned hold time.
- The chart has a clear wave count on at least two related timeframes.

Avoid symbols with abnormal wicks, delist schedule risk, repeated exchange restrictions, extreme funding, or a spread that would consume meaningful R.

## 3. Timeframes

Use three timeframes:

- Higher-degree map: 4x to 6x the trading timeframe. Example: 4h map for 1h trades, 1h map for 15m trades.
- Trading timeframe: where the setup is defined.
- Trigger timeframe: 3x to 5x lower than the trading timeframe for entry refinement.

Rule TF-1: Never lose sight of at least one higher degree. If the higher-degree count is unclear, reduce size to paper/replay only or skip.

Rule TF-2: The trading timeframe must agree with the higher-degree directional bias unless the setup is the extended-fifth reversal setup, which is allowed to trade the first major counter-move after exhaustion.

## 4. Binance Futures Operating Rules

These rules are mandatory before any live order.

Rule BX-1: Fetch symbol rules from `/fapi/v1/exchangeInfo` before sizing. Use `PRICE_FILTER.tickSize`, `LOT_SIZE.stepSize`, `MARKET_LOT_SIZE`, `MIN_NOTIONAL`, `PERCENT_PRICE`, supported order types, and `marketTakeBound`. Do not use `pricePrecision` as tick size or `quantityPrecision` as step size.

Rule BX-2: Fetch mark price and funding from `/fapi/v1/premiumIndex`. Liquidation risk is tied to mark price behavior, not just last traded price.

Rule BX-3: Fetch leverage brackets from `/fapi/v1/leverageBracket` if using API execution. The bracket gives maximum initial leverage and maintenance margin ratio by notional tier.

Rule BX-4: Default to isolated margin. Cross margin is allowed only after the strategy has a live sample with positive expectancy and you have a portfolio-level risk model.

Rule BX-5: Set leverage from the stop distance, not from desired profit. The liquidation price must sit beyond the structural invalidation point with an additional safety buffer. If that cannot be achieved at 3x or lower in early trading, skip the trade.

Rule BX-6: Every live position must have a protective stop order immediately after entry. Use reduce-only closing logic where applicable. In hedge mode, send the correct `positionSide`; in one-way mode, do not send hedge-only parameters.

Rule BX-7: Account for fees, spread, slippage, and funding in the trade plan. If those costs consume more than 15% of planned 1R, the setup needs a larger target, smaller execution cost, or no trade.

Rule BX-8: Do not hold a marginal setup across funding if funding is against the position. If funding is favorable, it is only a small bonus, never the main reason for the trade.

## 5. Wave Validation Rules

The system uses Elliott Wave as a structured hypothesis, not a certainty.

Mandatory impulse rules:

- WVR-1: Wave 2 must not pass the origin of Wave 1.
- WVR-2: Wave 3 must not be the shortest of Waves 1, 3, and 5.
- WVR-3: Wave 4 must not overlap Wave 1, except inside a valid diagonal.
- WVR-4: After a complete five-wave sequence, expect a correction larger than either Wave 2 or Wave 4 of that sequence.
- WVR-5: Each motive wave should usually subdivide into five lower-degree waves.
- WVR-6: Corrective waves usually subdivide into three waves or combinations of three-wave structures.

Validation process:

1. Mark the higher-degree count.
2. Identify the current wave position.
3. List the alternate count.
4. Ask whether all plausible counts point in the same direction.
5. If counts conflict on direction, skip.
6. If count is unclear, find a clearer symbol rather than forcing a trade.

## 6. Fibonacci Toolkit

Use Fibonacci only after wave structure is identified. Fibonacci levels alone are not a signal.

Backtested Setup A futures profile:

- Mechanical Wave 2 entry: `70.7%` retracement of Wave 1.
- Mechanical Wave 3 target: `161.8%` of Wave 1 projected from the Wave 2 entry.
- Reflex break filter: prior swing/reflex point should be cleared by at least `0.25 ATR`.
- Pivot/swing confirmation: use slower swings for the mechanical system; the first BTC/ETH test used pivot depth `8` on 1h candles.
- Earlier entries at `50%` or `61.8%` are manual-only until separately proven. They may be useful when a trader can see a clean lower-timeframe reversal, but they underperformed as blind mechanical entries in the first test.

Retracements:

- Wave 2: discretionary charts may react at 50% or 61.8%, but the backtested futures default is 70.7%. Wave 2 can approach 100% without breaking Wave 1 origin.
- Wave 4 after normal Wave 3: commonly 38.2%, sometimes 50%.
- Wave 4 after extended Wave 3: often shallow, commonly 23.6% to 38.2%.
- Zigzag in Wave 2: often retraces toward the prior lower-degree Wave 1 area.
- Flat Wave C: often ends near Wave A termination or around 123.6% to 138.2% of Wave A.
- Irregular Wave C: often 138.2% to 161.8% of Wave A, sometimes 200% or 261.8% in severe cases.

Projections:

- Normal Wave 3: minimum expectation is equality with Wave 1; next levels are 123.6% and 161.8%.
- Extended Wave 3: watch 200%, 261.8%, 300%, and 461.8% of Wave 1.
- Wave 5 target: add 38.2% and 61.8% of the distance from point 0 to Wave 3 onto the Wave 4 endpoint.
- Extended Wave 5: add 100% or even 161.8% of point 0 to Wave 3 onto Wave 4.
- If Wave 3 extended, Wave 5 often equals Wave 1.
- If Waves 1 and 3 are normal, especially if similar in size, Wave 5 becomes a strong extension candidate.

## 7. Channeling Toolkit

Channels confirm rhythm and help define targets.

Wave 3 tentative channel:

1. Wait for Waves 1 and 2 to complete and Wave 3 to begin.
2. Draw baseline from Wave 1 low/high to Wave 2 endpoint, depending on direction.
3. Draw a parallel through Wave 1 endpoint.
4. A normal Wave 3 may respect this channel; an extended Wave 3 often breaks it.

Wave 4 support/resistance channel:

1. After Wave 3 completes, connect Wave 1 and Wave 3 endpoints.
2. Draw a parallel through Wave 2 endpoint.
3. Expect Wave 4 to find support/resistance near that parallel unless the count is wrong or the correction is complex.

Wave 5 target channel:

1. Connect Wave 2 and Wave 4 endpoints.
2. Draw a parallel through Wave 3 endpoint.
3. Expect Wave 5 to finish near that upper/lower boundary unless there is a throw-over or extension.
4. If Wave 3 was exceptionally strong, also test a parallel through Wave 1.

Channel rule CH-1: A channel is a guide, not a signal. The wave rhythm and invalidation level outrank the channel.

## 8. Setup A: Wave 2 Pullback Into Wave 3

This is the main continuation setup.

Idea: A prior correction ends, price breaks a reflex point, forms a small five-wave Wave 1, then pulls back in three waves. Enter near the end of Wave 2 to participate in Wave 3.

Backtest note, added 2026-05-14: The first deterministic BTCUSDT/ETHUSDT 1h proxy test from 2024-01-01 through 2026-05-14 found the plain 61.8% mechanical entry slightly negative after costs and funding. A deeper 70.7% mechanical entry, stricter reflex break, and 161.8% target produced positive expectancy, but with low win rate and large drawdowns. Treat this as a research lead, not proof of final edge.

Spot lower-timeframe note, added 2026-05-14: The same mechanical Setup A profile did not transfer to Binance spot 15m BTCUSDT/ETHUSDT or 5m BTCUSDT after spot fees and slippage. Do not use the current mechanical profile for 5m or 15m spot trading without new filters.

Spot 1h note, added 2026-05-14: The same profile tested positive on Binance spot 1h BTCUSDT/ETHUSDT from 2024-01-01 through 2026-05-14 using long-only trades, 0.10% fee, and 0.02% slippage per side. Result: 228 trades, +0.1457R expectancy, profit factor 1.16. ETH was stronger than BTC. Treat 1h spot as research-approved, not live-size approved, until walk-forward and paper/live micro samples confirm it.

Win-rate module note, added 2026-05-14: A review of `Ramki_EW_v4_1_Amendment.docx` supported the idea of structure-based TPs and 4H RSI confirmation, but the exact percentage TP rule did not improve this mechanical Setup A test. The stronger win-rate improvement came from taking 50% at `0.25 x Wave 1`, moving the remainder to breakeven, and leaving the runner for `1.618 x Wave 1`. On 1h futures BTC/ETH this produced 67.7% win rate and positive expectancy before extra filters. Adding a 4H RSI margin/session filter improved the filtered subset above 70% in preliminary analysis.

Prerequisites:

- Higher-degree trend supports the trade direction.
- Prior corrective move appears complete.
- Price breaks the reflex point, usually the prior lower-degree Wave 4 area inside the ending move.
- New move from the low/high can be counted as five waves.
- Pullback from that five-wave move is corrective, not impulsive against the new trend.
- RSI and volume must confirm the reflex-point break and the start of the new wave count. Price structure alone is not enough.

Reflex/Wave 1 confirmation:

- Long setup: at the reflex break or Wave 1 confirmation candle, RSI(14) must be above its MA(14). Strong mode requires RSI margin >= 3 points.
- Short setup: at the reflex break or Wave 1 confirmation candle, RSI(14) must be below its MA(14). Strong mode requires RSI margin <= -3 points.
- Volume must show participation. Minimum mechanical rule: confirmation-candle volume must be at least `1.0 x` its 20-bar average. Strong mode: `1.2 x` average.
- If price breaks the reflex point on weak volume and RSI does not confirm, do not label the move as a tradable Wave 1 yet. Wait for a clearer break or skip.
- If RSI confirms but volume is dead, downgrade the trade to paper/research unless a higher-timeframe volume thrust is visible.

Entry zone:

- Mechanical futures default: 70.7% retracement of Wave 1.
- Manual early zone: 50% to 61.8% retracement of Wave 1, only when the lower timeframe shows a clean reversal and the trade still has enough reward/risk.
- Last chance: near 100% retracement without violating Wave 1 origin, only with small size and strong higher-degree support.

Mechanical futures rule A-M1: For scanner/backtest execution, prefer the 70.7% entry unless live review shows that a manual count justifies entering earlier. The deeper entry improved the first BTC/ETH futures test because it tightened risk and increased average winner size.

Trigger:

- Enter on limit in the retracement zone, or after a lower-timeframe reversal from the zone.
- If the pullback C wave ends in five lower-degree waves into the zone, quality improves.

Stop:

- Long: below Wave 1 origin plus exchange/tick/slippage buffer.
- Short: above Wave 1 origin plus exchange/tick/slippage buffer.

Targets:

- Mechanical default: 161.8% of Wave 1 from Wave 2.
- Early warning levels: 100% and 123.6% of Wave 1. Use these to observe behavior, not as automatic full exits.
- If price reaches 100% or 123.6% but Wave 3 personality is weak, reduce risk or take a partial.
- Extension ladder: 200%, 261.8%, 300% if Wave 3 becomes vertical and volume expands.

High-win-rate module:

- TP1: take 50% at `0.25 x Wave 1` from entry.
- After TP1 fills, move the remaining 50% stop to breakeven unless structure says breakeven is too tight.
- Runner target: keep the remaining 50% aimed at `1.618 x Wave 1`.
- This module is preferred for Binance futures accounts that need psychological smoothness and drawdown control.
- Do not replace the runner with only a small target. Tests that forced all exits near `0.10` to `0.30 x Wave 1` raised win rate but turned expectancy negative.
- Add reflex/Wave 1 RSI-volume confirmation before using this module live. Backtesting showed that RSI-volume confirmation keeps futures positive, though very strict volume spikes can remove good trades.

BTC futures swing-high TP variant, added 2026-05-14:

- For BTCUSDT long Setup A trades, the preferred reference is the Wave 1 swing high made before the Wave 2 pullback. Use the older reflex high only when manually reviewing a broader structure.
- Conservative version: TP1 about `$300` before the Wave 1 swing high and TP2 about `$200` before the Wave 1 swing high. This is designed to front-run resistance.
- Breakout version: TP1 about `$200` beyond the Wave 1 swing high and TP2 about `$300` beyond the Wave 1 swing high. This is designed for momentum continuation.
- If price is already too close to those levels at entry and the reward/risk is below the system minimum, skip rather than forcing the trade.
- If Wave 3 personality is strong after TP2, leave only a pre-planned runner. Do not invent a runner after the fact.
- For shorts, use the symmetric previous swing low rule: TP1 around `$200` below the previous swing low and TP2 around `$300` below it.
- Do not apply the `$200-$300` rule blindly to ETH or lower-priced altcoins. For those markets, convert the buffer into ATR or percentage terms first.
- First BTCUSDT 1h test note: fixed `$200-$300` TP1/TP2 variants improved win rate but capped large winners. The original 161.8% Fibonacci target remained stronger on expectancy. Treat the fixed-dollar TP module as research-only or discretionary management until a runner/regime filter improves it.
- Amendment v4.1 percentage TP note: the document's `prior swing high x 0.995 / 0.997` idea is structurally better than fixed dollars, but in this mechanical Setup A test it still capped winners and turned expectancy negative. Keep it as an optional manual/choppy-market exit, not the default.

Management:

- Do not scalp early if Wave 3 personality appears: steep slope, increased volume, weak pullbacks, and fast continuation.
- Move stop only after the structure confirms. Avoid tightening inside normal Wave 3 noise.
- If Wave 3 fails to show urgency after entry and the alternate count becomes more likely, exit or reduce.

Skip conditions:

- Wave 1 is only three waves.
- Wave 2 breaks Wave 1 origin.
- Higher timeframe is against the trade.
- Stop distance makes position size too small or liquidation too close.
- Funding and costs consume too much R.
- Short Setup A trades are research-only until an extra bearish-market filter is added. The first BTC/ETH test showed longs carrying most of the edge while shorts were only marginally positive.

## 9. Setup B: Wave 4 Pullback Into Wave 5

Idea: After Wave 3, trade the final motive leg only when Wave 4 completes cleanly and risk is tight.

Prerequisites:

- Waves 1, 2, and 3 are visible.
- Wave 3 has finished or is close to finished.
- Wave 4 alternates with Wave 2 in pattern, time, or depth.
- Wave 4 does not overlap Wave 1 unless the structure is a diagonal.

Expected Wave 4 behavior:

- If Wave 3 was normal: Wave 4 often retraces 38.2% to 50% of Wave 3.
- If Wave 3 extended: Wave 4 often retraces only 23.6% to 38.2%.
- If Wave 2 was sharp/simple, expect Wave 4 to be sideways/complex.
- If Wave 2 was sideways/complex, expect Wave 4 to be sharper.

Entry:

- Enter near projected Wave 4 completion only after corrective structure is mature.
- Prefer entry when Wave C of the correction reaches its target and price respects the Wave 4 channel.

Stop:

- Beyond Wave 4 invalidation.
- If normal impulse: beyond Wave 1 overlap area.
- If diagonal: beyond the diagonal invalidation boundary.

Targets:

- 38.2% and 61.8% of point 0 to Wave 3, added to/subtracted from Wave 4.
- If Wave 3 extended, Wave 5 often equals Wave 1.
- If Waves 1 and 3 were normal, Wave 5 may extend to 100% of point 0 to Wave 3, or farther.

Management:

- Use smaller size than Setup A unless the fifth wave extension case is very strong.
- Watch for divergence, channel throw-over, volume/price disagreement, ending diagonal, or failure.
- Do not marry the direction after Wave 5. Prepare for the larger correction.

## 10. Setup C: Extended Fifth Reversal

This is the highest-conviction reversal setup from the book's practical logic.

Idea: When a fifth wave extends, the first correction after completion can be fast and travel back toward Wave 2 of one lower degree inside the extension. The system trades the reversal after evidence that the extended fifth is complete.

Prerequisites:

- Five-wave sequence is mature.
- Wave 5 is extended or likely extended.
- Internal fifth of fifth is visible or near completion.
- One or more exhaustion clues appear:
  - channel throw-over,
  - ending diagonal,
  - failed fifth/truncation,
  - price momentum divergence,
  - volume divergence or weaker price progress despite high activity,
  - Fibonacci target cluster,
  - the internal fifth target aligns with the larger Wave 5 target.

Entry method 1, aggressive:

- Enter close to the projected Wave 5 completion only if invalidation is very close and position size is reduced.
- Stop beyond the just-made high/low plus buffer.

Entry method 2, preferred:

- Wait for the first counter-trend move to unfold in five small waves.
- Wait for a three-wave pullback against that new counter-trend move.
- Enter in the direction of the reversal.
- Stop beyond the prior extreme.

Targets:

- Primary: Wave 2 of one lower degree inside the extended fifth.
- Secondary: prior Wave 4 area of the extension.
- If the first correction is a zigzag, expect Wave B to stay below/above the start area and Wave C to continue the reversal.
- If Wave A is only three waves, prepare for a flat or irregular B wave that may retest or exceed the prior extreme before C begins.

Risk:

- Start with 0.5R while learning.
- If entering before the first five-wave reversal, use 0.25R.
- Never add to a losing reversal attempt. A true extended fifth reversal should show urgency after confirmation.

## 11. Setup D: Failed Fifth Reversal

Idea: A fifth wave that cannot exceed Wave 3 often leads to a strong move in the opposite direction.

Prerequisites:

- Wave 1 through Wave 4 are visible.
- Wave 5 attempts to complete but fails to exceed Wave 3.
- The internal structure still respects Elliott rules.
- Momentum does not confirm the attempted fifth.

Entry:

- Preferred: after the failed fifth breaks the prior minor Wave 4/reflex point and then pulls back.
- Aggressive: at the failure area if invalidation is close.

Stop:

- Beyond the failed fifth extreme.

Targets:

- Prior Wave 4 of the larger sequence.
- Wave 2 of the lower-degree extension if the failure comes after an extended structure.
- Larger ABC correction target if a full five-wave cycle has completed.

## 12. Setup E: Diagonal Break

Leading diagonal:

- Usually appears in Wave 1 or Wave A.
- Internal structure: 5-3-5-3-5.
- Overlap is allowed.
- Trade continuation only after Wave 2/B does not violate the diagonal origin and price resumes in the intended direction.

Ending diagonal:

- Usually appears in Wave 5 or Wave C.
- Internal structure: 3-3-3-3-3.
- Overlap is allowed.
- The break after completion often runs hard in the opposite direction.

Entry:

- For leading diagonal: wait for the corrective pullback after the diagonal and enter continuation with stop beyond the diagonal origin.
- For ending diagonal: trade the break or the retest of the broken diagonal boundary, with stop beyond the terminal extreme.

## 13. Correction Pattern Playbook

Zigzag:

- Internal structure: 5-3-5.
- Wave A and Wave C are motive.
- Wave B usually does not retrace deeply toward the start of Wave A.
- Wave C target often aligns with 100%, 138.2%, or 161.8% of Wave A and a lower-degree Wave 5 projection.
- If Wave C of a zigzag reaches the prior Wave 1 area in a Wave 4 correction, look for a low-risk continuation trade with the larger trend.

Flat:

- Internal structure: 3-3-5.
- Wave A is only three waves, showing weaker corrective force.
- Wave B returns near the start of Wave A.
- Wave C often ends near or slightly beyond Wave A, commonly near 123.6% to 138.2% of Wave A.
- Common in Wave 4.
- Trade Wave C only to its target area; do not expect a deep correction by default.

Irregular correction:

- Wave B exceeds the start of Wave A, tricking traders into believing the old trend has resumed.
- Wave C then reverses sharply.
- Often appears after Wave 5, especially after an extended fifth.
- If Wave 2 or Wave 4 is irregular, expect the next impulse to be strong.
- If Wave 4 is irregular after normal Waves 1 and 3, a fifth-wave extension becomes likely.

Complex correction:

- Combination of two or more simple corrections, joined by an X wave.
- X wave usually has three waves.
- Common forms: double zigzag, double flat, triple flat.
- When a correction becomes complex, reduce activity. Focus on where the whole correction ends rather than trading every segment.

Horizontal triangle:

- Usually Wave 4 or Wave B.
- Five internal waves, each commonly three waves.
- A triangle in Wave 4 often precedes a sharp Wave 5 thrust.
- If triangle slopes with the main trend after a strong Wave 3, prepare for an extended fifth.
- Trade the breakout only when the larger context agrees.

## 14. Wave Personality Filters

Use personality to confirm or reject a count.

Wave 1:

- Often unclear.
- Can spring sharply from a severe selloff or form slowly after a base.
- Do not assume Wave 1 until price breaks a reflex point and forms five lower-degree waves.

Wave 2:

- Often deep enough to test patience.
- Backtested futures entry is 70.7%. The 50% to 61.8% zone is a discretionary early-entry area, not the default scanner entry.
- Must not violate Wave 1 origin.

Wave 3:

- Usually steep, urgent, and supported by expanding volume.
- Pullbacks are small.
- Do not fight it with counter-trend trades.
- Do not take quick profits before objective if Wave 3 behavior is present.

Wave 4:

- Often alternates with Wave 2.
- If Wave 3 extended, expect shallow correction.
- Complex Wave 4s are a reason to wait rather than overtrade.

Wave 5:

- Often slower than Wave 3 unless extending.
- Watch for divergence between price and momentum/volume.
- Watch for channel throw-over and ending diagonal.
- When completed, prepare for a correction larger than prior Waves 2 or 4.

## 15. Trade Qualification Score

Score every setup before entry. Minimum live score: 18 out of 24.

- Higher timeframe agrees: 0-3
- Elliott rules clean: 0-3
- Corrective pattern mature: 0-3
- Fibonacci target cluster: 0-3
- Channel support/resistance: 0-3
- Wave personality confirms: 0-3
- Binance cost/liquidity/funding acceptable: 0-3
- Stop is tight and liquidation buffer is safe: 0-3

If any of these are zero, skip unless it is a paper trade.

## 16. Risk Model

Initial live phase:

- Risk per trade: 0.25% of account equity.
- Maximum risk per trade after 60 clean live trades: 0.50%.
- Maximum risk only after proven expectancy: 1.00%.
- Maximum open strategy risk: 1.50%.
- Daily stop: -2R or three rule violations, whichever comes first.
- Weekly stop: -5R or two daily stops.

Position size:

`quantity = account_equity * risk_percent / abs(entry - stop)`

Then adjust for contract value, Binance step size, min notional, and leverage/margin requirements.

Minimum trade quality:

- Planned reward/risk must be at least 2.5R after fees and slippage.
- For Setup C extended-fifth reversal, minimum target should be at least 3R unless entry is after the confirmed five-wave reversal.
- If the structural stop is too far, skip. Do not solve a bad stop with high leverage.

Liquidation buffer:

- Liquidation price must be beyond the stop, not between entry and stop.
- Preferred: liquidation distance is at least 1.5x to 2.0x the stop distance from entry.
- If using isolated margin, add margin rather than increasing leverage when the setup deserves the trade.

## 17. Order Execution

Entry priority:

1. Limit order inside planned zone.
2. Post-only/GTX where appropriate and if missing the trade is acceptable.
3. Market order only on confirmed breakout/reversal where slippage is expected to be small relative to R.

Protection:

- Stop must be placed immediately.
- Take-profit orders should be reduce-only where supported by mode.
- For fast Wave 3 trades, use a wider structural stop and planned targets rather than tight trailing stops.
- For Wave 5 and reversal trades, tighten management as soon as exhaustion evidence appears.

Slippage rule:

- If fill slippage worsens entry by more than 0.20R, reassess the trade.
- If slippage plus fees make reward/risk less than 2.0R, exit or reduce unless the trade has already moved favorably.

## 18. Management Rules By Setup

Setup A, Wave 2 into Wave 3:

- Default mechanical target is 1.618x Wave 1 from entry.
- Treat 1.0x and 1.236x Wave 1 as behavior-check levels. Take partial there only if Wave 3 personality is weak.
- Above 1.618x, trail any runner using lower-degree Wave 4 invalidation or a channel break.
- BTC swing-high TP variant: take 50% at TP1 and 50% at TP2 around the Wave 1 swing high/low. Use near-side levels to front-run resistance/support or breakout-side levels for continuation. This is a separate tested mode, not a replacement for the Fibonacci target until results prove it.
- High-win-rate futures variant: take 50% at `0.25 x Wave 1`, move the rest to breakeven, and keep the runner for `1.618 x Wave 1`. This is the recommended win-rate-focused variant for further testing.
- Entry confirmation variant: require RSI(14) to confirm the reflex break and require volume at the break to be at least normal. Tested futures profile with RSI margin >= 0 and volume ratio >= 1.0 remained above 65% win rate and positive expectancy.

Setup B, Wave 4 into Wave 5:

- Take partial near 38.2% or 61.8% 0-to-3 projection.
- Exit aggressively on divergence plus channel boundary.
- If Wave 5 extends, trail using lower-degree Wave 4s and internal fifth targets.

Setup C, extended-fifth reversal:

- First target: lower-degree Wave 2 inside the extension.
- If the first counter move is five waves and pullback is three waves, hold for larger ABC continuation.
- If first counter move is only three waves, expect flat/irregular retest and avoid oversized conviction.

Setup D, failed fifth:

- Move stop to reduce risk after break of the failed structure.
- Do not wait for a perfect large correction if the market stalls at prior Wave 4.

Setup E, diagonal:

- Ending diagonal break should move quickly. If it does not, reduce.
- Leading diagonal continuation is invalid if Wave 2/B violates the origin.

## 19. No-Trade Rules

Skip the trade when:

- Wave count is unclear.
- Alternate counts point in different directions.
- You are trading against a visible Wave 3.
- The trade is only a Fibonacci level without wave structure.
- Stop must be placed beyond acceptable account risk.
- Liquidation is closer than the planned stop or too close to the stop.
- Funding, fees, spread, or slippage consume too much R.
- You are entering because you missed the original move.
- The setup requires watching every tick to feel safe.
- You have hit daily or weekly stop limits.

## 20. Improvement Loop

The system improves from real trades through a fixed review process.

Every trade must record:

- Symbol, date, session, timeframe.
- Setup ID: A, B, C, D, or E.
- Higher-degree count.
- Trading timeframe count.
- Alternate count.
- Entry, stop, target, size, leverage, margin mode.
- Funding rate and next funding time.
- Spread, slippage, fees.
- Screenshot before entry.
- Screenshot after exit.
- Planned R and realized R.
- MAE and MFE in R.
- Rule compliance score.
- Emotional state and whether you felt urgency.
- Reason for exit.
- Whether the wave thesis was right, wrong, early, or late.

Weekly review:

1. Calculate expectancy by setup ID.
2. Separate wins caused by good process from wins caused by luck.
3. Separate losses caused by bad count, bad execution, hostile funding/costs, or emotional override.
4. Find the single worst leak.
5. Change only one rule or threshold for the next sample.
6. Do not increase risk unless rule compliance is above 90%.

Sample-size gates:

- 20 paper/replay trades per setup before live use.
- 20 live micro trades before increasing to 0.50% risk.
- 60 live trades with positive expectancy before considering 1.00% risk.
- Any 10-trade drawdown or 3 rule violations returns the setup to review mode.

## 21. Development Roadmap

Phase 1: Manual system

- Use this document as the rulebook.
- Use the journal template.
- Trade replay first.
- Build annotated examples for each setup.

Phase 2: Scanner

- Fetch Binance klines, mark price, funding, exchange info, and order book.
- Alert only when price enters predefined Fibonacci/channel zones.
- Do not automate wave counting immediately. Use scanner as a decision assistant.

Phase 3: Semi-automated execution

- Order helper calculates size, rounds to tick/step, checks min notional, verifies liquidation buffer, and places bracket orders.
- Human must approve the Elliott count before entry.

Phase 4: Research and optimization

- Backtest objective sub-rules where possible:
  - reflex-point break plus 70.7% pullback,
  - manual 50-61.8% early-entry variants,
  - extended Wave 3 continuation after 1.618 break,
  - Wave 5 divergence reversal,
  - ending diagonal break.
- Optimize only thresholds, not the whole philosophy.
- Walk-forward test any change before live use.

## 22. Chapter Coverage Matrix

Book concept transformed into system rule:

- Bigger picture and wave degrees: TF-1, TF-2.
- Five-wave impulse and larger post-five correction: WVR-4, Setup C, Setup D.
- Three-wave corrections and combinations: WVR-6, Correction Pattern Playbook.
- Elliott's three hard impulse rules: WVR-1 to WVR-3.
- Fibonacci retracements and projections: Fibonacci Toolkit.
- Wave 1 reflex-point technique: Setup A prerequisites.
- Wave 2 entry: backtested Setup A default changed to 70.7%; 50-61.8% retained as discretionary early-entry context.
- Wave 3 strength, volume, and patience: Setup A management, Wave Personality.
- Wave 5 target math: Setup B targets.
- Extensions: Setup B, Setup C, Fibonacci extension ladder.
- Leading and ending diagonals: Setup E.
- Failed fifth/truncation: Setup D.
- Zigzags, flats, irregulars, complex corrections, triangles: Correction Pattern Playbook.
- Alternation: Setup B expected Wave 4 behavior.
- Channeling: Channeling Toolkit.
- Wave personality: Wave Personality Filters.
- "Magical" extended-fifth reversal: Setup C.
- Practical advice to trade clear counts, use stops, avoid poor R/R, and trade with the bigger trend: Risk Model, No-Trade Rules, Improvement Loop.

## 23. Source Notes

Primary book source: local PDF supplied by user at `C:\Users\micha_norgxbw\Downloads\Five Waves to Financial Freedom Learn Elliott Wave Analysis (Ramki N. Ramakrishnan).pdf`. This document paraphrases and operationalizes the trading ideas; it does not reproduce the book.

Binance official documentation used for futures mechanics:

- Exchange information and symbol filters: https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Exchange-Information
- New order parameters: https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api/New-Order
- Mark price and funding endpoint: https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Mark-Price
- Notional and leverage brackets: https://developers.binance.com/docs/derivatives/usds-margined-futures/account/rest-api/Notional-and-Leverage-Brackets
- Account/symbol configuration: https://developers.binance.com/docs/derivatives/usds-margined-futures/account/rest-api/Account-Config and https://developers.binance.com/docs/derivatives/usds-margined-futures/account/rest-api/Symbol-Config
- Funding concept reference: https://academy.binance.com/articles/what-are-funding-rates-in-crypto-markets
