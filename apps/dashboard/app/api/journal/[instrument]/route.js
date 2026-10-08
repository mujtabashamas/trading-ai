import { NextResponse } from "next/server";
import { ObjectId } from "mongodb";
import { getDb } from "@/lib/mongodb";
import { checkAuth } from "@/lib/auth";

const PRODUCTS = {
  zec: {
    instrument: "ZEC", product: "Binance USDⓈ-M Futures ZECUSDT", source: "Binance USDⓈ-M Futures",
    strategy_id: "zec-regime-breakout-v1",
    setups: ["breakout", "trend_continuation", "range_reversion", "other"],
  },
  gold: {
    instrument: "GOLD", product: "Vantage Markets XAUUSD CFD demo reference", source: "Vantage Markets MT5 demo · XAUUSD",
    strategy_id: "gold-session-pullback-v1",
    setups: ["session_pullback", "other"],
  },
};

const EXIT_REASONS = ["STOP", "TARGET", "TRAILING_STOP", "TIME_EXIT", "RULE_INVALIDATION", "MANUAL"];

function parseInstrument(params) {
  const key = String(params?.instrument || "").toLowerCase();
  return PRODUCTS[key];
}

function validPrice(value, optional = false) {
  if (optional && (value === null || value === "" || value === undefined)) return null;
  const number = Number(value);
  return Number.isFinite(number) && number > 0 ? number : undefined;
}

export async function GET(request, context) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;
  const product = parseInstrument(await context.params);
  if (!product) return NextResponse.json({ error: "Unknown instrument" }, { status: 404 });
  const requestedPage = Number(new URL(request.url).searchParams.get("page") || 0);
  if (!Number.isInteger(requestedPage) || requestedPage < 0 || requestedPage > 100_000) {
    return NextResponse.json({ error: "Invalid journal page" }, { status: 400 });
  }
  try {
    const db = await getDb("trading-journal");
    const collection = db.collection("paper_trades");
    const filter = { instrument: product.instrument };
    const [trades, totalCount, overall, bySetup, byPlan] = await Promise.all([
      collection.find(filter).sort({ opened_at: -1 }).skip(requestedPage * 100).limit(100).toArray(),
      collection.countDocuments(filter),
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
      ]).toArray(),
      collection.aggregate([
        { $match: { ...filter, status: "CLOSED", r_multiple_estimate: { $type: "number" }, followed_plan: { $type: "bool" } } },
        { $group: { _id: "$followed_plan", count: { $sum: 1 }, totalR: { $sum: "$r_multiple_estimate" } } },
      ]).toArray(),
    ]);
    const totals = overall[0] || { count: 0, wins: 0, totalR: 0, winningR: 0, losingR: 0 };
    const summary = {
      closed_count: totals.count,
      win_rate_pct: totals.count ? 100 * totals.wins / totals.count : null,
      expectancy_r: totals.count ? totals.totalR / totals.count : null,
      profit_factor_r: totals.losingR ? totals.winningR / Math.abs(totals.losingR) : null,
    };
    return NextResponse.json({
      trades: trades.map((trade) => ({ ...trade, _id: trade._id.toString() })),
      summary,
      by_setup: bySetup.map((group) => ({ setup_type: group._id, count: group.count, avg_r: group.totalR / group.count })),
      by_plan: byPlan.map((group) => ({ followed_plan: group._id, count: group.count, avg_r: group.totalR / group.count })),
      page: requestedPage,
      page_size: 100,
      total_count: totalCount,
    });
  } catch (error) {
    console.error("Journal read failed:", error);
    return NextResponse.json({ error: "Paper journal is unavailable" }, { status: 503 });
  }
}

