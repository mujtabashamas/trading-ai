"use client";

import { useState, useEffect, useRef } from "react";
import { useAuth } from "./PasswordGate";

const MIN_VALUE = 1000;
const POLL_INTERVAL = 3000;

function timeAgo(ts) {
  const secs = Math.floor((Date.now() - ts) / 1000);
  if (secs < 60) return `${secs}s ago`;
  if (secs < 3600) return `${Math.floor(secs / 60)}m ago`;
  return `${Math.floor(secs / 3600)}h ago`;
}

function formatUsdCompact(val) {
  if (val >= 1e6) return `$${(val / 1e6).toFixed(2)}M`;
  if (val >= 1e3) return `$${(val / 1e3).toFixed(1)}K`;
  return `$${val.toFixed(0)}`;
}

export default function LiquidationsWidget() {
  const { authFetch } = useAuth();
  const [liqs, setLiqs] = useState([]);
  const [connected, setConnected] = useState(false);
  const [rawCount, setRawCount] = useState(0);
  const [collapsed, setCollapsed] = useState(false);
  const [startTime] = useState(Date.now());
  const [, setTick] = useState(0);
  const seenIdsRef = useRef(new Set());

  // Tick every second to update "X ago" counters
  useEffect(() => {
    const iv = setInterval(() => setTick(t => t + 1), 1000);
    return () => clearInterval(iv);
  }, []);

  useEffect(() => {
    let active = true;

    async function poll() {
      try {
        const res = await authFetch("/api/market/liquidations");
        if (!res.ok || !active) return;
        const data = await res.json();
        setConnected(data.connected ?? false);
        setRawCount(data.rawCount ?? 0);

        if (data.buffer?.length > 0) {
          const fresh = data.buffer.filter(l => !seenIdsRef.current.has(l.id));
          if (fresh.length > 0) {
            fresh.forEach(l => seenIdsRef.current.add(l.id));
            // Keep seenIds bounded
            if (seenIdsRef.current.size > 500) {
              const arr = [...seenIdsRef.current];
              seenIdsRef.current = new Set(arr.slice(-300));
            }
            setLiqs(data.buffer.slice(0, 30));
          }
        }
      } catch { /* ignore */ }
    }

    poll();
    const iv = setInterval(poll, POLL_INTERVAL);
    return () => { active = false; clearInterval(iv); };
  }, [authFetch]);

  // Default collapsed on mobile
  useEffect(() => {
    if (typeof window !== "undefined" && window.innerWidth < 640) {
      setCollapsed(true);
    }
  }, []);

  const waitSecs = Math.floor((Date.now() - startTime) / 1000);

  return (
    <div className="bg-[var(--bg-card)] border border-white/10 rounded-xl mt-4 overflow-hidden">
      {/* Header */}
      <button
        type="button"
        onClick={() => setCollapsed(c => !c)}
        className="w-full flex items-center justify-between px-4 py-2.5 hover:bg-white/[0.03] transition"
      >
        <div className="flex items-center gap-2">
          <span className={`w-2 h-2 rounded-full flex-shrink-0 ${connected ? "bg-red-500 animate-pulse" : "bg-white/20"}`} />
          <span className="text-sm font-semibold text-white/90">Live Liquidations</span>
          <span className="text-white/40 text-xs">
            {connected ? "server connected" : "connecting..."}
          </span>
          {rawCount > 0 && (
            <span className="text-white/40 text-xs">{rawCount} events</span>
          )}
          {liqs.length > 0 && (
            <span className="text-white/50 text-xs">· {liqs.length} shown</span>
          )}
        </div>
        <span className="text-white/50 text-xs">{collapsed ? "▼" : "▲"}</span>
      </button>

      {!collapsed && (
        <div className="max-h-[220px] overflow-y-auto divide-y divide-white/5">
          {liqs.length === 0 ? (
            <div className="px-4 py-6 text-center text-white/40 text-xs space-y-1">
              {!connected ? (
                <div>Server connecting to Binance futures stream...</div>
              ) : rawCount === 0 && waitSecs > 20 ? (
                <>
                  <div className="text-amber-600">Stream connected but no events received yet.</div>
                  <div>Binance may be temporarily quiet or restricting the stream.</div>
                </>
              ) : rawCount > 0 ? (
                <div>Received {rawCount} raw events — no liquidations &gt;${(MIN_VALUE / 1000).toFixed(0)}K yet</div>
              ) : (
                <div>Connected — waiting for liquidations &gt;${(MIN_VALUE / 1000).toFixed(0)}K...</div>
              )}
            </div>
          ) : (
            liqs.map(liq => (
              <div
                key={liq.id}
                className="flex items-center justify-between px-4 py-1.5 text-xs hover:bg-white/[0.03]"
              >
                <div className="flex items-center gap-2">
                  <span className="font-bold text-white/90 font-mono w-10">{liq.symbol}</span>
                  <span className={`font-semibold px-1.5 py-0.5 rounded text-[10px] ${
                    liq.isLong
                      ? "bg-red-500/15 text-red-400"
                      : "bg-emerald-500/15 text-emerald-400"
                  }`}>
                    {liq.isLong ? "LONG LIQ" : "SHORT LIQ"}
                  </span>
                </div>
                <div className="flex items-center gap-3">
                  <span className={`font-mono font-bold ${liq.isLong ? "text-red-400" : "text-emerald-400"}`}>
                    {formatUsdCompact(liq.value)}
                  </span>
                  <span className="text-white/40">{timeAgo(liq.ts)}</span>
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
