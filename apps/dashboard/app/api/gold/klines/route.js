import { NextResponse } from "next/server";
import { checkAuth } from "@/lib/auth";
import { getCachedGoldCandles } from "@/lib/gold-market-data";

export const dynamic = "force-dynamic";
const cache = new Map();
const TTL_MS = 30_000;
const intervalConfig = {
  "1m": { yahoo: "1m", range: "7d", ms: 60_000 },
  "5m": { yahoo: "5m", range: "60d", ms: 300_000 },
  "15m": { yahoo: "15m", range: "60d", ms: 900_000 },
  "1h": { yahoo: "1h", range: "730d", ms: 3_600_000 },
  "4h": { yahoo: "1h", range: "730d", ms: 14_400_000, resample: true },
  "1d": { yahoo: "1d", range: "5y", ms: 86_400_000 },
};

function resampleFourHour(candles) {
  const buckets = new Map();
  for (const candle of candles) {
    const bucketTime = Math.floor(candle.time / 14_400) * 14_400;
    const bucket = buckets.get(bucketTime);
    if (!bucket) {
      buckets.set(bucketTime, { ...candle, time: bucketTime, firstHour: candle.time, lastHour: candle.time, hourCount: 1 });
      continue;
    }
    bucket.high = Math.max(bucket.high, candle.high);
    bucket.low = Math.min(bucket.low, candle.low);
    bucket.close = candle.close;
    bucket.volume += candle.volume;
    bucket.lastHour = candle.time;
    bucket.hourCount += 1;
  }
  // Yahoo omits hours around the futures maintenance break. Exclude partial
  // and discontinuous groups instead of presenting them as full 4h candles.
  return [...buckets.values()].filter((bucket) =>
    bucket.hourCount === 4 && bucket.firstHour === bucket.time &&
    bucket.lastHour - bucket.firstHour === 10_800
  ).map(({ firstHour, lastHour, hourCount, ...candle }) => candle);
}

async function cachedScannerCandles(interval, limit, from, to) {
  const ordered = await getCachedGoldCandles(interval, { limit, from, to });
  if (!ordered) return null;
    const latest = ordered[ordered.length - 1];
    return NextResponse.json({
      candles: ordered.map(({ time, open, high, low, close, volume }) => ({ time, open, high, low, close, volume })),
      coin: "GOLD",
      symbol: "GC=F",
      interval,
      source: "Yahoo Finance GC=F · scanner candle cache",
      product: "COMEX gold futures continuous contract proxy",
      researchProxy: true,
      cacheFallback: true,
      lastUpdated: latest.stored_at?.toISOString?.() || null,
      latestCandleClose: latest.close_time?.toISOString?.() || null,
    });
}

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;

  const params = new URL(request.url).searchParams;
  const interval = params.get("interval") || "1h";
  const requestedLimit = parseInt(params.get("limit") || "200", 10);
  const fromValue = params.get("from");
  const toValue = params.get("to");
  const from = fromValue == null ? null : Number(fromValue);
  const to = toValue == null ? null : Number(toValue);
  if (!Number.isInteger(requestedLimit) || requestedLimit < 1) {
    return NextResponse.json({ error: "Invalid candle limit" }, { status: 400 });
  }
  if ((fromValue == null) !== (toValue == null) || (fromValue != null &&
      (!Number.isSafeInteger(from) || !Number.isSafeInteger(to) || from < 0 || to <= from))) {
    return NextResponse.json({ error: "Invalid candle time range" }, { status: 400 });
  }
  const limit = Math.min(requestedLimit, 500);
  const config = intervalConfig[interval];
  if (!config) return NextResponse.json({ error: "Unsupported Gold interval" }, { status: 400 });

  const cacheKey = `${interval}:${limit}:${from ?? "latest"}:${to ?? "latest"}`;
  const cached = cache.get(cacheKey);
  if (cached && Date.now() - cached.time < TTL_MS) return NextResponse.json(cached.data);

  try {
    const url = new URL("https://query1.finance.yahoo.com/v8/finance/chart/GC=F");
    url.searchParams.set("interval", config.yahoo);
    if (from == null) {
      url.searchParams.set("range", config.range);
    } else {
      // 4h bars are resampled from 1h source candles; fetch one prior 4h
      // bucket so the first requested candle can still be checked complete.
      const marginSeconds = config.resample ? Math.ceil(14_400_000 / 1000) : 0;
      url.searchParams.set("period1", String(Math.max(0, from - marginSeconds)));
      url.searchParams.set("period2", String(to + 1));
    }
    const response = await fetch(url, {
      headers: { "User-Agent": "Mozilla/5.0 trading-study-workspace" },
      next: { revalidate: 30 },
      signal: AbortSignal.timeout(8_000),
    });
    if (!response.ok) {
      const fallback = await cachedScannerCandles(interval, limit, from, to);
      return fallback || NextResponse.json({ error: "Yahoo Finance Gold data unavailable and no scanner candle cache is available" }, { status: 502 });
    }

    const payload = await response.json();
    const result = payload.chart?.result?.[0];
    if (!result) {
      const fallback = await cachedScannerCandles(interval, limit, from, to);
      return fallback || NextResponse.json({ error: "Yahoo Finance returned no GC=F candles and no scanner candle cache is available" }, { status: 502 });
    }
    const quote = result.indicators?.quote?.[0] || {};
    const rawCandles = (result.timestamp || []).map((time, index) => ({
      time,
      open: quote.open?.[index],
      high: quote.high?.[index],
      low: quote.low?.[index],
      close: quote.close?.[index],
      volume: quote.volume?.[index] || 0,
    })).filter((c) => [c.open, c.high, c.low, c.close].every(Number.isFinite));

    // Match the scanner's completed-bar behavior: never serve the active bar
    // as if its OHLC values were final.
    let candles = (config.resample ? resampleFourHour(rawCandles) : rawCandles)
      .filter((c) => (c.time * 1000 + config.ms) <= Date.now());
    if (from != null) candles = candles.filter((c) => c.time >= from && c.time <= to);
    candles = candles.slice(-limit);
    if (!candles.length) {
      const fallback = await cachedScannerCandles(interval, limit, from, to);
      if (fallback) return fallback;
    }
    const data = {
      candles,
      coin: "GOLD",
      symbol: "GC=F",
      interval,
      source: "Yahoo Finance GC=F",
      product: "COMEX gold futures continuous contract proxy",
      researchProxy: true,
      lastUpdated: new Date().toISOString(),
    };
    cache.set(cacheKey, { data, time: Date.now() });
    return NextResponse.json(data);
  } catch (error) {
    console.error("Gold klines fetch failed:", error.name);
    const fallback = await cachedScannerCandles(interval, limit, from, to);
    return fallback || NextResponse.json({ error: "Yahoo Finance timed out and no scanner candle cache is available" }, { status: 502 });
  }
}
