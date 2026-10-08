import { NextResponse } from "next/server";
import { checkAuth } from "@/lib/auth";

let cache = {};
const CACHE_TTL = 10000;

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;

  const { searchParams } = new URL(request.url);
  const coin = (searchParams.get("coin") || "").toUpperCase();
  const interval = searchParams.get("interval") || "1h";
  const limit = Math.min(parseInt(searchParams.get("limit") || "200"), 500);
  const fromValue = searchParams.get("from");
  const toValue = searchParams.get("to");
  const from = fromValue == null ? null : Number(fromValue);
  const to = toValue == null ? null : Number(toValue);

  if (coin !== "ZEC") {
    return NextResponse.json({ error: "Only ZEC futures data is enabled" }, { status: 400 });
  }
  if (!["1m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d", "3d", "1w", "1M"].includes(interval)) {
    return NextResponse.json({ error: "Unsupported interval" }, { status: 400 });
  }
  if (!Number.isInteger(limit) || limit < 1) {
    return NextResponse.json({ error: "Invalid candle limit" }, { status: 400 });
  }
  if ((fromValue == null) !== (toValue == null) || (fromValue != null &&
      (!Number.isSafeInteger(from) || !Number.isSafeInteger(to) || from < 0 || to <= from))) {
    return NextResponse.json({ error: "Invalid candle time range" }, { status: 400 });
  }

  const cacheKey = `${coin}_${interval}_${limit}_${from ?? "latest"}_${to ?? "latest"}`;
  const cached = cache[cacheKey];
  if (cached && Date.now() - cached.ts < CACHE_TTL) {
    return NextResponse.json(cached.data);
  }

  try {
    const url = new URL("https://fapi.binance.com/fapi/v1/klines");
    url.searchParams.set("symbol", `${coin}USDT`);
    url.searchParams.set("interval", interval);
    url.searchParams.set("limit", String(limit));
    if (to != null) url.searchParams.set("endTime", String(to * 1000));
    const res = await fetch(url);
    if (!res.ok) {
      return NextResponse.json({ error: "Binance API error" }, { status: res.status });
    }

    const raw = await res.json();
    // Binance includes the currently forming candle in klines. Exclude it so
    // indicators and the chart only consume completed OHLCV bars, matching the
    // scanner and Gold endpoint.
    if (!Array.isArray(raw)) return NextResponse.json({ error: "Binance returned invalid candle data" }, { status: 502 });
    const completed = raw.filter((k) => Number(k[6]) < Date.now() &&
      (from == null || (Number(k[0]) / 1000 >= from && Number(k[0]) / 1000 <= to)));
    const candles = completed.map((k) => ({
      time: Math.floor(k[0] / 1000),
      open: parseFloat(k[1]),
      high: parseFloat(k[2]),
      low: parseFloat(k[3]),
      close: parseFloat(k[4]),
      volume: parseFloat(k[5]),
    }));

    const data = { candles, coin, interval, source: "Binance USDⓈ-M Futures ZECUSDT", lastUpdated: new Date().toISOString() };
    cache[cacheKey] = { data, ts: Date.now() };

    return NextResponse.json(data);
  } catch (e) {
    console.error("Klines API error:", e);
    return NextResponse.json({ error: "Failed to fetch klines" }, { status: 500 });
  }
}
