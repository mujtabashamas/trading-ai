"""Discover ZEC trader wallets from Hyperliquid."""
import time
from hl_bot_scanner.hl_api import get_recent_trades

RATE_LIMIT_DELAY = 0.25


def discover_wallets(coin: str) -> set:
    """Get unique wallet addresses from recent trades for a coin.

    The recentTrades endpoint returns ~10 trades, each with a 'users' array
    containing both buyer and seller wallet addresses.
    """
    wallets = set()
    try:
        trades = get_recent_trades(coin)
        for trade in trades:
            for user in trade.get("users", []):
                if user:
                    wallets.add(user.lower())
        print(f"Found {len(wallets)} unique wallets from {len(trades)} recent {coin} trades")
    except Exception as e:
        print(f"[!] Error fetching recent trades: {e}")
    return wallets
