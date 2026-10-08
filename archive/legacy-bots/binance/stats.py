#!/usr/bin/env python3
"""Analytics and summary for signal bot and paper traders.

Usage:
    python3 stats.py                    # All bots
    python3 stats.py bot                # Signal bot only
    python3 stats.py paper              # All paper traders
    python3 stats.py 1h                 # Paper trader for 1h only
    python3 stats.py --log-dir logs/    # Custom log directory
"""

import argparse
import csv
import glob
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone


# ── Formatting helpers ──────────────────────────────────────────────────────

C_GREEN = "\033[92m"
C_RED = "\033[91m"
C_YELLOW = "\033[93m"
C_CYAN = "\033[96m"
C_DIM = "\033[2m"
C_BOLD = "\033[1m"
C_RESET = "\033[0m"


def _pnl(val):
    color = C_GREEN if val >= 0 else C_RED
    return f"{color}${val:+,.2f}{C_RESET}"


def _pct(val):
    color = C_GREEN if val >= 50 else C_RED if val < 30 else C_YELLOW
    return f"{color}{val:.1f}%{C_RESET}"


def _header(text):
    return f"\n{C_BOLD}{'─' * 60}\n  {text}\n{'─' * 60}{C_RESET}"


def _sub(text):
    return f"\n  {C_CYAN}{C_BOLD}{text}{C_RESET}"


# ── Signal bot analytics ───────────────────────────────────────────────────

def analyze_signal_bot(log_dir):
    """Parse signal bot log files and produce analytics."""
    log_pattern = os.path.join(log_dir, "*_????-??-??.log")
    log_files = sorted(glob.glob(log_pattern))

    if not log_files:
        print(f"  {C_DIM}No signal bot logs found in {log_dir}/{C_RESET}")
        return

    signals = defaultdict(lambda: defaultdict(int))  # (coin, tf) -> {signal: count}
    regimes = defaultdict(int)
    total_entries = 0
    coins_seen = set()
    tfs_seen = set()
    dates_seen = set()

    for lf in log_files:
        fname = os.path.basename(lf)
        # Extract date from filename: COIN_YYYY-MM-DD.log
        parts = fname.rsplit("_", 1)
        if len(parts) == 2:
            dates_seen.add(parts[1].replace(".log", ""))

        with open(lf) as f:
            for line in f:
                total_entries += 1
                fields = {}
                for segment in line.split(" | "):
                    segment = segment.strip()
                    if "=" not in segment:
                        continue
                    # First segment may have "YYYY-MM-DD HH:MM:SS coin=X"
                    # Find the first key=value in the segment
                    eq_pos = segment.index("=")
                    # Walk back to find the key start (no spaces in keys)
                    key_start = eq_pos
                    while key_start > 0 and segment[key_start - 1] not in (" ", "\t"):
                        key_start -= 1
                    key = segment[key_start:eq_pos].strip()
                    val = segment[eq_pos + 1:].strip()
                    if key:
                        fields[key] = val

                coin = fields.get("coin", "?")
                tf = fields.get("tf", "?")
                sig = fields.get("signal", "?")
                regime = fields.get("regime", "?")

                coins_seen.add(coin)
                tfs_seen.add(tf)
                signals[(coin, tf)][sig] += 1
                regimes[regime] += 1

    # Print summary
    date_range = ""
    if dates_seen:
        d_sorted = sorted(dates_seen)
        if len(d_sorted) == 1:
            date_range = f"  Date: {d_sorted[0]}"
        else:
            date_range = f"  Range: {d_sorted[0]} → {d_sorted[-1]}"

    print(f"  Log files: {len(log_files)}")
    print(f"  Signal entries: {total_entries:,}")
    if date_range:
        print(date_range)
    print(f"  Coins: {', '.join(sorted(coins_seen))}")
    print(f"  Timeframes: {', '.join(sorted(tfs_seen))}")

    # Regime distribution
    print(_sub("Regime Distribution"))
    total_r = sum(regimes.values()) or 1
    for regime in ["TRENDING", "RANGING"]:
        count = regimes.get(regime, 0)
        pct = count / total_r * 100
        bar_len = int(pct / 2)
        bar = "█" * bar_len
        print(f"    {regime:10s}  {count:6,}  ({pct:5.1f}%)  {C_DIM}{bar}{C_RESET}")

    # Signal distribution per coin
    print(_sub("Signals per Coin"))
    coin_totals = defaultdict(lambda: {"LONG": 0, "SHORT": 0, "NEUTRAL": 0})
    for (coin, tf), sig_counts in signals.items():
        for sig, cnt in sig_counts.items():
            coin_totals[coin][sig] += cnt

    for coin in sorted(coin_totals):
        d = coin_totals[coin]
        total = sum(d.values()) or 1
        long_pct = d["LONG"] / total * 100
        short_pct = d["SHORT"] / total * 100
        neutral_pct = d["NEUTRAL"] / total * 100
        print(f"    {coin:5s}  "
              f"{C_GREEN}L:{d['LONG']:4d}{C_RESET}  "
              f"{C_RED}S:{d['SHORT']:4d}{C_RESET}  "
              f"{C_YELLOW}N:{d['NEUTRAL']:4d}{C_RESET}  "
              f"{C_DIM}({long_pct:.0f}%/{short_pct:.0f}%/{neutral_pct:.0f}%){C_RESET}")

    # Active signals per timeframe (most recent per coin/tf)
    print(_sub("Signal Counts by Timeframe"))
    tf_totals = defaultdict(lambda: {"LONG": 0, "SHORT": 0, "NEUTRAL": 0})
    for (coin, tf), sig_counts in signals.items():
        for sig, cnt in sig_counts.items():
            tf_totals[tf][sig] += cnt

    tf_order = ["1m", "5m", "15m", "30m", "1h", "4h", "1d"]
    for tf in tf_order:
        if tf not in tf_totals:
            continue
        d = tf_totals[tf]
        print(f"    {tf:4s}  "
              f"{C_GREEN}L:{d['LONG']:4d}{C_RESET}  "
              f"{C_RED}S:{d['SHORT']:4d}{C_RESET}  "
              f"{C_YELLOW}N:{d['NEUTRAL']:4d}{C_RESET}")


