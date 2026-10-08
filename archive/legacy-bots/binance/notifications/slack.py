"""Slack webhook notifications for signal bot and paper trader.

Set SLACK_WEBHOOK_URL in .env file or environment variable.
If not set, all send functions are silent no-ops.
"""

import json
import os
import urllib.request
import urllib.error

_env_loaded = False


def _load_dotenv():
    """Load .env file from project root into os.environ (simple, no deps)."""
    global _env_loaded
    if _env_loaded:
        return
    _env_loaded = True
    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip("'\"")
            if key and key not in os.environ:
                os.environ[key] = value


def _get_slack_config():
    """Return (bot_token, channel_id) or (None, None)."""
    _load_dotenv()
    token = os.environ.get("SLACK_BOT_TOKEN", "")
    channel = os.environ.get("SLACK_CHANNEL_ID", "")
    return (token or None, channel or None)


def _get_webhook_url():
    """Return the Slack webhook URL from .env or environment, or None."""
    _load_dotenv()
    return os.environ.get("SLACK_WEBHOOK_URL", "") or None


def send_slack_message(text, blocks=None):
    """Send a message to Slack via Bot Token API (preferred) or webhook fallback.

    Uses chat.postMessage with bot token so the bot owns messages (deletable).
    Falls back to webhook if bot token is not configured.
    Returns True on success, False on failure.
    Never raises — failures are silently swallowed.
    """
    return False  # Slack notifications disabled

    token, channel = _get_slack_config()

    # Prefer bot token API — messages owned by bot are deletable
    if token and channel:
        payload = {"channel": channel, "text": text}
        if blocks:
            payload["blocks"] = blocks
        try:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                "https://slack.com/api/chat.postMessage", data=data,
                headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "Authorization": f"Bearer {token}",
                },
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                return body.get("ok", False)
        except (urllib.error.URLError, OSError, ValueError):
            pass  # fall through to webhook

    # Fallback: webhook (messages not deletable by bot token)
    url = _get_webhook_url()
    if not url:
        return False

    payload = {"text": text}
    if blocks:
        payload["blocks"] = blocks

    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=data,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


# -- Helpers -----------------------------------------------------------------

def _adx_label(adx):
    """Human-readable ADX interpretation."""
    if adx >= 40:
        return "very strong trend"
    elif adx >= 25:
        return "strong trend"
    elif adx >= 20:
        return "weak trend"
    return "no trend"


def _rsi_label(rsi):
    """Human-readable RSI interpretation."""
    if rsi >= 70:
        return "overbought"
    elif rsi >= 65:
        return "high"
    elif rsi <= 30:
        return "oversold"
    elif rsi <= 35:
        return "low"
    return "neutral"


def _pct_str(val, ref):
    """Format percentage distance from ref, or empty string."""
    if isinstance(val, (int, float)) and isinstance(ref, (int, float)) and ref > 0:
        return f" ({abs(val - ref) / ref * 100:.1f}%)"
    return ""


# -- Signal bot formatters ---------------------------------------------------

