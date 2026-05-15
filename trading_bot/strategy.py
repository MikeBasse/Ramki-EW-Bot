from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd

from backtest_elliott_setup_a import (
    add_atr,
    add_entry_confirmation_indicators,
    alternating_pivots,
    build_candidates,
    ms_to_iso,
)
from trading_bot.config import StrategySettings


@dataclass(frozen=True)
class StrategySignal:
    signal_id: str
    symbol: str
    direction: str
    entry: float
    stop: float
    tp1: float
    tp2: float
    tp1_fraction: float
    wave0_time: str
    wave1_time: str
    order_start_time: str
    order_start_open_time: int
    expiry_open_time: int
    max_hold_bars: int
    wave1_length: float
    retracement: float
    target_extension: float
    rsi_margin_at_reflex: float
    volume_ratio_at_reflex: float
    source: str = "A_WAVE2_INTO_WAVE3_PROXY"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def prepare_strategy_frame(df: pd.DataFrame, settings: StrategySettings) -> pd.DataFrame:
    prepared = df.copy().reset_index(drop=True)
    prepared = add_atr(prepared, settings.atr_period)
    prepared = add_entry_confirmation_indicators(prepared)
    return prepared


def find_active_signals(symbol: str, df: pd.DataFrame, settings: StrategySettings) -> list[StrategySignal]:
    if df.empty or len(df) < max(80, settings.pivot_depth * 5):
        return []

    prepared = prepare_strategy_frame(df, settings)
    pivots = alternating_pivots(prepared, settings.pivot_depth, settings.min_swing_atr)
    candidates = build_candidates(
        symbol=symbol,
        df=prepared,
        pivots=pivots,
        retracement=settings.wave2_retracement,
        target_extension=settings.runner_target_extension,
        target_mode=settings.target_mode,
        swing_reference="wave1",
        tp1_offset=0.0,
        tp2_offset=0.0,
        tp1_percent=0.0,
        tp2_percent=0.0,
        tp1_extension=settings.tp1_extension,
        min_wave_atr=settings.min_wave_atr,
        break_buffer_atr=settings.break_buffer_atr,
        stop_buffer_atr=settings.stop_buffer_atr,
        entry_rsi_margin=settings.entry_rsi_margin_minimum,
        entry_volume_ratio=settings.entry_volume_ratio_minimum,
        entry_wave_volume_ratio=settings.entry_wave_volume_ratio_minimum,
    )

    latest_index = len(prepared) - 1
    active: list[StrategySignal] = []
    for candidate in candidates:
        if candidate.direction not in settings.allowed_sides:
            continue
        age = latest_index - candidate.order_start_index
        if age < 0 or age > settings.entry_expiry_bars:
            continue
        if not _candidate_still_pending(candidate, prepared, latest_index):
            continue
        active.append(_candidate_to_signal(candidate, prepared, settings))
    return active


def _candidate_still_pending(candidate: Any, df: pd.DataFrame, latest_index: int) -> bool:
    window = df.iloc[candidate.order_start_index : latest_index + 1]
    if window.empty:
        return False
    if candidate.direction == "LONG":
        for _, candle in window.iterrows():
            if float(candle["low"]) <= float(candidate.stop):
                return False
            if float(candle["low"]) <= float(candidate.entry):
                return False
    else:
        for _, candle in window.iterrows():
            if float(candle["high"]) >= float(candidate.stop):
                return False
            if float(candle["high"]) >= float(candidate.entry):
                return False
    return True


def _candidate_to_signal(candidate: Any, df: pd.DataFrame, settings: StrategySettings) -> StrategySignal:
    order_start = int(df["open_time"].iloc[candidate.order_start_index])
    expiry_index = min(len(df) - 1, candidate.order_start_index + settings.entry_expiry_bars)
    expiry_open_time = int(df["open_time"].iloc[expiry_index])
    wave1_open_time = int(df["open_time"].iloc[candidate.wave1_index])
    signal_key = "|".join(
        [
            candidate.symbol,
            candidate.direction,
            str(int(df["open_time"].iloc[candidate.wave0_index])),
            str(wave1_open_time),
            f"{candidate.entry:.8f}",
            f"{candidate.stop:.8f}",
        ]
    )
    signal_id = hashlib.sha1(signal_key.encode("utf-8")).hexdigest()[:16]
    return StrategySignal(
        signal_id=signal_id,
        symbol=candidate.symbol,
        direction=candidate.direction,
        entry=float(candidate.entry),
        stop=float(candidate.stop),
        tp1=float(candidate.target1),
        tp2=float(candidate.target2),
        tp1_fraction=float(settings.tp1_fraction),
        wave0_time=ms_to_iso(int(df["open_time"].iloc[candidate.wave0_index])),
        wave1_time=ms_to_iso(wave1_open_time),
        order_start_time=ms_to_iso(order_start),
        order_start_open_time=order_start,
        expiry_open_time=expiry_open_time,
        max_hold_bars=int(settings.max_hold_bars),
        wave1_length=float(candidate.wave1_length),
        retracement=float(candidate.retracement),
        target_extension=float(candidate.target_extension),
        rsi_margin_at_reflex=float(df["rsi_margin"].iloc[candidate.wave1_index]),
        volume_ratio_at_reflex=float(df["volume_ratio"].iloc[candidate.wave1_index]),
    )