export async function POST(request, context) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;
  const product = parseInstrument(await context.params);
  if (!product) return NextResponse.json({ error: "Unknown instrument" }, { status: 404 });
  let body;
  try { body = await request.json(); } catch { return NextResponse.json({ error: "Invalid JSON" }, { status: 400 }); }
  if (!body || typeof body !== "object" || Array.isArray(body)) return NextResponse.json({ error: "Invalid trade details" }, { status: 400 });
  const entry = validPrice(body.entry_price);
  const stop = validPrice(body.stop_loss);
  const target = validPrice(body.take_profit, true);
  const quantity = validPrice(body.quantity);
  const side = String(body.side || "").toUpperCase();
  const timeframe = String(body.timeframe || "");
  const setupType = String(body.setup_type || "");
  if (entry === undefined || stop === undefined || target === undefined || quantity === undefined || !["LONG", "SHORT"].includes(side)) {
    return NextResponse.json({ error: "Enter a valid side, entry, stop, size, and optional positive target" }, { status: 400 });
  }
  if (!product.setups.includes(setupType)) return NextResponse.json({ error: "Choose a setup type for this instrument" }, { status: 400 });
  if (typeof body.followed_plan !== "boolean") return NextResponse.json({ error: "Record whether you followed the written plan" }, { status: 400 });
  if ((side === "LONG" && ((stop && stop >= entry) || (target && target <= entry))) ||
      (side === "SHORT" && ((stop && stop <= entry) || (target && target >= entry)))) {
    return NextResponse.json({ error: "For a Long, stop must be below and target above entry; reverse this for a Short" }, { status: 400 });
  }
  if (timeframe && !["5m", "15m", "1h", "4h", "1d"].includes(timeframe)) {
    return NextResponse.json({ error: "Unsupported timeframe" }, { status: 400 });
  }
  const notes = String(body.notes || "").trim().slice(0, 1500);
  const record = {
    instrument: product.instrument,
    product: product.product,
    source: product.source,
    strategy_id: product.strategy_id,
    mode: "PAPER",
    side,
    timeframe,
    setup_type: setupType,
    followed_plan: body.followed_plan,
    entry_price: entry,
    stop_loss: stop,
    take_profit: target,
    quantity,
    notes,
    status: "OPEN",
    opened_at: new Date(),
    closed_at: null,
    exit_price: null,
    pnl_quote_estimate: null,
  };
  try {
    const db = await getDb("trading-journal");
    const result = await db.collection("paper_trades").insertOne(record);
    return NextResponse.json({ trade: { ...record, _id: result.insertedId.toString() } }, { status: 201 });
  } catch (error) {
    console.error("Journal create failed:", error);
    return NextResponse.json({ error: "Could not save paper trade" }, { status: 503 });
  }
}

export async function PATCH(request, context) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;
  const product = parseInstrument(await context.params);
  if (!product) return NextResponse.json({ error: "Unknown instrument" }, { status: 404 });
  let body;
  try { body = await request.json(); } catch { return NextResponse.json({ error: "Invalid JSON" }, { status: 400 }); }
  if (!body || typeof body !== "object" || Array.isArray(body)) return NextResponse.json({ error: "Invalid trade details" }, { status: 400 });
  if (!ObjectId.isValid(body.id)) return NextResponse.json({ error: "Invalid journal entry" }, { status: 400 });
  const exit = validPrice(body.exit_price);
  if (exit === undefined) return NextResponse.json({ error: "Enter a valid exit price" }, { status: 400 });
  const exitReason = String(body.exit_reason || "").toUpperCase();
  if (!EXIT_REASONS.includes(exitReason)) return NextResponse.json({ error: "Choose a valid exit reason" }, { status: 400 });
  try {
    const db = await getDb("trading-journal");
    const collection = db.collection("paper_trades");
    const trade = await collection.findOne({ _id: new ObjectId(body.id), instrument: product.instrument, status: "OPEN" });
    if (!trade) return NextResponse.json({ error: "Open paper trade not found" }, { status: 404 });
    const signed = trade.side === "LONG" ? exit - trade.entry_price : trade.entry_price - exit;
    const initialRiskPerUnit = trade.stop_loss ? Math.abs(trade.entry_price - trade.stop_loss) : null;
    const update = {
      status: "CLOSED",
      exit_price: exit,
      closed_at: new Date(),
      pnl_quote_estimate: signed * trade.quantity,
      r_multiple_estimate: initialRiskPerUnit > 0 ? signed / initialRiskPerUnit : null,
      exit_reason: exitReason,
      exit_notes: String(body.exit_notes || "").trim().slice(0, 1000),
    };
    const result = await collection.updateOne({ _id: trade._id, status: "OPEN" }, { $set: update });
    if (!result.matchedCount) return NextResponse.json({ error: "Paper trade was already closed" }, { status: 409 });
    return NextResponse.json({ id: body.id, ...update });
  } catch (error) {
    console.error("Journal close failed:", error);
    return NextResponse.json({ error: "Could not close paper trade" }, { status: 503 });
  }
}
