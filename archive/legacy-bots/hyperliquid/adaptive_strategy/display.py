from datetime import datetime, timezone, timedelta
from tabulate import tabulate

PKT = timezone(timedelta(hours=5))  # Pakistan Standard Time (UTC+5)

# ANSI colors
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
MAGENTA = "\033[95m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"


def colorize_signal(signal):
    if signal == "LONG":
        return f"{GREEN}{BOLD}{signal}{RESET}"
    elif signal == "SHORT":
        return f"{RED}{BOLD}{signal}{RESET}"
    return f"{YELLOW}{signal}{RESET}"


def colorize_regime(regime):
    if regime == "TRENDING":
        return f"{MAGENTA}{regime}{RESET}"
    return f"{CYAN}{regime}{RESET}"


def format_price(price):
    if price is None:
        return "N/A"
    return f"{price:.2f}"


def format_adx(adx):
    if adx is None:
        return "N/A"
    if adx >= 25:
        return f"{MAGENTA}{adx:.1f}{RESET}"
    return f"{adx:.1f}"


def format_strength(strength):
    if strength == 0:
        return f"{DIM}-{RESET}"
    if strength >= 70:
        return f"{GREEN}{BOLD}{strength}%{RESET}"
    elif strength >= 40:
        return f"{YELLOW}{strength}%{RESET}"
    return f"{strength}%"


def display_adaptive_signals(results, symbol):
    """Display regime-adaptive signal analysis in a formatted table."""
    now_utc = datetime.now(timezone.utc)
    now_pkt = now_utc.astimezone(PKT)

    print(f"\n{BOLD}{CYAN}{'=' * 80}")
    print(f"  Multi-Regime Adaptive Strategy - ZEC/USDT")
    print(f"  Symbol: {symbol}")
    print(f"  UTC: {now_utc.strftime('%Y-%m-%d %H:%M:%S')}  |  "
          f"PKT: {now_pkt.strftime('%Y-%m-%d %I:%M:%S %p')} (UTC+5)")
    print(f"{'=' * 80}{RESET}\n")

    rows = []
    for tf, data in results.items():
        rows.append([
            tf,
            colorize_regime(data["regime"]),
            format_adx(data["adx"]),
            colorize_signal(data["signal"]),
            format_strength(data["strength"]),
            format_price(data["close"]),
            format_price(data["stop_loss"]),
            data["reason"][:50],
        ])

    headers = ["TF", "Regime", "ADX", "Signal", "Strength",
               "Price", "Stop Loss", "Reason"]
    print(tabulate(rows, headers=headers, tablefmt="rounded_grid",
                   stralign="center"))

    # Summary
    print(f"\n{BOLD}Signal Summary:{RESET}")
    for tf, data in results.items():
        print(f"  {tf:>3s}: [{data['regime']}] {data['reason']}")
    print()


def display_regime_details(results, symbol):
    """Display per-timeframe indicator breakdown."""
    print(f"{BOLD}{CYAN}Indicator Details - {symbol}{RESET}")
    print(f"{CYAN}{'-' * 80}{RESET}\n")

    for tf, data in results.items():
        ind = data.get("indicators", {})
        regime = data["regime"]

        print(f"  {BOLD}{tf}{RESET} ({colorize_regime(regime)}, "
              f"ADX: {format_adx(data['adx'])}):")

        if regime == "TRENDING":
            ema_8 = ind.get("ema_8")
            ema_21 = ind.get("ema_21")
            ema_55 = ind.get("ema_55")
            macd = ind.get("macd_diff")
            st = ind.get("supertrend")
            print(f"    EMA8: {format_price(ema_8)}  "
                  f"EMA21: {format_price(ema_21)}  "
                  f"EMA55: {format_price(ema_55)}")
            print(f"    MACD Hist: {macd:.4f}" if macd else "    MACD: N/A")
            print(f"    Supertrend: {format_price(st)}")
        else:
            rsi = ind.get("rsi")
            bb_up = ind.get("bb_upper")
            bb_lo = ind.get("bb_lower")
            print(f"    BB Upper: {format_price(bb_up)}  "
                  f"BB Lower: {format_price(bb_lo)}")
            if rsi is not None:
                color = GREEN if rsi < 30 else RED if rsi > 70 else ""
                reset = RESET if color else ""
                print(f"    RSI: {color}{rsi:.1f}{reset}")
            else:
                print(f"    RSI: N/A")

        atr = ind.get("atr")
        vr = ind.get("volume_ratio")
        print(f"    ATR: {format_price(atr)}  "
              f"Vol Ratio: {vr:.2f}x" if vr else f"    ATR: {format_price(atr)}")
        print()


