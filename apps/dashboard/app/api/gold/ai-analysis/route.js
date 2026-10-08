import { NextResponse } from "next/server";
import { checkAuth } from "@/lib/auth";
import { getLatestScannerContext } from "@/lib/scanner-context";
import { getOpenAIError } from "@/lib/openai-error";
import { getCachedGoldCandles } from "@/lib/gold-market-data";
import { getMt5Market } from "@/lib/mt5-bridge";

const cache = new Map();

async function getMt5Candles(timeframe) {
  const store = await getMt5Market("GOLD");
  const seconds = timeframe === "1d" ? 86_400 : 3_600;
  const native = store.timeframes?.[timeframe] || [];
  const source = native.length ? native : store.bars || [];
  const buckets = new Map();
  for (const candle of source) {
    const time = native.length ? candle.time : Math.floor(candle.time / seconds) * seconds;
    const bucket = buckets.get(time);
    if (!bucket) buckets.set(time, { time: new Date(time * 1000).toISOString(), open: candle.open, high: candle.high, low: candle.low, close: candle.close, volume: candle.volume || 0 });
    else { bucket.high = Math.max(bucket.high, candle.high); bucket.low = Math.min(bucket.low, candle.low); bucket.close = candle.close; bucket.volume += candle.volume || 0; }
  }
  return [...buckets.values()].sort((a, b) => new Date(a.time) - new Date(b.time));
}

