"""MarketContext for Hyperliquid — aggregated indicators for GOLD/SILVER signals."""

from dataclasses import dataclass
from market_data.fetcher import fetch_fear_greed, fetch_funding_rate, fetch_open_interest

# Thresholds for signal adjustment
FG_EXTREME_FEAR = 20
FG_EXTREME_GREED = 80
FG_MILD_BONUS = 5
FG_EXTREME_BONUS = 10

FUNDING_MILD = 0.0003
FUNDING_EXTREME = 0.001
FUNDING_MILD_BONUS = 5
FUNDING_EXTREME_BONUS = 10

MAX_ADJUSTMENT = 15


@dataclass
class MarketContext:
    fear_greed: int = None
    fear_greed_label: str = None
    fg_avg_7d: int = None
    fg_trend: str = None
    funding_rate: float = None
    open_interest: float = None
    oi_value_usd: float = None

    def strength_adjustment(self, signal_dir: str, coin: str = None) -> int:
        """Calculate strength modifier from market context. Positive = boost, negative = dampen."""
        adj = 0

        # Fear & Greed — contrarian
        if self.fear_greed is not None:
            fg = self.fear_greed
            if fg < FG_EXTREME_FEAR:
                adj += FG_EXTREME_BONUS if signal_dir == "LONG" else -FG_MILD_BONUS
            elif fg < 40:
                adj += FG_MILD_BONUS if signal_dir == "LONG" else 0
            elif fg > FG_EXTREME_GREED:
                adj += FG_EXTREME_BONUS if signal_dir == "SHORT" else -FG_MILD_BONUS
            elif fg > 60:
                adj += FG_MILD_BONUS if signal_dir == "SHORT" else 0

        # Funding Rate — contrarian
        if self.funding_rate is not None:
            fr = self.funding_rate
            if fr > FUNDING_EXTREME:
                adj += FUNDING_EXTREME_BONUS if signal_dir == "SHORT" else -FUNDING_MILD_BONUS
            elif fr > FUNDING_MILD:
                adj += FUNDING_MILD_BONUS if signal_dir == "SHORT" else 0
            elif fr < -FUNDING_EXTREME:
                adj += FUNDING_EXTREME_BONUS if signal_dir == "LONG" else -FUNDING_MILD_BONUS
            elif fr < -FUNDING_MILD:
                adj += FUNDING_MILD_BONUS if signal_dir == "LONG" else 0

        return max(-MAX_ADJUSTMENT, min(MAX_ADJUSTMENT, adj))

    def summary_str(self) -> str:
        parts = []
        if self.fear_greed is not None:
            parts.append(f"F&G={self.fear_greed}({self.fear_greed_label or ''})")
            if self.fg_avg_7d:
                parts.append(f"7d-avg={self.fg_avg_7d}")
        if self.funding_rate is not None:
            parts.append(f"FR={self.funding_rate * 100:+.4f}%")
        if self.oi_value_usd is not None:
            oi = self.oi_value_usd
            if oi >= 1e9:
                parts.append(f"OI=${oi/1e9:.1f}B")
            elif oi >= 1e6:
                parts.append(f"OI=${oi/1e6:.0f}M")
        return " ".join(parts)

    def to_dict(self) -> dict:
        return {
            "fear_greed": self.fear_greed,
            "fear_greed_label": self.fear_greed_label,
            "fg_avg_7d": self.fg_avg_7d,
            "funding_rate": self.funding_rate,
            "open_interest": self.open_interest,
            "oi_value_usd": self.oi_value_usd,
        }


def fetch_market_context(coin: str) -> MarketContext:
    """Fetch all market indicators for a HL coin. Each fetch is independent."""
    ctx = MarketContext()

    fg = fetch_fear_greed()
    if fg:
        ctx.fear_greed = fg["value"]
        ctx.fear_greed_label = fg["label"]
        ctx.fg_avg_7d = fg.get("avg_7d")
        ctx.fg_trend = fg.get("trend")

    fr = fetch_funding_rate(coin)
    if fr:
        ctx.funding_rate = fr["rate"]

    oi = fetch_open_interest(coin)
    if oi:
        ctx.open_interest = oi["oi"]
        ctx.oi_value_usd = oi.get("oi_value_usd")

    return ctx