def display_historical_signals(all_signals, symbol):
    """Display historical candles where signals fired, with regime column."""
    print(f"{BOLD}{CYAN}Historical Signals - {symbol}{RESET}")
    print(f"{CYAN}{'-' * 80}{RESET}\n")

    if not all_signals:
        print(f"  {YELLOW}No historical signals found in recent data.{RESET}\n")
        return

    longs = [s for s in all_signals if s["signal"] == "LONG"]
    shorts = [s for s in all_signals if s["signal"] == "SHORT"]
    print(f"  Total signals: {len(all_signals)}  "
          f"({GREEN}LONG: {len(longs)}{RESET} | "
          f"{RED}SHORT: {len(shorts)}{RESET})\n")

    rows = []
    for s in all_signals:
        utc_time = s["time"]
        if hasattr(utc_time, 'tzinfo') and utc_time.tzinfo is None:
            utc_time = utc_time.tz_localize(timezone.utc)
        pkt_time = utc_time.astimezone(PKT)
        rows.append([
            s["timeframe"],
            utc_time.strftime("%Y-%m-%d %H:%M"),
            pkt_time.strftime("%m-%d %I:%M %p"),
            colorize_regime(s["regime"]),
            colorize_signal(s["signal"]),
            f"{s['strength']}%",
            format_price(s["close"]),
            f"{s['adx']:.1f}" if s.get("adx") else "N/A",
        ])

    headers = ["TF", "UTC Time", "PKT Time", "Regime", "Signal",
               "Str", "Price", "ADX"]
    print(tabulate(rows, headers=headers, tablefmt="rounded_grid",
                   stralign="center"))
    print()


def display_backtest_results(result, symbol, timeframe):
    """Display backtest performance summary and trade log."""
    now_utc = datetime.now(timezone.utc)
    now_pkt = now_utc.astimezone(PKT)

    print(f"\n{BOLD}{CYAN}{'=' * 80}")
    print(f"  Backtest Results - {symbol} ({timeframe})")
    print(f"  Period: {result['start_date']} to {result['end_date']}")
    print(f"  Generated: {now_utc.strftime('%Y-%m-%d %H:%M')} UTC / "
          f"{now_pkt.strftime('%I:%M %p')} PKT")
    print(f"{'=' * 80}{RESET}\n")

    stats = result["stats"]

    # Performance summary
    pnl_color = GREEN if stats["total_pnl"] >= 0 else RED
    print(f"  {BOLD}Performance Summary:{RESET}")
    print(f"    Initial Capital:  ${stats['initial_capital']:,.2f}")
    print(f"    Final Capital:    ${stats['final_capital']:,.2f}")
    print(f"    Total PnL:        {pnl_color}"
          f"${stats['total_pnl']:+,.2f} "
          f"({stats['total_return_pct']:+.2f}%){RESET}")
    print(f"    Max Drawdown:     {RED}{stats['max_drawdown_pct']:.2f}%{RESET}")
    print()

    # Trade statistics
    print(f"  {BOLD}Trade Statistics:{RESET}")
    print(f"    Total Trades:     {stats['total_trades']}")
    print(f"    Win Rate:         {stats['win_rate']:.1f}%")
    print(f"    Avg Win:          {GREEN}${stats['avg_win']:+,.2f}{RESET}")
    print(f"    Avg Loss:         {RED}${stats['avg_loss']:+,.2f}{RESET}")
    print(f"    Profit Factor:    {stats['profit_factor']:.2f}")
    print(f"    Sharpe Ratio:     {stats['sharpe_ratio']:.2f}")
    print()

    # Regime breakdown
    if "regime_breakdown" in stats:
        print(f"  {BOLD}Regime Breakdown:{RESET}")
        for regime, rdata in stats["regime_breakdown"].items():
            print(f"    {regime}: {rdata['trades']} trades, "
                  f"win rate {rdata['win_rate']:.1f}%")
        print()

    # Trade log (last 20)
    trades = result.get("trades", [])
    if trades:
        print(f"  {BOLD}Recent Trades (last 20):{RESET}\n")
        recent = trades[-20:]
        rows = []
        for t in recent:
            pnl_c = GREEN if t["pnl"] >= 0 else RED
            rows.append([
                t["entry_time"].strftime("%m-%d %H:%M") if hasattr(
                    t["entry_time"], "strftime") else str(t["entry_time"]),
                colorize_signal(t["direction"]),
                colorize_regime(t["regime"]),
                format_price(t["entry_price"]),
                format_price(t["exit_price"]),
                f"{pnl_c}${t['pnl']:+.2f}{RESET}",
                t["exit_reason"],
            ])

        headers = ["Entry", "Dir", "Regime", "Entry$", "Exit$",
                   "PnL", "Exit Reason"]
        print(tabulate(rows, headers=headers, tablefmt="rounded_grid",
                       stralign="center"))
        print()
