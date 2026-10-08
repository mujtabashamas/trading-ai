import { NextResponse } from "next/server";
import { getDb } from "@/lib/mongodb";
import { checkAuth } from "@/lib/auth";

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;

  const { searchParams } = new URL(request.url);
  const page = parseInt(searchParams.get("page") || "1");
  const limit = Math.min(parseInt(searchParams.get("limit") || "20"), 100);
  const search = searchParams.get("q") || "";
  const network = searchParams.get("network") || "";
  const status = searchParams.get("status") || "";
  const sortBy = searchParams.get("sortBy") || "time";
  const sortDir = searchParams.get("sortDir") === "asc" ? 1 : -1;

  const skip = (page - 1) * limit;

  try {
    const db = await getDb("top-token-bot");
    const col = db.collection("signals");

    const query = {};

    if (search) {
      query.$or = [
        { token_name: { $regex: search, $options: "i" } },
        { token_address: { $regex: search, $options: "i" } },
      ];
    }
    if (network) {
      query.network = network;
    }
    if (status === "active") {
      query.closed_at_time = null;
    } else if (status === "closed") {
      query.closed_at_time = { $ne: null };
    }

    const [signals, total, networks] = await Promise.all([
      col.find(query).sort({ [sortBy]: sortDir }).skip(skip).limit(limit).toArray(),
      col.countDocuments(query),
      col.distinct("network"),
    ]);

    const serialized = signals.map((s) => ({
      ...s,
      _id: s._id.toString(),
    }));

    return NextResponse.json({
      signals: serialized,
      total,
      page,
      totalPages: Math.ceil(total / limit),
      networks,
    });
  } catch (e) {
    console.error("Meme API error:", e);
    return NextResponse.json({ error: "Database error" }, { status: 500 });
  }
}
