import { getDb } from "@/lib/mongodb";

export async function getCachedGoldCandles(interval, { limit = 500, from = null, to = null } = {}) {
  if (!["5m", "15m", "1h", "4h"].includes(interval)) return null;
  try {
    const db = await getDb("gold-gc-signals");
    const query = { coin: "GOLD", timeframe: interval, close_time: { $lte: new Date() } };
    if (from != null) query.open_time = { $gte: new Date(from * 1000), $lte: new Date(to * 1000) };
    const stored = await db.collection("market_candles")
      .find(query)
      .sort({ open_time: -1 })
      .limit(limit)
      .toArray();
    if (!stored.length) return null;
    // For live requests, never label an old scanner snapshot as a current quote.
    // Historical chart ranges are allowed to return older cached candles.
    if (from == null) {
      const maxAgeMs = { "5m": 15 * 60_000, "15m": 45 * 60_000, "1h": 3 * 60 * 60_000, "4h": 10 * 60 * 60_000 }[interval];
      const newestClose = stored[0].close_time instanceof Date
        ? stored[0].close_time.getTime()
        : new Date(stored[0].close_time).getTime();
      if (!Number.isFinite(newestClose) || Date.now() - newestClose > maxAgeMs) return null;
    }
    return stored.reverse().map((candle) => ({
      time: Math.floor(candle.open_time.getTime() / 1000),
      open: candle.open,
      high: candle.high,
      low: candle.low,
      close: candle.close,
      volume: candle.volume,
      close_time: candle.close_time,
      stored_at: candle.stored_at,
    }));
  } catch (error) {
    console.error("Gold scanner candle cache unavailable:", error.name);
    return null;
  }
}
