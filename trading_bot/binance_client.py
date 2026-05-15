from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from pathlib import Path
from typing import Any

import pandas as pd


BINANCE_FAPI = "https://fapi.binance.com"
BINANCE_SPOT_API = "https://api.binance.com"

KLINE_COLUMNS = [
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_volume",
    "trade_count",
    "taker_buy_base",
    "taker_buy_quote",
    "ignore",
]


def request_json(
    path: str,
    params: dict[str, Any] | None = None,
    base_url: str = BINANCE_FAPI,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    retries: int = 3,
) -> Any:
    params = params or {}
    headers = headers or {}
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            query = urllib.parse.urlencode(params, doseq=True)
            url = base_url + path
            data = None
            if query:
                url += "?" + query
            request = urllib.request.Request(
                url,
                data=data,
                method=method,
                headers={
                    "User-Agent": "ramki-ew-paper-bot/0.1",
                    "Accept": "application/json",
                    **headers,
                },
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                body = response.read().decode("utf-8")
            return json.loads(body)
        except Exception as exc:  # noqa: BLE001 - network/API failures are retried.
            last_error = exc
            time.sleep(1.0 + attempt)
    raise RuntimeError(f"Binance request failed: {path}") from last_error


def request_signed_futures(
    path: str,
    params: dict[str, Any],
    api_key: str,
    api_secret: str,
    method: str = "POST",
) -> Any:
    signed_params = {**params, "recvWindow": 5000, "timestamp": int(time.time() * 1000)}
    query = urllib.parse.urlencode(signed_params, doseq=True)
    signature = hmac.new(api_secret.encode("utf-8"), query.encode("utf-8"), hashlib.sha256).hexdigest()
    signed_params["signature"] = signature
    return request_json(
        path,
        signed_params,
        base_url=BINANCE_FAPI,
        method=method,
        headers={"X-MBX-APIKEY": api_key},
        retries=1,
    )


@dataclass(frozen=True)
class SymbolRules:
    symbol: str
    tick_size: Decimal
    step_size: Decimal
    min_qty: Decimal
    max_qty: Decimal
    min_notional: Decimal

    def price(self, value: float, mode: str) -> str:
        rounded = _round_to_step(Decimal(str(value)), self.tick_size, mode)
        return _decimal_to_text(rounded)

    def quantity(self, value: float) -> str:
        rounded = _round_to_step(Decimal(str(value)), self.step_size, "floor")
        if rounded < self.min_qty:
            return "0"
        if self.max_qty > 0 and rounded > self.max_qty:
            rounded = self.max_qty
        return _decimal_to_text(rounded)

    def quantity_decimal(self, value: float) -> Decimal:
        text = self.quantity(value)
        return Decimal(text) if text != "0" else Decimal("0")

    def min_notional_ok(self, quantity: Decimal, price: float) -> bool:
        if self.min_notional <= 0:
            return True
        return quantity * Decimal(str(price)) >= self.min_notional


class SignedFuturesClient:
    def __init__(self, api_key: str, api_secret: str) -> None:
        self.api_key = api_key
        self.api_secret = api_secret

    def new_order(self, **params: Any) -> Any:
        return request_signed_futures("/fapi/v1/order", _clean_params(params), self.api_key, self.api_secret, "POST")

    def query_order(self, symbol: str, orig_client_order_id: str | None = None, order_id: int | None = None) -> Any:
        params: dict[str, Any] = {"symbol": symbol}
        if orig_client_order_id:
            params["origClientOrderId"] = orig_client_order_id
        if order_id is not None:
            params["orderId"] = order_id
        return request_signed_futures("/fapi/v1/order", params, self.api_key, self.api_secret, "GET")

    def cancel_order(self, symbol: str, orig_client_order_id: str | None = None, order_id: int | None = None) -> Any:
        params: dict[str, Any] = {"symbol": symbol}
        if orig_client_order_id:
            params["origClientOrderId"] = orig_client_order_id
        if order_id is not None:
            params["orderId"] = order_id
        return request_signed_futures("/fapi/v1/order", params, self.api_key, self.api_secret, "DELETE")

    def change_margin_type(self, symbol: str, margin_type: str) -> Any:
        return request_signed_futures(
            "/fapi/v1/marginType",
            {"symbol": symbol, "marginType": margin_type.upper()},
            self.api_key,
            self.api_secret,
            "POST",
        )

    def change_leverage(self, symbol: str, leverage: int) -> Any:
        return request_signed_futures(
            "/fapi/v1/leverage",
            {"symbol": symbol, "leverage": int(leverage)},
            self.api_key,
            self.api_secret,
            "POST",
        )


def fetch_exchange_rules(symbols: list[str]) -> dict[str, SymbolRules]:
    payload = request_json("/fapi/v1/exchangeInfo")
    wanted = set(symbols)
    rules: dict[str, SymbolRules] = {}
    for item in payload.get("symbols", []):
        symbol = item.get("symbol")
        if symbol not in wanted:
            continue
        filters = {f.get("filterType"): f for f in item.get("filters", [])}
        price_filter = filters.get("PRICE_FILTER", {})
        lot_filter = filters.get("LOT_SIZE", {})
        notional_filter = filters.get("MIN_NOTIONAL", {})
        rules[symbol] = SymbolRules(
            symbol=symbol,
            tick_size=Decimal(str(price_filter.get("tickSize", "0.01"))),
            step_size=Decimal(str(lot_filter.get("stepSize", "0.001"))),
            min_qty=Decimal(str(lot_filter.get("minQty", "0"))),
            max_qty=Decimal(str(lot_filter.get("maxQty", "0"))),
            min_notional=Decimal(str(notional_filter.get("notional", "0"))),
        )
    missing = sorted(wanted - set(rules))
    if missing:
        raise RuntimeError(f"Missing exchange rules for: {', '.join(missing)}")
    return rules


def fetch_recent_klines(symbol: str, interval: str, market: str, limit: int) -> pd.DataFrame:
    if market == "spot":
        path = "/api/v3/klines"
        base_url = BINANCE_SPOT_API
    else:
        path = "/fapi/v1/klines"
        base_url = BINANCE_FAPI
    payload = request_json(path, {"symbol": symbol, "interval": interval, "limit": limit}, base_url=base_url)
    return normalize_klines(pd.DataFrame(payload, columns=KLINE_COLUMNS))


def load_cached_klines(data_dir: Path, market: str, symbol: str, interval: str, lookback: int) -> pd.DataFrame:
    candidates = sorted(data_dir.glob(f"{market}_{symbol}_{interval}_*_klines.csv"))
    if not candidates:
        candidates = sorted(data_dir.glob(f"{symbol}_{interval}_*_klines.csv"))
    if not candidates:
        raise FileNotFoundError(f"No cached kline file found for {market} {symbol} {interval} in {data_dir}")
    path = candidates[-1]
    df = pd.read_csv(path)
    if lookback > 0 and len(df) > lookback:
        df = df.tail(lookback)
    return normalize_klines(df)


def normalize_klines(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    df = df.copy()
    for col in KLINE_COLUMNS:
        if col not in df.columns:
            df[col] = 0
    numeric_cols = [
        "open",
        "high",
        "low",
        "close",
        "volume",
        "quote_volume",
        "taker_buy_base",
        "taker_buy_quote",
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in ["open_time", "close_time", "trade_count"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype("int64")
    return df[KLINE_COLUMNS].drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)


def get_live_credentials(api_key_env: str, api_secret_env: str) -> tuple[str, str]:
    api_key = os.environ.get(api_key_env, "")
    api_secret = os.environ.get(api_secret_env, "")
    if not api_key or not api_secret:
        raise RuntimeError(f"Missing {api_key_env} or {api_secret_env} environment variable")
    return api_key, api_secret


def _clean_params(params: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in params.items() if value is not None}


def _round_to_step(value: Decimal, step: Decimal, mode: str) -> Decimal:
    if step <= 0:
        return value
    rounding = ROUND_CEILING if mode == "ceil" else ROUND_FLOOR
    return (value / step).to_integral_value(rounding=rounding) * step


def _decimal_to_text(value: Decimal) -> str:
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"
