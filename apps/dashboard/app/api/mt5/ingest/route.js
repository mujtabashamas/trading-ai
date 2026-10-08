import { NextResponse } from "next/server";
import { writeMt5Snapshot } from "@/lib/mt5-bridge";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

function validNumber(value, positive = false) {
  return Number.isFinite(Number(value)) && (!positive || Number(value) > 0);
}

export async function POST(request) {
  if (!process.env.MT5_BRIDGE_TOKEN || request.headers.get("x-bridge-token") !== process.env.MT5_BRIDGE_TOKEN) {
    return NextResponse.json({ error: "Invalid bridge token" }, { status: 401 });
  }
  let body;
  try { body = await request.json(); } catch { return NextResponse.json({ error: "Invalid JSON" }, { status: 400 }); }
  const validSymbol = typeof body?.symbol === "string" && /^(XAUUSD|ZECUSD)[A-Za-z0-9._-]{0,16}$/.test(body.symbol);
  const instrument = validSymbol && body.symbol.startsWith("XAUUSD") ? "GOLD"
    : validSymbol && body.symbol.startsWith("ZECUSD") ? "ZEC" : null;
  if (!instrument || !body.quote || !validNumber(body.quote.time, true) ||
      !validNumber(body.quote.bid, true) || !validNumber(body.quote.ask, true) || body.quote.ask < body.quote.bid) {
    return NextResponse.json({ error: "Expected a valid Vantage XAUUSD or ZECUSD quote" }, { status: 400 });
  }
  const fallbackOffset = Number(process.env.MT5_BRIDGE_UTC_OFFSET_SECONDS || 10_800);
  const offsetSeconds = Number.isInteger(body.utcOffsetSeconds) && Math.abs(body.utcOffsetSeconds) <= 50_400
    ? body.utcOffsetSeconds
    : fallbackOffset;
  const quote = {
    time: Math.floor(Number(body.quote.time) - offsetSeconds),
    bid: Number(body.quote.bid),
    ask: Number(body.quote.ask),
    last: validNumber(body.quote.last, true) ? Number(body.quote.last) : null,
  };
  const bars = Array.isArray(body.bars) ? body.bars.slice(-5000).filter((bar) =>
    validNumber(bar.time, true) && [bar.open, bar.high, bar.low, bar.close].every((value) => validNumber(value, true)) &&
    bar.high >= bar.low
  ).map((bar) => ({ time: Math.floor(Number(bar.time) - offsetSeconds), open: Number(bar.open), high: Number(bar.high), low: Number(bar.low), close: Number(bar.close), volume: Math.max(0, Number(bar.volume) || 0) })) : [];
  const seconds = Array.isArray(body.seconds) ? body.seconds.slice(-60).filter((bar) =>
    validNumber(bar.time, true) && [bar.open, bar.high, bar.low, bar.close].every((value) => validNumber(value, true)) && bar.high >= bar.low
  ).map((bar) => ({ time: Math.floor(Number(bar.time) - offsetSeconds), open: Number(bar.open), high: Number(bar.high), low: Number(bar.low), close: Number(bar.close), volume: Math.max(0, Number(bar.volume) || 0) })) : [];
  const histories = {};
  for (const timeframe of ["5m", "15m", "1h", "4h", "1d"]) {
    const incoming = body.history?.[timeframe];
    histories[timeframe] = Array.isArray(incoming) ? incoming.slice(-5000).filter((bar) =>
      validNumber(bar.time, true) && [bar.open, bar.high, bar.low, bar.close].every((value) => validNumber(value, true)) && bar.high >= bar.low
    ).map((bar) => ({ time: Math.floor(Number(bar.time) - offsetSeconds), open: Number(bar.open), high: Number(bar.high), low: Number(bar.low), close: Number(bar.close), volume: Math.max(0, Number(bar.volume) || 0) })) : [];
  }
  const metadata = {};
  for (const key of ["digits", "point", "tickSize", "tickValue", "contractSize"]) {
    if (validNumber(body[key])) metadata[key] = Number(body[key]);
  }
  try {
    await writeMt5Snapshot({ instrument, symbol: body.symbol, quote, bars, seconds, histories, ...metadata });
    return NextResponse.json({ ok: true, instrument, received: Date.now() });
  } catch (error) {
    console.error("MT5 bridge write failed:", error.message);
    return NextResponse.json({ error: "Could not store MT5 market update" }, { status: 500 });
  }
}