# ── Paper trader analytics ─────────────────────────────────────────────────

def analyze_paper_trader(state_file, label=None):
    """Analyze a single paper trader from its state JSON file."""
    if not os.path.exists(state_file):
        if label:
            print(f"  {C_DIM}{label}: no state file{C_RESET}")
        return None

    with open(state_file) as f:
        state = json.load(f)

    trades = state.get("trades", [])
    capital = state.get("capital", 0)
    initial = state.get("initial_capital", 10000)
    positions = state.get("positions", {})
    tf = state.get("timeframe", "?")
    started = state.get("started_at", "?")

    if label is None:
        label = f"Paper Trader ({tf})"

    total = len(trades)
    if total == 0 and not positions:
        print(f"  {C_DIM}{label}: no trades, no positions{C_RESET}")
        return {"label": label, "trades": 0, "pnl": 0, "wr": 0}

    wins = [t for t in trades if t.get("pnl", 0) > 0]
    losses = [t for t in trades if t.get("pnl", 0) <= 0]
    total_pnl = sum(t.get("pnl", 0) for t in trades)
    win_rate = len(wins) / total * 100 if total else 0
    avg_win = sum(t["pnl"] for t in wins) / len(wins) if wins else 0
    avg_loss = sum(t["pnl"] for t in losses) / len(losses) if losses else 0

    # By exit reason
    reasons = defaultdict(lambda: {"count": 0, "pnl": 0})
    for t in trades:
        r = t.get("exit_reason", "UNKNOWN")
        reasons[r]["count"] += 1
        reasons[r]["pnl"] += t.get("pnl", 0)

    # By coin
    by_coin = defaultdict(lambda: {"count": 0, "pnl": 0, "wins": 0})
    for t in trades:
        c = t.get("coin", "?")
        by_coin[c]["count"] += 1
        by_coin[c]["pnl"] += t.get("pnl", 0)
        if t.get("pnl", 0) > 0:
            by_coin[c]["wins"] += 1

    # By direction
    by_dir = defaultdict(lambda: {"count": 0, "pnl": 0, "wins": 0})
    for t in trades:
        d = t.get("direction", "?")
        by_dir[d]["count"] += 1
        by_dir[d]["pnl"] += t.get("pnl", 0)
        if t.get("pnl", 0) > 0:
            by_dir[d]["wins"] += 1

    # Print
    print(f"  Started: {started[:19] if len(started) > 19 else started}")
    print(f"  Capital: ${initial:,.2f} → ${capital:,.2f}  ({_pnl(capital - initial)})")
    print(f"  Trades: {total}  |  Win Rate: {_pct(win_rate)}  |  PnL: {_pnl(total_pnl)}")
    if wins or losses:
        print(f"  Avg Win: {_pnl(avg_win)}  |  Avg Loss: {_pnl(avg_loss)}")
        if avg_loss != 0:
            rr = abs(avg_win / avg_loss)
            print(f"  Reward/Risk: {rr:.2f}")

    # Open positions
    if positions:
        print(_sub("Open Positions"))
        for coin, pos in positions.items():
            direction = pos.get("direction", "?")
            entry = pos.get("entry_price", 0)
            stop = pos.get("stop_loss", 0)
            tp = pos.get("take_profit", 0)
            trail = " [trailing]" if pos.get("trailing_active") else ""
            print(f"    {coin} {direction} @ ${entry:,.2f}  "
                  f"SL=${stop:,.2f}  TP=${tp:,.2f}{trail}")

    # Exit reasons
    if reasons:
        print(_sub("Exit Reasons"))
        for r in ["TAKE_PROFIT", "STOP_LOSS", "SIGNAL_REVERSE", "REGIME_CHANGE"]:
            if r not in reasons:
                continue
            d = reasons[r]
            pct = d["count"] / total * 100 if total else 0
            print(f"    {r:18s}  {d['count']:3d}  ({pct:4.1f}%)  {_pnl(d['pnl'])}")

    # Per coin
    if len(by_coin) > 1:
        print(_sub("By Coin"))
        for c in sorted(by_coin):
            d = by_coin[c]
            wr = d["wins"] / d["count"] * 100 if d["count"] else 0
            print(f"    {c:5s}  {d['count']:3d} trades  WR: {_pct(wr)}  {_pnl(d['pnl'])}")

    # By direction
    if by_dir:
        print(_sub("By Direction"))
        for d_name in ["LONG", "SHORT"]:
            if d_name not in by_dir:
                continue
            d = by_dir[d_name]
            wr = d["wins"] / d["count"] * 100 if d["count"] else 0
            color = C_GREEN if d_name == "LONG" else C_RED
            print(f"    {color}{d_name:5s}{C_RESET}  {d['count']:3d} trades  "
                  f"WR: {_pct(wr)}  {_pnl(d['pnl'])}")

    return {"label": label, "trades": total, "pnl": total_pnl, "wr": win_rate}


