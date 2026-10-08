"use client";

import { useState } from "react";
import { useAuth } from "./PasswordGate";
import { useLivePrices } from "@/app/contexts/LivePricesContext";

export default function ExternalMarketContext({ instrument }) {
  const { authFetch } = useAuth();
  const { prices } = useLivePrices();
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function loadContext() {
    setLoading(true);
    setError("");
    try {
      const response = await authFetch(`/api/market-context?instrument=${instrument}`);
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "Could not load external analysis");
      setResult(payload);
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="rounded-xl border border-sky-400/20 bg-sky-400/[0.035] p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-white">External market cross-check</h2>
          <p className="mt-1 text-xs leading-5 text-white/50">
            {instrument === "ZEC" ? "Independent Binance multi-timeframe analysis." : "COMEX metals futures snapshot; this is not a retail XAUUSD CFD quote."}
            {" "}Independent community MCP, with no TradingView account or broker connected. Reference only; it does not change this page’s strategy signals.
          </p>
        </div>
        <button type="button" onClick={loadContext} disabled={loading} className="rounded-lg border border-sky-300/25 bg-sky-300/10 px-3 py-2 text-xs font-semibold text-sky-100 transition hover:bg-sky-300/15 disabled:cursor-wait disabled:opacity-50">
          {loading ? "Checking provider…" : result ? "Refresh cross-check" : "Run cross-check"}
        </button>
      </div>
      {error && <p role="status" className="mt-3 text-xs text-amber-200">{error}</p>}
      {result && (() => {
        const text = result.content?.find((item) => item.type === "text")?.text;
        let analysis = result.structuredContent ?? text ?? result.content;
        if (typeof analysis === "string") {
          try { analysis = JSON.parse(analysis); } catch { /* keep provider text */ }
        }
        const currentPrice = prices[instrument]?.price;
        const reportPrices = instrument === "ZEC"
          ? Object.values(analysis?.timeframes || {}).map((frame) => frame?.price).filter(Number.isFinite)
          : [];
        const priceMismatch = Number.isFinite(currentPrice) && reportPrices.some((price) => Math.abs(price / currentPrice - 1) > 0.03);
        return <div className="mt-3 border-t border-white/10 pt-3">
          <div className="flex flex-wrap justify-between gap-2 text-[10px] text-white/45"><span>{result.source}</span><span>{result.retrievedAt ? new Date(result.retrievedAt).toLocaleString() : ""}{result.cached ? " · cached" : ""}</span></div>
          {priceMismatch && <p role="alert" className="mt-2 rounded-lg border border-amber-300/25 bg-amber-300/10 px-3 py-2 text-xs leading-5 text-amber-100">The provider’s reported ZEC price differs from this dashboard’s Binance quote by more than 3%. Treat this cross-check as unreliable and ignore its price-based read.</p>}
          <pre className="mt-2 max-h-80 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-black/25 p-3 text-xs leading-5 text-white/75">{JSON.stringify(analysis, null, 2)}</pre>
        </div>;
      })()}
    </section>
  );
}
