from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


BINANCE_FAPI = "https://fapi.binance.com"
BINANCE_SPOT_API = "https://api.binance.com"
BINANCE_SPOT_API_FALLBACKS = [
    "https://api.binance.com",
    "https://api1.binance.com",
    "https://api2.binance.com",
    "https://api3.binance.com",
    "https://api4.binance.com",
    "https://data-api.binance.vision",
]

INTERVAL_MS = {
    "1m": 60_000,
    "3m": 180_000,
    "5m": 300_000,
    "15m": 900_000,
    "30m": 1_800_000,
    "1h": 3_600_000,
    "2h": 7_200_000,
    "4h": 14_400_000,
    "6h": 21_600_000,
    "8h": 28_800_000,
    "12h": 43_200_000,
    "1d": 86_400_000,
}


@dataclass
class Pivot:
    kind: str
    index: int
    confirm_index: int
    price: float


@dataclass
class Candidate:
    symbol: str
    direction: str
    wave0_index: int
    wave1_index: int
    order_start_index: int
    entry: float
    stop: float
    target: float
    target1: float
    target2: float
    target_mode: str
    target_reference: float
    wave1_length: float
    retracement: float
    target_extension: float


def utc_ms(value: str) -> int:
    if value.isdigit():
        return int(value)
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return int(parsed.timestamp() * 1000)


def ms_to_iso(ms: int) -> str:
    return dt.datetime.fromtimestamp(ms / 1000, tz=dt.timezone.utc).isoformat()


def request_json(
    path: str,
    params: dict[str, object] | None = None,
    retries: int = 5,
    base_url: str | list[str] = BINANCE_FAPI,
):
    params = params or {}
    base_urls = [base_url] if isinstance(base_url, str) else base_url
    last_error: Exception | None = None
    for attempt in range(retries):
        for root in base_urls:
            url = root + path
            if params:
                url += "?" + urllib.parse.urlencode(params)
            try:
                req = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": "codex-elliott-backtest/0.1",
                        "Accept": "application/json",
                    },
                )
                with urllib.request.urlopen(req, timeout=30) as response:
                    body = response.read().decode("utf-8")
                return json.loads(body)
            except Exception as exc:  # noqa: BLE001 - retry network/API failures.
                last_error = exc
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Request failed after {retries} attempts: {path}") from last_error


def fetch_klines(
    symbol: str,
    interval: str,
    start_ms: int,
    end_ms: int,
    market: str = "futures",
    cache_path: Path | None = None,
    initial: pd.DataFrame | None = None,
) -> pd.DataFrame:
    columns = [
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
    rows: list[list[object]] = []
    step = INTERVAL_MS[interval]
    if initial is not None and not initial.empty:
        initial = initial[columns].drop_duplicates("open_time").sort_values("open_time")
        rows = initial.values.tolist()
        cursor = int(initial["open_time"].iloc[-1]) + step
    else:
        cursor = start_ms
    base_url = BINANCE_SPOT_API_FALLBACKS if market == "spot" else BINANCE_FAPI
    api_path = "/api/v3/klines" if market == "spot" else "/fapi/v1/klines"
    while cursor < end_ms:
        payload = request_json(
            api_path,
            {
                "symbol": symbol,
                "interval": interval,
                "startTime": cursor,
                "endTime": end_ms,
                "limit": 1500,
            },
            base_url=base_url,
        )
        if not payload:
            break
        rows.extend(payload)
        if cache_path is not None:
            temp_path = cache_path.with_name(cache_path.name + ".tmp")
            pd.DataFrame(rows, columns=columns).drop_duplicates("open_time").sort_values("open_time").to_csv(
                temp_path,
                index=False,
            )
            try:
                temp_path.replace(cache_path)
            except OSError:
                try:
                    temp_path.unlink()
                except OSError:
                    pass
        last_open = int(payload[-1][0])
        next_cursor = last_open + step
        if next_cursor <= cursor:
            break
        cursor = next_cursor
        time.sleep(0.08)

    df = pd.DataFrame(rows, columns=columns)
    if df.empty:
        return df
    numeric = [
        "open",
        "high",
        "low",
        "close",
        "volume",
        "quote_volume",
        "taker_buy_base",
        "taker_buy_quote",
    ]
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in ["open_time", "close_time", "trade_count"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("int64")
    df = df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)
    return df[df["open_time"].between(start_ms, end_ms)].reset_index(drop=True)


def fetch_funding(symbol: str, start_ms: int, end_ms: int) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    cursor = start_ms
    while cursor < end_ms:
        payload = request_json(
            "/fapi/v1/fundingRate",
            {
                "symbol": symbol,
                "startTime": cursor,
                "endTime": end_ms,
                "limit": 1000,
            },
        )
        if not payload:
            break
        rows.extend(payload)
        last_time = int(payload[-1]["fundingTime"])
        next_cursor = last_time + 1
        if next_cursor <= cursor:
            break
        cursor = next_cursor
        time.sleep(0.08)

    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=["fundingTime", "fundingRate", "markPrice"])
    df["fundingTime"] = pd.to_numeric(df["fundingTime"], errors="coerce").astype("int64")
    df["fundingRate"] = pd.to_numeric(df["fundingRate"], errors="coerce")
    df["markPrice"] = pd.to_numeric(df["markPrice"], errors="coerce")
    return df.drop_duplicates("fundingTime").sort_values("fundingTime").reset_index(drop=True)