def analyze_trades_csv(log_dir):
    """Analyze the combined trades CSV if it exists."""
    csv_path = os.path.join(log_dir, "paper_trades.csv")
    if not os.path.exists(csv_path):
        return

    trades = []
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            row["pnl"] = float(row.get("pnl", 0))
            trades.append(row)

    if not trades:
        return

    print(_sub(f"Trade Log ({len(trades)} trades)"))

    # Last 10 trades
    print(f"\n    {'Time':>11s}  {'Coin':5s} {'Dir':5s} {'Entry':>10s} {'Exit':>10s} "
          f"{'PnL':>10s}  {'Reason'}")
    print(f"    {'─' * 68}")
    for t in trades[-10:]:
        ts = t.get("exit_time", "")[:19]
        ts_short = ts[11:] if len(ts) >= 19 else ts
        pnl = t["pnl"]
        pnl_str = _pnl(pnl)
        print(f"    {ts_short:>11s}  {t.get('coin','?'):5s} {t.get('direction','?'):5s} "
              f"${float(t.get('entry_price',0)):>9,.2f} ${float(t.get('exit_price',0)):>9,.2f} "
              f"{pnl_str:>20s}  {t.get('exit_reason','?')}")


# ── Collector data analytics ──────────────────────────────────────────────

def analyze_collector_data(log_dir):
    """Analyze collector CSV files and show data summary + volatility snapshot."""
    pattern = os.path.join(log_dir, "data_*_????-??-??.csv")
    csv_files = sorted(glob.glob(pattern))

    if not csv_files:
        print(f"  {C_DIM}No collector data files found in {log_dir}/{C_RESET}")
        return

    # Group by timeframe
    tf_info = defaultdict(lambda: {
        "files": [], "rows": 0, "dates": set(),
        "atr_pcts": [], "bb_widths": [], "candle_ranges": [],
        "last_ts": "",
    })

    for fp in csv_files:
        fname = os.path.basename(fp)
        # data_ZEC_1m_2026-02-11.csv
        parts = fname.replace(".csv", "").split("_")
        if len(parts) < 4:
            continue
        coin = parts[1]
        tf = parts[2]
        date = parts[3]

        tf_info[tf]["files"].append(fp)
        tf_info[tf]["dates"].add(date)

        with open(fp) as f:
            reader = csv.DictReader(f)
            for row in reader:
                tf_info[tf]["rows"] += 1

                atr_pct = row.get("atr_pct", "")
                if atr_pct:
                    try:
                        tf_info[tf]["atr_pcts"].append(float(atr_pct))
                    except ValueError:
                        pass

                bb_width = row.get("bb_width_pct", "")
                if bb_width:
                    try:
                        tf_info[tf]["bb_widths"].append(float(bb_width))
                    except ValueError:
                        pass

                cr_pct = row.get("candle_range_pct", "")
                if cr_pct:
                    try:
                        tf_info[tf]["candle_ranges"].append(float(cr_pct))
                    except ValueError:
                        pass

                ts = row.get("timestamp", "")
                if ts > tf_info[tf]["last_ts"]:
                    tf_info[tf]["last_ts"] = ts

    # Summary table
    total_files = len(csv_files)
    total_rows = sum(d["rows"] for d in tf_info.values())
    all_dates = set()
    for d in tf_info.values():
        all_dates |= d["dates"]

    print(f"  Files: {total_files}  |  Total rows: {total_rows:,}")
    if all_dates:
        d_sorted = sorted(all_dates)
        if len(d_sorted) == 1:
            print(f"  Date: {d_sorted[0]}")
        else:
            print(f"  Range: {d_sorted[0]} -> {d_sorted[-1]}  ({len(d_sorted)} days)")

    # Per-timeframe breakdown
    print(_sub("Data per Timeframe"))
    tf_order = ["1m", "5m", "15m", "1h", "4h"]
    for tf in tf_order:
        if tf not in tf_info:
            continue
        d = tf_info[tf]
        freshness = d["last_ts"] if d["last_ts"] else "never"
        print(f"    {tf:4s}  {d['rows']:6,} rows  "
              f"{len(d['files']):2d} files  "
              f"{C_DIM}last: {freshness}{C_RESET}")

    # Volatility snapshot
    print(_sub("Volatility Snapshot (averages)"))
    print(f"    {'TF':4s}  {'ATR%':>8s}  {'BB Width%':>10s}  {'Candle Range%':>14s}")
    print(f"    {'─' * 42}")
    for tf in tf_order:
        if tf not in tf_info:
            continue
        d = tf_info[tf]
        avg_atr = sum(d["atr_pcts"]) / len(d["atr_pcts"]) if d["atr_pcts"] else 0
        avg_bb = sum(d["bb_widths"]) / len(d["bb_widths"]) if d["bb_widths"] else 0
        avg_cr = sum(d["candle_ranges"]) / len(d["candle_ranges"]) if d["candle_ranges"] else 0
        print(f"    {tf:4s}  {avg_atr:7.3f}%  {avg_bb:9.3f}%  {avg_cr:13.3f}%")