def format_signal_change(coin, tf, result):
    """Format a signal change notification for the signal bot."""
    sig = result["signal"]
    strength = result["strength"]
    regime = result["regime"]
    close = result.get("close")
    stop = result.get("stop_loss")
    tp = result.get("take_profit")
    reason = result.get("reason", "")
    adx = result.get("adx")
    indicators = result.get("indicators", {})

    emoji = {"LONG": ":chart_with_upwards_trend:", "SHORT": ":chart_with_downwards_trend:"}.get(sig, ":yellow_circle:")

    close_str = f"${close:,.2f}" if isinstance(close, (int, float)) else "N/A"

    # ADX with interpretation
    if isinstance(adx, (int, float)):
        adx_str = f"{adx:.1f} ({_adx_label(adx)})"
    else:
        adx_str = "N/A"

    # RSI with interpretation
    rsi = indicators.get("rsi")
    if isinstance(rsi, (int, float)):
        rsi_str = f"{rsi:.1f} ({_rsi_label(rsi)})"
    else:
        rsi_str = "N/A"

    # ATR
    atr = indicators.get("atr")
    atr_str = f"${atr:.2f}" if isinstance(atr, (int, float)) else "N/A"

    # SL / TP with percentages
    if isinstance(close, (int, float)) and close > 0:
        stop_str = f"${stop:,.2f}{_pct_str(stop, close)}" if isinstance(stop, (int, float)) else "N/A"
        tp_str = f"${tp:,.2f}{_pct_str(tp, close)}" if isinstance(tp, (int, float)) else "N/A"
    else:
        stop_str = "N/A"
        tp_str = "N/A"

    squeeze_tag = " :zap:SQUEEZE" if result.get("squeeze_active") else ""
    lines = [
        f"{emoji} *{coin}* {tf} → *{sig}* (str={strength}) [{regime}]{squeeze_tag}",
        f"Price: {close_str} | ADX: {adx_str}",
        f"RSI: {rsi_str} | ATR: {atr_str}",
        f":dart: TP: {tp_str}  |  :octagonal_sign: SL: {stop_str}  |  R:R 1:2",
    ]

    # Regime-specific indicators with context
    if regime == "TRENDING":
        ema8 = indicators.get("ema_8")
        ema21 = indicators.get("ema_21")
        ema55 = indicators.get("ema_55")
        if all(isinstance(v, (int, float)) for v in [ema8, ema21, ema55]):
            cross = "<" if ema8 < ema21 else ">"
            bias = "bearish" if ema8 < ema21 else "bullish"
            lines.append(f"EMA: 8({ema8:.2f}) {cross} 21({ema21:.2f}) — {bias} cross")
            pos = "below" if close < ema55 else "above"
            lines.append(f"EMA55: {ema55:.2f} (price {pos})")
    else:
        bb_upper = indicators.get("bb_upper")
        bb_lower = indicators.get("bb_lower")
        if all(isinstance(v, (int, float)) for v in [bb_upper, bb_lower]):
            if isinstance(close, (int, float)):
                if close <= bb_lower:
                    bb_note = "price at/below lower band — oversold"
                elif close >= bb_upper:
                    bb_note = "price at/above upper band — overbought"
                else:
                    bb_note = "price inside bands"
            else:
                bb_note = ""
            lines.append(f"BB: {bb_lower:.2f} — {bb_upper:.2f} ({bb_note})")

    lines.append(f"_{reason}_")

    # Market context
    mkt = result.get("market_context")
    if mkt:
        mkt_parts = []
        if mkt.get("fear_greed") is not None:
            mkt_parts.append(f"F&G: {mkt['fear_greed']} ({mkt.get('fear_greed_label', '')})")
        if mkt.get("funding_rate") is not None:
            mkt_parts.append(f"Funding: {mkt['funding_rate'] * 100:+.3f}%")
        if mkt.get("long_short_ratio") is not None:
            lp = mkt.get("long_pct", 0)
            sp = 100 - lp if lp else 0
            mkt_parts.append(f"L/S: {mkt['long_short_ratio']:.2f} ({lp:.0f}%/{sp:.0f}%)")
        if mkt.get("oi_value_usd") is not None:
            oi = mkt["oi_value_usd"]
            if oi >= 1e9:
                mkt_parts.append(f"OI: ${oi / 1e9:.1f}B")
            else:
                mkt_parts.append(f"OI: ${oi / 1e6:.0f}M")
        if mkt_parts:
            lines.append(f":bar_chart: {' | '.join(mkt_parts)}")
        adj = mkt.get("strength_adj", 0)
        if adj != 0:
            lines.append(f"_Market adjustment: {adj:+d}_")

    return "\n".join(lines)


def notify_signal_change(coin, tf, result):
    """Send a Slack notification for a signal change."""
    text = format_signal_change(coin, tf, result)
    return send_slack_message(text)


# -- Paper trader formatters -------------------------------------------------