def load_or_fetch_klines(
    symbol: str,
    interval: str,
    start_ms: int,
    end_ms: int,
    data_dir: Path,
    refresh: bool,
    market: str = "futures",
    checkpoint: bool = True,
) -> pd.DataFrame:
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / f"{market}_{symbol}_{interval}_{start_ms}_{end_ms}_klines.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path)
    partial_path = data_dir / f"{market}_{symbol}_{interval}_{start_ms}_{end_ms}_klines.partial.csv"
    initial = pd.DataFrame()
    if partial_path.exists() and not refresh:
        initial = pd.read_csv(partial_path)
        if not initial.empty:
            last_time = int(initial["open_time"].max())
            print(f"Resuming {market} {symbol} {interval} from {ms_to_iso(last_time + INTERVAL_MS[interval])}")
    elif partial_path.exists() and refresh:
        partial_path.unlink()
    cache_path = partial_path if checkpoint else None
    df = fetch_klines(symbol, interval, start_ms, end_ms, market, cache_path=cache_path, initial=initial)
    df.to_csv(path, index=False)
    if partial_path.exists():
        partial_path.unlink()
    return df


def load_or_fetch_funding(
    symbol: str,
    start_ms: int,
    end_ms: int,
    data_dir: Path,
    refresh: bool,
) -> pd.DataFrame:
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / f"{symbol}_{start_ms}_{end_ms}_funding.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path)
    df = fetch_funding(symbol, start_ms, end_ms)
    df.to_csv(path, index=False)
    return df


