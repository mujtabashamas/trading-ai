"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "./PasswordGate";
import { formatTime } from "@/lib/format";

export default function MT5BridgeStatus({ compact = false, instrument = "GOLD" }) {
  const isZec = instrument === "ZEC";
  const symbol = isZec ? "ZECUSD" : "XAUUSD";
  const { authFetch } = useAuth();
  const [market, setMarket] = useState(null);
  const [token, setToken] = useState("");
  const [copied, setCopied] = useState(false);
  const [showToken, setShowToken] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const [configResponse, marketResponse] = await Promise.all([
        authFetch("/api/mt5/config"),
        authFetch(`/api/mt5/market?coin=${instrument}&interval=1m&limit=1`),
      ]);
      const [config, data] = await Promise.all([configResponse.json(), marketResponse.json()]);
      if (!configResponse.ok || !marketResponse.ok) throw new Error("Could not read MT5 bridge status.");
      setToken(config.token || "");
      setMarket(data);
      setError(config.configured ? "" : "MT5 bridge token is not configured; restart the dashboard after setup.");
    } catch (err) {
      setError(err.message || "Could not read MT5 bridge status.");
    }
  }, [authFetch, instrument]);

  useEffect(() => { refresh(); const timer = setInterval(refresh, 3000); return () => clearInterval(timer); }, [refresh]);

  const connected = Boolean(market?.connected);
  const bridgeActive = Boolean(market?.lastReceived && Date.now() - new Date(market.lastReceived).getTime() < 6000);
  const quote = market?.quote;
  const price = quote?.last > 0 ? quote.last : quote ? (quote.bid + quote.ask) / 2 : null;

  return <section className="rounded-2xl border border-white/10 bg-[var(--bg-card)] p-4 sm:p-5" aria-label={`MT5 ${symbol} market data bridge`}>
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><p className="font-mono text-[10px] uppercase tracking-[0.16em] text-amber-200/60">Vantage demo · {symbol} CFD</p><h2 className="mt-1 text-base font-semibold text-white">MT5 market feed</h2></div>
      <span className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-[10px] font-mono uppercase tracking-wide ${connected ? "border-emerald-300/20 bg-emerald-300/[0.05] text-emerald-200" : "border-amber-300/20 bg-amber-300/[0.05] text-amber-200"}`}><span className={`h-1.5 w-1.5 rounded-full ${connected ? "animate-pulse bg-emerald-300" : "bg-amber-300"}`} />{connected ? "Live quote" : bridgeActive ? "Bridge active · quote stale" : "Waiting for bridge"}</span>
    </div>
    <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
      {[["Mid quote", price == null ? "—" : Number(price).toFixed(quote?.digits ?? 2)], ["Bid / ask", quote ? `${quote.bid} / ${quote.ask}` : "—"], ["Spread", quote ? (quote.ask - quote.bid).toFixed(quote.digits ?? 2) : "—"], ["Last message", market?.lastUpdated ? formatTime(market.lastUpdated) : "—"]].map(([label, value]) => <div key={label} className="rounded-lg border border-white/[0.07] bg-white/[0.02] px-3 py-2"><p className="text-[10px] text-white/40">{label}</p><p className="mt-1 truncate font-mono text-xs font-semibold text-white/80">{value}</p></div>)}
    </div>
    {!compact && <>
      <p className="mt-4 text-xs leading-5 text-white/50">This is a read-only quote bridge. It streams live broker bid/ask, M1 history, and tick-built second bars to the app. It has no order or account-control functions.</p>
      <div className="mt-4 rounded-xl border border-white/[0.07] p-3 sm:p-4">
        <p className="text-xs font-semibold text-white">Connect the MT5 Expert Advisor</p>
        <ol className="mt-2 list-decimal space-y-1 pl-4 text-xs leading-5 text-white/50">
          <li>In MT5, open <b className="font-medium text-white/75">Tools → Options → Expert Advisors</b>; allow WebRequest for <code className="text-amber-200">http://127.0.0.1:3000</code>.</li>
          <li>Copy the <a className="text-amber-200 underline" href="/mt5/AcmeQuoteBridge.ex5" download>compiled AcmeQuoteBridge.ex5</a> into <code className="text-amber-200">MQL5/Experts</code>. If you prefer to build it yourself, use <a className="text-amber-200 underline" href="/mt5/AcmeQuoteBridge.mq5" download>AcmeQuoteBridge.mq5</a> and compile in MetaEditor with <b className="font-medium text-white/75">F7</b>.</li>
          <li>Return to MT5, open the broker’s <b className="font-medium text-white/75">{symbol}</b> chart, and attach <b className="font-medium text-white/75">AcmeQuoteBridge</b>. In Inputs, paste the local token below.</li>
        </ol>
        {token ? <div className="mt-3 flex flex-wrap items-center gap-2"><input aria-label="Local MT5 bridge token" type={showToken ? "text" : "password"} readOnly value={token} onFocus={(event) => event.target.select()} className="min-w-0 flex-1 rounded-md border border-white/10 bg-[#0c1219] px-3 py-2 font-mono text-[11px] text-white/75" /><button type="button" onClick={() => setShowToken((value) => !value)} className="min-h-9 rounded-md border border-white/10 px-3 text-xs text-white/60 hover:bg-white/[0.04]">{showToken ? "Hide" : "Show"}</button><button type="button" onClick={async () => { await navigator.clipboard.writeText(token); setCopied(true); setTimeout(() => setCopied(false), 1800); }} className="min-h-9 rounded-md border border-amber-300/20 px-3 text-xs text-amber-200 hover:bg-amber-300/[0.06]">{copied ? "Copied" : "Copy token"}</button></div> : <p className="mt-3 text-xs text-amber-200/80">{error || "Local bridge token is not configured."}</p>}
      </div>
      {market?.warning && <p className="mt-3 text-[11px] leading-5 text-amber-200/65">{market.warning}</p>}
      <p className="mt-2 text-[10px] leading-4 text-white/35">{isZec ? "ZEC strategy signals and research remain on Binance USDⓈ-M ZECUSDT. Compare them with Vantage ZECUSD cautiously; CFD pricing and contract terms differ." : "Gold scanner/AI research remains on Yahoo GC=F until its strategy pipeline is moved to broker XAUUSD. Do not compare GC=F scanner entries directly with XAUUSD CFD fills."}</p>
    </>}
  </section>;
}