def format_trade_open(coin, direction, entry_price, size, stop_loss, regime,
                      take_profit=None, signal_result=None, timeframe=None,
                      rsi_1m=None):
    """Format a position-open notification (plain text fallback)."""
    emoji = ":green_circle:" if direction == "LONG" else ":red_circle:"
    sl_pct = _pct_str(stop_loss, entry_price)
    tp_part = ""
    if isinstance(take_profit, (int, float)):
        tp_pct = _pct_str(take_profit, entry_price)
        tp_part = f" | :dart: TP: ${take_profit:,.2f}{tp_pct}"

    tf_str = f" [{timeframe}]" if timeframe else ""
    lines = [
        f"{emoji} *OPEN {coin} {direction}*{tf_str}",
        f"Entry: ${entry_price:,.2f} | Size: {size:.4f}",
        f":octagonal_sign: SL: ${stop_loss:,.2f}{sl_pct}{tp_part}",
        f"Regime: {regime}",
    ]

    if signal_result:
        strength = signal_result.get("strength", 0)
        adx = signal_result.get("adx")
        indicators = signal_result.get("indicators", {})
        reason = signal_result.get("reason", "")

        adx_str = f"{adx:.1f} ({_adx_label(adx)})" if isinstance(adx, (int, float)) else "N/A"
        rsi = indicators.get("rsi")
        rsi_str = f"{rsi:.1f} ({_rsi_label(rsi)})" if isinstance(rsi, (int, float)) else "N/A"
        atr = indicators.get("atr")
        atr_str = f"${atr:.2f}" if isinstance(atr, (int, float)) else "N/A"

        lines.append(f"Strength: {strength} | ADX: {adx_str}")
        lines.append(f"RSI: {rsi_str} | ATR: {atr_str}")

        if rsi_1m is not None:
            lines.append(f"1m RSI: {rsi_1m:.1f} ({_rsi_label(rsi_1m)})")

        if regime == "TRENDING":
            ema8 = indicators.get("ema_8")
            ema21 = indicators.get("ema_21")
            ema55 = indicators.get("ema_55")
            if all(isinstance(v, (int, float)) for v in [ema8, ema21, ema55]):
                cross = "<" if ema8 < ema21 else ">"
                bias = "bearish" if ema8 < ema21 else "bullish"
                lines.append(f"EMA: 8({ema8:.2f}) {cross} 21({ema21:.2f}) — {bias}")
                pos = "below" if entry_price < ema55 else "above"
                lines.append(f"EMA55: {ema55:.2f} (price {pos})")
        else:
            bb_upper = indicators.get("bb_upper")
            bb_lower = indicators.get("bb_lower")
            if all(isinstance(v, (int, float)) for v in [bb_upper, bb_lower]):
                lines.append(f"BB: {bb_lower:.2f} — {bb_upper:.2f}")

        lines.append(f"_{reason}_")

    return "\n".join(lines)


