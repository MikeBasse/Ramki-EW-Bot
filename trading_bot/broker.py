from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd

from trading_bot.binance_client import SignedFuturesClient, SymbolRules, fetch_exchange_rules, get_live_credentials
from trading_bot.config import BotConfig
from trading_bot.journal import append_csv
from trading_bot.strategy import StrategySignal


@dataclass
class BotEvent:
    level: str
    message: str
    symbol: str | None = None
    signal_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PaperBroker:
    def __init__(self, config: BotConfig) -> None:
        self.config = config
        self.state_dir = config.state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / "paper_state.json"
        self.journal_path = self.state_dir / "paper_journal.csv"
        self.state = self._load_state()

    def _load_state(self) -> dict[str, Any]:
        if self.state_path.exists():
            with self.state_path.open("r", encoding="utf-8") as handle:
                return json.load(handle)
        return {
            "equity_usdt": self.config.risk.paper_starting_equity_usdt,
            "signals": {},
            "closed_count": 0,
        }

    def save(self) -> None:
        temp_path = self.state_path.with_suffix(".tmp")
        with temp_path.open("w", encoding="utf-8") as handle:
            json.dump(self.state, handle, indent=2, sort_keys=True)
        temp_path.replace(self.state_path)

    def add_signal(self, signal: StrategySignal) -> BotEvent | None:
        signals = self.state.setdefault("signals", {})
        if signal.signal_id in signals:
            return None
        risk_per_unit = abs(signal.entry - signal.stop)
        if risk_per_unit <= 0:
            return BotEvent("WARN", "Skipped signal with invalid risk distance", signal.symbol, signal.signal_id)
        equity = float(self.state.get("equity_usdt", self.config.risk.paper_starting_equity_usdt))
        risk_usdt = equity * self.config.risk.risk_per_trade_pct
        raw_qty = risk_usdt / risk_per_unit
        max_notional = equity * self.config.risk.max_notional_pct
        max_qty = max_notional / signal.entry if signal.entry > 0 else raw_qty
        qty = max(0.0, min(raw_qty, max_qty))
        if qty <= 0:
            return BotEvent("WARN", "Skipped signal because calculated quantity is zero", signal.symbol, signal.signal_id)
        signals[signal.signal_id] = {
            **signal.to_dict(),
            "status": "PENDING",
            "qty": qty,
            "remaining_fraction": 1.0,
            "tp1_hit": False,
            "active_stop": signal.stop,
            "entry_time": None,
            "entry_open_time": None,
            "opened_index": None,
            "last_processed_open_time": signal.order_start_open_time - 1,
            "paper_r": 0.0,
            "legs": [],
        }
        append_csv(
            self.journal_path,
            {
                "event": "SIGNAL",
                "symbol": signal.symbol,
                "signal_id": signal.signal_id,
                "direction": signal.direction,
                "time": signal.order_start_time,
                "price": signal.entry,
                "qty": qty,
                "r": 0.0,
                "note": "pending_limit_entry",
            },
        )
        return BotEvent("INFO", "Added paper signal", signal.symbol, signal.signal_id)

    def process_candles(self, symbol: str, df: pd.DataFrame) -> list[BotEvent]:
        events: list[BotEvent] = []
        for signal in list(self.state.get("signals", {}).values()):
            if signal.get("symbol") != symbol or signal.get("status") in {"CLOSED", "CANCELLED"}:
                continue
            last_processed = int(signal.get("last_processed_open_time", 0))
            rows = df[df["open_time"] > last_processed]
            for index, candle in rows.iterrows():
                event = self._process_candle(signal, candle, int(index))
                signal["last_processed_open_time"] = int(candle["open_time"])
                if event is not None:
                    events.append(event)
                if signal.get("status") in {"CLOSED", "CANCELLED"}:
                    break
        if events:
            self.save()
        return events

    def _process_candle(self, signal: dict[str, Any], candle: pd.Series, index: int) -> BotEvent | None:
        if signal["status"] == "PENDING":
            return self._process_pending(signal, candle, index)
        if signal["status"] == "OPEN":
            return self._process_open(signal, candle, index)
        return None

    def _process_pending(self, signal: dict[str, Any], candle: pd.Series, index: int) -> BotEvent | None:
        open_time = int(candle["open_time"])
        if open_time < int(signal["order_start_open_time"]):
            return None
        if open_time > int(signal["expiry_open_time"]):
            signal["status"] = "CANCELLED"
            self._journal(signal, candle, "CANCEL", signal["entry"], 0.0, "entry_expired")
            return BotEvent("INFO", "Paper signal expired", signal["symbol"], signal["signal_id"])

        high = float(candle["high"])
        low = float(candle["low"])
        entry = float(signal["entry"])
        stop = float(signal["stop"])
        direction = signal["direction"]
        if direction == "LONG":
            if low <= stop:
                signal["status"] = "CANCELLED"
                self._journal(signal, candle, "CANCEL", stop, 0.0, "invalidated_before_entry")
                return BotEvent("INFO", "Paper signal invalidated before entry", signal["symbol"], signal["signal_id"])
            if low <= entry:
                self._open_signal(signal, candle, index)
                return BotEvent("INFO", "Paper position opened", signal["symbol"], signal["signal_id"])
        else:
            if high >= stop:
                signal["status"] = "CANCELLED"
                self._journal(signal, candle, "CANCEL", stop, 0.0, "invalidated_before_entry")
                return BotEvent("INFO", "Paper signal invalidated before entry", signal["symbol"], signal["signal_id"])
            if high >= entry:
                self._open_signal(signal, candle, index)
                return BotEvent("INFO", "Paper position opened", signal["symbol"], signal["signal_id"])
        return None

    def _open_signal(self, signal: dict[str, Any], candle: pd.Series, index: int) -> None:
        signal["status"] = "OPEN"
        signal["entry_time"] = _ms_to_iso(int(candle["open_time"]))
        signal["entry_open_time"] = int(candle["open_time"])
        signal["opened_index"] = index
        self._journal(signal, candle, "ENTRY", signal["entry"], 0.0, "limit_filled")

    def _process_open(self, signal: dict[str, Any], candle: pd.Series, index: int) -> BotEvent | None:
        opened_index = int(signal.get("opened_index", index))
        if index - opened_index > int(signal["max_hold_bars"]):
            return self._close_remaining(signal, candle, float(candle["close"]), "TIME")

        direction = signal["direction"]
        high = float(candle["high"])
        low = float(candle["low"])
        active_stop = float(signal["entry"] if signal.get("tp1_hit") and self.config.strategy.breakeven_after_tp1 else signal["stop"])
        if direction == "LONG":
            if low <= active_stop:
                reason = "STOP_AFTER_TP1" if signal.get("tp1_hit") else "STOP"
                return self._close_remaining(signal, candle, active_stop, reason)
            if not signal.get("tp1_hit") and high >= float(signal["tp1"]):
                self._close_fraction(signal, candle, float(signal["tp1"]), float(signal["tp1_fraction"]), "TP1")
                signal["tp1_hit"] = True
                signal["active_stop"] = signal["entry"] if self.config.strategy.breakeven_after_tp1 else signal["stop"]
            if high >= float(signal["tp2"]):
                return self._close_remaining(signal, candle, float(signal["tp2"]), "TP2")
        else:
            if high >= active_stop:
                reason = "STOP_AFTER_TP1" if signal.get("tp1_hit") else "STOP"
                return self._close_remaining(signal, candle, active_stop, reason)
            if not signal.get("tp1_hit") and low <= float(signal["tp1"]):
                self._close_fraction(signal, candle, float(signal["tp1"]), float(signal["tp1_fraction"]), "TP1")
                signal["tp1_hit"] = True
                signal["active_stop"] = signal["entry"] if self.config.strategy.breakeven_after_tp1 else signal["stop"]
            if low <= float(signal["tp2"]):
                return self._close_remaining(signal, candle, float(signal["tp2"]), "TP2")
        return None

    def _close_fraction(
        self,
        signal: dict[str, Any],
        candle: pd.Series,
        price: float,
        fraction: float,
        reason: str,
    ) -> float:
        fraction = min(fraction, float(signal["remaining_fraction"]))
        if fraction <= 0:
            return 0.0
        r_value = self._r_for_exit(signal, price) * fraction
        signal["paper_r"] = float(signal.get("paper_r", 0.0)) + r_value
        signal["remaining_fraction"] = float(signal["remaining_fraction"]) - fraction
        signal.setdefault("legs", []).append(
            {
                "reason": reason,
                "price": price,
                "fraction": fraction,
                "r": r_value,
                "time": _ms_to_iso(int(candle["open_time"])),
            }
        )
        self._journal(signal, candle, reason, price, r_value, f"fraction={fraction:.4f}")
        return r_value

    def _close_remaining(self, signal: dict[str, Any], candle: pd.Series, price: float, reason: str) -> BotEvent:
        remaining = float(signal.get("remaining_fraction", 0.0))
        if remaining > 0:
            self._close_fraction(signal, candle, price, remaining, reason)
        signal["status"] = "CLOSED"
        self.state["closed_count"] = int(self.state.get("closed_count", 0)) + 1
        equity_change = float(signal.get("paper_r", 0.0)) * (
            float(self.state.get("equity_usdt", self.config.risk.paper_starting_equity_usdt))
            * self.config.risk.risk_per_trade_pct
        )
        self.state["equity_usdt"] = float(self.state.get("equity_usdt", self.config.risk.paper_starting_equity_usdt)) + equity_change
        return BotEvent("INFO", f"Paper position closed: {reason}", signal["symbol"], signal["signal_id"])

    def _r_for_exit(self, signal: dict[str, Any], price: float) -> float:
        risk_per_unit = abs(float(signal["entry"]) - float(signal["stop"]))
        if risk_per_unit <= 0:
            return 0.0
        gross = price - float(signal["entry"])
        if signal["direction"] == "SHORT":
            gross = -gross
        cost = (float(signal["entry"]) + price) * (self.config.risk.fee_rate + self.config.risk.slippage_rate)
        return (gross - cost) / risk_per_unit

    def _journal(self, signal: dict[str, Any], candle: pd.Series, event: str, price: float, r_value: float, note: str) -> None:
        append_csv(
            self.journal_path,
            {
                "event": event,
                "symbol": signal["symbol"],
                "signal_id": signal["signal_id"],
                "direction": signal["direction"],
                "time": _ms_to_iso(int(candle["open_time"])),
                "price": price,
                "qty": signal.get("qty", 0.0),
                "r": r_value,
                "note": note,
            },
        )


