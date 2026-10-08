/**
 * Server-side singleton that maintains a persistent WebSocket connection
 * to Binance's liquidation stream. Buffers recent events so API routes
 * can serve them without each request needing its own connection.
 *
 * Works in Next.js local dev (module-level state persists between requests).
 */

const MAX_BUFFER = 100;
const MIN_VALUE = 1000;
const WS_URL = "wss://fstream.binance.com/ws/!forceOrder@arr";

let buffer = [];
let connected = false;
let rawCount = 0;
let wsInstance = null;
let reconnectTimer = null;
let initialized = false;

function cleanSymbol(sym) {
  return sym.replace(/USDT$|BUSD$|USD$/, "");
}

function connect() {
  if (wsInstance) {
    try { wsInstance.terminate(); } catch { /* ignore */ }
    wsInstance = null;
  }
  connected = false;

  try {
    // Dynamic require so this only runs server-side
    const WebSocket = require("ws");
    const ws = new WebSocket(WS_URL);
    wsInstance = ws;

    ws.on("open", () => {
      connected = true;
      console.log("[liqStream] Connected to Binance liquidation stream");
    });

    ws.on("message", (data) => {
      try {
        const msg = JSON.parse(data.toString());
        const events = Array.isArray(msg) ? msg : [msg];
        rawCount += events.length;
        for (const event of events) {
          const o = event.o ?? event;
          if (!o || !o.s) continue;
          const ap = parseFloat(o.ap);
          const z = parseFloat(o.z);
          const value = ap * z;
          if (value < MIN_VALUE) continue;
          const isLong = o.S === "SELL"; // SELL = long got liquidated
          buffer.unshift({
            id: `${o.T ?? Date.now()}-${o.s}-${rawCount}`,
            symbol: cleanSymbol(o.s),
            isLong,
            value,
            ts: o.T ?? Date.now(),
          });
          if (buffer.length > MAX_BUFFER) buffer = buffer.slice(0, MAX_BUFFER);
        }
      } catch { /* ignore */ }
    });

    ws.on("close", () => {
      connected = false;
      console.log("[liqStream] Disconnected, reconnecting in 3s...");
      reconnectTimer = setTimeout(connect, 3000);
    });

    ws.on("error", (err) => {
      console.error("[liqStream] WS error:", err.message);
      ws.terminate();
    });
  } catch (err) {
    console.error("[liqStream] Failed to create WebSocket:", err.message);
    reconnectTimer = setTimeout(connect, 5000);
  }
}

export function ensureStream() {
  if (!initialized) {
    initialized = true;
    connect();
  }
}

export function getStreamState() {
  return { connected, rawCount, buffer: [...buffer] };
}