def _build_trade_open_blocks(coin, direction, entry_price, size, stop_loss,
                             regime, take_profit=None, signal_result=None,
                             timeframe=None, rsi_1m=None):
    """Build Slack Block Kit blocks for a position-open notification."""
    emoji = ":large_green_circle:" if direction == "LONG" else ":red_circle:"
    dir_label = "LONG :arrow_up:" if direction == "LONG" else "SHORT :arrow_down:"
    sl_pct = abs(stop_loss - entry_price) / entry_price * 100 if entry_price else 0
    tf_str = f"  [{timeframe}]" if timeframe else ""
    squeeze_tag = "  [SQUEEZE]" if (signal_result and signal_result.get("squeeze_active")) else ""

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"{coin}  {direction} OPENED{tf_str}{squeeze_tag}"}
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Direction*\n{emoji} {dir_label}"},
                {"type": "mrkdwn", "text": f"*Regime*\n{regime}"},
                {"type": "mrkdwn", "text": f"*Entry Price*\n`${entry_price:,.2f}`"},
                {"type": "mrkdwn", "text": f"*Size*\n`{size:.4f}`"},
            ]
        },
        {"type": "divider"},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn",
                 "text": f":octagonal_sign: *Stop Loss*\n`${stop_loss:,.2f}` ({sl_pct:.1f}%)"},
                {"type": "mrkdwn",
                 "text": (f":dart: *Take Profit*\n`${take_profit:,.2f}` "
                          f"({abs(take_profit - entry_price) / entry_price * 100:.1f}%)")
                         if isinstance(take_profit, (int, float))
                         else ":dart: *Take Profit*\n_not set_"},
            ]
        },
    ]

    # Add indicator details if signal_result is provided
    if signal_result:
        strength = signal_result.get("strength", 0)
        adx = signal_result.get("adx")
        indicators = signal_result.get("indicators", {})
        reason = signal_result.get("reason", "")

        adx_str = f"{adx:.1f} ({_adx_label(adx)})" if isinstance(adx, (int, float)) else "N/A"
        rsi = indicators.get("rsi")
        rsi_str = f"{rsi:.1f} ({_rsi_label(rsi)})" if isinstance(rsi, (int, float)) else "N/A"
        atr = indicators.get("atr")
        atr_str = f"${atr:.2f}" if isinstance(atr, (int, float)) else "N/A"

        rsi_1m_str = ""
        if rsi_1m is not None:
            rsi_1m_str = f"\n1m RSI: `{rsi_1m:.1f}` ({_rsi_label(rsi_1m)})"

        blocks.append({"type": "divider"})
        blocks.append({
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Strength*\n`{strength}`"},
                {"type": "mrkdwn", "text": f"*ADX*\n{adx_str}"},
                {"type": "mrkdwn", "text": f"*RSI*\n{rsi_str}{rsi_1m_str}"},
                {"type": "mrkdwn", "text": f"*ATR*\n{atr_str}"},
            ]
        })

        # Regime-specific indicators
        if regime == "TRENDING":
            ema8 = indicators.get("ema_8")
            ema21 = indicators.get("ema_21")
            ema55 = indicators.get("ema_55")
            macd = indicators.get("macd_diff")
            st = indicators.get("supertrend")
            if all(isinstance(v, (int, float)) for v in [ema8, ema21, ema55]):
                cross = "<" if ema8 < ema21 else ">"
                bias = "bearish" if ema8 < ema21 else "bullish"
                pos = "below" if entry_price < ema55 else "above"
                ema_text = (f"EMA8 `{ema8:.2f}` {cross} EMA21 `{ema21:.2f}` — {bias}\n"
                            f"EMA55 `{ema55:.2f}` (price {pos})")
                confirms = []
                if isinstance(macd, (int, float)):
                    confirms.append(f"MACD: `{macd:.4f}` {'bullish' if macd > 0 else 'bearish'}")
                if isinstance(st, (int, float)):
                    confirms.append(f"Supertrend: `{st:.2f}`")
                vol = indicators.get("volume_ratio")
                if isinstance(vol, (int, float)):
                    confirms.append(f"Vol ratio: `{vol:.2f}x`")
                confirm_text = "\n".join(confirms) if confirms else "N/A"
                blocks.append({
                    "type": "section",
                    "fields": [
                        {"type": "mrkdwn", "text": f"*EMA Crossover*\n{ema_text}"},
                        {"type": "mrkdwn", "text": f"*Confirmations*\n{confirm_text}"},
                    ]
                })
        else:
            bb_upper = indicators.get("bb_upper")
            bb_lower = indicators.get("bb_lower")
            if all(isinstance(v, (int, float)) for v in [bb_upper, bb_lower]):
                if isinstance(entry_price, (int, float)):
                    if entry_price <= bb_lower:
                        bb_note = "at/below lower band"
                    elif entry_price >= bb_upper:
                        bb_note = "at/above upper band"
                    else:
                        bb_note = "inside bands"
                else:
                    bb_note = ""
                bb_text = (f"Lower: `{bb_lower:.2f}`\n"
                           f"Upper: `{bb_upper:.2f}`\n"
                           f"Price {bb_note}")
                extras = []
                vol = indicators.get("volume_ratio")
                if isinstance(vol, (int, float)):
                    extras.append(f"Vol ratio: `{vol:.2f}x`")
                extras_text = "\n".join(extras) if extras else "_none_"
                blocks.append({
                    "type": "section",
                    "fields": [
                        {"type": "mrkdwn", "text": f"*Bollinger Bands*\n{bb_text}"},
                        {"type": "mrkdwn", "text": f"*Extras*\n{extras_text}"},
                    ]
                })

        # Market context
        mkt = signal_result.get("market_context")
        if mkt:
            mkt_fields = []
            if mkt.get("fear_greed") is not None:
                mkt_fields.append(f"F&G: `{mkt['fear_greed']}` ({mkt.get('fear_greed_label', '')})")
            if mkt.get("funding_rate") is not None:
                mkt_fields.append(f"Funding: `{mkt['funding_rate'] * 100:+.3f}%`")
            if mkt.get("long_short_ratio") is not None:
                lp = mkt.get("long_pct", 0)
                sp = 100 - lp if lp else 0
                mkt_fields.append(f"L/S: `{mkt['long_short_ratio']:.2f}` ({lp:.0f}%/{sp:.0f}%)")
            if mkt.get("oi_value_usd") is not None:
                oi = mkt["oi_value_usd"]
                oi_str = f"${oi / 1e9:.1f}B" if oi >= 1e9 else f"${oi / 1e6:.0f}M"
                mkt_fields.append(f"OI: `{oi_str}`")
            if mkt_fields:
                adj = mkt.get("strength_adj", 0)
                adj_text = f" | Adj: `{adj:+d}`" if adj != 0 else ""
                blocks.append({
                    "type": "context",
                    "elements": [
                        {"type": "mrkdwn",
                         "text": f":bar_chart: {' | '.join(mkt_fields)}{adj_text}"}
                    ]
                })

        # Reason / strategy reasoning
        if reason:
            blocks.append({
                "type": "context",
                "elements": [
                    {"type": "mrkdwn", "text": f":memo: _{reason}_"}
                ]
            })

    return blocks


