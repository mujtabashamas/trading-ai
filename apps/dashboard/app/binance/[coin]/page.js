"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { useParams } from "next/navigation";
import { useAuth } from "../../components/PasswordGate";
import { useLivePrices } from "@/app/contexts/LivePricesContext";
import { formatPrice, formatUsd, formatTime } from "@/lib/format";
import TradingChart from "../../components/TradingChart";
import IndicatorPanel from "../../components/IndicatorPanel";
import AIAnalysis from "../../components/AIAnalysis";
import SignalHistory from "../../components/SignalHistory";
import StrategyBrief from "../../components/StrategyBrief";
import ResearchSummary from "../../components/ResearchSummary";
import ExternalMarketContext from "../../components/ExternalMarketContext";
import MT5BridgeStatus from "../../components/MT5BridgeStatus";

const VALID_COINS = ["ZEC"];

export default function CoinPage() {
  const { coin: rawCoin } = useParams();
  const coin = rawCoin?.toUpperCase();
  const { authFetch } = useAuth();
  const { prices } = useLivePrices();

  const [signals, setSignals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [chartSource, setChartSource] = useState("vantage");
  const isFetchingRef = useRef(false);

  useEffect(() => {
    const saved = window.localStorage.getItem(`chart-source-${coin.toLowerCase()}`);
    if (saved === "binance" || saved === "vantage") setChartSource(saved);
  }, [coin]);

  const selectChartSource = (source) => {
    setChartSource(source);
    window.localStorage.setItem(`chart-source-${coin.toLowerCase()}`, source);
  };

  if (!VALID_COINS.includes(coin)) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="text-center">
          <h1 className="text-5xl font-bold text-white/30 mb-3">404</h1>
          <p className="text-white/60 text-lg">Coin &quot;{rawCoin}&quot; not found</p>
          <p className="text-white/50 text-sm mt-1">Valid: {VALID_COINS.join(", ")}</p>
        </div>
      </div>
    );
  }

  const priceData = prices[coin];
  const latestSignal = signals[0] || null;
  const quoteAgeMs = priceData?.lastUpdated ? Date.now() - new Date(priceData.lastUpdated).getTime() : null;
  const quoteStale = quoteAgeMs != null && quoteAgeMs > 2 * 60_000;

  const fetchData = useCallback(async (silent = false) => {
    if (isFetchingRef.current) return;
    isFetchingRef.current = true;
    if (!silent) setLoading(true);
    try {
      const response = await authFetch(`/api/binance/signals?coin=${coin}&view=tracker&limit=20&sortBy=time&sortDir=desc`);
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
    <div className="min-w-0 space-y-4 sm:space-y-5">
      {/* Header row */}
      <div className="flex flex-col sm:flex-row sm:items-center gap-2 sm:gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-white">ZEC market</h1>
          <p className="mt-1 text-xs text-white/40">Strategy signals and research use Binance USDⓈ-M Futures · chart feed can be switched to Vantage MT5</p>
          <p className={`mt-1 text-[10px] font-mono ${quoteStale ? "text-amber-300" : "text-white/35"}`}>{priceData?.lastUpdated ? `Quote timestamp: ${formatTime(priceData.lastUpdated)}${quoteStale ? " · STALE" : ""}` : "Waiting for a timestamped quote"}</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-2xl sm:text-3xl font-bold font-mono text-white">
            {priceData?.price != null ? formatPrice(priceData.price) : "—"}
          </span>
          {priceData?.change24h != null && (
            <span className={`text-base sm:text-lg font-mono font-bold px-2.5 py-0.5 rounded-md ${
              priceData.change24h >= 0 ? "bg-emerald-500/15 text-emerald-400" : "bg-red-500/15 text-red-400"
            }`}>
              {priceData.change24h >= 0 ? "+" : ""}{priceData.change24h.toFixed(2)}%
            </span>
          )}
        </div>
      </div>

      {/* Stats bar */}
      <div className="flex flex-wrap gap-4 sm:gap-6 text-sm">
        <div>
          <span className="text-white/50">24h High </span>
          <span className="font-mono font-semibold text-emerald-400">{priceData?.high24h != null ? formatPrice(priceData.high24h) : "—"}</span>
        </div>
        <div>
          <span className="text-white/50">24h Low </span>
          <span className="font-mono font-semibold text-red-400">{priceData?.low24h != null ? formatPrice(priceData.low24h) : "—"}</span>
        </div>
        <div>
          <span className="text-white/50">24h Vol </span>
          <span className="font-mono font-semibold text-white/80">{priceData?.volume24h != null ? formatUsd(priceData.volume24h) : "—"}</span>
        </div>
      </div>

      <StrategyBrief instrument="ZEC" />
      <ResearchSummary instrument="ZEC" />
      <ExternalMarketContext instrument="ZEC" />

      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-white/10 bg-[var(--bg-card)] p-3">
        <span className="mr-1 text-xs font-semibold uppercase tracking-wide text-white/45">Chart feed</span>
        {[ ["binance", "Binance ZECUSDT perp"], ["vantage", "Vantage ZECUSD CFD"] ].map(([source, label]) => <button key={source} type="button" onClick={() => selectChartSource(source)} className={`rounded-lg border px-3 py-2 text-xs font-semibold transition ${chartSource === source ? "border-amber-300/40 bg-amber-300/10 text-amber-100" : "border-white/10 text-white/55 hover:bg-white/[0.04]"}`}>{label}</button>)}
        <span className="ml-auto text-[11px] text-white/35">Signals stay on Binance data.</span>
      </div>
      {chartSource === "vantage" && <MT5BridgeStatus instrument="ZEC" />}

      {/* Chart + Indicator panel — stacked on mobile, side-by-side on xl */}
      <div className="grid min-w-0 grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(280px,320px)]">
        <TradingChart coin={coin} exchange={chartSource === "vantage" ? "mt5" : "binance"} />
        <IndicatorPanel latestSignal={chartSource === "vantage" ? null : latestSignal} coin={coin} exchange={chartSource === "vantage" ? "mt5" : "binance"} />
      </div>

      {/* AI Analysis */}
      <AIAnalysis coin={coin} />

      <SignalHistory signals={signals} loading={loading} price={priceData?.price} />

    </div>
  );
}