# ── Main ────────────────────────────────────────────────────────────────────

def find_paper_state_files(script_dir):
    """Find all paper_state_*.json files."""
    pattern = os.path.join(script_dir, "paper_state_*.json")
    files = sorted(glob.glob(pattern))
    # Also check for default paper_state.json
    default = os.path.join(script_dir, "paper_state.json")
    if os.path.exists(default) and default not in files:
        files.insert(0, default)
    return files


def main():
    parser = argparse.ArgumentParser(description="Signal bot and paper trader analytics")
    parser.add_argument("target", nargs="?", default="all",
                        help="What to analyze: all, bot, paper, or a timeframe (1h, 4h, etc.)")
    parser.add_argument("--log-dir", default="logs", help="Log directory")
    parser.add_argument("--script-dir", default=os.path.dirname(os.path.abspath(__file__)),
                        help="Project directory (for state files)")
    args = parser.parse_args()

    target = args.target.lower()
    log_dir = args.log_dir
    script_dir = args.script_dir

    show_bot = target in ("all", "bot")
    show_paper = target in ("all", "paper")
    show_data = target in ("data",)
    show_specific_tf = target not in ("all", "bot", "paper", "data")

    if show_bot:
        print(_header("Signal Bot Analytics"))
        analyze_signal_bot(log_dir)

    if show_paper:
        state_files = find_paper_state_files(script_dir)
        if state_files:
            results = []
            for sf in state_files:
                fname = os.path.basename(sf)
                tf = fname.replace("paper_state_", "").replace("paper_state", "default").replace(".json", "")
                label = f"Paper Trader ({tf})"
                print(_header(label))
                r = analyze_paper_trader(sf, label)
                if r:
                    results.append(r)

            # Summary table if multiple
            if len(results) > 1:
                print(_header("Paper Trading Summary"))
                total_trades = sum(r["trades"] for r in results)
                total_pnl = sum(r["pnl"] for r in results)
                print(f"  {'Bot':30s}  {'Trades':>7s}  {'Win Rate':>10s}  {'PnL':>12s}")
                print(f"  {'─' * 65}")
                for r in results:
                    print(f"  {r['label']:30s}  {r['trades']:7d}  "
                          f"{_pct(r['wr']):>20s}  {_pnl(r['pnl']):>22s}")
                print(f"  {'─' * 65}")
                print(f"  {'TOTAL':30s}  {total_trades:7d}  {'':10s}  {_pnl(total_pnl):>22s}")

            # Trade log
            analyze_trades_csv(log_dir)
        else:
            print(f"\n  {C_DIM}No paper trader state files found.{C_RESET}")

    if show_data:
        print(_header("Collector Data Summary"))
        analyze_collector_data(log_dir)

    if show_specific_tf:
        tf = args.target
        sf = os.path.join(script_dir, f"paper_state_{tf}.json")
        label = f"Paper Trader ({tf})"
        print(_header(label))
        analyze_paper_trader(sf, label)
        analyze_trades_csv(log_dir)


if __name__ == "__main__":
    main()