def format_trade_close(coin, direction, entry_price, exit_price, pnl, exit_reason,
                       signal_result=None, timeframe=None):
    """Format a position-close notification (plain text fallback)."""
    emoji = ":white_check_mark:" if pnl >= 0 else ":x:"
    pnl_str = f"${pnl:+,.2f}"
    pnl_pct = ""
    if isinstance(entry_price, (int, float)) and entry_price > 0:
        pct = abs(exit_price - entry_price) / entry_price * 100
        sign = "+" if exit_price >= entry_price else "-"
        if direction == "SHORT":
            sign = "-" if exit_price >= entry_price else "+"
        pnl_pct = f" ({sign}{pct:.1f}%)"

    tf_str = f" [{timeframe}]" if timeframe else ""
    lines = [
        f"{emoji} *CLOSE {coin} {direction}* ({exit_reason}){tf_str}",
        f"Entry: ${entry_price:,.2f} → Exit: ${exit_price:,.2f}",
        f"PnL: *{pnl_str}{pnl_pct}*",
    ]

    if signal_result:
        adx = signal_result.get("adx")
        indicators = signal_result.get("indicators", {})
        regime = signal_result.get("regime", "")

        adx_str = f"{adx:.1f}" if isinstance(adx, (int, float)) else "N/A"
        rsi = indicators.get("rsi")
        rsi_str = f"{rsi:.1f}" if isinstance(rsi, (int, float)) else "N/A"
        lines.append(f"ADX: {adx_str} | RSI: {rsi_str} | Regime: {regime}")

    return "\n".join(lines)


