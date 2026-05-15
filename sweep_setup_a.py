from __future__ import annotations

import argparse
import datetime as dt
import itertools
from pathlib import Path

import pandas as pd

import backtest_elliott_setup_a as bt


def parse_float_list(value: str) -> list[float]:
    return [float(item.strip()) for item in value.split(",") if item.strip()]


def parse_int_list(value: str) -> list[int]:
    return [int(item.strip()) for item in value.split(",") if item.strip()]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sweep parameters for the Elliott Setup A proxy.")
    parser.add_argument("--symbols", nargs="+", default=["BTCUSDT", "ETHUSDT"])
    parser.add_argument("--market", choices=["futures", "spot"], default="futures")
    parser.add_argument("--interval", default="1h", choices=sorted(bt.INTERVAL_MS))
    parser.add_argument("--start", default="2024-01-01T00:00:00Z")
    parser.add_argument("--end", default="2026-05-14T00:00:00Z")
    parser.add_argument("--data-dir", default="backtest_data")
    parser.add_argument("--output-dir", default="backtest_results")
    parser.add_argument("--include-funding", action="store_true")
    parser.add_argument("--trade-sides", choices=["auto", "both", "long", "short"], default="auto")
    parser.add_argument("--top", type=int, default=25)

    parser.add_argument("--pivot-depths", default="8,6,10")
    parser.add_argument("--min-swing-atrs", default="0.5,0.75,1.0")
    parser.add_argument("--min-wave-atrs", default="1.0,1.5,2.0,2.5")
    parser.add_argument("--break-buffer-atrs", default="0.25,0.1")
    parser.add_argument("--retracements", default="0.707,0.618,0.5")
    parser.add_argument("--target-extensions", default="1.618,1.236,1.0")
    parser.add_argument("--expiry-bars-list", default="48,72")
    parser.add_argument("--max-hold-bars-list", default="72,168")

    parser.add_argument("--atr-period", type=int, default=14)
    parser.add_argument("--stop-buffer-atr", type=float, default=0.10)
    parser.add_argument("--fee-rate", type=float, default=0.0004)
    parser.add_argument("--slippage-rate", type=float, default=0.0002)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    start_ms = bt.utc_ms(args.start)
    end_ms = bt.utc_ms(args.end)
    data_dir = Path(args.data_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    market_data: dict[str, tuple[pd.DataFrame, pd.DataFrame]] = {}
    for symbol in args.symbols:
        print(f"Loading {symbol} cached data...")
        klines = bt.load_or_fetch_klines(symbol, args.interval, start_ms, end_ms, data_dir, refresh=False, market=args.market)
        funding = pd.DataFrame(columns=["fundingTime", "fundingRate", "markPrice"])
        if args.include_funding and args.market == "futures":
            funding = bt.load_or_fetch_funding(symbol, start_ms, end_ms, data_dir, refresh=False)
        market_data[symbol] = (klines, funding)

    grid = itertools.product(
        parse_int_list(args.pivot_depths),
        parse_float_list(args.min_swing_atrs),
        parse_float_list(args.min_wave_atrs),
        parse_float_list(args.break_buffer_atrs),
        parse_float_list(args.retracements),
        parse_float_list(args.target_extensions),
        parse_int_list(args.expiry_bars_list),
        parse_int_list(args.max_hold_bars_list),
    )

    rows: list[dict[str, object]] = []
    for number, params in enumerate(grid, start=1):
        (
            pivot_depth,
            min_swing_atr,
            min_wave_atr,
            break_buffer_atr,
            retracement,
            target_extension,
            expiry_bars,
            max_hold_bars,
        ) = params
        run_args = argparse.Namespace(
            pivot_depth=pivot_depth,
            atr_period=args.atr_period,
            min_swing_atr=min_swing_atr,
            min_wave_atr=min_wave_atr,
            break_buffer_atr=break_buffer_atr,
            stop_buffer_atr=args.stop_buffer_atr,
            retracement=retracement,
            target_extension=target_extension,
            expiry_bars=expiry_bars,
            max_hold_bars=max_hold_bars,
            fee_rate=args.fee_rate,
            slippage_rate=args.slippage_rate,
            market=args.market,
            trade_sides=args.trade_sides,
        )

        parts: list[pd.DataFrame] = []
        for symbol, (klines, funding) in market_data.items():
            trades = bt.simulate_symbol(symbol, klines, funding, run_args)
            parts.append(trades)
        trades_all = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        summary = bt.summarize(trades_all)
        rows.append(
            {
                "run": number,
                "pivot_depth": pivot_depth,
                "min_swing_atr": min_swing_atr,
                "min_wave_atr": min_wave_atr,
                "break_buffer_atr": break_buffer_atr,
                "retracement": retracement,
                "target_extension": target_extension,
                "expiry_bars": expiry_bars,
                "max_hold_bars": max_hold_bars,
                **summary,
            }
        )
        if number % 50 == 0:
            print(f"Completed {number} runs...")

    results = pd.DataFrame(rows)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    all_path = output_dir / f"setup_a_sweep_all_{stamp}.csv"
    top_path = output_dir / f"setup_a_sweep_top_{stamp}.csv"
    results.to_csv(all_path, index=False)

    ranked = results[results["trades"] >= 30].sort_values(
        ["expectancy_r", "profit_factor", "total_net_r"],
        ascending=[False, False, False],
    )
    ranked.head(args.top).to_csv(top_path, index=False)

    print(f"All sweep results written to: {all_path}")
    print(f"Top sweep results written to: {top_path}")
    if ranked.empty:
        print("No ranked result had at least 30 trades.")
    else:
        print(ranked.head(args.top).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
