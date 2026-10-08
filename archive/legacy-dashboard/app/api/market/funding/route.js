import { NextResponse } from "next/server";

let cache = null;
let cacheTs = 0;
const TTL = 60000;

const COINS = ["BTC", "ETH", "SOL"];
const BYBIT = { BTC: "BTCUSDT", ETH: "ETHUSDT", SOL: "SOLUSDT" };
const OKX = { BTC: "BTC-USD-SWAP", ETH: "ETH-USD-SWAP", SOL: "SOL-USD-SWAP" };

export async function GET() {
  if (cache && Date.now() - cacheTs < TTL) return NextResponse.json(cache);
  try {
    const [bybitResults, okxResults] = await Promise.all([
      Promise.allSettled(COINS.map(c =>
        fetch(`https://api.bybit.com/v5/market/tickers?category=linear&symbol=${BYBIT[c]}`).then(r => r.json())
      )),
      Promise.allSettled(COINS.map(c =>
        fetch(`https://www.okx.com/api/v5/public/funding-rate?instId=${OKX[c]}`).then(r => r.json())
      )),
    ]);
    const result = {};
    COINS.forEach((coin, i) => {
      result[coin] = {};
      if (bybitResults[i].status === "fulfilled") {
        const t = bybitResults[i].value?.result?.list?.[0];
        if (t) result[coin].bybit = { rate: parseFloat(t.fundingRate) * 100, next: t.nextFundingTime };
      }
      if (okxResults[i].status === "fulfilled") {
        const d = okxResults[i].value?.data?.[0];
        if (d) result[coin].okx = { rate: parseFloat(d.fundingRate) * 100, next: d.nextFundingTime };
      }
    });
    result.fetched_at = new Date().toISOString();
    cache = result; cacheTs = Date.now();
    return NextResponse.json(result);
  } catch (e) {
    console.error("Funding rates error:", e);
    if (cache) return NextResponse.json(cache);
    return NextResponse.json({ error: "fetch failed" }, { status: 500 });
  }
}
