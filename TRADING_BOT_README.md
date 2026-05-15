# Ramki Elliott Wave Binance Futures Bot

This is a paper-first trading bot scaffold built around the tested 1h Binance USD-M futures profile.

It watches for the mechanical Setup A pattern:

- confirmed reflex break from the pivot sequence;
- RSI(14) above or below its RSI MA at the reflex point;
- volume ratio at the reflex point at least 1.0;
- Wave 2 limit entry at the 70.7% retracement;
- stop beyond the Wave 1 origin with ATR buffer;
- 50% TP1 at 0.25 x Wave 1;
- remaining size moves to breakeven after TP1;
- runner target at 1.618 x Wave 1.

The bot defaults to paper mode and cached data. It will not send Binance orders.

## Run A Paper Scan

```powershell
& "C:\Users\micha_norgxbw\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -m trading_bot.bot --config bot_config.example.json --once
```

The paper state and journal are written to:

- `bot_state/paper_state.json`
- `bot_state/paper_journal.csv`

## Watch Live Public Binance Candles In Paper Mode

Edit `bot_config.example.json`:

```json
"data_source": "binance"
```

Then run:

```powershell
& "C:\Users\micha_norgxbw\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -m trading_bot.bot --config bot_config.example.json --loop
```

The loop checks every `poll_seconds`. Keep `mode` as `paper` while forward testing.

If your normal Python is on PATH, `python -m trading_bot.bot ...` is fine too.

## Run Live With A 100 USDT Cap

The live config is:

- `bot_config.live_100usdt.example.json`
- `mode`: `live`
- `data_source`: `binance`
- `live_account_cap_usdt`: `100.0`
- `risk_per_trade_pct`: `0.005`, or about 0.50 USDT planned risk before exchange rounding
- `max_active_live_signals`: `1`
- `symbols`: `ETHUSDT` only for the first live phase
- `leverage`: `2`
- `margin_type`: `ISOLATED`
- `working_type`: `MARK_PRICE`

This live broker is built for Binance Futures One-way Mode because it uses reduce-only exit orders. Do not run it on Hedge Mode without adapting the order parameters.

Set your Binance Futures API credentials in PowerShell:

```powershell
$env:BINANCE_API_KEY="your_key_here"
$env:BINANCE_API_SECRET="your_secret_here"
```

Then start live mode:

```powershell
& "C:\Users\micha_norgxbw\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -m trading_bot.bot --config bot_config.live_100usdt.example.json --loop
```

Live state and journal are written to:

- `bot_state/live_state.json`
- `bot_state/live_journal.csv`

When a signal appears, live mode places a real Binance USD-M futures limit entry. After the entry fills, it places exchange-side reduce-only protective orders:

- stop market at the system stop;
- TP1 reduce-only limit for 50%;
- TP2 reduce-only limit for the runner;
- after TP1 fills, the bot cancels the old stop and sends a breakeven stop for the remaining size.

## Live Trading Guard

Live order placement is now available only when all live gates are open:

- `mode` must be `live`;
- `data_source` must be `binance`;
- `enable_live_order_execution` must be `true`;
- acknowledgement must equal `I_ACCEPT_BINANCE_FUTURES_LIVE_RISK`;
- `BINANCE_API_KEY` and `BINANCE_API_SECRET` must be set.

Before enabling real orders, forward-test at least 50 to 100 paper signals and compare:

- win rate above 60%;
- positive expectancy after fees/slippage;
- maximum drawdown in R;
- whether TP1 plus breakeven behavior matches Binance fills.

For the 100 USDT live phase, keep the bot running while any entry or position is active. Binance holds the reduce-only stop and take-profit orders, but the bot is responsible for cancelling sibling orders and moving the stop to breakeven after TP1.

## Current Recommendation

Use only:

- Binance USD-M futures;
- 1h timeframe;
- BTCUSDT and ETHUSDT first;
- small paper risk of 0.25% per trade;
- TP1-runner profile from `winrate_profile_recommended.json`.

Keep 5m/15m spot disabled. The backtests did not support those profiles.
