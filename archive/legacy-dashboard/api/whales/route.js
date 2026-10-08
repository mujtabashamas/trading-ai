import { NextResponse } from "next/server";
import { getDb } from "@/lib/mongodb";
import { checkAuth } from "@/lib/auth";

let cache = {};
const CACHE_TTL = 10000;

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;

  const { searchParams } = new URL(request.url);
  const page = parseInt(searchParams.get("page") || "1");
  const limit = Math.min(parseInt(searchParams.get("limit") || "50"), 200);
  const wallet = searchParams.get("wallet") || "";

  const skip = (page - 1) * limit;

  const cacheKey = `whales_${wallet}_${page}_${limit}`;
  const cached = cache[cacheKey];
  if (cached && Date.now() - cached.ts < CACHE_TTL) {
    return NextResponse.json(cached.data);
  }

  try {
    const db = await getDb("hl-signals");

    // Get whale wallets
    const whalesCol = db.collection("whale_wallets");
    const whales = await whalesCol.find({}).toArray();
    const serializedWhales = whales.map((w) => ({
      ...w,
      _id: w._id.toString(),
    }));

    // Get whale trades
    const tradesCol = db.collection("whale_trades");
    const query = wallet ? { wallet } : {};
    const [trades, total] = await Promise.all([
      tradesCol.find(query).sort({ time: -1 }).skip(skip).limit(limit).toArray(),
      tradesCol.countDocuments(query),
    ]);

    const serializedTrades = trades.map((t) => ({
      ...t,
      _id: t._id.toString(),
    }));

    const data = {
      whales: serializedWhales,
      trades: serializedTrades,
      total,
      page,
      totalPages: Math.ceil(total / limit),
    };
    cache[cacheKey] = { data, ts: Date.now() };
    return NextResponse.json(data);
  } catch (e) {
    console.error("Whales API error:", e);
    return NextResponse.json({ error: "Database error" }, { status: 500 });
  }
}
