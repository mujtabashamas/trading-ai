import { NextResponse } from "next/server";
import { getDb } from "@/lib/mongodb";
import { checkAuth } from "@/lib/auth";

let cache = null;
let cacheTs = 0;
const CACHE_TTL = 30000;

const KNOWN_COINS = ["ZEC"];

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;

  if (cache && Date.now() - cacheTs < CACHE_TTL) {
    return NextResponse.json(cache);
  }

  try {
    const db = await getDb("binance-signals");
    const col = db.collection("tracker_signals");

    const distinctCoins = await col.distinct("coin");

    const coins = {};
    await Promise.all(
      distinctCoins.filter((coin) => KNOWN_COINS.includes(coin)).map(async (coin) => {
        const doc = await col
          .find({ coin })
          .sort({ time: -1 })
          .limit(1)
          .next();
        if (!doc) return;
        coins[coin] = {
          fear_greed: doc.fear_greed ?? null,
          fear_greed_label: doc.fear_greed_label ?? null,
          fg_avg_7d: doc.fg_avg_7d ?? null,
          fg_trend: doc.fg_trend ?? null,
          funding_rate: doc.funding_rate ?? null,
          long_short_ratio: doc.long_short_ratio ?? null,
          open_interest_usd: doc.open_interest_usd ?? null,
          oi_trend: doc.oi_trend ?? null,
          oi_change_8h_pct: doc.oi_change_8h_pct ?? null,
        };
      })
    );

    // Ensure all known coins always show, even with no recent signal data
    for (const coin of KNOWN_COINS) {
      if (!coins[coin]) {
        coins[coin] = {
          fear_greed: null, fear_greed_label: null, fg_avg_7d: null,
          fg_trend: null, funding_rate: null, long_short_ratio: null,
          open_interest_usd: null, oi_trend: null, oi_change_8h_pct: null,
        };
      }
    }

    const data = { coins };
    cache = data;
    cacheTs = Date.now();
    return NextResponse.json(data);
  } catch (e) {
    console.error("Binance market API error:", e);
    return NextResponse.json({ error: "Database error" }, { status: 500 });
  }
}
