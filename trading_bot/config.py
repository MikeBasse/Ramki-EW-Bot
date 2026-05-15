from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class StrategySettings:
    pivot_depth: int = 8
    atr_period: int = 14
    min_swing_atr: float = 0.75
    min_wave_atr: float = 1.5
    break_buffer_atr: float = 0.25
    stop_buffer_atr: float = 0.1
    wave2_retracement: float = 0.707
    entry_rsi_margin_minimum: float = 0.0
    entry_volume_ratio_minimum: float = 1.0
    entry_wave_volume_ratio_minimum: float = 0.0
    target_mode: str = "partial_extension_runner"
    tp1_extension: float = 0.25
    tp1_fraction: float = 0.5
    breakeven_after_tp1: bool = True
    runner_target_extension: float = 1.618
    entry_expiry_bars: int = 48
    max_hold_bars: int = 168
    allowed_sides: list[str] = field(default_factory=lambda: ["LONG", "SHORT"])


@dataclass(frozen=True)
class RiskSettings:
    paper_starting_equity_usdt: float = 1000.0
    live_account_cap_usdt: float = 100.0
    risk_per_trade_pct: float = 0.0025
    max_notional_pct: float = 0.50
    max_risk_overshoot_pct: float = 0.25
    max_active_live_signals: int = 1
    fee_rate: float = 0.0004
    slippage_rate: float = 0.0002


@dataclass(frozen=True)
class LiveSettings:
    enable_live_order_execution: bool = False
    require_manual_live_acknowledgement: str = "PAPER_ONLY"
    api_key_env: str = "BINANCE_API_KEY"
    api_secret_env: str = "BINANCE_API_SECRET"
    leverage: int = 2
    margin_type: str = "ISOLATED"
    working_type: str = "MARK_PRICE"
    price_protect: bool = False
    configure_margin_and_leverage: bool = True


@dataclass(frozen=True)
class BotConfig:
    mode: str = "paper"
    market: str = "futures"
    interval: str = "1h"
    symbols: list[str] = field(default_factory=lambda: ["BTCUSDT", "ETHUSDT"])
    data_source: str = "cache"
    data_dir: Path = Path("backtest_data")
    state_dir: Path = Path("bot_state")
    lookback_candles: int = 800
    use_closed_candles_only: bool = True
    poll_seconds: int = 60
    strategy: StrategySettings = field(default_factory=StrategySettings)
    risk: RiskSettings = field(default_factory=RiskSettings)
    live: LiveSettings = field(default_factory=LiveSettings)

    @classmethod
    def from_file(cls, path: str | Path) -> "BotConfig":
        config_path = Path(path)
        with config_path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
        return cls.from_dict(raw, base_dir=config_path.parent)

    @classmethod
    def from_dict(cls, raw: dict[str, Any], base_dir: Path | None = None) -> "BotConfig":
        base_dir = base_dir or Path.cwd()
        strategy = StrategySettings(**raw.get("strategy", {}))
        risk = RiskSettings(**raw.get("risk", {}))
        live = LiveSettings(**raw.get("live", {}))
        data_dir = _resolve_path(raw.get("data_dir", "backtest_data"), base_dir)
        state_dir = _resolve_path(raw.get("state_dir", "bot_state"), base_dir)
        return cls(
            mode=raw.get("mode", "paper"),
            market=raw.get("market", "futures"),
            interval=raw.get("interval", "1h"),
            symbols=list(raw.get("symbols", ["BTCUSDT", "ETHUSDT"])),
            data_source=raw.get("data_source", "cache"),
            data_dir=data_dir,
            state_dir=state_dir,
            lookback_candles=int(raw.get("lookback_candles", 800)),
            use_closed_candles_only=bool(raw.get("use_closed_candles_only", True)),
            poll_seconds=int(raw.get("poll_seconds", 60)),
            strategy=strategy,
            risk=risk,
            live=live,
        )


def _resolve_path(value: str | Path, base_dir: Path) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return (base_dir / path).resolve()
