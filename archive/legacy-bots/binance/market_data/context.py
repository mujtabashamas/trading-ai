"""MarketContext — aggregated market indicators for signal evaluation."""

from dataclasses import dataclass, field
from adaptive_strategy.config import (
    MARKET_FG_EXTREME_FEAR, MARKET_FG_FEAR,
    MARKET_FG_GREED, MARKET_FG_EXTREME_GREED,
    MARKET_FG_EXTREME_BONUS, MARKET_FG_MILD_BONUS,
    MARKET_FUNDING_MILD_THRESHOLD, MARKET_FUNDING_EXTREME_THRESHOLD,
    MARKET_FUNDING_MILD_BONUS, MARKET_FUNDING_EXTREME_BONUS,
    MARKET_LS_CROWD_LONG, MARKET_LS_CROWD_SHORT, MARKET_LS_BONUS,
    MARKET_MAX_ADJUSTMENT, MARKET_MAX_ADJUSTMENT_SQUEEZE,
    get_coin_param,
)
from market_data.fetcher import (
    fetch_fear_greed, fetch_funding_rate,
    fetch_long_short_ratio, fetch_open_interest, fetch_oi_trend,
)


@dataclass
class MarketContext:
    """Aggregated external market indicators for a specific coin."""

    fear_greed: int = None
    fear_greed_label: str = None
    funding_rate: float = None
    long_short_ratio: float = None
    long_pct: float = None
    open_interest: float = None
    oi_value_usd: float = None
    oi_trend: str = None
    oi_change_8h_pct: float = None

    def is_short_squeeze(self, coin=None) -> bool:
        """Detect if conditions indicate an active short squeeze.

        Requires both: negative funding below threshold AND high OI.
        Only activates for coins with SQUEEZE_ENABLED=True in COIN_PARAMS.
        """
        if not coin:
            return False
        enabled = get_coin_param(coin, "SQUEEZE_ENABLED")
        if not enabled:
            return False
        funding_thresh = get_coin_param(coin, "SQUEEZE_FUNDING_THRESHOLD")
        oi_min = get_coin_param(coin, "SQUEEZE_OI_USD_MIN")

        funding_ok = (self.funding_rate is not None
                      and self.funding_rate < funding_thresh)
        oi_ok = (self.oi_value_usd is not None
                 and self.oi_value_usd >= oi_min)
        return funding_ok and oi_ok

    def strength_adjustment(self, signal_dir: str, coin: str = None) -> int:
        """Calculate net strength modifier from market context.

        Positive = boost the signal, negative = dampen it.
        Capped at MARKET_MAX_ADJUSTMENT (or higher cap during squeeze).
        """
        adj = 0

        # Fear & Greed — contrarian
        if self.fear_greed is not None:
            fg = self.fear_greed
            if fg < MARKET_FG_EXTREME_FEAR:
                adj += MARKET_FG_EXTREME_BONUS if signal_dir == "LONG" else -MARKET_FG_MILD_BONUS
            elif fg < MARKET_FG_FEAR:
                adj += MARKET_FG_MILD_BONUS if signal_dir == "LONG" else 0
            elif fg > MARKET_FG_EXTREME_GREED:
                adj += MARKET_FG_EXTREME_BONUS if signal_dir == "SHORT" else -MARKET_FG_MILD_BONUS
            elif fg > MARKET_FG_GREED:
                adj += MARKET_FG_MILD_BONUS if signal_dir == "SHORT" else 0

        # Funding Rate — contrarian (positive rate = longs pay, bearish pressure)
        if self.funding_rate is not None:
            fr = self.funding_rate
            if fr > MARKET_FUNDING_EXTREME_THRESHOLD:
                adj += MARKET_FUNDING_EXTREME_BONUS if signal_dir == "SHORT" else -MARKET_FUNDING_MILD_BONUS
            elif fr > MARKET_FUNDING_MILD_THRESHOLD:
                adj += MARKET_FUNDING_MILD_BONUS if signal_dir == "SHORT" else 0
            elif fr < -MARKET_FUNDING_EXTREME_THRESHOLD:
                adj += MARKET_FUNDING_EXTREME_BONUS if signal_dir == "LONG" else -MARKET_FUNDING_MILD_BONUS
            elif fr < -MARKET_FUNDING_MILD_THRESHOLD:
                adj += MARKET_FUNDING_MILD_BONUS if signal_dir == "LONG" else 0

        # Long/Short Ratio — contrarian
        if self.long_short_ratio is not None:
            ls = self.long_short_ratio
            if ls > MARKET_LS_CROWD_LONG:
                adj += MARKET_LS_BONUS if signal_dir == "SHORT" else 0
            elif ls < MARKET_LS_CROWD_SHORT:
                adj += MARKET_LS_BONUS if signal_dir == "LONG" else 0

        # Squeeze boost/penalty (ON TOP of existing adjustments)
        squeeze_active = coin and self.is_short_squeeze(coin)
        if squeeze_active:
            if signal_dir == "LONG":
                adj += get_coin_param(coin, "SQUEEZE_LONG_BOOST")
            elif signal_dir == "SHORT":
                adj += get_coin_param(coin, "SQUEEZE_SHORT_PENALTY")

        # Use higher cap during squeeze so boost/penalty isn't clipped
        cap = MARKET_MAX_ADJUSTMENT_SQUEEZE if squeeze_active else MARKET_MAX_ADJUSTMENT
        return max(-cap, min(cap, adj))

    def summary_str(self, coin=None) -> str:
        """Compact one-line summary for console output."""
        parts = []
        if coin and self.is_short_squeeze(coin):
            parts.append("SQUEEZE")
        if self.fear_greed is not None:
            label = self.fear_greed_label or ""
            parts.append(f"F&G={self.fear_greed}({label})")
        if self.funding_rate is not None:
            parts.append(f"FR={self.funding_rate * 100:+.3f}%")
        if self.long_short_ratio is not None:
            parts.append(f"L/S={self.long_short_ratio:.2f}")
        if self.oi_value_usd is not None:
            oi = self.oi_value_usd
            if oi >= 1e9:
                parts.append(f"OI=${oi / 1e9:.1f}B")
            elif oi >= 1e6:
                parts.append(f"OI=${oi / 1e6:.0f}M")
            else:
                parts.append(f"OI=${oi:,.0f}")
        elif self.open_interest is not None:
            parts.append(f"OI={self.open_interest:.1f}")
        if self.oi_trend:
            parts.append(f"OI-trend={self.oi_trend}({self.oi_change_8h_pct:+.1f}%)")
        return " ".join(parts)

    def to_dict(self) -> dict:
        """Serialize for MongoDB storage."""
        return {
            "fear_greed": self.fear_greed,
            "fear_greed_label": self.fear_greed_label,
            "funding_rate": self.funding_rate,
            "long_short_ratio": self.long_short_ratio,
            "long_pct": self.long_pct,
            "open_interest": self.open_interest,
            "oi_value_usd": self.oi_value_usd,
            "oi_trend": self.oi_trend,
            "oi_change_8h_pct": self.oi_change_8h_pct,
        }


