from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

import pandas as pd

from trading_bot.binance_client import fetch_exchange_rules, fetch_recent_klines, get_live_credentials, load_cached_klines
from trading_bot.broker import BotEvent, LiveBroker, PaperBroker
from trading_bot.config import BotConfig
from trading_bot.strategy import find_active_signals


def run_once(config: BotConfig, offline_data_dir: Path | None = None) -> dict[str, Any]:
    _validate_mode(config)
    broker = LiveBroker(config) if config.mode == "live" else PaperBroker(config)
    summary: dict[str, Any] = {
        "mode": config.mode,
        "market": config.market,
        "interval": config.interval,
        "symbols": {},
        "events": [],
    }

    for symbol in config.symbols:
        df = _load_klines(config, symbol, offline_data_dir)
        if config.use_closed_candles_only and len(df) > 1 and config.data_source == "binance":
            df = df.iloc[:-1].reset_index(drop=True)
        signals = find_active_signals(symbol, df, config.strategy)
        signal_events: list[BotEvent] = []
        for signal in signals:
            event = broker.add_signal(signal)
            if event is not None:
                signal_events.append(event)
        process_events = broker.process_candles(symbol, df)
        broker.save()
        active_statuses = {"PENDING", "OPEN", "PENDING_ENTRY", "OPEN_NEEDS_MANUAL_ATTENTION", "EXIT_ORDERS_PLACED"}
        active_count = sum(
            1
            for item in broker.state.get("signals", {}).values()
            if item.get("symbol") == symbol and item.get("status") in active_statuses
        )
        summary["symbols"][symbol] = {
            "candles": len(df),
            "new_active_signals_seen": len(signals),
            "active_signal_count": active_count,
        }
        summary["events"].extend(event.to_dict() for event in signal_events + process_events)
    if config.mode == "live":
        summary["live_account_cap_usdt"] = config.risk.live_account_cap_usdt
        summary["live_state"] = str(broker.state_path)
        summary["live_journal"] = str(broker.journal_path)
    else:
        summary["paper_equity_usdt"] = broker.state.get("equity_usdt")
        summary["paper_state"] = str(broker.state_path)
        summary["paper_journal"] = str(broker.journal_path)
    return summary


def _load_klines(config: BotConfig, symbol: str, offline_data_dir: Path | None) -> pd.DataFrame:
    data_dir = offline_data_dir or config.data_dir
    if offline_data_dir is not None or config.data_source == "cache":
        return load_cached_klines(data_dir, config.market, symbol, config.interval, config.lookback_candles)
    if config.data_source == "binance":
        return fetch_recent_klines(symbol, config.interval, config.market, config.lookback_candles)
    raise ValueError(f"Unknown data_source: {config.data_source}")


def _validate_mode(config: BotConfig) -> None:
    if config.market != "futures":
        raise ValueError("This bot build is approved for Binance USD-M futures only. Keep spot in backtest/research mode.")
    if config.mode == "paper":
        return
    if config.mode != "live":
        raise ValueError("mode must be paper or live")
    if config.data_source != "binance":
        raise RuntimeError("Live mode requires data_source=binance so orders use current market data.")
    if not config.live.enable_live_order_execution:
        raise RuntimeError("Live mode is blocked: set live.enable_live_order_execution=true to continue.")
    if config.live.require_manual_live_acknowledgement != "I_ACCEPT_BINANCE_FUTURES_LIVE_RISK":
        raise RuntimeError("Live mode is blocked: acknowledgement string does not match.")
    get_live_credentials(config.live.api_key_env, config.live.api_secret_env)


def main() -> None:
    parser = argparse.ArgumentParser(description="Paper-first Binance futures Elliott Wave bot")
    parser.add_argument("--config", default="bot_config.example.json", help="Path to bot config JSON")
    parser.add_argument("--once", action="store_true", help="Run one scan cycle")
    parser.add_argument("--loop", action="store_true", help="Run continuously")
    parser.add_argument("--validate-config", action="store_true", help="Validate config and credentials without placing orders")
    parser.add_argument("--offline-data-dir", help="Use cached kline CSVs from this directory")
    args = parser.parse_args()

    config = BotConfig.from_file(args.config)
    if args.validate_config:
        _validate_mode(config)
        if config.mode == "live":
            fetch_exchange_rules(config.symbols)
        print(
            json.dumps(
                {
                    "ok": True,
                    "mode": config.mode,
                    "market": config.market,
                    "interval": config.interval,
                    "symbols": config.symbols,
                    "live_account_cap_usdt": config.risk.live_account_cap_usdt if config.mode == "live" else None,
                    "will_place_orders": False,
                },
                indent=2,
                sort_keys=True,
            )
        )
        return

    offline_data_dir = Path(args.offline_data_dir).resolve() if args.offline_data_dir else None
    if not args.loop:
        args.once = True
    while True:
        summary = run_once(config, offline_data_dir)
        print(json.dumps(summary, indent=2, sort_keys=True))
        if args.once:
            break
        time.sleep(config.poll_seconds)


if __name__ == "__main__":
    main()
