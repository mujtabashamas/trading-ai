import { NextResponse } from "next/server";
import { checkAuth } from "@/lib/auth";
import { getLatestScannerContext } from "@/lib/scanner-context";
import { getOpenAIError } from "@/lib/openai-error";

let cache = {};
const CACHE_TTL = 60 * 60 * 1000;

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;

  const { searchParams } = new URL(request.url);
  const coin = (searchParams.get("coin") || "").toUpperCase();
  const force = searchParams.get("force") === "true";

  if (coin !== "ZEC") {
    return NextResponse.json({ error: "Only ZEC futures analysis is enabled" }, { status: 400 });
  }

  const cached = cache[coin];
  if (!force && cached && Date.now() - cached.ts < CACHE_TTL) {
    return NextResponse.json(cached.data);
  }

  try {
    const [klines1h, klines4h, klines1d, ticker, strategyContext] = await Promise.all([
      fetch(`https://fapi.binance.com/fapi/v1/klines?symbol=${coin}USDT&interval=1h&limit=24`).then(r => r.json()),
      fetch(`https://fapi.binance.com/fapi/v1/klines?symbol=${coin}USDT&interval=4h&limit=14`).then(r => r.json()),
      fetch(`https://fapi.binance.com/fapi/v1/klines?symbol=${coin}USDT&interval=1d&limit=7`).then(r => r.json()),
      fetch(`https://fapi.binance.com/fapi/v1/ticker/24hr?symbol=${coin}USDT`).then(r => r.json()),
      getLatestScannerContext("ZEC"),
    ]);

    const formatCandles = (raw) => {
      if (!Array.isArray(raw)) return [];
      return raw.filter((k) => Number(k[6]) < Date.now()).map(k => ({
        time: new Date(k[0]).toISOString(),
        o: parseFloat(k[1]).toFixed(2),
        h: parseFloat(k[2]).toFixed(2),
        l: parseFloat(k[3]).toFixed(2),
        c: parseFloat(k[4]).toFixed(2),
        v: parseFloat(k[5]).toFixed(0),
      }));
    };

    const marketSummary = {
      coin,
      price: parseFloat(ticker.lastPrice),
      change24h: parseFloat(ticker.priceChangePercent),
      high24h: parseFloat(ticker.highPrice),
      low24h: parseFloat(ticker.lowPrice),
      volume24h: parseFloat(ticker.quoteVolume),
      hourly: formatCandles(klines1h),
      fourHourly: formatCandles(klines4h),
      daily: formatCandles(klines1d),
    };

    const apiKey = process.env.OPENAI_API_KEY;
    const model = process.env.OPENAI_MODEL || "gpt-5.2";

    if (!apiKey) {
      return NextResponse.json({ error: "OPENAI_API_KEY not configured" }, { status: 500 });
    }

    const latestHourly = marketSummary.hourly.at(-1);
    const prompt = `You are a careful trading tutor reviewing Binance USDⓈ-M ${coin}USDT perpetual data for a paper-only learning helper. Never tell the user to enter, close, scale, or place a trade. Explain evidence, uncertainty, and what would change the view. A directional view is a conditional scenario, not an instruction. When evidence conflicts or is insufficient, say WAIT.

ZEC candidate strategy context (still an unvalidated hypothesis): short-timeframe volatility/volume breakouts filtered by higher-timeframe EMA direction, with separate 1h/4h continuation and low-ADX range hypotheses. Raw candles below are 1h, 4h, and daily. A separate scanner snapshot is supplied; only refer to its 5m/15m results when that timeframe is present and marked fresh. Call stale, missing, or neutral scanner data out explicitly, and do not upgrade a strategy hypothesis into an instruction. The research report shows substantial regime dependence; communicate that uncertainty.

Latest scanner context by timeframe (database records, freshness tagged):
${JSON.stringify(strategyContext)}

Current Market Data:
- Price: $${marketSummary.price}
- 24h Change: ${marketSummary.change24h.toFixed(2)}%
- 24h High: $${marketSummary.high24h} | Low: $${marketSummary.low24h}
- 24h Volume: $${(marketSummary.volume24h / 1e6).toFixed(1)}M

Last 24 hourly candles (time, open, high, low, close, volume):
${marketSummary.hourly.map(c => `${c.time} O:${c.o} H:${c.h} L:${c.l} C:${c.c} V:${c.v}`).join("\n")}

Last 14 4-hour candles:
${marketSummary.fourHourly.map(c => `${c.time} O:${c.o} H:${c.h} L:${c.l} C:${c.c} V:${c.v}`).join("\n")}

Last 7 daily candles:
${marketSummary.daily.map(c => `${c.time} O:${c.o} H:${c.h} L:${c.l} C:${c.c} V:${c.v}`).join("\n")}

Respond as raw JSON. Add a "learning_note" field with one short explanation of the market concept visible here. Confidence is confidence in the market read, not probability of profit. Do not invent levels absent from the supplied data. Use "direction": LONG/SHORT only as a scenario bias; otherwise WAIT. Use "entry_zone" only as a conditional observation area, "stop_loss": "Not defined — no order plan", an empty take_profit array, and "risk_reward": "Not computed — no order plan". Put structural invalidation in the invalidation field. "action.do" must be WAIT or MONITOR, and steps must describe evidence to watch, never trading actions.
{
  "direction": "LONG" or "SHORT" or "WAIT",
  "bias": "BULLISH" or "BEARISH" or "NEUTRAL",
  "confidence": 1-100,
  "summary": "3-4 sentence market overview explaining current structure, momentum, and volume context",
  "regime": "TRENDING" or "RANGING" or "VOLATILE",
  "regime_detail": "1 sentence explaining the current market regime",
  "entry_zone": "conditional observation area or Not defined",
  "stop_loss": "Not defined — no order plan",
  "take_profit": [],
  "risk_reward": "Not computed — no order plan",
  "key_levels": {
    "support": [price1, price2],
    "resistance": [price1, price2]
  },
  "short_term": "2-3 sentence outlook for next 1-4 hours with conditional scenarios",
  "medium_term": "2-3 sentence outlook for next 1-3 days",
  "conditions": ["observable condition to monitor", "another observable condition"],
  "invalidation": "what would invalidate this analysis",
  "risk_factors": ["risk1", "risk2", "risk3"],
  "action": {
    "do": "WAIT" or "MONITOR",
    "reason": "short 1-sentence reason why",
    "steps": ["observable evidence to monitor", "another evidence check"]
  }
}`;

    const aiRes = await fetch("https://api.openai.com/v1/chat/completions", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${apiKey}`,
      },
      body: JSON.stringify({
        model,
        messages: [{ role: "user", content: prompt }],
        max_completion_tokens: 2048,
        response_format: { type: "json_object" },
      }),
    });

    if (!aiRes.ok) {
      const failure = await getOpenAIError(aiRes, "ZEC");
      return NextResponse.json({ error: failure.message }, { status: failure.status });
    }

    const aiData = await aiRes.json();
    const content = aiData.choices?.[0]?.message?.content || "";

    let analysis;
    try {
      const cleaned = content.replace(/```json\n?/g, "").replace(/```\n?/g, "").trim();
      analysis = JSON.parse(cleaned);
    } catch {
      analysis = {
        bias: "NEUTRAL",
        confidence: 50,
        summary: content.slice(0, 300),
        key_levels: { support: [], resistance: [] },
        short_term: "Analysis parsing failed",
        medium_term: "Please try again",
        risk_factors: [],
        action: "Wait for clearer signals",
      };
    }

    const data = {
      coin,
      analysis,
      source: "Binance USDⓈ-M ZECUSDT",
      data_as_of: latestHourly ? new Date(Date.parse(latestHourly.time) + 3_600_000).toISOString() : null,
      strategy_context: strategyContext,
      generated_at: new Date().toISOString(),
      model,
    };

    cache[coin] = { data, ts: Date.now() };
    return NextResponse.json(data);
  } catch (e) {
    console.error("AI analysis error:", e);
    return NextResponse.json({ error: "Failed to generate analysis" }, { status: 500 });
  }
}
