"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import Link from "next/link";
import { useAuth } from "./PasswordGate";
import { useLivePrices } from "@/app/contexts/LivePricesContext";
import { formatPrice, formatTime } from "@/lib/format";
import TradingChart from "./TradingChart";
import IndicatorPanel from "./IndicatorPanel";
import AIAnalysis from "./AIAnalysis";
import SignalHistory from "./SignalHistory";
import StrategyBrief from "./StrategyBrief";
import ResearchSummary from "./ResearchSummary";
import ExternalMarketContext from "./ExternalMarketContext";
import MT5BridgeStatus from "./MT5BridgeStatus";

export default function GoldDashboard() {
  const coin = "GOLD";
  const { authFetch } = useAuth();
  const { prices } = useLivePrices();

  const [signals, setSignals] = useState([]);
  const [loading, setLoading] = useState(true);
  const isFetchingRef = useRef(false);

  const priceData = prices.GOLD;
  const latestSignal = signals[0] || null;
  const quoteAgeMs = priceData?.lastUpdated ? Date.now() - new Date(priceData.lastUpdated).getTime() : null;
  const quoteStale = !priceData?.connected || quoteAgeMs == null || quoteAgeMs > 15_000;
  const bridgeConnected = Boolean(priceData?.bridgeConnected);
  const quoteState = !bridgeConnected ? "Bridge waiting" : quoteStale ? "Bridge active · quote stale" : "Demo quote streaming";

  const fetchData = useCallback(async (silent = false) => {
    if (isFetchingRef.current) return;
    isFetchingRef.current = true;
    if (!silent) setLoading(true);
    try {
      const response = await authFetch(`/api/gold/signals?view=tracker&limit=20`);
      const data = await response.json();
      setSignals(data.signals || []);
    } catch { /* auth handled by PasswordGate */ }
    finally {
      isFetchingRef.current = false;
      if (!silent) setLoading(false);
    }
  }, [authFetch, coin]);

  useEffect(() => { fetchData(); }, [fetchData]);
  useEffect(() => {
    const iv = setInterval(() => { if (!isFetchingRef.current) fetchData(true); }, 15000);
    return () => clearInterval(iv);
  }, [fetchData]);


  return (
    <div className="w-full min-w-0 space-y-6 sm:space-y-7">
      <header className="grid gap-5 xl:grid-cols-[1fr_auto] xl:items-end">
        <div>
          <p className="font-mono text-xs font-semibold uppercase tracking-[0.18em] text-amber-300">Instrument workspace · research only</p>
          <h1 className="mt-2 text-3xl font-bold text-white sm:text-4xl">Gold market</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-white/55">Review Gold price action, strategy context, and scanner signals in this workspace.</p>
          <p className={`mt-3 text-xs font-mono ${quoteStale ? "text-amber-300" : "text-white/45"}`}>{priceData?.lastUpdated ? `Vantage MT5 quote · ${formatTime(priceData.lastUpdated)}${quoteStale ? ` · ${bridgeConnected ? "STALE · market may be closed" : "STALE · bridge not responding"}` : " · LIVE"}` : "Waiting for Vantage MT5 bridge"}</p>
        </div>
        <section className="min-w-0 rounded-2xl border border-amber-300/20 bg-amber-300/[0.045] p-5 sm:min-w-[300px] sm:p-6" aria-label="Gold price snapshot">
          <p className="text-xs font-semibold uppercase tracking-wide text-amber-100/60">XAUUSD · Vantage CFD</p>
          <div className="mt-2 flex flex-wrap items-end gap-x-3 gap-y-1">
            <span className="font-mono text-3xl font-bold tracking-tight text-white sm:text-4xl">{priceData?.price != null ? formatPrice(priceData.price) : "—"}</span>
            {priceData?.change24h != null && <span className={`pb-1 font-mono text-sm font-semibold ${priceData.change24h >= 0 ? "text-emerald-300" : "text-rose-300"}`}>{priceData.change24h >= 0 ? "+" : ""}{priceData.change24h.toFixed(2)}% session</span>}
          </div>
          <p className="mt-2 text-xs text-white/40">Vantage Markets MT5 demo · bid/ask feed</p>
        </section>
      </header>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Gold workspace status">
        {[
          ["Data source", "Vantage MT5 · XAUUSD", quoteState],
          ["Broker connection", bridgeConnected ? "Demo connected" : "Not connected", quoteStale ? "Read-only bridge · quote is stale" : "Read-only quote bridge"],
          ["Trading mode", "Analysis only", "App sends no orders"],
          ["Last session range", `${priceData?.high24h != null ? formatPrice(priceData.high24h) : "—"} / ${priceData?.low24h != null ? formatPrice(priceData.low24h) : "—"}`, "High / low"],
        ].map(([label, value, detail]) => <article key={label} className="min-w-0 rounded-xl border border-white/[0.08] bg-[var(--bg-card)] p-4 sm:p-5"><p className="text-xs font-medium text-white/45">{label}</p><p className="mt-2 truncate text-base font-semibold text-white sm:text-lg">{value}</p><p className="mt-1 text-xs text-white/40">{detail}</p></article>)}
      </section>

      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-amber-300/15 bg-amber-300/[0.035] px-4 py-3 text-sm text-white/65">
        <span className="font-semibold text-amber-200">How to use:</span><span>1. Check the MT5 XAUUSD chart</span><span className="text-white/25">→</span><span>2. Review scanner and AI context</span><span className="text-white/25">→</span><Link href="/simulations" className="text-amber-200 underline decoration-amber-200/30 underline-offset-2 hover:text-amber-100">3. Open simulations separately</Link>
      </div>

      <p className="rounded-lg border border-amber-300/15 bg-amber-300/[0.035] px-4 py-3 text-xs leading-5 text-amber-100/70">Feed separation: chart and paper quote use Vantage XAUUSD. The strategy scanner and its stored history still use Yahoo GC=F futures and are not matched to CFD entries yet.</p>

      <MT5BridgeStatus instrument="GOLD" />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3" aria-label="Recent Gold market measures">
        {[["Last 24h high", priceData?.high24h != null ? formatPrice(priceData.high24h) : "—"], ["Last 24h low", priceData?.low24h != null ? formatPrice(priceData.low24h) : "—"], ["Live spread", priceData?.spread != null ? formatPrice(priceData.spread) : "—"]].map(([label, value]) => <div key={label} className="rounded-xl border border-white/[0.07] bg-white/[0.02] px-4 py-3"><p className="text-xs text-white/40">{label}</p><p className="mt-1 font-mono text-base font-semibold text-white/85">{value}</p></div>)}
      </div>

      {/* Chart + Indicator panel */}
      <div className="grid min-w-0 grid-cols-1 gap-5 2xl:grid-cols-[minmax(0,1fr)_minmax(320px,390px)]">
        <TradingChart coin={coin} exchange="gold" />
        <IndicatorPanel latestSignal={null} coin={coin} exchange="gold" />
      </div>

      <details className="group rounded-xl border border-white/10 bg-[var(--bg-card)]">
        <summary className="flex min-h-16 cursor-pointer list-none items-center justify-between gap-4 px-5 py-4 text-base font-semibold text-white marker:content-none">
          <span>Strategy rules and research evidence</span>
          <span className="rounded-full border border-white/10 px-3 py-1 text-xs font-medium text-white/50 group-open:text-amber-200">Show details</span>
        </summary>
        <div className="space-y-5 border-t border-white/[0.08] p-4 sm:p-5">
          <StrategyBrief instrument="GOLD" />
          <ResearchSummary instrument="GOLD" />
          <ExternalMarketContext instrument="GOLD" />
        </div>
      </details>

      {/* AI Analysis */}
      <AIAnalysis coin={coin} exchange="gold" />

      <SignalHistory signals={signals} loading={loading} price={null} sourceNote="Yahoo GC=F scanner prices only. Live chart quotes use Vantage XAUUSD; no cross-market return is calculated." />

    </div>
  );
}