def fetch_market_context(coin: str) -> MarketContext:
    """Fetch all market indicators for a coin and return a MarketContext.

    Each individual fetch is independent — if one fails, the rest still populate.
    """
    ctx = MarketContext()

    # Fear & Greed (global, not per-coin)
    fg = fetch_fear_greed()
    if fg:
        ctx.fear_greed = fg["value"]
        ctx.fear_greed_label = fg["label"]

    # Funding Rate (per-coin)
    fr = fetch_funding_rate(coin)
    if fr:
        ctx.funding_rate = fr["rate"]

    # Long/Short Ratio (per-coin)
    ls = fetch_long_short_ratio(coin)
    if ls:
        ctx.long_short_ratio = ls["ratio"]
        ctx.long_pct = ls["long_pct"]

    # Open Interest (per-coin)
    oi = fetch_open_interest(coin)
    if oi:
        ctx.open_interest = oi["oi"]
        ctx.oi_value_usd = oi.get("oi_value_usd")

    # OI trend (per-coin)
    oi_trend = fetch_oi_trend(coin)
    if oi_trend:
        ctx.oi_trend = oi_trend.get("trend")
        ctx.oi_change_8h_pct = oi_trend.get("oi_change_8h_pct")
        if ctx.oi_value_usd is None:
            ctx.oi_value_usd = oi_trend.get("oi_value_usd")

    return ctx
