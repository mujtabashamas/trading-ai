"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "./PasswordGate";
import { useLivePrices } from "@/app/contexts/LivePricesContext";
import { formatPrice, formatTime } from "@/lib/format";
import PaperJournal from "./PaperJournal";
import SignalBadge from "./SignalBadge";
import MT5BridgeStatus from "./MT5BridgeStatus";

const INSTRUMENTS = [
  { key: "GOLD", title: "Gold", source: "MT5 quote · XAUUSD CFD; scanner records remain GC=F", tracker: "/api/gold/signals?view=tracker&limit=20", outcomes: "/api/gold/signals?view=trades&limit=50" },
  { key: "ZEC", title: "ZEC", source: "Binance Futures · ZECUSDT", tracker: "/api/binance/signals?coin=ZEC&view=tracker&limit=20&sortBy=time&sortDir=desc", outcomes: "/api/binance/signals?coin=ZEC&view=trades&limit=50&sortBy=time&sortDir=desc" },
];

function InstrumentSimulation({ instrument, price }) {
  const { authFetch } = useAuth();
  const [signals, setSignals] = useState([]);
  const [outcomes, setOutcomes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const responses = await Promise.all([authFetch(instrument.tracker), authFetch(instrument.outcomes)]);
      const payloads = await Promise.all(responses.map((response) => response.json()));
      if (responses.some((response) => !response.ok)) throw new Error("Could not load simulation records.");
      setSignals(payloads[0].signals || []);
      setOutcomes(payloads[1].signals || []);
      setError("");
    } catch (err) {
      setError(err.message || "Could not load simulation records.");
    } finally {
      setLoading(false);
    }
  }, [authFetch, instrument]);

  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    const timer = setInterval(refresh, 15000);
    return () => clearInterval(timer);
  }, [refresh]);

  return <section className="space-y-4 rounded-2xl border border-white/10 bg-[var(--bg-card)] p-4 sm:p-6">
    <header className="flex flex-wrap items-start justify-between gap-3">
      <div><p className="font-mono text-[10px] uppercase tracking-[0.16em] text-amber-200/65">{instrument.source}</p><h2 className="mt-1 text-xl font-semibold text-white">{instrument.title} simulation</h2></div>
      <span className="rounded-full border border-amber-300/20 bg-amber-300/[0.05] px-3 py-1.5 text-[10px] font-mono uppercase tracking-wide text-amber-200">Manual paper only</span>
    </header>
    <div className="grid gap-3 sm:grid-cols-3">
      {[["Latest setups", signals.length], ["Outcome records", outcomes.length], ["Current quote", price == null ? "—" : formatPrice(price)]].map(([label, value]) => <div key={label} className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3"><p className="text-xs text-white/45">{label}</p><p className="mt-1 font-mono text-base font-semibold text-white">{value}</p></div>)}
    </div>
    <div className="rounded-xl border border-white/[0.07] p-4">
      <div className="flex flex-wrap items-center justify-between gap-2"><div><h3 className="text-sm font-semibold text-white">Scanner outcome history</h3><p className="mt-1 text-xs text-white/40">Recorded strategy outcomes; this scanner does not open simulated trades automatically.</p></div><button type="button" onClick={refresh} className="min-h-9 rounded-lg border border-white/10 px-3 text-xs text-white/60 hover:text-white">Refresh</button></div>
      {error ? <p role="alert" className="mt-4 text-sm text-rose-300">{error}</p> : loading ? <p className="mt-4 text-sm text-white/40">Loading records…</p> : outcomes.length === 0 ? <p className="mt-4 rounded-lg border border-dashed border-white/10 px-3 py-6 text-center text-sm text-white/40">No scanner outcomes recorded yet.</p> : <div className="mt-4 overflow-x-auto"><table className="w-full min-w-[540px] text-sm"><thead className="text-left text-white/45"><tr>{["Signal", "Entry", "Exit", "Result", "Time"].map((label) => <th key={label} className="px-2 py-2 font-medium">{label}</th>)}</tr></thead><tbody className="divide-y divide-white/5">{outcomes.map((row) => <tr key={row._id}><td className="px-2 py-2"><SignalBadge value={row.signal} /></td><td className="px-2 py-2 font-mono">{row.entry_price != null ? formatPrice(row.entry_price) : row.close != null ? formatPrice(row.close) : "—"}</td><td className="px-2 py-2 font-mono">{row.exit_price != null ? formatPrice(row.exit_price) : "Open"}</td><td className={`px-2 py-2 font-mono ${row.pnl == null ? "text-white/40" : row.pnl >= 0 ? "text-emerald-300" : "text-rose-300"}`}>{row.pnl == null ? "—" : `${row.pnl >= 0 ? "+" : ""}${row.pnl.toFixed(2)}`}</td><td className="whitespace-nowrap px-2 py-2 text-xs text-white/45">{formatTime(row.time)}</td></tr>)}</tbody></table></div>}
    </div>
    <PaperJournal instrument={instrument.key} currentPrice={price} latestSignal={signals[0] || null} />
  </section>;
}

export default function SimulationDashboard() {
  const { prices } = useLivePrices();
  return <div className="w-full min-w-0 space-y-6">
    <header><p className="font-mono text-xs font-semibold uppercase tracking-[0.18em] text-amber-300">Separate practice workspace</p><h1 className="mt-2 text-3xl font-bold text-white sm:text-4xl">Simulations &amp; paper practice</h1><p className="mt-2 max-w-3xl text-sm leading-6 text-white/55">Gold and ZEC practice stay separate. Scanner outcome records are read-only; use each manual journal to record, size, and review paper trades. Nothing here sends broker orders.</p></header>
    <section className="relative overflow-hidden rounded-2xl border border-amber-300/15 bg-[var(--bg-card)] p-5 sm:p-6" aria-label="Paper simulation workflow preview">
      <div className="grid gap-5 xl:grid-cols-[0.8fr_1.2fr] xl:items-center">
        <div><span className="inline-flex items-center gap-2 rounded-full border border-amber-300/20 bg-amber-300/[0.06] px-3 py-1.5 text-[10px] font-mono font-semibold uppercase tracking-wide text-amber-200"><span className="h-1.5 w-1.5 rounded-full bg-amber-300/70" />Workflow preview · manual only</span><h2 className="mt-3 text-lg font-semibold text-white">How paper practice is organized</h2><p className="mt-1 text-sm leading-5 text-white/50">The animation illustrates the review flow. It does not create or manage trades automatically.</p></div>
        <div className="relative grid grid-cols-3 gap-2 sm:gap-4"><div className="simulation-trace" aria-hidden="true" />{[["01", "Setup", "Review signal"], ["02", "Paper entry", "Log your plan"], ["03", "Review", "Track outcome"]].map(([step, title, detail]) => <div key={step} className="simulation-node relative z-10 rounded-xl border border-white/10 bg-[#111923] p-3 text-center sm:p-4"><span className="mx-auto flex h-8 w-8 items-center justify-center rounded-full border border-amber-300/20 bg-amber-300/[0.07] font-mono text-xs text-amber-200">{step}</span><p className="mt-3 text-sm font-semibold text-white">{title}</p><p className="mt-1 text-[11px] leading-4 text-white/40">{detail}</p></div>)}</div>
      </div>
    </section>
    <MT5BridgeStatus />
    <div className="space-y-6">{INSTRUMENTS.map((instrument) => <InstrumentSimulation key={instrument.key} instrument={instrument} price={prices[instrument.key]?.price} />)}</div>
  </div>;
}
