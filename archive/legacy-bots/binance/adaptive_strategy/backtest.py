import bisect
import time
import requests
import pandas as pd
from .config import (
    BASE_URL, BACKTEST_KLINE_LIMIT, INITIAL_CAPITAL,
    POSITION_SIZE_PCT, COMMISSION_PCT, ATR_MULTIPLIER,
    RSI_OVERBOUGHT, RSI_OVERSOLD,
    TAKE_PROFIT_RR_RATIO, TIGHTENED_STOP_ATR_MULTIPLIER,
    SHORT_TIMEFRAMES,
    VOL_ATR_RATIO_MIN, VOL_VOLUME_RATIO_MIN, VOL_CANDLE_BODY_MIN,
    VOL_ATR_MULTIPLIER, VOL_TAKE_PROFIT_RR, VOL_POSITION_SIZE_PCT,
    VOL_COOLDOWN_CANDLES, VOL_REQUIRE_TRENDING,
    MIN_HOLD_BEFORE_REVERSE, LOSS_COOLDOWN_CANDLES,
    MIN_CONFIRMS_TRENDING, ADX_THRESHOLD, get_coin_param, COIN_PARAMS,
)
from .indicators import add_all_indicators
from .regime import detect_regime_series


def fetch_historical_klines(symbol, interval, start_time, end_time):
    """Fetch historical klines from Binance with pagination (1000 candles per request).

    Args:
        symbol: Coin name (e.g. "BTC") — bare, no pair suffix.
                Automatically appends "USDT" for Binance.
        interval: Timeframe (e.g. "1h")
        start_time: Start datetime or millisecond timestamp
        end_time: End datetime or millisecond timestamp

    Returns:
        DataFrame with all candles in the period.
    """
    if isinstance(start_time, pd.Timestamp):
        start_ms = int(start_time.timestamp() * 1000)
    elif isinstance(start_time, (int, float)):
        start_ms = int(start_time)
    else:
        start_ms = int(pd.Timestamp(start_time).timestamp() * 1000)

    if isinstance(end_time, pd.Timestamp):
        end_ms = int(end_time.timestamp() * 1000)
    elif isinstance(end_time, (int, float)):
        end_ms = int(end_time)
    else:
        end_ms = int(pd.Timestamp(end_time).timestamp() * 1000)

    binance_symbol = f"{symbol.upper()}USDT"
    all_data = []
    current_start = start_ms

    while current_start < end_ms:
        params = {
            "symbol": binance_symbol,
            "interval": interval,
            "startTime": current_start,
            "endTime": end_ms,
            "limit": 1000,
        }
        resp = requests.get(f"{BASE_URL}/klines", params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        if not data:
            break

        all_data.extend(data)
        # Move start to after the last candle's close time
        last_close_time = data[-1][6]  # closeTime is index 6
        current_start = last_close_time + 1

        if len(data) < 1000:
            break

        # Rate limit
        time.sleep(0.1)

    if not all_data:
        return pd.DataFrame()

    # Binance returns arrays:
    # [openTime, open, high, low, close, volume, closeTime, ...]
    df = pd.DataFrame(all_data, columns=[
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trades", "taker_buy_base",
        "taker_buy_quote", "ignore",
    ])

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)

    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms")
    df["close_time"] = pd.to_datetime(df["close_time"], unit="ms")

    # Keep only standard columns
    df = df[["open_time", "open", "high", "low", "close", "volume", "close_time"]]

    # Remove duplicates
    df = df.drop_duplicates(subset=["open_time"]).reset_index(drop=True)

    return df


