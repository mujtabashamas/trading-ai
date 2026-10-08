import { NextResponse } from "next/server";
import { checkAuth } from "@/lib/auth";
import { getBotStore, hasFreshDemoHeartbeat, updateBot } from "@/lib/demo-bots";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;
  let body;
  try { body = await request.json(); } catch { return NextResponse.json({ error: "Invalid JSON" }, { status: 400 }); }
  const instrument = String(body.instrument || "").toUpperCase();
  if (!["GOLD", "ZEC"].includes(instrument)) return NextResponse.json({ error: "Unsupported bot" }, { status: 400 });
  const riskPercent = Number(body.riskPercent), maxDailyLossPercent = Number(body.maxDailyLossPercent), maxTradesPerDay = Number(body.maxTradesPerDay);
  if (!Number.isFinite(riskPercent) || riskPercent < 0.1 || riskPercent > 0.25 ||
      !Number.isFinite(maxDailyLossPercent) || maxDailyLossPercent < 0.5 || maxDailyLossPercent > 1 ||
      !Number.isInteger(maxTradesPerDay) || maxTradesPerDay < 1 || maxTradesPerDay > 3 || typeof body.enabled !== "boolean") {
    return NextResponse.json({ error: "Bot settings are outside the allowed demo limits" }, { status: 400 });
  }
  if (body.enabled) {
    const current = (await getBotStore())[instrument];
    if (!hasFreshDemoHeartbeat(current)) {
      return NextResponse.json({ error: "A fresh MT5 demo heartbeat is required before enabling this agent" }, { status: 409 });
    }
  }
  const bot = await updateBot(instrument, { enabled: body.enabled, riskPercent, maxDailyLossPercent, maxTradesPerDay });
  return NextResponse.json({ ok: true, bot });
}
