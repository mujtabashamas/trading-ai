import { NextResponse } from "next/server";
import { getDb } from "@/lib/mongodb";
import { checkAuth } from "@/lib/auth";

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;

  const { searchParams } = new URL(request.url);
  const coin = searchParams.get("coin") || "";
  const alertType = searchParams.get("alertType") || "";
  const limit = Math.min(parseInt(searchParams.get("limit") || "50"), 200);

  try {
    const db = await getDb("binance-signals");
    const col = db.collection("alerts");

    const query = {};
    if (coin) query.coin = coin.toUpperCase();
    if (alertType) query.alert_type = alertType;

    const [alerts, total, coins, alertTypes] = await Promise.all([
      col.find(query).sort({ time: -1 }).limit(limit).toArray(),
      col.countDocuments(query),
      col.distinct("coin"),
      col.distinct("alert_type"),
    ]);

    const serialized = alerts.map((a) => ({
      ...a,
      _id: a._id.toString(),
    }));

    return NextResponse.json({
      alerts: serialized,
      total,
      coins: coins.sort(),
      alertTypes,
    });
  } catch (e) {
    console.error("Alerts API error:", e);
    return NextResponse.json({ error: "Database error" }, { status: 500 });
  }
}
