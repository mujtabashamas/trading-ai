import { NextResponse } from "next/server";

let cache = null;
let cacheTs = 0;
const TTL = 30000;

export async function GET() {
  if (cache && Date.now() - cacheTs < TTL) return NextResponse.json(cache);
  try {
    const [clRes, cbRes] = await Promise.allSettled([
      fetch("https://api.coinlore.net/api/global/").then(r => r.json()),
      fetch("https://api.coinybubble.com/v1/latest").then(r => r.json()),
    ]);
    const result = {};
    if (clRes.status === "fulfilled") {
      const g = Array.isArray(clRes.value) ? clRes.value[0] : clRes.value;
      result.total_mcap = parseFloat(g.total_mcap);
      result.total_volume = parseFloat(g.total_volume);
      result.btc_dominance = parseFloat(g.btc_d);
      result.eth_dominance = parseFloat(g.eth_d);
      result.mcap_change = parseFloat(g.mcap_change);
    }
    if (cbRes.status === "fulfilled") {
      const d = cbRes.value;
      result.fg_value = d.value ?? d.data?.value;
      result.fg_label = d.value_classification ?? d.data?.value_classification;
      result.fg_prev = d.previous?.value ?? d.data?.previous?.value;
      result.fg_updated = d.timestamp ?? d.data?.timestamp;
    }
    result.fetched_at = new Date().toISOString();
    cache = result; cacheTs = Date.now();
    return NextResponse.json(result);
  } catch (e) {
    console.error("Global market error:", e);
    if (cache) return NextResponse.json(cache);
    return NextResponse.json({ error: "fetch failed" }, { status: 500 });
  }
}
