import { NextResponse } from "next/server";
import { appendBotEvent, updateBot } from "@/lib/demo-bots";
import { normalizeBotPositions, normalizeBotTradeHistory, normalizeDemoPositions, normalizeDemoTradeHistory } from "@/lib/mt5-bot-report.mjs";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(request) {
  if (!process.env.MT5_BRIDGE_TOKEN || request.headers.get("x-bridge-token") !== process.env.MT5_BRIDGE_TOKEN) {
    return NextResponse.json({ error: "Invalid bridge token" }, { status: 401 });
  }
  let body;
  try { body = await request.json(); } catch { return NextResponse.json({ error: "Invalid JSON" }, { status: 400 }); }
  const instrument = String(body.instrument || "").toUpperCase();
  if (!["GOLD", "ZEC"].includes(instrument) || !["DEMO", "BLOCKED", "PAUSED"].includes(body.accountMode) || typeof body.status !== "string") {
    return NextResponse.json({ error: "Invalid bot status report" }, { status: 400 });
  }
  const status = {
    reportVersion: Number.isInteger(Number(body.reportVersion)) ? Number(body.reportVersion) : 1,
    accountMode: body.accountMode,
    enabled: body.enabled === true,
    symbol: String(body.symbol || "").slice(0, 32),
    equity: Number.isFinite(Number(body.equity)) ? Number(body.equity) : null,
    balance: Number.isFinite(Number(body.balance)) ? Number(body.balance) : null,
    floatingPnl: Number.isFinite(Number(body.floatingPnl)) ? Number(body.floatingPnl) : null,
    openPositions: Number.isInteger(Number(body.openPositions)) ? Number(body.openPositions) : 0,
    dailyTrades: Number.isInteger(Number(body.dailyTrades)) ? Number(body.dailyTrades) : 0,
    dailyPnl: Number.isFinite(Number(body.dailyPnl)) ? Number(body.dailyPnl) : null,
    signal: ["LONG", "SHORT", "WAIT"].includes(body.signal) ? body.signal : "WAIT",
    positions: normalizeBotPositions(body.positions),
    tradeHistory: normalizeBotTradeHistory(body.tradeHistory),
    demoPositions: normalizeDemoPositions(body.demoPositions),
    demoTradeHistory: normalizeDemoTradeHistory(body.demoTradeHistory),
    updatedAt: new Date().toISOString(),
  };
  const saved = await updateBot(instrument, { status });
  if (body.event && typeof body.event.type === "string") {
    const event = { type: body.event.type.slice(0, 40), message: String(body.event.message || "").slice(0, 240), time: status.updatedAt };
    await appendBotEvent(instrument, event);
  }
  return NextResponse.json({ ok: true, enabled: saved.enabled });
}
