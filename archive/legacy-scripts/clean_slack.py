#!/usr/bin/env python3
"""Delete messages from a Slack channel using the Bot Token API.

Only deletes messages the bot can delete (its own messages).
Skips system messages (joins, bot_add, etc.) automatically.

Usage:
    python clean_slack.py [--days N] [--yes]

Reads SLACK_BOT_TOKEN and SLACK_CHANNEL_ID from:
  1. Environment variables
  2. .env in current directory
  3. binance-signal-generator/.env
"""

import json
import os
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path


def load_env():
    """Load .env files into os.environ."""
    for envfile in [".env", "binance-signal-generator/.env"]:
        p = Path(envfile)
        if not p.exists():
            continue
        with open(p) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip("'\"")
                if key and key not in os.environ:
                    os.environ[key] = value


def get_bot_user_id(token):
    """Get the bot's user ID from auth.test (messages we post have this as 'user')."""
    data = slack_api("auth.test", token)
    if not data.get("ok"):
        return None
    return data.get("user_id")


def slack_api(method, token, params=None, post_data=None):
    """Call a Slack API method."""
    url = f"https://slack.com/api/{method}"
    if params:
        url += "?" + "&".join(f"{k}={v}" for k, v in params.items())

    headers = {"Authorization": f"Bearer {token}"}

    if post_data:
        data = json.dumps(post_data).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
        req = urllib.request.Request(url, data=data, headers=headers)
    else:
        req = urllib.request.Request(url, headers=headers)

    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_all_messages(token, channel, oldest=None):
    """Fetch all messages from a channel, paginating automatically."""
    messages = []
    cursor = None

    while True:
        params = {"channel": channel, "limit": "200"}
        if cursor:
            params["cursor"] = cursor
        if oldest:
            params["oldest"] = str(oldest)

        data = slack_api("conversations.history", token, params=params)
        if not data.get("ok"):
            print(f"Error fetching messages: {data.get('error')}")
            sys.exit(1)

        msgs = data.get("messages", [])
        messages.extend(msgs)
        print(f"  Fetched {len(messages)} messages...", end="\r")

        if not data.get("has_more"):
            break
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break

    print(f"  Fetched {len(messages)} messages total.    ")
    return messages


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Delete Slack channel messages")
    parser.add_argument("--days", type=int, help="Only delete messages older than N days")
    parser.add_argument("--yes", action="store_true", help="Skip confirmation prompt")
    parser.add_argument("--token", help="Slack bot token (overrides env)")
    parser.add_argument("--channel", help="Slack channel ID (overrides env)")
    args = parser.parse_args()

    load_env()

    token = args.token or os.environ.get("SLACK_BOT_TOKEN", "")
    channel = args.channel or os.environ.get("SLACK_CHANNEL_ID", "")

    if not token:
        print("Error: SLACK_BOT_TOKEN not set. Use --token or set in .env")
        sys.exit(1)
    if not channel:
        print("Error: SLACK_CHANNEL_ID not set. Use --channel or set in .env")
        sys.exit(1)

    # Calculate oldest timestamp
    oldest = None
    if args.days:
        oldest = int(time.time()) - (args.days * 86400)

    bot_user_id = get_bot_user_id(token)
    if not bot_user_id:
        print("Error: Could not get bot user ID from auth.test")
        sys.exit(1)
    print(f"Bot user ID: {bot_user_id} (only our messages will be deleted)")

    print(f"Fetching messages from channel {channel}...")
    messages = fetch_all_messages(token, channel, oldest)

    if not messages:
        print("No messages found.")
        return

    # Keep only messages posted by this bot (we can only delete our own)
    deletable = [m for m in messages if m.get("user") == bot_user_id]
    skipped = len(messages) - len(deletable)

    print(f"Found {len(deletable)} bot messages ({skipped} other messages skipped)")

    if not deletable:
        print("Nothing to delete.")
        return

    if not args.yes:
        reply = input("Delete these messages? (y/N): ").strip().lower()
        if reply != "y":
            print("Aborted.")
            return

    # Delete messages with rate limiting
    deleted = 0
    failed = 0
    for i, msg in enumerate(deletable):
        ts = msg["ts"]
        try:
            result = slack_api("chat.delete", token,
                               post_data={"channel": channel, "ts": ts})
            if result.get("ok"):
                deleted += 1
            else:
                error = result.get("error", "unknown")
                if error == "ratelimited":
                    retry_after = int(result.get("headers", {}).get("Retry-After", 2))
                    time.sleep(retry_after)
                    # Retry once
                    result = slack_api("chat.delete", token,
                                       post_data={"channel": channel, "ts": ts})
                    if result.get("ok"):
                        deleted += 1
                    else:
                        failed += 1
                else:
                    failed += 1
        except Exception:
            failed += 1

        print(f"  Deleted {deleted}/{len(deletable)} ({failed} failed)    ", end="\r")

        # Slack rate limit: ~50 requests per minute for chat.delete
        # Sleep 1.2s to stay safe
        if (i + 1) % 45 == 0:
            time.sleep(3)  # extra pause every 45 deletes
        else:
            time.sleep(0.3)  # faster than 1s, still safe

    print(f"\nDone! Deleted {deleted}, failed {failed}, skipped {skipped} non-bot messages.")


if __name__ == "__main__":
    main()
