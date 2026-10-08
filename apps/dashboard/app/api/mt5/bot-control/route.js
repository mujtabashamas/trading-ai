import { NextResponse } from "next/server";
import { getBotStore, hasFreshDemoHeartbeat, updateBot } from "@/lib/demo-bots";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request) {
  if (!process.env.MT5_BRIDGE_TOKEN || request.headers.get("x-bridge-token") !== process.env.MT5_BRIDGE_TOKEN) {
    return NextResponse.json({ error: "Invalid bridge token" }, { status: 401 });
  }
  const params = new URL(request.url).searchParams;
  const instrument = (params.get("instrument") || "").toUpperCase();
  if (!["GOLD", "ZEC"].includes(instrument)) return NextResponse.json({ error: "Unsupported bot" }, { status: 400 });
  let bot = (await getBotStore())[instrument];
  const demoHeartbeatFresh = hasFreshDemoHeartbeat(bot);
  if (bot.enabled && !demoHeartbeatFresh) bot = await updateBot(instrument, { enabled: false });
  return NextResponse.json({ instrument, enabled: Boolean(bot.enabled && demoHeartbeatFresh), riskPercent: bot.riskPercent, maxDailyLossPercent: bot.maxDailyLossPercent, maxTradesPerDay: bot.maxTradesPerDay });
}