def _build_trade_close_blocks(coin, direction, entry_price, exit_price, pnl,
                              exit_reason, signal_result=None, timeframe=None):
    """Build Slack Block Kit blocks for a position-close notification."""
    win = pnl >= 0
    emoji = ":white_check_mark:" if win else ":x:"
    result_label = "WIN" if win else "LOSS"
    tf_str = f"  [{timeframe}]" if timeframe else ""

    pnl_pct = ""
    if isinstance(entry_price, (int, float)) and entry_price > 0:
        pct = abs(exit_price - entry_price) / entry_price * 100
        sign = "+" if exit_price >= entry_price else "-"
        if direction == "SHORT":
            sign = "-" if exit_price >= entry_price else "+"
        pnl_pct = f" ({sign}{pct:.1f}%)"

    reason_labels = {
        "STOP_LOSS": ":octagonal_sign: Stop Loss",
        "TAKE_PROFIT": ":dart: Take Profit",
        "SIGNAL_REVERSE": ":arrows_counterclockwise: Signal Reverse",
        "REGIME_CHANGE": ":cyclone: Regime Change",
    }
    reason_str = reason_labels.get(exit_reason, exit_reason)

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text",
                     "text": f"{coin}  {direction} CLOSED  —  {result_label}{tf_str}"}
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Entry*\n`${entry_price:,.2f}`"},
                {"type": "mrkdwn", "text": f"*Exit*\n`${exit_price:,.2f}`"},
                {"type": "mrkdwn",
                 "text": f"*PnL*\n`${pnl:+,.2f}{pnl_pct}`"},
                {"type": "mrkdwn", "text": f"*Reason*\n{reason_str}"},
            ]
        },
    ]

    # Add indicator snapshot at close time
    if signal_result:
        adx = signal_result.get("adx")
        regime = signal_result.get("regime", "")
        indicators = signal_result.get("indicators", {})

        adx_str = f"{adx:.1f} ({_adx_label(adx)})" if isinstance(adx, (int, float)) else "N/A"
        rsi = indicators.get("rsi")
        rsi_str = f"{rsi:.1f} ({_rsi_label(rsi)})" if isinstance(rsi, (int, float)) else "N/A"
        atr = indicators.get("atr")
        atr_str = f"${atr:.2f}" if isinstance(atr, (int, float)) else "N/A"

        blocks.append({"type": "divider"})
        blocks.append({
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Regime*\n{regime}"},
                {"type": "mrkdwn", "text": f"*ADX*\n{adx_str}"},
                {"type": "mrkdwn", "text": f"*RSI*\n{rsi_str}"},
                {"type": "mrkdwn", "text": f"*ATR*\n{atr_str}"},
            ]
        })

        # Regime-specific at exit time
        if regime == "TRENDING":
            ema8 = indicators.get("ema_8")
            ema21 = indicators.get("ema_21")
            ema55 = indicators.get("ema_55")
            if all(isinstance(v, (int, float)) for v in [ema8, ema21, ema55]):
                cross = "<" if ema8 < ema21 else ">"
                bias = "bearish" if ema8 < ema21 else "bullish"
                pos = "below" if exit_price < ema55 else "above"
                blocks.append({
                    "type": "context",
                    "elements": [
                        {"type": "mrkdwn",
                         "text": (f"EMA8 `{ema8:.2f}` {cross} EMA21 `{ema21:.2f}` ({bias}) "
                                  f"| EMA55 `{ema55:.2f}` (price {pos})")}
                    ]
                })
        else:
            bb_upper = indicators.get("bb_upper")
            bb_lower = indicators.get("bb_lower")
            if all(isinstance(v, (int, float)) for v in [bb_upper, bb_lower]):
                blocks.append({
                    "type": "context",
                    "elements": [
                        {"type": "mrkdwn",
                         "text": f"BB: `{bb_lower:.2f}` — `{bb_upper:.2f}`"}
                    ]
                })

    return blocks


def notify_trade_open(coin, direction, entry_price, size, stop_loss, regime,
                      take_profit=None, signal_result=None, timeframe=None,
                      rsi_1m=None):
    """Send a Slack notification for a position open."""
    text = format_trade_open(coin, direction, entry_price, size, stop_loss,
                             regime, take_profit=take_profit,
                             signal_result=signal_result, timeframe=timeframe,
                             rsi_1m=rsi_1m)
    blocks = _build_trade_open_blocks(coin, direction, entry_price, size,
                                      stop_loss, regime, take_profit=take_profit,
                                      signal_result=signal_result,
                                      timeframe=timeframe, rsi_1m=rsi_1m)
    return send_slack_message(text, blocks=blocks)