async function getCandles(interval, range) {
  const url = new URL("https://query1.finance.yahoo.com/v8/finance/chart/GC=F");
  url.searchParams.set("interval", interval);
  url.searchParams.set("range", range);
  try {
    const response = await fetch(url, {
      headers: { "User-Agent": "Mozilla/5.0 trading-study-workspace" },
      next: { revalidate: interval === "1h" ? 120 : 3600 },
      signal: AbortSignal.timeout(8_000),
    });
    if (!response.ok) throw new Error("Yahoo Finance could not provide Gold candles");
    const payload = await response.json();
    const result = payload.chart?.result?.[0];
    if (!result) throw new Error("No GC=F candles returned");
    const quote = result.indicators?.quote?.[0] || {};
    const candles = (result.timestamp || []).map((time, index) => ({
      time: new Date(time * 1000).toISOString(),
      open: quote.open?.[index],
      high: quote.high?.[index],
      low: quote.low?.[index],
      close: quote.close?.[index],
      volume: quote.volume?.[index] || 0,
    })).filter((candle) => [candle.open, candle.high, candle.low, candle.close].every(Number.isFinite));
    if (candles.length) return candles;
  } catch (error) {
    const cached = await getCachedGoldCandles(interval, { limit: 500 });
    if (cached?.length) return cached.map((candle) => ({
      time: new Date(candle.time * 1000).toISOString(),
      open: candle.open,
      high: candle.high,
      low: candle.low,
      close: candle.close,
      volume: candle.volume,
    }));
    throw error;
  }
  const cached = await getCachedGoldCandles(interval, { limit: 500 });
  if (cached?.length) return cached.map((candle) => ({
    time: new Date(candle.time * 1000).toISOString(),
    open: candle.open,
    high: candle.high,
    low: candle.low,
    close: candle.close,
    volume: candle.volume,
  }));
  throw new Error("No GC=F candles returned");
}

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;
  const force = new URL(request.url).searchParams.get("force") === "true";
  const cached = cache.get("GOLD");
  if (!force && cached && Date.now() - cached.time < 60 * 60 * 1000) {
    return NextResponse.json(cached.data);
  }
  const apiKey = process.env.OPENAI_API_KEY;
  if (!apiKey) return NextResponse.json({ error: "OPENAI_API_KEY is not configured" }, { status: 503 });

  try {
    let hourly;
    let daily = [];
    let strategyContext;
    let marketSource = "Vantage Markets MT5 demo XAUUSD CFD";
    let researchProxy = false;
    try {
      [hourly, daily, strategyContext] = await Promise.all([getMt5Candles("1h"), getMt5Candles("1d"), getLatestScannerContext("GOLD")]);
      if (hourly.length < 24) {
        marketSource = "Yahoo Finance GC=F";
        researchProxy = true;
        [hourly, daily] = await Promise.all([
          getCandles("1h", "60d"),
          getCandles("1d", "1y").catch((error) => {
            console.error("Gold daily history unavailable; continuing with hourly data", error.name);
            return [];
          }),
        ]);
      }
    } catch (error) {
      console.error("Gold market history unavailable:", error.name);
      return NextResponse.json({ error: "Gold hourly history is unavailable from both Vantage MT5 and the GC=F fallback." }, { status: 503 });
    }
    const now = Date.now();
    const closedHourly = hourly.filter((candle) => new Date(candle.time).getTime() + 3_600_000 <= now);
    const closedDaily = daily.filter((candle) => new Date(candle.time).getTime() + 86_400_000 <= now);
    const latest = closedHourly.at(-1);
    if (!latest || closedHourly.length < 24) {
      return NextResponse.json({ error: "Not enough completed Yahoo Finance GC=F hourly history for analysis." }, { status: 503 });
    }

    const model = process.env.OPENAI_MODEL || "gpt-5.2";
    const evidence = `Market candles: ${marketSource}. ${researchProxy ? "This is a COMEX futures research proxy, not the broker CFD." : "These are the user's broker demo XAUUSD CFD candles; they do not establish live execution quality or costs."}
Separate scanner context: Yahoo GC=F session-pullback research records. Do not merge scanner entry levels with XAUUSD prices when the market candles come from Vantage.
The executable MT5 Gold EA uses a different, unvalidated M15 rule. This analysis must not imply that either rule has a proven edge.
Use only the supplied completed OHLCV and freshness-tagged scanner context. Call out stale, missing, neutral, or cross-feed evidence. Do not invent prices, events, or evidence.
Latest closed 1h candle: ${JSON.stringify(latest)}
Last 48 closed hourly candles: ${JSON.stringify(closedHourly.slice(-48))}
Last 20 closed daily candles (empty if unavailable): ${JSON.stringify(closedDaily.slice(-20))}
Latest scanner context by timeframe: ${JSON.stringify(strategyContext)}`;

    const callAnalyst = async (rolePrompt, maxTokens = 900) => {
      const response = await fetch("https://api.openai.com/v1/chat/completions", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${apiKey}` },
        body: JSON.stringify({
          model,
          messages: [{ role: "user", content: `${rolePrompt}\n\n${evidence}` }],
          max_completion_tokens: maxTokens,
          reasoning_effort: "low",
          response_format: { type: "json_object" },
        }),
      });
      if (!response.ok) {
        const failure = await getOpenAIError(response, "Gold");
        throw new Error(failure.message);
      }
      const payload = await response.json();
      const content = payload.choices?.[0]?.message?.content;
      if (!content) throw new Error("Gold analysis model returned no structured content");
      return JSON.parse(content);
    };

    const analysis = await callAnalyst(`Produce a careful Bull / Bear / Judge market research review. State the strongest evidence-based case on each side, then judge them. Do not force a directional case when evidence is weak. When evidence conflicts or is insufficient, choose WAIT. Never tell the user to enter, close, scale, or place a trade. Treat direction only as a conditional market scenario, not an instruction. Return raw JSON with this exact structure:
{"direction":"LONG|SHORT|WAIT","bias":"BULLISH|BEARISH|NEUTRAL","confidence":0,"summary":"...","regime":"TRENDING|RANGING|VOLATILE|UNCLEAR","regime_detail":"...","entry_zone":"conditional observation area or Not defined","stop_loss":"Not defined — no order plan","take_profit":[],"risk_reward":"Not computed — no order plan","key_levels":{"support":[],"resistance":[]},"short_term":"...","medium_term":"...","conditions":["..."],"invalidation":"...","risk_factors":["..."],"action":{"do":"WAIT|MONITOR","reason":"...","steps":["...","..."]},"learning_note":"One concise concept this setup illustrates","debate":{"bull":{"case":"...","evidence":["..."],"counterpoints":["..."],"confidence":0},"bear":{"case":"...","evidence":["..."],"counterpoints":["..."],"confidence":0},"verdict":"...","disagreement":"..."}}
Confidence values describe confidence in the interpretation, not probability of profit. Do not invent values absent from the supplied data.`, 3000);
    const data = {
      coin: "GOLD",
      symbol: researchProxy ? "GC=F" : "XAUUSD",
      source: marketSource,
      researchProxy,
      data_as_of: new Date(new Date(latest.time).getTime() + 3_600_000).toISOString(),
      daily_history_available: closedDaily.length > 0,
      strategy_context: strategyContext,
      review_method: "structured-bull-bear-judge",
      analysis,
      generated_at: new Date().toISOString(),
      model,
    };
    cache.set("GOLD", { data, time: Date.now() });
    return NextResponse.json(data);
  } catch (error) {
    console.error("Gold analysis error:", error);
    return NextResponse.json({ error: "Could not generate Gold learning analysis" }, { status: 502 });
  }
}
