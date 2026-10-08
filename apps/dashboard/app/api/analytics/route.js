import { NextResponse } from "next/server";
import { getDb } from "@/lib/mongodb";
import { checkAuth } from "@/lib/auth";

const cache = new Map();
const CACHE_TTL = 15_000;
const INSTRUMENTS = ["ZEC", "GOLD"];

async function aggregateJournal(instrument) {
  const db = await getDb("trading-journal");
  const collection = db.collection("paper_trades");
  const filter = { instrument };
  const [openCount, overall, bySetup, byPlan] = await Promise.all([
    collection.countDocuments({ ...filter, status: "OPEN" }),
    collection.aggregate([
      { $match: { ...filter, status: "CLOSED", r_multiple_estimate: { $type: "number" } } },
      { $group: {
        _id: null,
        count: { $sum: 1 },
        wins: { $sum: { $cond: [{ $gt: ["$r_multiple_estimate", 0] }, 1, 0] } },
        totalR: { $sum: "$r_multiple_estimate" },
        winningR: { $sum: { $cond: [{ $gt: ["$r_multiple_estimate", 0] }, "$r_multiple_estimate", 0] } },
        losingR: { $sum: { $cond: [{ $lt: ["$r_multiple_estimate", 0] }, "$r_multiple_estimate", 0] } },
      } },
    ]).toArray(),
    collection.aggregate([
      { $match: { ...filter, status: "CLOSED", r_multiple_estimate: { $type: "number" } } },
      { $group: { _id: "$setup_type", count: { $sum: 1 }, totalR: { $sum: "$r_multiple_estimate" } } },
      { $sort: { _id: 1 } },
    ]).toArray(),
    collection.aggregate([
      { $match: { ...filter, status: "CLOSED", r_multiple_estimate: { $type: "number" }, followed_plan: { $type: "bool" } } },
      { $group: { _id: "$followed_plan", count: { $sum: 1 }, totalR: { $sum: "$r_multiple_estimate" } } },
    ]).toArray(),
  ]);
  const totals = overall[0] || { count: 0, wins: 0, totalR: 0, winningR: 0, losingR: 0 };
  return {
    open_count: openCount,
    closed_count: totals.count,
    win_rate_pct: totals.count ? 100 * totals.wins / totals.count : null,
    expectancy_r: totals.count ? totals.totalR / totals.count : null,
    profit_factor_r: totals.losingR < 0 ? totals.winningR / Math.abs(totals.losingR) : null,
    by_setup: bySetup.map((group) => ({ setup_type: group._id, count: group.count, avg_r: group.totalR / group.count })),
    by_plan: byPlan.map((group) => ({ followed_plan: group._id, count: group.count, avg_r: group.totalR / group.count })),
  };
}

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;
  const cached = cache.get("paper-journal");
  if (cached && Date.now() - cached.time < CACHE_TTL) return NextResponse.json(cached.data);
  const results = await Promise.allSettled(INSTRUMENTS.map(aggregateJournal));
  const data = Object.fromEntries(INSTRUMENTS.map((instrument, index) => [
    instrument.toLowerCase(),
    results[index].status === "fulfilled" ? results[index].value : null,
  ]));
  data.mode = "manual paper journal";
  data.updated_at = new Date().toISOString();
  cache.set("paper-journal", { data, time: Date.now() });
  return NextResponse.json(data);
}
