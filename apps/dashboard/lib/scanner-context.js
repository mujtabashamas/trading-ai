import { getDb } from "@/lib/mongodb";

const SOURCES = {
  ZEC: { db: "binance-signals", source: "Binance USDⓈ-M Futures ZECUSDT" },
  GOLD: { db: "gold-gc-signals", source: "Yahoo Finance GC=F" },
};
const MAX_AGE = { "5m": 10 * 60_000, "15m": 30 * 60_000, "1h": 2 * 60 * 60_000, "4h": 8 * 60 * 60_000 };

export async function getLatestScannerContext(instrument) {
  const config = SOURCES[instrument];
  if (!config) return { status: "unavailable", source: null, signals: [] };
  try {
    const db = await getDb(config.db);
    const documents = await db.collection("tracker_signals")
      .find({ coin: instrument })
      .sort({ time: -1 })
      .limit(100)
      .toArray();
    const latestByTimeframe = new Map();
    for (const doc of documents) {
      if (!latestByTimeframe.has(doc.timeframe)) latestByTimeframe.set(doc.timeframe, doc);
    }
    const now = Date.now();
    const signals = [...latestByTimeframe.values()].map((doc) => {
      const scannedAt = doc.time ? new Date(doc.time) : null;
      const candleAt = doc.candle_close_time ? new Date(doc.candle_close_time) : null;
      const validCandleAt = candleAt && Number.isFinite(candleAt.getTime()) ? candleAt : null;
      const validScannedAt = scannedAt && Number.isFinite(scannedAt.getTime()) ? scannedAt : null;
      const freshnessAt = validCandleAt || validScannedAt;
      const stale = !freshnessAt || now - freshnessAt.getTime() > (MAX_AGE[doc.timeframe] || 2 * 60 * 60_000);
      return {
        timeframe: doc.timeframe,
        signal: doc.signal || "UNKNOWN",
        strength: Number.isFinite(doc.strength) ? doc.strength : null,
        regime: doc.regime || "UNKNOWN",
        close: Number.isFinite(doc.close) ? doc.close : null,
        adx: Number.isFinite(doc.adx) ? doc.adx : null,
        rsi: Number.isFinite(doc.rsi) ? doc.rsi : null,
        ema_8: Number.isFinite(doc.ema_8) ? doc.ema_8 : null,
        ema_21: Number.isFinite(doc.ema_21) ? doc.ema_21 : null,
        ema_55: Number.isFinite(doc.ema_55) ? doc.ema_55 : null,
        reason: doc.reason || "",
        strategy_id: doc.strategy_id || null,
        candle_close_time: validCandleAt?.toISOString() || null,
        scanned_at: validScannedAt?.toISOString() || null,
        stale,
      };
    }).sort((a, b) => a.timeframe.localeCompare(b.timeframe));
    return { status: signals.length ? "available" : "no_scanner_records", source: config.source, signals };
  } catch (error) {
    console.error(`${instrument} scanner context unavailable:`, error.message);
    return { status: "unavailable", source: config.source, signals: [] };
  }
}
