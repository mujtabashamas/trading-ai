// AI decision loop for XAUUSD (demo). LOG-ONLY: it records what it would trade and never sends orders.
// Usage: node scripts/ai-trader.mjs   (run from apps/dashboard; reads .env.local and .data/)
import { readFileSync, appendFileSync, existsSync } from "node:fs";

const env = Object.fromEntries(
  (existsSync(".env.local") ? readFileSync(".env.local", "utf8") : "")
    .split("\n").map((l) => l.match(/^([A-Z0-9_]+)=(.*)$/)).filter(Boolean).map((m) => [m[1], m[2]]),
);
const cfg = (k, d) => process.env[k] ?? env[k] ?? d;
const API_KEY = cfg("OPENROUTER_API_KEY", "");
const MODEL = cfg("AI_MODEL", "anthropic/claude-sonnet-5.5");
const DECIDE_TF = cfg("AI_DECIDE_TF", "5m"); // new closed candle on this timeframe wakes the AI: 1m | 5m | 15m
const RISK_PCT = Number(cfg("AI_RISK_PERCENT", "0.25"));
const MAX_TRADES_DAY = Number(cfg("AI_MAX_TRADES_PER_DAY", "3"));
const TFS = { "1m": { file: "mt5-bars.json", n: 60 }, "5m": { file: "mt5-5m-bars.json", n: 48 }, "15m": { file: "mt5-15m-bars.json", n: 32 } };
const LOG = ".data/ai-decisions.jsonl";

if (!API_KEY) { console.error("Set OPENROUTER_API_KEY in apps/dashboard/.env.local"); process.exit(1); }
if (!TFS[DECIDE_TF]) { console.error("AI_DECIDE_TF must be 1m, 5m or 15m"); process.exit(1); }

const readJson = (f) => JSON.parse(readFileSync(`.data/${f}`, "utf8"));
const ema = (v, p) => { const k = 2 / (p + 1); return v.reduce((a, x, i) => (i ? a + (x - a) * k : x), v[0]); };
function rsi(c, p = 14) {
  let g = 0, l = 0;
  for (let i = c.length - p; i < c.length; i++) { const d = c[i] - c[i - 1]; d >= 0 ? (g += d) : (l -= d); }
  return l === 0 ? 100 : 100 - 100 / (1 + g / l);
}
function atr(b, p = 14) {
  let s = 0;
  for (let i = b.length - p; i < b.length; i++) s += Math.max(b[i].high - b[i].low, Math.abs(b[i].high - b[i - 1].close), Math.abs(b[i].low - b[i - 1].close));
  return s / p;
}

function snapshot() {
  const out = {};
  for (const [tf, { file, n }] of Object.entries(TFS)) {
    const closed = readJson(file).slice(0, -1); // last bar is still forming
    const c = closed.map((b) => b.close);
    out[tf] = {
      lastClosedTime: closed.at(-1).time,
      ema21: +ema(c.slice(-120), 21).toFixed(2), ema55: +ema(c.slice(-200), 55).toFixed(2),
      rsi14: +rsi(c).toFixed(1), atr14: +atr(closed).toFixed(2),
      bars: closed.slice(-n).map((b) => [b.time, b.open, b.high, b.low, b.close, b.volume]),
    };
  }
  return out;
}

const SYSTEM = `You are a cautious intraday XAUUSD (gold CFD) trading decision engine on a DEMO account.
You receive closed candles and indicators for M1, M5 and M15 (bars are [unix_time, open, high, low, close, volume]).
Decide BUY, SELL or HOLD. HOLD is the default; trade only when the timeframes agree and a clear setup exists.
If trading, give an absolute stop_loss and take_profit price with reward:risk >= 1.5 and a stop distance of 0.8-3 x the M15 ATR.
Call the decide tool exactly once.`;

const TOOL = {
  name: "decide",
  description: "Return the trading decision.",
  input_schema: {
    type: "object",
    properties: {
      action: { type: "string", enum: ["BUY", "SELL", "HOLD"] },
      stop_loss: { type: "number" }, take_profit: { type: "number" },
      confidence: { type: "number", description: "0-1" },
      reason: { type: "string", description: "Max 2 sentences." },
    },
    required: ["action", "reason"],
  },
};