class BacktestEngine:
    """Walk-forward backtest engine for the adaptive strategy."""

    def __init__(self, df, initial_capital=INITIAL_CAPITAL,
                 position_size_pct=POSITION_SIZE_PCT,
                 commission_pct=COMMISSION_PCT,
                 timeframe=None, adjacent_dfs=None, coin=None):
        self.df = df.copy()
        self.initial_capital = initial_capital
        self.position_size_pct = position_size_pct
        self.commission_pct = commission_pct
        self.timeframe = timeframe
        self.coin = coin
        self.is_short_tf = timeframe in SHORT_TIMEFRAMES if timeframe else False
        self._trend_data = {}  # {tf_name: (sorted_times, ema8_values, ema21_values)}
        self._last_trade_idx = None  # cooldown tracking for short TF (candle index)
        self._entry_idx = None  # candle index when position was opened
        self._loss_cooldown_until = None  # candle index to wait until after a loss

        # Resolve per-coin parameters (with per-TF resolution)
        if coin:
            self._atr_mult = get_coin_param(coin, "ATR_MULTIPLIER", timeframe)
            self._tp_rr = get_coin_param(coin, "TAKE_PROFIT_RR_RATIO", timeframe)
            self._adx_thresh = get_coin_param(coin, "ADX_THRESHOLD", timeframe)
            self._min_confirms = get_coin_param(coin, "MIN_CONFIRMS_TRENDING", timeframe)
            coin_cfg = COIN_PARAMS.get(coin.upper(), {})
            self._strategy = coin_cfg.get("STRATEGY", "DEFAULT")
            self._short_tf_strategy = coin_cfg.get("SHORT_TF_STRATEGY", "DEFAULT")
            # Per-coin + per-TF short TF vol window overrides
            self._vol_atr_ratio_min = get_coin_param(coin, "VOL_ATR_RATIO_MIN", timeframe)
            self._vol_atr_mult = get_coin_param(coin, "VOL_ATR_MULTIPLIER", timeframe)
            self._vol_tp_rr = get_coin_param(coin, "VOL_TAKE_PROFIT_RR", timeframe)
            self._vol_volume_ratio_min = get_coin_param(coin, "VOL_VOLUME_RATIO_MIN", timeframe)
            self._vol_candle_body_min = get_coin_param(coin, "VOL_CANDLE_BODY_MIN", timeframe)
            self._vol_pos_size_pct = get_coin_param(coin, "VOL_POSITION_SIZE_PCT", timeframe)
            self._vol_cooldown_candles = get_coin_param(coin, "VOL_COOLDOWN_CANDLES", timeframe)
        else:
            self._atr_mult = ATR_MULTIPLIER
            self._tp_rr = TAKE_PROFIT_RR_RATIO
            self._adx_thresh = ADX_THRESHOLD
            self._min_confirms = MIN_CONFIRMS_TRENDING
            self._strategy = "DEFAULT"
            self._short_tf_strategy = "DEFAULT"
            self._vol_atr_ratio_min = VOL_ATR_RATIO_MIN
            self._vol_atr_mult = VOL_ATR_MULTIPLIER
            self._vol_tp_rr = VOL_TAKE_PROFIT_RR
            self._vol_volume_ratio_min = VOL_VOLUME_RATIO_MIN
            self._vol_candle_body_min = VOL_CANDLE_BODY_MIN
            self._vol_pos_size_pct = VOL_POSITION_SIZE_PCT
            self._vol_cooldown_candles = VOL_COOLDOWN_CANDLES
        if adjacent_dfs and self.is_short_tf:
            for tf_name, adj_df in adjacent_dfs.items():
                adj_df = add_all_indicators(adj_df)
                times = []
                ema8_vals = []
                ema21_vals = []
                for _, row in adj_df.iterrows():
                    e8 = row.get("ema_8")
                    e21 = row.get("ema_21")
                    if (e8 is not None and not pd.isna(e8)
                            and e21 is not None and not pd.isna(e21)):
                        times.append(row["open_time"])
                        ema8_vals.append(e8)
                        ema21_vals.append(e21)
                self._trend_data[tf_name] = (times, ema8_vals, ema21_vals)

    def run(self):
        """Run the backtest and return results dict."""
        df = self.df
        df = add_all_indicators(df)
        df = detect_regime_series(df, adx_threshold=self._adx_thresh)

        capital = self.initial_capital
        position = None  # {direction, entry_price, size, stop_loss, regime, entry_time}
        trades = []
        equity_curve = []

        # Start after indicators warm up (need ~55 candles)
        start_idx = 60

        for i in range(start_idx, len(df)):
            row = df.iloc[i]
            close = row["close"]

            # Track equity
            unrealized = 0
            if position:
                if position["direction"] == "LONG":
                    unrealized = (close - position["entry_price"]) * position["size"]
                else:
                    unrealized = (position["entry_price"] - close) * position["size"]
            equity_curve.append({
                "time": row["open_time"],
                "equity": capital + unrealized,
            })

            # Check take profit first
            if position:
                tp = position.get("take_profit")
                hit_tp = False
                if tp is not None:
                    high = row["high"]
                    low = row["low"]
                    if position["direction"] == "LONG" and high >= tp:
                        hit_tp = True
                    elif position["direction"] == "SHORT" and low <= tp:
                        hit_tp = True
                if hit_tp:
                    trade = self._close_position(
                        position, tp, row["open_time"], "TAKE_PROFIT")
                    capital += trade["pnl"]
                    trades.append(trade)
                    position = None
                    continue

            # Check stop loss (use high/low for realistic wick detection)
            if position:
                hit_stop = False
                if position["direction"] == "LONG" and row["low"] <= position["stop_loss"]:
                    hit_stop = True
                elif position["direction"] == "SHORT" and row["high"] >= position["stop_loss"]:
                    hit_stop = True

                if hit_stop:
                    trade = self._close_position(
                        position, position["stop_loss"], row["open_time"], "STOP_LOSS")
                    capital += trade["pnl"]
                    trades.append(trade)
                    position = None
                    self._loss_cooldown_until = i + LOSS_COOLDOWN_CANDLES
                    continue

            # Generate signal for this candle
            regime = row["regime"]
            adx = row["adx"]
            signal = self._evaluate_candle(row, regime, i)

            if position:
                # Soft regime change: exit losers, tighten winners
                if position["regime"] != regime:
                    if position["direction"] == "LONG":
                        unrealized = close - position["entry_price"]
                    else:
                        unrealized = position["entry_price"] - close

                    if unrealized <= 0:
                        trade = self._close_position(
                            position, close, row["open_time"], "REGIME_CHANGE")
                        capital += trade["pnl"]
                        trades.append(trade)
                        self._loss_cooldown_until = i + LOSS_COOLDOWN_CANDLES
                        position = None
                    else:
                        # Tighten stop for profitable position
                        atr = row.get("atr", None)
                        if atr and not pd.isna(atr):
                            tight = atr * TIGHTENED_STOP_ATR_MULTIPLIER
                            if position["direction"] == "LONG":
                                new_stop = close - tight
                                if new_stop > position["stop_loss"]:
                                    position["stop_loss"] = new_stop
                            else:
                                new_stop = close + tight
                                if new_stop < position["stop_loss"]:
                                    position["stop_loss"] = new_stop
                        position["regime"] = regime

                # Check for signal reversal (with minimum hold period)
                if position and (
                    (position["direction"] == "LONG" and signal == "SHORT") or
                    (position["direction"] == "SHORT" and signal == "LONG")):
                    held_candles = i - self._entry_idx if self._entry_idx else 999
                    if held_candles >= MIN_HOLD_BEFORE_REVERSE:
                        trade = self._close_position(
                            position, close, row["open_time"], "SIGNAL_REVERSE")
                        capital += trade["pnl"]
                        trades.append(trade)
                        if trade["pnl"] <= 0:
                            self._loss_cooldown_until = i + LOSS_COOLDOWN_CANDLES
                        position = None

            # Open new position (with loss cooldown check)
            if position is None and signal in ("LONG", "SHORT"):
                if self._loss_cooldown_until and i < self._loss_cooldown_until:
                    continue
                atr = row.get("atr", None)
                if atr and not pd.isna(atr):
                    atr_mult = self._vol_atr_mult if self.is_short_tf else self._atr_mult
                    tp_ratio = self._vol_tp_rr if self.is_short_tf else self._tp_rr
                    pos_pct = self._vol_pos_size_pct if self.is_short_tf else self.position_size_pct
                    risk_amount = capital * pos_pct
                    size = risk_amount / (atr * atr_mult)

                    if signal == "LONG":
                        stop = close - atr * atr_mult
                        tp = close + atr * atr_mult * tp_ratio
                    else:
                        stop = close + atr * atr_mult
                        tp = close - atr * atr_mult * tp_ratio

                    commission = close * size * self.commission_pct
                    capital -= commission

                    position = {
                        "direction": signal,
                        "entry_price": close,
                        "size": size,
                        "stop_loss": stop,
                        "take_profit": tp,
                        "regime": regime,
                        "entry_time": row["open_time"],
                        "commission": commission,
                    }
                    self._entry_idx = i
                    if self.is_short_tf:
                        self._last_trade_idx = i

        # Close any remaining position at last price
        if position:
            last_row = df.iloc[-1]
            trade = self._close_position(
                position, last_row["close"], last_row["open_time"], "END_OF_DATA")
            capital += trade["pnl"]
            trades.append(trade)

        return self._compile_results(trades, equity_curve, capital)

    def _evaluate_candle(self, row, regime, candle_idx=None):
        """Quick signal evaluation for a single candle row.

        BB_RSI strategy: Always use BB + RSI regardless of regime.
        Short TF: Volatility window detection (TRENDING only).
        Trending: tiered — EMA cross (required) + at least 1/3 confirmations.
        Ranging: BB touch + RSI in zone (no volume gate).
        """
        if self.is_short_tf:
            if self._short_tf_strategy == "BB_RSI":
                return self._evaluate_candle_bb_rsi_trend_filtered(row)
            if VOL_REQUIRE_TRENDING and regime != "TRENDING":
                return "NEUTRAL"
            return self._evaluate_candle_short_tf(row, candle_idx)

        # BB_RSI strategy: use BB + RSI for all regimes
        if self._strategy == "BB_RSI":
            return self._evaluate_candle_bb_rsi(row)

        if regime == "TRENDING":
            ema_8 = row.get("ema_8")
            ema_21 = row.get("ema_21")
            ema_55 = row.get("ema_55")
            macd_hist = row.get("macd_hist")
            st_dir = row.get("supertrend_dir", 0)

            if any(pd.isna(v) for v in [ema_8, ema_21, ema_55, macd_hist]):
                return "NEUTRAL"

            if ema_8 > ema_21:
                n_confirms = sum([
                    macd_hist > 0,
                    row["close"] > ema_55,
                    st_dir == 1,
                ])
                if n_confirms >= self._min_confirms:
                    return "LONG"
            elif ema_8 < ema_21:
                n_confirms = sum([
                    macd_hist < 0,
                    row["close"] < ema_55,
                    st_dir == -1,
                ])
                if n_confirms >= self._min_confirms:
                    return "SHORT"
        # Ranging regime — skip (historically loses money)
        return "NEUTRAL"

    def _evaluate_candle_bb_rsi(self, row):
        """BB + RSI mean reversion signal (used for BB_RSI strategy and ranging)."""
        rsi = row.get("rsi")
        bb_upper = row.get("bb_upper")
        bb_lower = row.get("bb_lower")

        if any(pd.isna(v) for v in [rsi, bb_upper, bb_lower]):
            return "NEUTRAL"

        if row["close"] <= bb_lower and rsi < RSI_OVERSOLD:
            return "LONG"
        elif row["close"] >= bb_upper and rsi > RSI_OVERBOUGHT:
            return "SHORT"

        return "NEUTRAL"

    def _evaluate_candle_bb_rsi_trend_filtered(self, row):
        """BB + RSI with higher TF trend filter for short timeframes.

        Only takes signals that align with the higher TF trend:
        - Downtrend (BEARISH): only SHORT at upper BB + RSI overbought
        - Uptrend (BULLISH): only LONG at lower BB + RSI oversold
        - No trend data: allow both directions
        """
        signal = self._evaluate_candle_bb_rsi(row)
        if signal == "NEUTRAL":
            return "NEUTRAL"

        # Check higher TF trend
        if self._trend_data:
            candle_time = row["open_time"]
            for tf_name, (times, ema8_vals, ema21_vals) in self._trend_data.items():
                trend = self._lookup_trend(times, ema8_vals, ema21_vals, candle_time)
                if trend is None:
                    continue
                # Block counter-trend signals
                if signal == "LONG" and trend == "BEARISH":
                    return "NEUTRAL"
                if signal == "SHORT" and trend == "BULLISH":
                    return "NEUTRAL"

        return signal

    def _evaluate_candle_short_tf(self, row, candle_idx=None):
        """Volatility window detection for short timeframe backtest.

        Fires when: ATR expanding + volume up + directional candle + EMA alignment
        + higher TF trend confirms direction.
        """
        atr_ratio = row.get("atr_ratio")
        volume_ratio = row.get("volume_ratio", 0)
        candle_body_pct = row.get("candle_body_pct", 0)
        ema_21 = row.get("ema_21")
        close = row["close"]
        open_price = row.get("open", close)

        # Check indicators available
        if (atr_ratio is None or pd.isna(atr_ratio)
                or ema_21 is None or pd.isna(ema_21)):
            return "NEUTRAL"

        # Gate 1: Volatility spike
        if atr_ratio < self._vol_atr_ratio_min:
            return "NEUTRAL"

        # Gate 2: Volume confirmation
        if pd.isna(volume_ratio) or volume_ratio < self._vol_volume_ratio_min:
            return "NEUTRAL"

        # Gate 3: Directional candle
        if pd.isna(candle_body_pct) or candle_body_pct < self._vol_candle_body_min:
            return "NEUTRAL"

        # Determine direction
        is_bearish = close < open_price
        is_bullish = close > open_price

        if is_bearish and close < ema_21:
            signal = "SHORT"
        elif is_bullish and close > ema_21:
            signal = "LONG"
        else:
            return "NEUTRAL"

        # Candle-based cooldown check
        if self._last_trade_idx is not None and candle_idx is not None:
            if candle_idx - self._last_trade_idx < self._vol_cooldown_candles:
                return "NEUTRAL"

        # Check higher TF trend if available
        if self._trend_data:
            candle_time = row["open_time"]
            for tf_name, (times, ema8_vals, ema21_vals) in self._trend_data.items():
                trend = self._lookup_trend(times, ema8_vals, ema21_vals, candle_time)
                if trend is None:
                    continue
                # Block if trend contradicts
                if signal == "LONG" and trend == "BEARISH":
                    return "NEUTRAL"
                if signal == "SHORT" and trend == "BULLISH":
                    return "NEUTRAL"

        return signal

    @staticmethod
    def _lookup_trend(times, ema8_vals, ema21_vals, target_time):
        """Find trend direction from the most recent candle <= target_time."""
        idx = bisect.bisect_right(times, target_time) - 1
        if idx < 0:
            return None
        e8 = ema8_vals[idx]
        e21 = ema21_vals[idx]
        if e8 > e21:
            return "BULLISH"
        elif e8 < e21:
            return "BEARISH"
        return "NEUTRAL"

    def _close_position(self, position, exit_price, exit_time, reason):
        """Close a position and calculate PnL."""
        if position["direction"] == "LONG":
            raw_pnl = (exit_price - position["entry_price"]) * position["size"]
        else:
            raw_pnl = (position["entry_price"] - exit_price) * position["size"]

        commission = exit_price * position["size"] * self.commission_pct
        pnl = raw_pnl - commission - position["commission"]

        return {
            "direction": position["direction"],
            "regime": position["regime"],
            "entry_time": position["entry_time"],
            "entry_price": position["entry_price"],
            "exit_time": exit_time,
            "exit_price": exit_price,
            "size": position["size"],
            "pnl": pnl,
            "exit_reason": reason,
        }

    def _compile_results(self, trades, equity_curve, final_capital):
        """Compile backtest statistics."""
        total_trades = len(trades)
        if total_trades == 0:
            return {
                "start_date": self.df["open_time"].iloc[0].strftime("%Y-%m-%d"),
                "end_date": self.df["open_time"].iloc[-1].strftime("%Y-%m-%d"),
                "stats": {
                    "initial_capital": self.initial_capital,
                    "final_capital": final_capital,
                    "total_pnl": 0,
                    "total_return_pct": 0,
                    "total_trades": 0,
                    "win_rate": 0,
                    "avg_win": 0,
                    "avg_loss": 0,
                    "max_drawdown_pct": 0,
                    "profit_factor": 0,
                    "sharpe_ratio": 0,
                },
                "trades": [],
                "equity_curve": equity_curve,
            }

        wins = [t for t in trades if t["pnl"] > 0]
        losses = [t for t in trades if t["pnl"] <= 0]
        win_rate = len(wins) / total_trades * 100

        avg_win = sum(t["pnl"] for t in wins) / len(wins) if wins else 0
        avg_loss = sum(t["pnl"] for t in losses) / len(losses) if losses else 0

        gross_profit = sum(t["pnl"] for t in wins) if wins else 0
        gross_loss = abs(sum(t["pnl"] for t in losses)) if losses else 0
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')

        # Max drawdown
        peak = self.initial_capital
        max_dd = 0
        for eq in equity_curve:
            if eq["equity"] > peak:
                peak = eq["equity"]
            dd = (peak - eq["equity"]) / peak * 100
            if dd > max_dd:
                max_dd = dd

        # Sharpe ratio (annualized, assuming daily returns)
        pnls = [t["pnl"] for t in trades]
        if len(pnls) > 1:
            avg_pnl = sum(pnls) / len(pnls)
            std_pnl = (sum((p - avg_pnl) ** 2 for p in pnls) / len(pnls)) ** 0.5
            sharpe = (avg_pnl / std_pnl * (252 ** 0.5)) if std_pnl > 0 else 0
        else:
            sharpe = 0

        total_pnl = final_capital - self.initial_capital
        total_return_pct = total_pnl / self.initial_capital * 100

        # Regime breakdown
        regime_breakdown = {}
        for t in trades:
            r = t["regime"]
            if r not in regime_breakdown:
                regime_breakdown[r] = {"trades": 0, "wins": 0}
            regime_breakdown[r]["trades"] += 1
            if t["pnl"] > 0:
                regime_breakdown[r]["wins"] += 1

        for r in regime_breakdown:
            rd = regime_breakdown[r]
            rd["win_rate"] = rd["wins"] / rd["trades"] * 100 if rd["trades"] else 0

        return {
            "start_date": self.df["open_time"].iloc[0].strftime("%Y-%m-%d"),
            "end_date": self.df["open_time"].iloc[-1].strftime("%Y-%m-%d"),
            "stats": {
                "initial_capital": self.initial_capital,
                "final_capital": final_capital,
                "total_pnl": total_pnl,
                "total_return_pct": total_return_pct,
                "total_trades": total_trades,
                "win_rate": win_rate,
                "avg_win": avg_win,
                "avg_loss": avg_loss,
                "max_drawdown_pct": max_dd,
                "profit_factor": profit_factor,
                "sharpe_ratio": sharpe,
                "regime_breakdown": regime_breakdown,
            },
            "trades": trades,
            "equity_curve": equity_curve,
        }