def add_atr(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    df = df.copy()
    df["atr"] = tr.rolling(period, min_periods=period).mean()
    return df


def add_entry_confirmation_indicators(
    df: pd.DataFrame,
    rsi_period: int = 14,
    rsi_ma_period: int = 14,
    volume_period: int = 20,
) -> pd.DataFrame:
    df = df.copy()
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / rsi_period, adjust=False, min_periods=rsi_period).mean()
    avg_loss = loss.ewm(alpha=1 / rsi_period, adjust=False, min_periods=rsi_period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["rsi14"] = (100 - (100 / (1 + rs))).fillna(50)
    df["rsi_ma14"] = df["rsi14"].rolling(rsi_ma_period, min_periods=rsi_ma_period).mean()
    df["rsi_margin"] = df["rsi14"] - df["rsi_ma14"]
    df["volume_sma20"] = df["volume"].rolling(volume_period, min_periods=volume_period).mean()
    df["volume_ratio"] = df["volume"] / df["volume_sma20"].replace(0, np.nan)
    return df


def raw_fractal_pivots(df: pd.DataFrame, depth: int) -> list[Pivot]:
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    pivots: list[Pivot] = []
    last_index = len(df) - depth - 1
    for i in range(depth, last_index + 1):
        high_window = highs[i - depth : i + depth + 1]
        low_window = lows[i - depth : i + depth + 1]
        is_high = highs[i] == np.max(high_window) and np.sum(high_window == highs[i]) == 1
        is_low = lows[i] == np.min(low_window) and np.sum(low_window == lows[i]) == 1
        if is_high and is_low:
            continue
        if is_high:
            pivots.append(Pivot("H", i, i + depth, float(highs[i])))
        if is_low:
            pivots.append(Pivot("L", i, i + depth, float(lows[i])))
    return pivots


def alternating_pivots(df: pd.DataFrame, depth: int, min_swing_atr: float) -> list[Pivot]:
    raw = raw_fractal_pivots(df, depth)
    atr = df["atr"].to_numpy()
    pivots: list[Pivot] = []

    for pivot in raw:
        if not math.isfinite(atr[pivot.index]):
            continue
        if not pivots:
            pivots.append(pivot)
            continue
        last = pivots[-1]
        if pivot.kind == last.kind:
            if pivot.kind == "H" and pivot.price > last.price:
                pivots[-1] = pivot
            elif pivot.kind == "L" and pivot.price < last.price:
                pivots[-1] = pivot
            continue

        swing = abs(pivot.price - last.price)
        threshold = min_swing_atr * float(atr[pivot.index])
        if swing >= threshold:
            pivots.append(pivot)
    return pivots


def build_candidates(
    symbol: str,
    df: pd.DataFrame,
    pivots: list[Pivot],
    retracement: float,
    target_extension: float,
    target_mode: str,
    swing_reference: str,
    tp1_offset: float,
    tp2_offset: float,
    tp1_percent: float,
    tp2_percent: float,
    tp1_extension: float,
    min_wave_atr: float,
    break_buffer_atr: float,
    stop_buffer_atr: float,
    entry_rsi_margin: float | None = None,
    entry_volume_ratio: float = 0.0,
    entry_wave_volume_ratio: float = 0.0,
) -> list[Candidate]:
    atr = df["atr"].to_numpy()
    rsi_margin = df["rsi_margin"].to_numpy() if "rsi_margin" in df else np.full(len(df), np.nan)
    volume_ratio = df["volume_ratio"].to_numpy() if "volume_ratio" in df else np.full(len(df), np.nan)
    candidates: list[Candidate] = []

    for i in range(2, len(pivots)):
        a, b, c = pivots[i - 2], pivots[i - 1], pivots[i]

        if a.kind == "H" and b.kind == "L" and c.kind == "H":
            wave1 = c.price - b.price
            if wave1 <= 0 or not math.isfinite(atr[c.index]):
                continue
            if wave1 < min_wave_atr * float(atr[c.index]):
                continue
            if c.price <= a.price + break_buffer_atr * float(atr[c.index]):
                continue
            if entry_rsi_margin is not None and not (rsi_margin[c.index] >= entry_rsi_margin):
                continue
            if entry_volume_ratio and not (volume_ratio[c.index] >= entry_volume_ratio):
                continue
            if entry_wave_volume_ratio:
                wave_volume_ratio = np.nanmean(volume_ratio[b.index : c.index + 1])
                if not (wave_volume_ratio >= entry_wave_volume_ratio):
                    continue
            entry = c.price - retracement * wave1
            stop = b.price - stop_buffer_atr * float(atr[b.index])
            if entry <= stop:
                continue
            reference = c.price if swing_reference == "wave1" else a.price
            if target_mode == "swing_offset":
                target1 = reference + tp1_offset
                target2 = reference + tp2_offset
                if target2 < target1:
                    target1, target2 = target2, target1
                if entry >= target1 or entry >= target2:
                    continue
            elif target_mode == "swing_near":
                target1 = reference - tp2_offset
                target2 = reference - tp1_offset
                if target2 < target1:
                    target1, target2 = target2, target1
                if entry >= target1 or entry >= target2:
                    continue
            elif target_mode == "swing_percent_near":
                target1 = reference * (1.0 - tp1_percent)
                target2 = reference * (1.0 - tp2_percent)
                if target2 < target1:
                    target1, target2 = target2, target1
                if entry >= target1 or entry >= target2:
                    continue
            elif target_mode == "partial_extension_runner":
                target1 = entry + tp1_extension * wave1
                target2 = entry + target_extension * wave1
                if entry >= target1 or entry >= target2:
                    continue
            else:
                target1 = entry + target_extension * wave1
                target2 = target1
            target = target2
            candidates.append(
                Candidate(
                    symbol=symbol,
                    direction="LONG",
                    wave0_index=b.index,
                    wave1_index=c.index,
                    order_start_index=c.confirm_index + 1,
                    entry=entry,
                    stop=stop,
                    target=target,
                    target1=target1,
                    target2=target2,
                    target_mode=target_mode,
                    target_reference=reference,
                    wave1_length=wave1,
                    retracement=retracement,
                    target_extension=target_extension,
                )
            )

        if a.kind == "L" and b.kind == "H" and c.kind == "L":
            wave1 = b.price - c.price
            if wave1 <= 0 or not math.isfinite(atr[c.index]):
                continue
            if wave1 < min_wave_atr * float(atr[c.index]):
                continue
            if c.price >= a.price - break_buffer_atr * float(atr[c.index]):
                continue
            if entry_rsi_margin is not None and not (rsi_margin[c.index] <= -entry_rsi_margin):
                continue
            if entry_volume_ratio and not (volume_ratio[c.index] >= entry_volume_ratio):
                continue
            if entry_wave_volume_ratio:
                wave_volume_ratio = np.nanmean(volume_ratio[b.index : c.index + 1])
                if not (wave_volume_ratio >= entry_wave_volume_ratio):
                    continue
            entry = c.price + retracement * wave1
            stop = b.price + stop_buffer_atr * float(atr[b.index])
            if entry >= stop:
                continue
            reference = c.price if swing_reference == "wave1" else a.price
            if target_mode == "swing_offset":
                target1 = reference - tp1_offset
                target2 = reference - tp2_offset
                if target2 > target1:
                    target1, target2 = target2, target1
                if entry <= target1 or entry <= target2:
                    continue
            elif target_mode == "swing_near":
                target1 = reference + tp2_offset
                target2 = reference + tp1_offset
                if target2 > target1:
                    target1, target2 = target2, target1
                if entry <= target1 or entry <= target2:
                    continue
            elif target_mode == "swing_percent_near":
                target1 = reference * (1.0 + tp1_percent)
                target2 = reference * (1.0 + tp2_percent)
                if target2 > target1:
                    target1, target2 = target2, target1
                if entry <= target1 or entry <= target2:
                    continue
            elif target_mode == "partial_extension_runner":
                target1 = entry - tp1_extension * wave1
                target2 = entry - target_extension * wave1
                if entry <= target1 or entry <= target2:
                    continue
            else:
                target1 = entry - target_extension * wave1
                target2 = target1
            target = target2
            candidates.append(
                Candidate(
                    symbol=symbol,
                    direction="SHORT",
                    wave0_index=b.index,
                    wave1_index=c.index,
                    order_start_index=c.confirm_index + 1,
                    entry=entry,
                    stop=stop,
                    target=target,
                    target1=target1,
                    target2=target2,
                    target_mode=target_mode,
                    target_reference=reference,
                    wave1_length=wave1,
                    retracement=retracement,
                    target_extension=target_extension,
                )
            )

    candidates = [c for c in candidates if c.order_start_index < len(df)]
    return sorted(candidates, key=lambda c: c.order_start_index)


def funding_r_for_trade(
    funding: pd.DataFrame,
    entry_time: int,
    exit_time: int,
    direction: str,
    risk_per_unit: float,
) -> float:
    if funding.empty or risk_per_unit <= 0:
        return 0.0
    window = funding[(funding["fundingTime"] > entry_time) & (funding["fundingTime"] <= exit_time)]
    if window.empty:
        return 0.0
    side = 1.0 if direction == "LONG" else -1.0
    pnl_per_unit = float((-side * window["fundingRate"] * window["markPrice"]).sum())
    return pnl_per_unit / risk_per_unit


def funding_r_for_legs(
    funding: pd.DataFrame,
    entry_time: int,
    legs: list[tuple[float, int]],
    direction: str,
    risk_per_unit: float,
) -> float:
    if funding.empty or risk_per_unit <= 0:
        return 0.0
    total = 0.0
    for fraction, exit_time in legs:
        total += fraction * funding_r_for_trade(funding, entry_time, exit_time, direction, risk_per_unit)
    return total


def simulate_candidate(
    df: pd.DataFrame,
    funding: pd.DataFrame,
    candidate: Candidate,
    expiry_bars: int,
    max_hold_bars: int,
    fee_rate: float,
    slippage_rate: float,
    tp1_fraction_override: float | None = None,
    breakeven_after_tp1: bool = False,
) -> dict[str, object] | None:
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    closes = df["close"].to_numpy()
    open_times = df["open_time"].to_numpy()
    close_times = df["close_time"].to_numpy()

    start = candidate.order_start_index
    expiry = min(len(df) - 1, start + expiry_bars)
    fill_index: int | None = None

    for i in range(start, expiry + 1):
        if candidate.direction == "LONG":
            if lows[i] <= candidate.stop:
                return None
            if lows[i] <= candidate.entry:
                fill_index = i
                break
        else:
            if highs[i] >= candidate.stop:
                return None
            if highs[i] >= candidate.entry:
                fill_index = i
                break

    if fill_index is None:
        return None

    last_index = min(len(df) - 1, fill_index + max_hold_bars)
    partial_target_mode = candidate.target_mode in {
        "swing_offset",
        "swing_near",
        "swing_percent_near",
        "partial_extension_runner",
    }
    tp1_fraction = 0.5 if partial_target_mode else 0.0
    if tp1_fraction_override is not None and partial_target_mode:
        tp1_fraction = tp1_fraction_override
    remaining_fraction = 1.0
    tp1_hit = False
    exit_legs: list[tuple[float, float, int, str]] = []

    for i in range(fill_index, last_index + 1):
        if candidate.direction == "LONG":
            active_stop = candidate.entry if tp1_hit and breakeven_after_tp1 else candidate.stop
            stop_hit = lows[i] <= active_stop
            if stop_hit:
                reason = "STOP_AFTER_TP1" if tp1_hit else "STOP"
                exit_legs.append((remaining_fraction, active_stop, i, reason))
                remaining_fraction = 0.0
                break

            if partial_target_mode:
                if not tp1_hit and highs[i] >= candidate.target1:
                    exit_legs.append((tp1_fraction, candidate.target1, i, "TP1"))
                    remaining_fraction -= tp1_fraction
                    tp1_hit = True
                if highs[i] >= candidate.target2:
                    exit_legs.append((remaining_fraction, candidate.target2, i, "TP2"))
                    remaining_fraction = 0.0
                    break
            elif highs[i] >= candidate.target:
                exit_legs.append((remaining_fraction, candidate.target, i, "TARGET"))
                remaining_fraction = 0.0
                break
        else:
            active_stop = candidate.entry if tp1_hit and breakeven_after_tp1 else candidate.stop
            stop_hit = highs[i] >= active_stop
            if stop_hit:
                reason = "STOP_AFTER_TP1" if tp1_hit else "STOP"
                exit_legs.append((remaining_fraction, active_stop, i, reason))
                remaining_fraction = 0.0
                break

            if partial_target_mode:
                if not tp1_hit and lows[i] <= candidate.target1:
                    exit_legs.append((tp1_fraction, candidate.target1, i, "TP1"))
                    remaining_fraction -= tp1_fraction
                    tp1_hit = True
                if lows[i] <= candidate.target2:
                    exit_legs.append((remaining_fraction, candidate.target2, i, "TP2"))
                    remaining_fraction = 0.0
                    break
            elif lows[i] <= candidate.target:
                exit_legs.append((remaining_fraction, candidate.target, i, "TARGET"))
                remaining_fraction = 0.0
                break

    if remaining_fraction > 0.0:
        reason = "TIME_AFTER_TP1" if tp1_hit else "TIME"
        exit_legs.append((remaining_fraction, float(closes[last_index]), last_index, reason))

    risk_per_unit = abs(candidate.entry - candidate.stop)
    if risk_per_unit <= 0:
        return None

    gross_r = 0.0
    exit_cost_value = 0.0
    exit_index = max(leg[2] for leg in exit_legs)
    exit_price = sum(fraction * price for fraction, price, _, _ in exit_legs)
    exit_reason = "+".join(dict.fromkeys(leg[3] for leg in exit_legs))

    if candidate.direction == "LONG":
        for fraction, price, _, _ in exit_legs:
            gross_r += fraction * (price - candidate.entry) / risk_per_unit
    else:
        for fraction, price, _, _ in exit_legs:
            gross_r += fraction * (candidate.entry - price) / risk_per_unit
    for fraction, price, _, _ in exit_legs:
        exit_cost_value += fraction * price

    transaction_cost = (candidate.entry + exit_cost_value) * (fee_rate + slippage_rate)
    cost_r = transaction_cost / risk_per_unit
    funding_r = funding_r_for_legs(
        funding,
        int(open_times[fill_index]),
        [(fraction, int(close_times[index])) for fraction, _, index, _ in exit_legs],
        candidate.direction,
        risk_per_unit,
    )
    net_r = gross_r - cost_r + funding_r

    return {
        "symbol": candidate.symbol,
        "setup_id": "A_WAVE2_INTO_WAVE3_PROXY",
        "direction": candidate.direction,
        "wave0_time": ms_to_iso(int(open_times[candidate.wave0_index])),
        "wave1_time": ms_to_iso(int(open_times[candidate.wave1_index])),
        "order_start_time": ms_to_iso(int(open_times[start])),
        "entry_time": ms_to_iso(int(open_times[fill_index])),
        "exit_time": ms_to_iso(int(close_times[exit_index])),
        "entry": candidate.entry,
        "stop": candidate.stop,
        "target": candidate.target,
        "target1": candidate.target1,
        "target2": candidate.target2,
        "target_mode": candidate.target_mode,
        "target_reference": candidate.target_reference,
        "tp1_fraction": tp1_fraction,
        "exit_price": exit_price,
        "exit_reason": exit_reason,
        "wave1_length": candidate.wave1_length,
        "retracement": candidate.retracement,
        "target_extension": candidate.target_extension,
        "risk_per_unit": risk_per_unit,
        "gross_r": gross_r,
        "cost_r": cost_r,
        "funding_r": funding_r,
        "net_r": net_r,
        "bars_held": int(exit_index - fill_index + 1),
    }


def simulate_symbol(
    symbol: str,
    df: pd.DataFrame,
    funding: pd.DataFrame,
    args: argparse.Namespace,
) -> pd.DataFrame:
    df = add_atr(df, args.atr_period)
    df = add_entry_confirmation_indicators(df)
    pivots = alternating_pivots(df, args.pivot_depth, args.min_swing_atr)
    trade_sides = getattr(args, "trade_sides", "auto")
    if trade_sides == "auto":
        trade_sides = "long" if getattr(args, "market", "futures") == "spot" else "both"
    candidates = build_candidates(
        symbol=symbol,
        df=df,
        pivots=pivots,
        retracement=args.retracement,
        target_extension=args.target_extension,
        target_mode=getattr(args, "target_mode", "fib_extension"),
        swing_reference=getattr(args, "swing_reference", "reflex"),
        tp1_offset=getattr(args, "tp1_offset", 200.0),
        tp2_offset=getattr(args, "tp2_offset", 300.0),
        tp1_percent=getattr(args, "tp1_percent", 0.005),
        tp2_percent=getattr(args, "tp2_percent", 0.003),
        tp1_extension=getattr(args, "tp1_extension", 0.25),
        min_wave_atr=args.min_wave_atr,
        break_buffer_atr=args.break_buffer_atr,
        stop_buffer_atr=args.stop_buffer_atr,
        entry_rsi_margin=getattr(args, "entry_rsi_margin", None),
        entry_volume_ratio=getattr(args, "entry_volume_ratio", 0.0),
        entry_wave_volume_ratio=getattr(args, "entry_wave_volume_ratio", 0.0),
    )
    if trade_sides == "long":
        candidates = [candidate for candidate in candidates if candidate.direction == "LONG"]
    elif trade_sides == "short":
        candidates = [candidate for candidate in candidates if candidate.direction == "SHORT"]

    trades: list[dict[str, object]] = []
    locked_until = -1
    for candidate in candidates:
        if candidate.order_start_index <= locked_until:
            continue
        trade = simulate_candidate(
            df,
            funding,
            candidate,
            expiry_bars=args.expiry_bars,
            max_hold_bars=args.max_hold_bars,
            fee_rate=args.fee_rate,
            slippage_rate=args.slippage_rate,
            tp1_fraction_override=getattr(args, "tp1_fraction", None),
            breakeven_after_tp1=getattr(args, "breakeven_after_tp1", False),
        )
        if trade is None:
            continue
        trades.append(trade)
        exit_time = pd.Timestamp(trade["exit_time"]).timestamp() * 1000
        exit_indices = np.where(df["close_time"].to_numpy() >= exit_time)[0]
        if len(exit_indices):
            locked_until = int(exit_indices[0])
    return pd.DataFrame(trades)


def max_drawdown(series: Iterable[float]) -> float:
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for value in series:
        equity += float(value)
        peak = max(peak, equity)
        max_dd = min(max_dd, equity - peak)
    return max_dd


def summarize(trades: pd.DataFrame) -> dict[str, object]:
    if trades.empty:
        return {
            "trades": 0,
            "win_rate": 0.0,
            "expectancy_r": 0.0,
            "total_net_r": 0.0,
            "max_drawdown_r": 0.0,
            "profit_factor": 0.0,
        }
    wins = trades[trades["net_r"] > 0]["net_r"]
    losses = trades[trades["net_r"] <= 0]["net_r"]
    gross_profit = float(wins.sum())
    gross_loss = float(losses.sum())
    profit_factor = gross_profit / abs(gross_loss) if gross_loss < 0 else math.inf
    return {
        "trades": int(len(trades)),
        "win_rate": float((trades["net_r"] > 0).mean()),
        "expectancy_r": float(trades["net_r"].mean()),
        "median_r": float(trades["net_r"].median()),
        "total_net_r": float(trades["net_r"].sum()),
        "max_drawdown_r": float(max_drawdown(trades["net_r"])),
        "profit_factor": profit_factor,
        "avg_win_r": float(wins.mean()) if len(wins) else 0.0,
        "avg_loss_r": float(losses.mean()) if len(losses) else 0.0,
        "best_r": float(trades["net_r"].max()),
        "worst_r": float(trades["net_r"].min()),
    }


def write_summary(path: Path, args: argparse.Namespace, trades: pd.DataFrame) -> None:
    lines: list[str] = []
    lines.append("# Backtest Results: Setup A Proxy")
    lines.append("")
    lines.append(f"Run generated: {dt.datetime.now(dt.timezone.utc).isoformat()}")
    lines.append(f"Symbols: {', '.join(args.symbols)}")
    lines.append(f"Market: {getattr(args, 'market', 'futures')}")
    lines.append(f"Interval: {args.interval}")
    lines.append(f"Start: {args.start}")
    lines.append(f"End: {args.end}")
    lines.append("")
    lines.append("## Parameters")
    lines.append("")
    params = {
        "pivot_depth": args.pivot_depth,
        "atr_period": args.atr_period,
        "min_swing_atr": args.min_swing_atr,
        "min_wave_atr": args.min_wave_atr,
        "break_buffer_atr": args.break_buffer_atr,
        "stop_buffer_atr": args.stop_buffer_atr,
        "entry_rsi_margin": getattr(args, "entry_rsi_margin", None),
        "entry_volume_ratio": getattr(args, "entry_volume_ratio", 0.0),
        "entry_wave_volume_ratio": getattr(args, "entry_wave_volume_ratio", 0.0),
        "retracement": args.retracement,
        "target_extension": args.target_extension,
        "target_mode": getattr(args, "target_mode", "fib_extension"),
        "swing_reference": getattr(args, "swing_reference", "reflex"),
        "tp1_offset": getattr(args, "tp1_offset", 200.0),
        "tp2_offset": getattr(args, "tp2_offset", 300.0),
        "tp1_percent": getattr(args, "tp1_percent", 0.005),
        "tp2_percent": getattr(args, "tp2_percent", 0.003),
        "tp1_extension": getattr(args, "tp1_extension", 0.25),
        "tp1_fraction": getattr(args, "tp1_fraction", None),
        "breakeven_after_tp1": getattr(args, "breakeven_after_tp1", False),
        "trade_sides": getattr(args, "trade_sides", "auto"),
        "expiry_bars": args.expiry_bars,
        "max_hold_bars": args.max_hold_bars,
        "fee_rate": args.fee_rate,
        "slippage_rate": args.slippage_rate,
        "include_funding": args.include_funding,
    }
    for key, value in params.items():
        lines.append(f"- {key}: `{value}`")
    lines.append("")
    lines.append("## Overall")
    lines.append("")
    overall = summarize(trades)
    for key, value in overall.items():
        if isinstance(value, float):
            lines.append(f"- {key}: `{value:.4f}`")
        else:
            lines.append(f"- {key}: `{value}`")

    if not trades.empty:
        lines.append("")
        lines.append("## By Symbol")
        lines.append("")
        for symbol, group in trades.groupby("symbol"):
            stats = summarize(group)
            stat_text = ", ".join(
                f"{key}={value:.4f}" if isinstance(value, float) else f"{key}={value}"
                for key, value in stats.items()
            )
            lines.append(f"- {symbol}: {stat_text}")

        lines.append("")
        lines.append("## By Direction")
        lines.append("")
        for direction, group in trades.groupby("direction"):
            stats = summarize(group)
            stat_text = ", ".join(
                f"{key}={value:.4f}" if isinstance(value, float) else f"{key}={value}"
                for key, value in stats.items()
            )
            lines.append(f"- {direction}: {stat_text}")

    lines.append("")
    lines.append("## Interpretation")
    lines.append("")
    lines.append(
        "This is not a full discretionary Elliott Wave backtest. It is a mechanical "
        "test of the main Wave 2 pullback idea using confirmed fractal swings, "
        "reflex-point breakout logic, Fibonacci pullback entry, structural stop, "
        "and either a Fibonacci extension target or the optional swing-offset TP1/TP2 mode."
    )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backtest Elliott Wave Setup A proxy on Binance USD-M futures.")
    parser.add_argument("--symbols", nargs="+", default=["BTCUSDT", "ETHUSDT"])
    parser.add_argument("--market", choices=["futures", "spot"], default="futures")
    parser.add_argument("--interval", default="1h", choices=sorted(INTERVAL_MS))
    parser.add_argument("--start", default="2024-01-01T00:00:00Z")
    parser.add_argument("--end", default="2026-05-14T00:00:00Z")
    parser.add_argument("--data-dir", default="backtest_data")
    parser.add_argument("--output-dir", default="backtest_results")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--no-checkpoint", action="store_true")
    parser.add_argument("--include-funding", action="store_true")
    parser.add_argument("--trade-sides", choices=["auto", "both", "long", "short"], default="auto")

    parser.add_argument("--pivot-depth", type=int, default=8)
    parser.add_argument("--atr-period", type=int, default=14)
    parser.add_argument("--min-swing-atr", type=float, default=0.75)
    parser.add_argument("--min-wave-atr", type=float, default=1.50)
    parser.add_argument("--break-buffer-atr", type=float, default=0.25)
    parser.add_argument("--stop-buffer-atr", type=float, default=0.10)
    parser.add_argument("--entry-rsi-margin", type=float, default=None)
    parser.add_argument("--entry-volume-ratio", type=float, default=0.0)
    parser.add_argument("--entry-wave-volume-ratio", type=float, default=0.0)
    parser.add_argument("--retracement", type=float, default=0.707)
    parser.add_argument("--target-extension", type=float, default=1.618)
    parser.add_argument(
        "--target-mode",
        choices=["fib_extension", "swing_offset", "swing_near", "swing_percent_near", "partial_extension_runner"],
        default="fib_extension",
    )
    parser.add_argument("--swing-reference", choices=["reflex", "wave1"], default="reflex")
    parser.add_argument("--tp1-offset", type=float, default=200.0)
    parser.add_argument("--tp2-offset", type=float, default=300.0)
    parser.add_argument("--tp1-percent", type=float, default=0.005)
    parser.add_argument("--tp2-percent", type=float, default=0.003)
    parser.add_argument("--tp1-extension", type=float, default=0.25)
    parser.add_argument("--tp1-fraction", type=float, default=None)
    parser.add_argument("--breakeven-after-tp1", action="store_true")
    parser.add_argument("--expiry-bars", type=int, default=48)
    parser.add_argument("--max-hold-bars", type=int, default=168)
    parser.add_argument("--fee-rate", type=float, default=0.0004)
    parser.add_argument("--slippage-rate", type=float, default=0.0002)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.interval not in INTERVAL_MS:
        print(f"Unsupported interval: {args.interval}", file=sys.stderr)
        return 2

    start_ms = utc_ms(args.start)
    end_ms = utc_ms(args.end)
    data_dir = Path(args.data_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    all_trades: list[pd.DataFrame] = []
    for symbol in args.symbols:
        print(f"Fetching/loading {args.market} {symbol} {args.interval} klines...")
        klines = load_or_fetch_klines(
            symbol,
            args.interval,
            start_ms,
            end_ms,
            data_dir,
            args.refresh,
            args.market,
            checkpoint=not args.no_checkpoint,
        )
        if klines.empty:
            print(f"No kline data for {symbol}; skipping.", file=sys.stderr)
            continue
        funding = pd.DataFrame(columns=["fundingTime", "fundingRate", "markPrice"])
        if args.include_funding and args.market == "futures":
            print(f"Fetching/loading {symbol} funding...")
            funding = load_or_fetch_funding(symbol, start_ms, end_ms, data_dir, args.refresh)
        elif args.include_funding and args.market == "spot":
            print("Spot market has no perpetual funding; ignoring --include-funding.")
        trades = simulate_symbol(symbol, klines, funding, args)
        all_trades.append(trades)
        print(f"{symbol}: {len(trades)} trades")

    if all_trades:
        combined = pd.concat(all_trades, ignore_index=True)
    else:
        combined = pd.DataFrame()

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    trades_path = output_dir / f"setup_a_trades_{stamp}.csv"
    summary_path = output_dir / f"setup_a_summary_{stamp}.md"
    combined.to_csv(trades_path, index=False, quoting=csv.QUOTE_MINIMAL)
    write_summary(summary_path, args, combined)

    print(f"Trades written to: {trades_path}")
    print(f"Summary written to: {summary_path}")
    print(json.dumps(summarize(combined), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
