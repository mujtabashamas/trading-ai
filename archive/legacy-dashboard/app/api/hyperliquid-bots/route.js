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
  const limit = Math.min(parseInt(searchParams.get("limit") || "20"), 100);
  const sortBy = searchParams.get("sortBy") || "bot_score";
  const sortDir = searchParams.get("sortDir") === "asc" ? 1 : -1;
  const minScore = parseInt(searchParams.get("minScore") || "0");

  const skip = (page - 1) * limit;

  const cacheKey = `bots_${sortBy}_${sortDir}_${page}_${limit}_${minScore}`;
  const cached = cache[cacheKey];
  if (cached && Date.now() - cached.ts < CACHE_TTL) {
    return NextResponse.json(cached.data);
  }

  try {
    const db = await getDb("hl-signals");
    const col = db.collection("zec_bots");

    const query = minScore > 0 ? { bot_score: { $gte: minScore } } : {};

    const [bots, total] = await Promise.all([
      col.find(query).sort({ [sortBy]: sortDir }).skip(skip).limit(limit).toArray(),
      col.countDocuments(query),
    ]);

    const serialized = bots.map((b) => ({
      ...b,
      _id: b._id.toString(),
    }));

    const data = {
      bots: serialized,
      total,
      page,
      totalPages: Math.ceil(total / limit),
    };
    cache[cacheKey] = { data, ts: Date.now() };
    return NextResponse.json(data);
  } catch (e) {
    console.error("Bots API error:", e);
    return NextResponse.json({ error: "Database error" }, { status: 500 });
  }
}
