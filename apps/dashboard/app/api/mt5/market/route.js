import { NextResponse } from "next/server";
import { checkAuth } from "@/lib/auth";
import { getMt5Market, makeBars } from "@/lib/mt5-bridge";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
const intervalSeconds = { "1S": 1, "5S": 5, "15S": 15, "1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400 };

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;
  const params = new URL(request.url).searchParams;
  const timeframe = params.get("interval") || "1m";
  const requestedInstrument = (params.get("coin") || "GOLD").toUpperCase();
  if (!["GOLD", "XAUUSD", "ZEC", "ZECUSD"].includes(requestedInstrument)) {
    return NextResponse.json({ error: "Unsupported MT5 instrument" }, { status: 400 });
  }
  const instrument = requestedInstrument === "ZEC" || requestedInstrument === "ZECUSD" ? "ZEC" : "GOLD";
  const seconds = intervalSeconds[timeframe];
  if (!seconds) return NextResponse.json({ error: "Unsupported MT5 chart interval" }, { status: 400 });
  const requestedLimit = Number(params.get("limit") || 500);
  if (!Number.isInteger(requestedLimit) || requestedLimit < 1) return NextResponse.json({ error: "Invalid chart limit" }, { status: 400 });
  const limit = Math.min(requestedLimit, 5000);
  const fromRaw = params.get("from"), toRaw = params.get("to");
  const from = fromRaw == null ? null : Number(fromRaw), to = toRaw == null ? null : Number(toRaw);
  if ((fromRaw == null) !== (toRaw == null) || (from != null && (!Number.isSafeInteger(from) || !Number.isSafeInteger(to) || to <= from))) {
    return NextResponse.json({ error: "Invalid time range" }, { status: 400 });
  }
  const store = await getMt5Market(instrument);
  const candles = makeBars(store, seconds, from, to, limit, timeframe);
  const cutoff = Date.now() / 1000 - 86_400;
  const recentBars = store.bars.filter((bar) => bar.time >= cutoff);
  const stale = !store.quote || Date.now() - store.quote.time * 1000 > 15_000;
  return NextResponse.json({
    candles,
    quote: store.quote,
    stats24h: recentBars.length ? { high: Math.max(...recentBars.map((bar) => bar.high)), low: Math.min(...recentBars.map((bar) => bar.low)) } : null,
    connected: !stale,
    stale,
    lastUpdated: store.quote?.time ? new Date(store.quote.time * 1000).toISOString() : null,
    lastReceived: store.quote?.receivedAt ? new Date(store.quote.receivedAt).toISOString() : null,
    symbol: store.quote?.symbol || (instrument === "ZEC" ? "ZECUSD" : "XAUUSD"),
    product: instrument === "ZEC" ? "Vantage Markets ZECUSD CFD" : "Vantage Markets XAUUSD CFD",
    source: "Vantage Markets MT5 demo",
    interval: timeframe,
    warning: seconds < 60 ? "Second bars are aggregated from ticks received while the bridge is running; history begins when streaming starts." : null,
  });
}
