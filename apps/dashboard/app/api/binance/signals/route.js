import { NextResponse } from "next/server";
import { getDb } from "@/lib/mongodb";
import { checkAuth } from "@/lib/auth";

let cache = {};
const CACHE_TTL = 5000;

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;

  const { searchParams } = new URL(request.url);
  const page = parseInt(searchParams.get("page") || "1");
  const limit = Math.min(parseInt(searchParams.get("limit") || "20"), 100);
  const search = searchParams.get("q") || "";
  const coin = searchParams.get("coin") || "ZEC";
  const timeframe = searchParams.get("timeframe") || "";
  const signal = searchParams.get("signal") || "";
  const regime = searchParams.get("regime") || "";
  const signalType = searchParams.get("signalType") || "";
  const status = searchParams.get("status") || "";
  const sortBy = searchParams.get("sortBy") || "time";
  const sortDir = searchParams.get("sortDir") === "asc" ? 1 : -1;
  const view = searchParams.get("view") || "trades"; // "trades" | "tracker"

  if (coin && coin.toUpperCase() !== "ZEC") {
    return NextResponse.json({ error: "Only ZEC signals are enabled" }, { status: 400 });
  }

  const skip = (page - 1) * limit;

  const cacheKey = `${view}_${coin}_${timeframe}_${signal}_${regime}_${signalType}_${status}_${sortBy}_${sortDir}_${page}_${limit}_${search}`;
  const cached = cache[cacheKey];
  if (cached && Date.now() - cached.ts < CACHE_TTL) {
    return NextResponse.json(cached.data);
  }

  try {
    const db = await getDb("binance-signals");
    const col = db.collection(view === "tracker" ? "tracker_signals" : "signals");

    const query = {};

    if (search) {
      query.coin = { $regex: search, $options: "i" };
    }
    if (coin) {
      query.coin = coin.toUpperCase();
    }
    if (timeframe) {
      query.timeframe = timeframe;
    }
    if (signal) {
      query.signal = signal.toUpperCase();
    }
    if (regime) {
      query.regime = regime.toUpperCase();
    }
    if (signalType) {
      query.signal_type = signalType.toUpperCase();
    }
    if (view === "trades" && status === "open") {
      query.exit_price = null;
    } else if (view === "trades" && status === "closed") {
      query.exit_price = { $ne: null };
    }

    const [signals, total, coins, timeframes] = await Promise.all([
      col.find(query).sort({ [sortBy]: sortDir }).skip(skip).limit(limit).toArray(),
      col.countDocuments(query),
      col.distinct("coin"),
      col.distinct("timeframe"),
    ]);

    const serialized = signals.map((s) => ({
      ...s,
      _id: s._id.toString(),
    }));

    const data = {
      signals: serialized,
      total,
      page,
      totalPages: Math.ceil(total / limit),
      coins: coins.sort(),
      timeframes,
    };
    cache[cacheKey] = { data, ts: Date.now() };
    return NextResponse.json(data);
  } catch (e) {
    console.error("Binance API error:", e);
    return NextResponse.json({ error: "Database error" }, { status: 500 });
  }
}