async function ask(snap, quote, account) {
  const res = await fetch("https://openrouter.ai/api/v1/chat/completions", {
    method: "POST",
    headers: { authorization: `Bearer ${API_KEY}`, "content-type": "application/json" },
    body: JSON.stringify({
      model: MODEL, max_tokens: 3000,
      messages: [{ role: "system", content: SYSTEM }, { role: "user", content: JSON.stringify({ quote, account, timeframes: snap }) }],
      tools: [{ type: "function", function: { name: TOOL.name, description: TOOL.description, parameters: TOOL.input_schema } }],
    }),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${(await res.text()).slice(0, 200)}`);
  const msg = (await res.json()).choices?.[0]?.message;
  const call = msg?.tool_calls?.[0];
  if (call) return JSON.parse(call.function.arguments);
  const json = msg?.content?.match(/\{[\s\S]*\}/)?.[0]; // fallback: JSON in plain text
  if (!json) throw new Error("model returned no decision");
  return JSON.parse(json);
}

// Plain-code risk guard: the model's answer is never trusted as-is.
function guard(d, quote, snap, account) {
  if (d.action === "HOLD") return { ok: true, volume: 0 };
  const buy = d.action === "BUY", entry = buy ? quote.ask : quote.bid;
  const { stop_loss: sl, take_profit: tp } = d;
  if (![sl, tp].every(Number.isFinite)) return { ok: false, why: "missing SL/TP" };
  if (buy ? !(sl < entry && tp > entry) : !(sl > entry && tp < entry)) return { ok: false, why: "SL/TP on wrong side" };
  const stop = Math.abs(entry - sl), reward = Math.abs(tp - entry), a = snap["15m"].atr14;
  if (stop < 0.8 * a || stop > 3 * a) return { ok: false, why: `stop ${stop.toFixed(2)} outside 0.8-3 x ATR(${a})` };
  if (reward / stop < 1.5) return { ok: false, why: "reward:risk below 1.5" };
  if (quote.ask - quote.bid > 0.15 * a) return { ok: false, why: "spread too wide" };
  if (account.dailyTrades >= MAX_TRADES_DAY) return { ok: false, why: "daily trade cap reached" };
  if (account.openPositions > 0) return { ok: false, why: "position already open" };
  const riskPerLot = stop * quote.contractSize; // USD per 1.0 lot at this stop
  const volume = Math.floor(((account.equity * RISK_PCT) / 100 / riskPerLot) * 100) / 100;
  return volume >= 0.01 ? { ok: true, volume } : { ok: false, why: "min volume exceeds risk cap" };
}

let lastSeen = null;
async function tick() {
  const snap = snapshot(), seen = snap[DECIDE_TF].lastClosedTime;
  if (seen === lastSeen) return;
  const first = lastSeen === null; lastSeen = seen;
  if (first) return console.log(`watching ${DECIDE_TF} closes (model ${MODEL}, log-only)...`);
  const quote = readJson("mt5-live.json").quote;
  const st = readJson("demo-bots.json").GOLD?.status ?? {};
  const account = { equity: st.equity ?? 0, openPositions: st.openPositions ?? 0, dailyTrades: st.dailyTrades ?? 0, dailyPnl: st.dailyPnl ?? 0 };
  const decision = await ask(snap, quote, account);
  const verdict = guard(decision, quote, snap, account);
  const rec = { at: new Date().toISOString(), tf: DECIDE_TF, bid: quote.bid, ask: quote.ask, decision, verdict, mode: "log-only" };
  appendFileSync(LOG, JSON.stringify(rec) + "\n");
  console.log(`${rec.at} ${decision.action}${verdict.ok ? "" : ` (blocked: ${verdict.why})`} - ${decision.reason}`);
}

console.log(`AI trader starting (log-only). Decision log: ${LOG}`);
for (;;) {
  try { await tick(); } catch (e) { console.error("error:", e.message); }
  await new Promise((r) => setTimeout(r, 5000));
}
