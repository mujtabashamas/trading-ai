import { NextResponse } from "next/server";
import { getDb } from "@/lib/mongodb";
import { checkAuth } from "@/lib/auth";

const cache = new Map();

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;
  const params = new URL(request.url).searchParams;
  const view = params.get("view") === "tracker" ? "tracker" : "trades";
  const limit = Math.max(1, Math.min(parseInt(params.get("limit") || "20", 10), 100));
  const timeframe = params.get("timeframe") || "";
  const cacheKey = `${view}:${limit}:${timeframe}`;
  const cached = cache.get(cacheKey);
  if (cached && Date.now() - cached.time < 5_000) return NextResponse.json(cached.data);

  try {
    const db = await getDb("gold-gc-signals");
    const collection = db.collection(view === "tracker" ? "tracker_signals" : "signals");
    const query = { coin: "GOLD" };
    if (timeframe) query.timeframe = timeframe;
    const [signals, total] = await Promise.all([
      collection.find(query).sort({ time: -1 }).limit(limit).toArray(),
      collection.countDocuments(query),
    ]);
    const data = {
      signals: signals.map((signal) => ({ ...signal, _id: signal._id.toString() })),
      total,
      source: "Yahoo Finance GC=F",
      researchProxy: true,
    };
    cache.set(cacheKey, { data, time: Date.now() });
    return NextResponse.json(data);
  } catch (error) {
    console.error("Gold signals query failed:", error);
    return NextResponse.json({ error: "Gold research journal is unavailable" }, { status: 503 });
  }
}