def notify_caution_exit(coin, timeframe, direction, level, reason,
                        close_price=None, entry_price=None, indicators=None):
    """Send a CAUTION alert when conditions turn against an open position.

    level: "WARNING" (early signs) or "DANGER" (strongly consider exiting)
    """
    emoji = ":warning:" if level == "WARNING" else ":rotating_light:"
    level_label = "CAUTION" if level == "WARNING" else "DANGER — Consider Exiting"

    pnl_str = ""
    if isinstance(close_price, (int, float)) and isinstance(entry_price, (int, float)) and entry_price > 0:
        if direction == "LONG":
            pnl_pct = (close_price - entry_price) / entry_price * 100
        else:
            pnl_pct = (entry_price - close_price) / entry_price * 100
        pnl_str = f"  |  Unrealized: {pnl_pct:+.1f}%"

    tf_str = f" [{timeframe}]" if timeframe else ""
    close_str = f"${close_price:,.2f}" if isinstance(close_price, (int, float)) else ""

    lines = [
        f"{emoji} *{level_label}: {coin} {direction}*{tf_str}",
        f"Price: {close_str}{pnl_str}",
        f"_{reason}_",
    ]

    if level == "DANGER":
        lines.append(":point_right: *Tighten stop or take profit*")

    if indicators:
        rsi = indicators.get("rsi")
        ema_21 = indicators.get("ema_21")
        parts = []
        if isinstance(rsi, (int, float)):
            parts.append(f"RSI: {rsi:.1f}")
        if isinstance(ema_21, (int, float)):
            parts.append(f"EMA21: {ema_21:.2f}")
        if parts:
            lines.append(f"({' | '.join(parts)})")

    text = "\n".join(lines)
    return send_slack_message(text)


def notify_late_entry(coin, timeframe, direction, distance_pct, reason,
                      close_price=None):
    """Send a warning that a signal is a late entry (price already extended)."""
    close_str = f" @ ${close_price:,.2f}" if isinstance(close_price, (int, float)) else ""
    tf_str = f" [{timeframe}]" if timeframe else ""

    text = (
        f":snail: *LATE ENTRY WARNING: {coin} {direction}*{tf_str}{close_str}\n"
        f"Price already {distance_pct:.1f}% extended from EMA21\n"
        f"_Higher risk of reversal — use tighter stop or skip_"
    )
    return send_slack_message(text)


def notify_trailing_stop(coin, timeframe, direction, new_stop, entry_price,
                         best_price=None):
    """Send a notification when trailing stop activates or tightens."""
    sl_pct = abs(new_stop - entry_price) / entry_price * 100 if entry_price > 0 else 0
    lock_label = "profit locked" if (
        (direction == "LONG" and new_stop > entry_price) or
        (direction == "SHORT" and new_stop < entry_price)
    ) else "loss reduced"

    tf_str = f" [{timeframe}]" if timeframe else ""
    best_str = ""
    if isinstance(best_price, (int, float)):
        best_str = f"  |  Peak: ${best_price:,.2f}"

    text = (
        f":shield: *Trailing Stop: {coin} {direction}*{tf_str}\n"
        f"New SL: ${new_stop:,.2f} ({sl_pct:.1f}% from entry) — _{lock_label}_{best_str}"
    )
    return send_slack_message(text)


def notify_trade_close(coin, direction, entry_price, exit_price, pnl, exit_reason,
                       signal_result=None, timeframe=None):
    """Send a Slack notification for a position close."""
    text = format_trade_close(coin, direction, entry_price, exit_price, pnl,
                              exit_reason, signal_result=signal_result,
                              timeframe=timeframe)
    blocks = _build_trade_close_blocks(coin, direction, entry_price, exit_price,
                                       pnl, exit_reason,
                                       signal_result=signal_result,
                                       timeframe=timeframe)
    return send_slack_message(text, blocks=blocks)
