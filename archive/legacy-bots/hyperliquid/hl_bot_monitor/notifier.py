"""Send Slack notifications for bot trades."""
import requests
from datetime import datetime, timezone, timedelta

from hl_bot_monitor.config import SLACK_WEBHOOK_URL, SLACK_BOT_TOKEN, SLACK_CHANNEL_ID

PKT = timezone(timedelta(hours=5))


def format_trade_message(wallet: str, bot_info: dict, trade: dict) -> str:
    """Format a single trade into a Slack message text."""
    side = "BUY" if trade.get("side") == "B" else "SELL"
    side_emoji = ":chart_with_upwards_trend:" if side == "BUY" else ":chart_with_downwards_trend:"
    coin = trade.get("coin", "ZEC")
    px = trade.get("px", "?")
    sz = trade.get("sz", "?")
    pnl = float(trade.get("closedPnl", "0"))
    pnl_str = f"+${pnl:.2f}" if pnl >= 0 else f"-${abs(pnl):.2f}"
    pnl_emoji = ":white_check_mark:" if pnl > 0 else ":red_circle:" if pnl < 0 else ":black_circle:"

    trade_time = trade.get("time", 0)
    utc_time = datetime.fromtimestamp(trade_time / 1000, tz=timezone.utc)
    pkt_time = utc_time.astimezone(PKT)
    time_str = f"{utc_time.strftime('%Y-%m-%d %H:%M UTC')} / {pkt_time.strftime('%H:%M PKT')}"

    short_wallet = f"{wallet[:6]}...{wallet[-4:]}"
    label = bot_info.get("label", "")
    score = bot_info.get("bot_score", 0)
    pattern = bot_info.get("pattern_type", "unknown").replace("_", " ")
    explorer_url = f"https://app.hyperliquid.xyz/explorer/address/{wallet}"

    direction = trade.get("dir", "")

    header = f":whale: *Whale Trade — {label}*" if label else f":robot_face: *{coin} Bot Trade Detected*"

    text = (
        f"{header}\n\n"
        f"*Wallet:* `{short_wallet}`\n"
        f"*Score:* {score} | *Pattern:* {pattern}\n\n"
        f"{side_emoji} *{side}* {sz} {coin} @ ${px}\n"
        f"{':arrow_right:' if direction else ''} {direction}\n"
        f"{pnl_emoji} *PnL:* {pnl_str}\n\n"
        f":link: <{explorer_url}|View on Hyperliquid Explorer>\n\n"
        f":clock3: {time_str}"
    )

    return text


def _send_via_bot_token(text: str) -> bool:
    """Send message using Slack Bot Token (chat.postMessage API)."""
    try:
        resp = requests.post(
            "https://slack.com/api/chat.postMessage",
            headers={"Authorization": f"Bearer {SLACK_BOT_TOKEN}"},
            json={"channel": SLACK_CHANNEL_ID, "text": text, "unfurl_links": False},
            timeout=10,
        )
        data = resp.json()
        if not data.get("ok"):
            print(f"  [!] Slack bot API error: {data.get('error', 'unknown')}")
            return False
        return True
    except Exception as e:
        print(f"  [!] Slack bot notification failed: {e}")
        return False


def _send_via_webhook(text: str) -> bool:
    """Send message using Slack Incoming Webhook."""
    try:
        resp = requests.post(
            SLACK_WEBHOOK_URL,
            json={"text": text, "unfurl_links": False},
            timeout=10,
        )
        resp.raise_for_status()
        return True
    except Exception as e:
        print(f"  [!] Slack webhook notification failed: {e}")
        return False


def send_slack_notification(wallet: str, bot_info: dict, trade: dict) -> bool:
    """Send a Slack notification for a new trade. Returns True if successful."""
    return False  # Slack notifications disabled

    text = format_trade_message(wallet, bot_info, trade)

    # Prefer bot token, fall back to webhook, fall back to console
    if SLACK_BOT_TOKEN and SLACK_CHANNEL_ID:
        return _send_via_bot_token(text)
    elif SLACK_WEBHOOK_URL:
        return _send_via_webhook(text)
    else:
        print(f"  [!] No Slack config set, printing instead:")
        print(f"  {text[:200]}...")
        return False


def send_startup_message(wallet_count: int) -> bool:
    """Send a startup notification to Slack."""
    now_utc = datetime.now(timezone.utc)
    now_pkt = now_utc.astimezone(PKT)
    text = (
        f":robot_face: *HL Bot Monitor Started*\n\n"
        f"Monitoring *{wallet_count}* wallets (bots + whales)\n"
        f"Checking every 5 minutes\n\n"
        f":clock3: {now_utc.strftime('%Y-%m-%d %H:%M UTC')} / {now_pkt.strftime('%H:%M PKT')}"
    )

    if SLACK_BOT_TOKEN and SLACK_CHANNEL_ID:
        return _send_via_bot_token(text)
    elif SLACK_WEBHOOK_URL:
        return _send_via_webhook(text)
    return False
