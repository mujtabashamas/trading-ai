from datetime import datetime, timezone, timedelta
from tabulate import tabulate

PKT = timezone(timedelta(hours=5))  # Pakistan Standard Time (UTC+5)

# ANSI colors
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def colorize_signal(signal):
    if signal == "LONG":
        return f"{GREEN}{BOLD}{signal}{RESET}"
    elif signal == "SHORT":
        return f"{RED}{BOLD}{signal}{RESET}"
    return f"{YELLOW}{signal}{RESET}"


def format_price(price):
    if price is None:
        return "N/A"
    return f"{price:.2f}"


def format_rsi(rsi):
    if rsi is None:
        return "N/A"
    if rsi < 30:
        return f"{GREEN}{rsi:.1f}{RESET}"
    elif rsi > 70:
        return f"{RED}{rsi:.1f}{RESET}"
    return f"{rsi:.1f}"


def display_signals(results, symbol):
    """Display signal analysis results in a formatted table."""
    now_utc = datetime.now(timezone.utc)
    now_pkt = now_utc.astimezone(PKT)

    print(f"\n{BOLD}{CYAN}{'=' * 70}")
    print(f"  ZEC Trading Signal Analyzer - Bollinger Bands + RSI (Hyperliquid)")
    print(f"  Symbol: {symbol}")
    print(f"  UTC: {now_utc.strftime('%Y-%m-%d %H:%M:%S')}  |  "
          f"PKT: {now_pkt.strftime('%Y-%m-%d %I:%M:%S %p')} (UTC+5)")
    print(f"{'=' * 70}{RESET}\n")

    rows = []
    for tf, data in results.items():
        rows.append([
            tf,
            colorize_signal(data["signal"]),
            f"{data['strength']}%" if data["strength"] else "-",
            format_price(data["close"]),
            format_rsi(data["rsi"]),
            format_price(data["bb_lower"]),
            format_price(data["bb_middle"]),
            format_price(data["bb_upper"]),
        ])

    headers = ["Timeframe", "Signal", "Strength", "Price", "RSI",
               "BB Lower", "BB Mid", "BB Upper"]
    print(tabulate(rows, headers=headers, tablefmt="rounded_grid",
                   stralign="center"))

    # Summary
    print(f"\n{BOLD}Signal Summary:{RESET}")
    for tf, data in results.items():
        print(f"  {tf:>3s}: {data['reason']}")
    print()


def display_historical_signals(all_signals, symbol):
    """Display historical candles where LONG/SHORT signals fired."""
    print(f"{BOLD}{CYAN}Historical Signals - {symbol}{RESET}")
    print(f"{CYAN}{'-' * 70}{RESET}\n")

    if not all_signals:
        print(f"  {YELLOW}No historical LONG/SHORT signals found in recent data.{RESET}\n")
        return

    longs = [s for s in all_signals if s["signal"] == "LONG"]
    shorts = [s for s in all_signals if s["signal"] == "SHORT"]
    print(f"  Total signals found: {len(all_signals)}  "
          f"({GREEN}LONG: {len(longs)}{RESET} | {RED}SHORT: {len(shorts)}{RESET})\n")

    rows = []
    for s in all_signals:
        utc_time = s["time"]
        if utc_time.tzinfo is None:
            utc_time = utc_time.tz_localize(timezone.utc)
        pkt_time = utc_time.astimezone(PKT)
        rows.append([
            s["timeframe"],
            utc_time.strftime("%Y-%m-%d %H:%M"),
            pkt_time.strftime("%m-%d %I:%M %p"),
            colorize_signal(s["signal"]),
            f"{s['strength']}%",
            format_price(s["close"]),
            format_rsi(s["rsi"]),
            format_price(s["bb_lower"]),
            format_price(s["bb_upper"]),
        ])

    headers = ["TF", "UTC Time", "PKT Time", "Signal", "Str",
               "Price", "RSI", "BB Low", "BB Up"]
    print(tabulate(rows, headers=headers, tablefmt="rounded_grid",
                   stralign="center"))
    print()