def _ms_to_iso(ms: int) -> str:
    return pd.Timestamp(ms, unit="ms", tz="UTC").isoformat()


class LiveBroker:
    def __init__(self, config: BotConfig) -> None:
        self.config = config
        api_key, api_secret = get_live_credentials(config.live.api_key_env, config.live.api_secret_env)
        self.client = SignedFuturesClient(api_key, api_secret)
        self.rules = fetch_exchange_rules(config.symbols)
        self.state_dir = config.state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / "live_state.json"
        self.journal_path = self.state_dir / "live_journal.csv"
        self.state = self._load_state()
        if config.live.configure_margin_and_leverage:
            self._configure_symbols()

    def _load_state(self) -> dict[str, Any]:
        if self.state_path.exists():
            with self.state_path.open("r", encoding="utf-8") as handle:
                return json.load(handle)
        return {
            "live_account_cap_usdt": self.config.risk.live_account_cap_usdt,
            "signals": {},
            "closed_count": 0,
            "configured_symbols": [],
        }

    def _configure_symbols(self) -> None:
        configured = set(self.state.get("configured_symbols", []))
        for symbol in self.config.symbols:
            if symbol in configured:
                continue
            try:
                self.client.change_margin_type(symbol, self.config.live.margin_type)
            except Exception as exc:  # noqa: BLE001 - Binance returns an error when already set.
                self._journal_raw("LIVE_MARGIN_TYPE_WARN", symbol, "", "", 0.0, 0.0, str(exc))
            try:
                self.client.change_leverage(symbol, self.config.live.leverage)
                self._journal_raw(
                    "LIVE_LEVERAGE_SET",
                    symbol,
                    "",
                    "",
                    0.0,
                    0.0,
                    f"leverage={self.config.live.leverage}",
                )
            except Exception as exc:  # noqa: BLE001 - keep bot state visible if leverage fails.
                self._journal_raw("LIVE_LEVERAGE_ERROR", symbol, "", "", 0.0, 0.0, str(exc))
                raise
            configured.add(symbol)
        self.state["configured_symbols"] = sorted(configured)
        self.save()

    def save(self) -> None:
        temp_path = self.state_path.with_suffix(".tmp")
        with temp_path.open("w", encoding="utf-8") as handle:
            json.dump(self.state, handle, indent=2, sort_keys=True)
        temp_path.replace(self.state_path)

    def add_signal(self, signal: StrategySignal) -> BotEvent | None:
        signals = self.state.setdefault("signals", {})
        if signal.signal_id in signals:
            return None
        active = [
            item
            for item in signals.values()
            if item.get("status") in {"PENDING_ENTRY", "OPEN", "OPEN_NEEDS_MANUAL_ATTENTION", "EXIT_ORDERS_PLACED"}
        ]
        if len(active) >= self.config.risk.max_active_live_signals:
            return BotEvent("INFO", "Skipped live signal because max active live signal count is reached", signal.symbol, signal.signal_id)

        sizing = self._size_signal(signal)
        if sizing["qty"] <= Decimal("0"):
            return BotEvent("WARN", sizing["reason"], signal.symbol, signal.signal_id)

        rules = self.rules[signal.symbol]
        side = _entry_side(signal.direction)
        entry_price = rules.price(signal.entry, "floor" if signal.direction == "LONG" else "ceil")
        client_order_id = _client_order_id(signal.signal_id, "E")
        try:
            response = self.client.new_order(
                symbol=signal.symbol,
                side=side,
                type="LIMIT",
                timeInForce="GTC",
                quantity=sizing["qty_text"],
                price=entry_price,
                newClientOrderId=client_order_id,
            )
        except Exception as exc:  # noqa: BLE001 - return visible event without continuing blindly.
            return BotEvent("ERROR", f"Live entry order failed: {exc}", signal.symbol, signal.signal_id)

        signals[signal.signal_id] = {
            **signal.to_dict(),
            "status": "PENDING_ENTRY",
            "entry_side": side,
            "exit_side": _exit_side(signal.direction),
            "qty": sizing["qty_text"],
            "qty_decimal": str(sizing["qty"]),
            "initial_risk_usdt": str(sizing["risk_usdt"]),
            "initial_notional_usdt": str(sizing["notional_usdt"]),
            "entry_price_rounded": entry_price,
            "entry_client_order_id": client_order_id,
            "entry_order_id": response.get("orderId"),
            "entry_exchange_status": response.get("status"),
            "filled_qty": "0",
            "remaining_qty": "0",
            "tp1_hit": False,
            "stop_client_order_id": None,
            "tp1_client_order_id": None,
            "tp2_client_order_id": None,
            "legs": [],
        }
        self._journal_signal(signal, "LIVE_ENTRY_LIMIT_PLACED", entry_price, sizing["qty_text"], "real_order_sent")
        self.save()
        return BotEvent("INFO", "Live entry limit order placed", signal.symbol, signal.signal_id)

    def process_candles(self, symbol: str, df: pd.DataFrame) -> list[BotEvent]:
        latest_open_time = int(df["open_time"].iloc[-1]) if not df.empty else 0
        events: list[BotEvent] = []
        for signal in list(self.state.get("signals", {}).values()):
            if signal.get("symbol") != symbol or signal.get("status") in {"CLOSED", "CANCELLED"}:
                continue
            if signal["status"] == "PENDING_ENTRY":
                event = self._process_pending_entry(signal, latest_open_time)
            else:
                event = self._process_open_live(signal, latest_open_time)
            if event is not None:
                events.append(event)
        if events:
            self.save()
        return events

    def _process_pending_entry(self, signal: dict[str, Any], latest_open_time: int) -> BotEvent | None:
        if latest_open_time > int(signal["expiry_open_time"]):
            self._cancel_order_safe(signal["symbol"], signal.get("entry_client_order_id"))
            signal["status"] = "CANCELLED"
            self._journal_state(signal, "LIVE_ENTRY_CANCELLED", signal["entry_price_rounded"], signal["qty"], "entry_expired")
            return BotEvent("INFO", "Live entry order cancelled after expiry", signal["symbol"], signal["signal_id"])

        order = self.client.query_order(signal["symbol"], orig_client_order_id=signal["entry_client_order_id"])
        signal["entry_exchange_status"] = order.get("status")
        if order.get("status") == "FILLED":
            filled_qty = Decimal(str(order.get("executedQty", signal["qty"])))
            signal["filled_qty"] = str(filled_qty)
            signal["remaining_qty"] = str(filled_qty)
            signal["status"] = "OPEN"
            self._journal_state(signal, "LIVE_ENTRY_FILLED", order.get("avgPrice") or signal["entry_price_rounded"], str(filled_qty), "entry_filled")
            try:
                self._place_exit_orders(signal)
            except Exception as exc:  # noqa: BLE001 - entry is live, so make the fault explicit.
                signal["status"] = "OPEN_NEEDS_MANUAL_ATTENTION"
                self._journal_state(signal, "LIVE_EXIT_PLACEMENT_ERROR", signal["entry_price_rounded"], str(filled_qty), str(exc))
                return BotEvent("ERROR", "Entry filled but exit placement failed; check Binance manually now", signal["symbol"], signal["signal_id"])
            return BotEvent("INFO", "Live entry filled and protective exits placed", signal["symbol"], signal["signal_id"])
        if order.get("status") in {"CANCELED", "EXPIRED", "REJECTED"}:
            signal["status"] = "CANCELLED"
            self._journal_state(signal, "LIVE_ENTRY_NOT_ACTIVE", signal["entry_price_rounded"], signal["qty"], str(order.get("status")))
            return BotEvent("INFO", "Live entry order is no longer active", signal["symbol"], signal["signal_id"])
        return None

    def _place_exit_orders(self, signal: dict[str, Any]) -> None:
        rules = self.rules[signal["symbol"]]
        qty = Decimal(str(signal["filled_qty"]))
        tp1_qty = rules.quantity_decimal(float(qty * Decimal(str(signal["tp1_fraction"]))))
        remaining = rules.quantity_decimal(float(qty - tp1_qty))
        if tp1_qty <= Decimal("0") or remaining <= Decimal("0"):
            tp1_qty = Decimal("0")
            remaining = qty
        signal["remaining_qty"] = str(remaining)

        stop_price = rules.price(signal["stop"], "floor" if signal["direction"] == "LONG" else "ceil")
        stop_id = _client_order_id(signal["signal_id"], "S")
        self.client.new_order(
            symbol=signal["symbol"],
            side=signal["exit_side"],
            type="STOP_MARKET",
            stopPrice=stop_price,
            quantity=_decimal_text(qty),
            reduceOnly="true",
            workingType=self.config.live.working_type,
            priceProtect="TRUE" if self.config.live.price_protect else "FALSE",
            newClientOrderId=stop_id,
        )
        signal["stop_client_order_id"] = stop_id
        self._journal_state(signal, "LIVE_STOP_PLACED", stop_price, _decimal_text(qty), "protective_stop")

        if tp1_qty > Decimal("0"):
            tp1_price = rules.price(signal["tp1"], "ceil" if signal["direction"] == "LONG" else "floor")
            tp1_id = _client_order_id(signal["signal_id"], "T1")
            self.client.new_order(
                symbol=signal["symbol"],
                side=signal["exit_side"],
                type="LIMIT",
                timeInForce="GTC",
                quantity=_decimal_text(tp1_qty),
                price=tp1_price,
                reduceOnly="true",
                newClientOrderId=tp1_id,
            )
            signal["tp1_client_order_id"] = tp1_id
            self._journal_state(signal, "LIVE_TP1_PLACED", tp1_price, _decimal_text(tp1_qty), "partial_take_profit")

        tp2_price = rules.price(signal["tp2"], "ceil" if signal["direction"] == "LONG" else "floor")
        tp2_id = _client_order_id(signal["signal_id"], "T2")
        self.client.new_order(
            symbol=signal["symbol"],
            side=signal["exit_side"],
            type="LIMIT",
            timeInForce="GTC",
            quantity=_decimal_text(remaining),
            price=tp2_price,
            reduceOnly="true",
            newClientOrderId=tp2_id,
        )
        signal["tp2_client_order_id"] = tp2_id
        self._journal_state(signal, "LIVE_TP2_PLACED", tp2_price, _decimal_text(remaining), "runner_take_profit")

    def _process_open_live(self, signal: dict[str, Any], latest_open_time: int) -> BotEvent | None:
        stop_order = self._query_order_safe(signal["symbol"], signal.get("stop_client_order_id"))
        tp1_order = self._query_order_safe(signal["symbol"], signal.get("tp1_client_order_id"))
        tp2_order = self._query_order_safe(signal["symbol"], signal.get("tp2_client_order_id"))

        if stop_order and stop_order.get("status") == "FILLED":
            self._cancel_order_safe(signal["symbol"], signal.get("tp1_client_order_id"))
            self._cancel_order_safe(signal["symbol"], signal.get("tp2_client_order_id"))
            signal["status"] = "CLOSED"
            self._journal_state(signal, "LIVE_STOP_FILLED", stop_order.get("avgPrice") or signal["stop"], stop_order.get("executedQty", ""), "position_closed")
            return BotEvent("INFO", "Live position closed by stop", signal["symbol"], signal["signal_id"])

        if tp1_order and tp1_order.get("status") == "FILLED" and not signal.get("tp1_hit"):
            signal["tp1_hit"] = True
            signal["remaining_qty"] = str(Decimal(str(signal["filled_qty"])) - Decimal(str(tp1_order.get("executedQty", "0"))))
            self._journal_state(signal, "LIVE_TP1_FILLED", tp1_order.get("avgPrice") or signal["tp1"], tp1_order.get("executedQty", ""), "moving_stop_to_breakeven")
            if self.config.strategy.breakeven_after_tp1:
                self._cancel_order_safe(signal["symbol"], signal.get("stop_client_order_id"))
                self._place_breakeven_stop(signal)

        if tp2_order and tp2_order.get("status") == "FILLED":
            self._cancel_order_safe(signal["symbol"], signal.get("stop_client_order_id"))
            signal["status"] = "CLOSED"
            self.state["closed_count"] = int(self.state.get("closed_count", 0)) + 1
            self._journal_state(signal, "LIVE_TP2_FILLED", tp2_order.get("avgPrice") or signal["tp2"], tp2_order.get("executedQty", ""), "runner_closed")
            return BotEvent("INFO", "Live position closed by runner target", signal["symbol"], signal["signal_id"])

        if latest_open_time > int(signal["order_start_open_time"]) + int(signal["max_hold_bars"]) * 3_600_000:
            self._cancel_order_safe(signal["symbol"], signal.get("stop_client_order_id"))
            self._cancel_order_safe(signal["symbol"], signal.get("tp1_client_order_id"))
            self._cancel_order_safe(signal["symbol"], signal.get("tp2_client_order_id"))
            qty = signal.get("remaining_qty") or signal.get("filled_qty")
            response = self.client.new_order(
                symbol=signal["symbol"],
                side=signal["exit_side"],
                type="MARKET",
                quantity=qty,
                reduceOnly="true",
                newClientOrderId=_client_order_id(signal["signal_id"], "X"),
            )
            signal["status"] = "CLOSED"
            self.state["closed_count"] = int(self.state.get("closed_count", 0)) + 1
            self._journal_state(signal, "LIVE_TIME_EXIT", response.get("avgPrice", 0.0), qty, "max_hold_market_exit")
            return BotEvent("INFO", "Live position closed by time exit", signal["symbol"], signal["signal_id"])
        return None

    def _place_breakeven_stop(self, signal: dict[str, Any]) -> None:
        rules = self.rules[signal["symbol"]]
        remaining = rules.quantity_decimal(float(Decimal(str(signal.get("remaining_qty", "0")))))
        if remaining <= Decimal("0"):
            return
        stop_price = rules.price(signal["entry"], "floor" if signal["direction"] == "LONG" else "ceil")
        stop_id = _client_order_id(signal["signal_id"], "BE")
        self.client.new_order(
            symbol=signal["symbol"],
            side=signal["exit_side"],
            type="STOP_MARKET",
            stopPrice=stop_price,
            quantity=_decimal_text(remaining),
            reduceOnly="true",
            workingType=self.config.live.working_type,
            priceProtect="TRUE" if self.config.live.price_protect else "FALSE",
            newClientOrderId=stop_id,
        )
        signal["stop_client_order_id"] = stop_id
        self._journal_state(signal, "LIVE_BREAKEVEN_STOP_PLACED", stop_price, _decimal_text(remaining), "after_tp1")

    def _size_signal(self, signal: StrategySignal) -> dict[str, Any]:
        rules = self.rules[signal.symbol]
        risk_per_unit = abs(signal.entry - signal.stop)
        if risk_per_unit <= 0:
            return {"qty": Decimal("0"), "reason": "invalid risk distance"}
        cap = Decimal(str(self.config.risk.live_account_cap_usdt))
        risk_budget = cap * Decimal(str(self.config.risk.risk_per_trade_pct))
        max_notional = cap * Decimal(str(self.config.risk.max_notional_pct))
        raw_qty = risk_budget / Decimal(str(risk_per_unit))
        notional_qty = max_notional / Decimal(str(signal.entry))
        qty = rules.quantity_decimal(float(min(raw_qty, notional_qty)))
        if qty <= Decimal("0"):
            return {"qty": Decimal("0"), "reason": "quantity rounded below exchange minimum"}
        notional = qty * Decimal(str(signal.entry))
        if not rules.min_notional_ok(qty, signal.entry):
            return {"qty": Decimal("0"), "reason": "quantity below Binance minimum notional"}
        actual_risk = qty * Decimal(str(risk_per_unit))
        max_allowed_risk = risk_budget * (Decimal("1") + Decimal(str(self.config.risk.max_risk_overshoot_pct)))
        if actual_risk > max_allowed_risk:
            return {"qty": Decimal("0"), "reason": "rounded quantity exceeds live risk budget"}
        return {
            "qty": qty,
            "qty_text": _decimal_text(qty),
            "risk_usdt": actual_risk,
            "notional_usdt": notional,
            "reason": "ok",
        }

    def _query_order_safe(self, symbol: str, client_order_id: str | None) -> dict[str, Any] | None:
        if not client_order_id:
            return None
        try:
            return self.client.query_order(symbol, orig_client_order_id=client_order_id)
        except Exception as exc:  # noqa: BLE001 - record and keep managing other orders.
            self._journal_raw("LIVE_QUERY_WARN", symbol, client_order_id, "", 0.0, 0.0, str(exc))
            return None

    def _cancel_order_safe(self, symbol: str, client_order_id: str | None) -> None:
        if not client_order_id:
            return
        try:
            self.client.cancel_order(symbol, orig_client_order_id=client_order_id)
            self._journal_raw("LIVE_CANCEL_SENT", symbol, client_order_id, "", 0.0, 0.0, "cancel_requested")
        except Exception as exc:  # noqa: BLE001 - cancellation can fail after fills; journal it.
            self._journal_raw("LIVE_CANCEL_WARN", symbol, client_order_id, "", 0.0, 0.0, str(exc))

    def _journal_signal(self, signal: StrategySignal, event: str, price: Any, qty: Any, note: str) -> None:
        self._journal_raw(event, signal.symbol, signal.signal_id, signal.direction, price, qty, note)

    def _journal_state(self, signal: dict[str, Any], event: str, price: Any, qty: Any, note: str) -> None:
        self._journal_raw(event, signal["symbol"], signal["signal_id"], signal.get("direction", ""), price, qty, note)

    def _journal_raw(self, event: str, symbol: str, signal_id: str, direction: str, price: Any, qty: Any, note: str) -> None:
        append_csv(
            self.journal_path,
            {
                "event": event,
                "symbol": symbol,
                "signal_id": signal_id,
                "direction": direction,
                "time": pd.Timestamp.utcnow().isoformat(),
                "price": price,
                "qty": qty,
                "note": note,
            },
        )


def _entry_side(direction: str) -> str:
    return "BUY" if direction == "LONG" else "SELL"


def _exit_side(direction: str) -> str:
    return "SELL" if direction == "LONG" else "BUY"


def _client_order_id(signal_id: str, leg: str) -> str:
    return f"ew_{signal_id[:12]}_{leg}"


def _decimal_text(value: Decimal) -> str:
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"
