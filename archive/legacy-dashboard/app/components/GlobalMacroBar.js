"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { useAuth } from "./PasswordGate";

function fgColor(val) {
  if (val == null) return "text-white/50";
  if (val <= 25) return "text-red-400";
  if (val <= 45) return "text-amber-400";
  if (val <= 55) return "text-yellow-300";
  if (val <= 75) return "text-emerald-400";
  return "text-emerald-300";
}

function fundingColor(rate) {
  if (rate == null) return "text-white/60";
  if (rate < 0) return "text-emerald-400";
  if (rate > 0) return "text-red-400";
  return "text-white/60";
}

function formatMcap(val) {
  if (val == null) return "—";
  if (val >= 1e12) return `$${(val / 1e12).toFixed(2)}T`;
  if (val >= 1e9) return `$${(val / 1e9).toFixed(1)}B`;
  return `$${val.toFixed(0)}`;
}

function formatRate(rate) {
  if (rate == null) return "—";
  const sign = rate >= 0 ? "+" : "";
  return `${sign}${rate.toFixed(4)}%`;
}

function secondsAgo(isoStr) {
  if (!isoStr) return null;
  return Math.floor((Date.now() - new Date(isoStr).getTime()) / 1000);
}

function ElapsedCounter({ fetchedAt }) {
  const [secs, setSecs] = useState(() => secondsAgo(fetchedAt));

  useEffect(() => {
    setSecs(secondsAgo(fetchedAt));
    const iv = setInterval(() => setSecs(secondsAgo(fetchedAt)), 1000);
    return () => clearInterval(iv);
  }, [fetchedAt]);

  if (secs == null) return null;
  const display = secs < 60 ? `${secs}s ago` : `${Math.floor(secs / 60)}m ago`;
  return <span className="text-white/40 text-[10px] ml-1">{display}</span>;
}

export default function GlobalMacroBar() {
  const { authFetch } = useAuth();
  const [global, setGlobal] = useState(null);
  const [funding, setFunding] = useState(null);
  const [loadingG, setLoadingG] = useState(true);
  const [loadingF, setLoadingF] = useState(true);

  const fetchGlobal = useCallback(async () => {
    try {
      const res = await authFetch("/api/market/global");
      const data = await res.json();
      setGlobal(data);
    } catch { /* ignore */ } finally { setLoadingG(false); }
  }, [authFetch]);

  const fetchFunding = useCallback(async () => {
    try {
      const res = await authFetch("/api/market/funding");
      const data = await res.json();
      setFunding(data);
    } catch { /* ignore */ } finally { setLoadingF(false); }
  }, [authFetch]);

  useEffect(() => {
    fetchGlobal();
    fetchFunding();
    const ivG = setInterval(fetchGlobal, 60000);
    const ivF = setInterval(fetchFunding, 60000);
    return () => { clearInterval(ivG); clearInterval(ivF); };
  }, [fetchGlobal, fetchFunding]);

  const loading = loadingG && loadingF;

  if (loading) {
    return (
      <div className="flex gap-2 overflow-x-auto pb-1 mb-3">
        {[1, 2, 3, 4].map(i => (
          <div key={i} className="flex-shrink-0 h-[52px] w-[140px] bg-[var(--bg-card)] border border-white/10 rounded-lg animate-pulse" />
        ))}
      </div>
    );
  }

  const fg = global?.fg_value != null ? parseInt(global.fg_value, 10) : null;
  const fgLabel = global?.fg_label ?? null;
  const mcap = global?.total_mcap ?? null;
  const btcD = global?.btc_dominance ?? null;
  const mcapChange = global?.mcap_change ?? null;

  const COINS = ["BTC", "ETH", "SOL"];

  return (
    <div className="flex gap-2 overflow-x-auto pb-1 mb-3 scrollbar-thin">
      {/* Fear & Greed */}
      <div className="flex-shrink-0 bg-[var(--bg-card)] border border-white/10 rounded-lg px-3 py-2 min-w-[130px]">
        <div className="text-white/50 text-[10px] font-semibold uppercase tracking-wide mb-1">Fear & Greed</div>
        <div className="flex items-baseline gap-1.5">
          <span className={`text-lg font-bold font-mono leading-none ${fgColor(fg)}`}>
            {fg != null ? fg : "—"}
          </span>
          {fgLabel && (
            <span className={`text-[10px] font-medium ${fgColor(fg)}`}>{fgLabel}</span>
          )}
        </div>
        {global?.fg_prev != null && (
          <div className="text-white/40 text-[10px] mt-0.5">prev {global.fg_prev}</div>
        )}
        <ElapsedCounter fetchedAt={global?.fetched_at} />
      </div>

      {/* Total Market Cap */}
      <div className="flex-shrink-0 bg-[var(--bg-card)] border border-white/10 rounded-lg px-3 py-2 min-w-[130px]">
        <div className="text-white/50 text-[10px] font-semibold uppercase tracking-wide mb-1">Total MCap</div>
        <div className="text-sm font-bold font-mono text-white/90">{formatMcap(mcap)}</div>
        {mcapChange != null && (
          <div className={`text-[10px] font-mono mt-0.5 ${mcapChange >= 0 ? "text-emerald-400" : "text-red-400"}`}>
            {mcapChange >= 0 ? "+" : ""}{mcapChange.toFixed(2)}% 24h
          </div>
        )}
        <ElapsedCounter fetchedAt={global?.fetched_at} />
      </div>

      {/* BTC Dominance */}
      <div className="flex-shrink-0 bg-[var(--bg-card)] border border-white/10 rounded-lg px-3 py-2 min-w-[110px]">
        <div className="text-white/50 text-[10px] font-semibold uppercase tracking-wide mb-1">BTC Dom</div>
        <div className="text-sm font-bold font-mono text-amber-400">
          {btcD != null ? `${btcD.toFixed(1)}%` : "—"}
        </div>
        {global?.eth_dominance != null && (
          <div className="text-white/50 text-[10px] mt-0.5">ETH {global.eth_dominance.toFixed(1)}%</div>
        )}
        <ElapsedCounter fetchedAt={global?.fetched_at} />
      </div>

      {/* Funding Rates per coin */}
      {COINS.map(coin => {
        const coinData = funding?.[coin];
        const bybit = coinData?.bybit;
        const okx = coinData?.okx;
        return (
          <div key={coin} className="flex-shrink-0 bg-[var(--bg-card)] border border-white/10 rounded-lg px-3 py-2 min-w-[120px]">
            <div className="text-white/50 text-[10px] font-semibold uppercase tracking-wide mb-1">
              {coin} Funding
            </div>
            <div className="space-y-0.5">
              <div className="flex items-center gap-1">
                <span className="text-white/40 text-[10px] w-4">B:</span>
                <span className={`text-xs font-mono font-semibold ${fundingColor(bybit?.rate)}`}>
                  {bybit ? formatRate(bybit.rate) : "—"}
                </span>
              </div>
              <div className="flex items-center gap-1">
                <span className="text-white/40 text-[10px] w-4">O:</span>
                <span className={`text-xs font-mono font-semibold ${fundingColor(okx?.rate)}`}>
                  {okx ? formatRate(okx.rate) : "—"}
                </span>
              </div>
            </div>
            <ElapsedCounter fetchedAt={funding?.fetched_at} />
          </div>
        );
      })}
    </div>
  );
}
