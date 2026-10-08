"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useAuth } from "./PasswordGate";
import { formatPrice, formatTime } from "@/lib/format";
import eaResearch from "@/data/mt5-demo-ea.json";

const PAGE_SIZE = 8;

function researchEvidence(key) {
  const result = eaResearch.results[key];
  const holdout = result.holdout;
  const expectancy = holdout.expectancy_r == null ? "unavailable" : `${holdout.expectancy_r >= 0 ? "+" : ""}${holdout.expectancy_r.toFixed(3)}R`;
  return `Broker matched smoke test: ${holdout.trades} holdout trades, ${expectancy} average before costs (${result.from.slice(0, 10)} to ${result.to.slice(0, 10)} full window). Short sample; demo observation only.`;
}

const INSTRUMENTS = [
  { key: "GOLD", name: "Gold", symbol: "XAUUSD", icon: "Au", strategy: "M15 EMA21/55 pullback, RSI filter, 1.5 ATR stop and 2R target.", evidence: researchEvidence("GOLD") },
  { key: "ZEC", name: "Zcash", symbol: "ZECUSD", icon: "Z", strategy: "M15 20 bar range break, ADX and EMA8/21/55 filter, 1.5 ATR stop and 2R target.", evidence: researchEvidence("ZEC") },
];

const VIEWS = [["overview", "Overview"], ["positions", "Open positions"], ["deals", "Deal history"], ["activity", "Activity"]];

function isConnected(status) {
  return Boolean(status?.updatedAt && Date.now() - Date.parse(status.updatedAt) < 10_000);
}

function PageControls({ page, total, pageSize = PAGE_SIZE, onPage }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const safePage = Math.min(page, pages - 1);
  const start = total ? safePage * pageSize + 1 : 0;
  const end = Math.min(total, (safePage + 1) * pageSize);
  return <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.07] px-4 py-3 text-xs text-white/40">
    <span>{total ? `${start}–${end} of ${total}` : "0 records"}</span>
    <div className="flex items-center gap-2">
      <button type="button" disabled={safePage === 0} onClick={() => onPage(safePage - 1)} className="rounded-lg border border-white/10 px-3 py-1.5 text-white/60 transition hover:bg-white/[0.04] disabled:cursor-not-allowed disabled:opacity-30">Previous</button>
      <span className="min-w-16 text-center font-mono text-white/50">{safePage + 1} / {pages}</span>
      <button type="button" disabled={safePage >= pages - 1} onClick={() => onPage(safePage + 1)} className="rounded-lg border border-white/10 px-3 py-1.5 text-white/60 transition hover:bg-white/[0.04] disabled:cursor-not-allowed disabled:opacity-30">Next</button>
    </div>
  </div>;
}

function EmptyState({ children }) {
  return <div className="m-4 rounded-xl border border-dashed border-white/10 px-4 py-12 text-center text-sm text-white/40">{children}</div>;
}

function PositionsView({ positions, instrument }) {
  const [page, setPage] = useState(0);
  useEffect(() => setPage(0), [instrument.key]);
  const rows = positions.slice(page * PAGE_SIZE, page * PAGE_SIZE + PAGE_SIZE);
  return <section className="overflow-hidden rounded-xl border border-white/[0.08] bg-[#0d141c]">
    <div className="px-4 py-4 sm:px-5"><h3 className="font-semibold text-white">Open {instrument.symbol} positions</h3><p className="mt-1 text-xs text-white/40">All broker reported demo positions for this symbol, including manual and Acme activity.</p></div>
    {positions.length ? <div className="overflow-x-auto border-t border-white/[0.07]"><table className="w-full min-w-[760px] text-left text-xs"><thead className="bg-white/[0.02] text-[10px] uppercase tracking-wide text-white/35"><tr><th className="px-4 py-3">Source</th><th>Side / ticket</th><th>Lots</th><th>Entry</th><th>Stop</th><th>Target</th><th>Floating P&amp;L</th></tr></thead><tbody>{rows.map((position) => <tr key={position.ticket} className="border-t border-white/[0.06] text-white/70"><td className="px-4 py-3"><span className="rounded border border-white/10 px-2 py-1 font-mono text-[9px]">{position.source || "BOT"}</span></td><td><span className={position.side === "BUY" ? "text-emerald-300" : "text-rose-300"}>{position.side}</span><span className="ml-2 font-mono text-white/35">{position.ticket}</span></td><td>{position.lots}</td><td className="font-mono">{formatPrice(position.entry)}</td><td className="font-mono">{formatPrice(position.stop)}</td><td className="font-mono">{formatPrice(position.target)}</td><td className={`font-mono ${(position.pnl ?? 0) >= 0 ? "text-emerald-300" : "text-rose-300"}`}>{(position.pnl ?? 0) >= 0 ? "+" : ""}{(position.pnl ?? 0).toFixed(2)}</td></tr>)}</tbody></table></div> : <EmptyState>No open positions for {instrument.symbol}.</EmptyState>}
    <PageControls page={page} total={positions.length} onPage={setPage} />
  </section>;
}

function DealsView({ deals, instrument }) {
  const [page, setPage] = useState(0);
  useEffect(() => setPage(0), [instrument.key]);
  const rows = deals.slice(page * PAGE_SIZE, page * PAGE_SIZE + PAGE_SIZE);
  return <section className="overflow-hidden rounded-xl border border-white/[0.08] bg-[#0d141c]">
    <div className="px-4 py-4 sm:px-5"><h3 className="font-semibold text-white">Recent {instrument.symbol} deals</h3><p className="mt-1 text-xs text-white/40">Last 30 days from the MT5 demo account. Source identifies manual, Acme bot, or another EA.</p></div>
    {deals.length ? <div className="overflow-x-auto border-t border-white/[0.07]"><table className="w-full min-w-[860px] text-left text-xs"><thead className="bg-white/[0.02] text-[10px] uppercase tracking-wide text-white/35"><tr><th className="px-4 py-3">Time</th><th>Source</th><th>Action</th><th>Side</th><th>Lots</th><th>Price</th><th>Net P&amp;L*</th><th>Ticket</th></tr></thead><tbody>{rows.map((deal) => { const net = (deal.pnl ?? 0) + (deal.commission ?? 0) + (deal.swap ?? 0); return <tr key={deal.ticket} className="border-t border-white/[0.06] text-white/70"><td className="px-4 py-3 font-mono">{deal.time ? formatTime(new Date(deal.time * 1000).toISOString()) : "—"}</td><td><span className="rounded border border-white/10 px-2 py-1 font-mono text-[9px]">{deal.source || "BOT"}</span></td><td>{deal.entry}</td><td className={deal.side === "BUY" ? "text-emerald-300" : "text-rose-300"}>{deal.side}</td><td>{deal.lots}</td><td className="font-mono">{formatPrice(deal.price)}</td><td className={`font-mono ${net >= 0 ? "text-emerald-300" : "text-rose-300"}`}>{net >= 0 ? "+" : ""}{net.toFixed(2)}</td><td className="font-mono text-white/40">{deal.ticket}</td></tr>; })}</tbody></table><p className="px-4 py-3 text-[10px] text-white/35">* MT5 deal profit + commission + swap; broker fees may post separately.</p></div> : <EmptyState>No completed deals reported for {instrument.symbol}.</EmptyState>}
    <PageControls page={page} total={deals.length} onPage={setPage} />
  </section>;
}

function ActivityView({ events, instrument }) {
  const [page, setPage] = useState(0);
  useEffect(() => setPage(0), [instrument.key]);
  const ordered = useMemo(() => [...events].reverse(), [events]);
  const rows = ordered.slice(page * PAGE_SIZE, page * PAGE_SIZE + PAGE_SIZE);
  return <section className="overflow-hidden rounded-xl border border-white/[0.08] bg-[#0d141c]">
    <div className="px-4 py-4 sm:px-5"><h3 className="font-semibold text-white">{instrument.name} agent activity</h3><p className="mt-1 text-xs text-white/40">Connection, signal, order, and broker response events from the local demo agent.</p></div>
    {events.length ? <div className="divide-y divide-white/[0.06] border-t border-white/[0.07]">{rows.map((event, index) => <div key={`${event.time}-${index}`} className="grid gap-1 px-4 py-3 sm:grid-cols-[120px_1fr] sm:px-5"><span className="font-mono text-xs text-white/35">{formatTime(event.time)}</span><span className="text-sm text-white/65">{event.message || event.type}</span></div>)}</div> : <EmptyState>No agent activity has been reported.</EmptyState>}
    <PageControls page={page} total={events.length} onPage={setPage} />
  </section>;
}

function Overview({ instrument, bot, status }) {
  const metrics = [["Last M15 setup", status?.signal || "—"], ["Open bot positions", status?.openPositions ?? "—"], ["Bot entries today", status?.dailyTrades ?? "—"], ["Account daily P&L", status?.dailyPnl == null ? "—" : `${status.dailyPnl >= 0 ? "+" : ""}${status.dailyPnl.toFixed(2)}`]];
  return <div className="grid gap-4 xl:grid-cols-[minmax(0,1.35fr)_minmax(300px,0.65fr)]">
    <section className="rounded-xl border border-white/[0.08] bg-[#0d141c] p-4 sm:p-5">
      <div className="bot-flow grid grid-cols-2 gap-2 sm:grid-cols-4" aria-label={`${instrument.name} bot workflow`}>{[["01", "Scan", "M15 candles"], ["02", "Confirm", "Trend / regime"], ["03", "Risk", "SL + volume"], ["04", "MT5 demo", "Order + report"]].map(([n, label, detail], i) => <div key={n} className={`bot-flow-step rounded-xl border border-white/[0.08] bg-[#111923] p-3 text-center ${bot?.enabled ? "is-running" : ""}`} style={{ "--flow-delay": `${i * 180}ms` }}><span className="mx-auto flex h-7 w-7 items-center justify-center rounded-full bg-white/[0.06] font-mono text-[10px] text-amber-200">{n}</span><p className="mt-2 text-xs font-semibold text-white">{label}</p><p className="mt-1 text-[10px] leading-4 text-white/40">{detail}</p></div>)}</div>
      <div className="mt-4 grid grid-cols-2 gap-2 lg:grid-cols-4">{metrics.map(([label, value]) => <div key={label} className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3"><p className="text-[10px] text-white/40">{label}</p><p className="mt-1 truncate font-mono text-base font-semibold text-white">{value}</p></div>)}</div>
      <div className="mt-4 rounded-xl border border-amber-300/15 bg-amber-300/[0.035] px-4 py-3"><p className="text-[10px] font-mono uppercase tracking-wide text-amber-200/70">Validation gate · demo observation only</p><p className="mt-1 text-xs leading-5 text-white/55">{instrument.evidence}</p></div>
    </section>
    <section className="rounded-xl border border-white/[0.08] bg-[#0d141c] p-4 sm:p-5">
      <div className="flex items-center justify-between"><h3 className="font-semibold text-white">Account &amp; guardrails</h3><span className="font-mono text-[9px] text-emerald-200/75">DEMO ONLY</span></div>
      <div className="mt-4 space-y-2 text-xs">{[["Balance", status?.balance == null ? "—" : formatPrice(status.balance)], ["Equity", status?.equity == null ? "—" : formatPrice(status.equity)], ["Floating P&L", status?.floatingPnl == null ? "—" : formatPrice(status.floatingPnl)], ["Last report", status?.updatedAt ? formatTime(status.updatedAt) : "—"], ["Risk per trade", `${bot?.riskPercent ?? 0.25}%`], ["Daily loss stop", `${bot?.maxDailyLossPercent ?? 1}%`], ["Entries per day", bot?.maxTradesPerDay ?? 3], ["Position cap", `1 ${instrument.name.toLowerCase()}`]].map(([label, value]) => <p key={label} className="flex justify-between gap-4 rounded-lg border border-white/[0.06] px-3 py-2"><span className="text-white/45">{label}</span><b className="font-mono text-white/80">{value}</b></p>)}</div>
    </section>
  </div>;
}

function BotWorkspace({ instrument, bot, refresh }) {
  const { authFetch } = useAuth();
  const [view, setView] = useState("overview");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirmingEnable, setConfirmingEnable] = useState(false);
  useEffect(() => { setView("overview"); setError(""); }, [instrument.key]);
  const status = bot?.status;
  const connected = isConnected(status);
  const verifiedDemo = connected && status?.accountMode === "DEMO";
  const positions = status?.demoPositions ?? status?.positions ?? [];
  const deals = status?.demoTradeHistory ?? status?.tradeHistory ?? [];
  const events = bot?.history || [];

  const configure = async (enabled) => {
    if (enabled && !verifiedDemo) { setError("A fresh MT5 demo heartbeat is required before enabling this agent."); return; }
    setBusy(true); setError("");
    try {
      const response = await authFetch("/api/bots/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ instrument: instrument.key, enabled, riskPercent: bot?.riskPercent ?? 0.25, maxDailyLossPercent: bot?.maxDailyLossPercent ?? 1, maxTradesPerDay: bot?.maxTradesPerDay ?? 3 }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Could not update bot.");
      await refresh();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  };

  return <article className="overflow-hidden rounded-2xl border border-white/10 bg-[var(--bg-card)]">
    <header className="flex flex-wrap items-start justify-between gap-4 border-b border-white/[0.07] p-5 sm:p-6">
      <div><p className="font-mono text-[10px] uppercase tracking-[0.18em] text-amber-200/60">Demo agent · {instrument.symbol}</p><h2 className="mt-1 text-2xl font-semibold text-white">{instrument.name} bot</h2><p className="mt-2 max-w-3xl text-sm leading-5 text-white/50">{instrument.strategy}</p></div>
      <div className="flex flex-wrap items-center gap-2"><span className={`rounded-full border px-3 py-1.5 text-[10px] font-mono uppercase tracking-wide ${verifiedDemo ? "border-emerald-300/20 bg-emerald-300/[0.06] text-emerald-200" : "border-amber-300/20 bg-amber-300/[0.05] text-amber-200"}`}>{verifiedDemo ? "Demo connected" : connected ? status?.accountMode : "EA offline"}</span><span className={`rounded-full border px-3 py-1.5 text-[10px] font-mono uppercase tracking-wide ${bot?.enabled ? "border-emerald-300/20 bg-emerald-300/[0.06] text-emerald-200" : "border-white/10 text-white/45"}`}>{bot?.enabled ? "Running" : "Paused"}</span></div>
    </header>
    <nav className="flex gap-1 overflow-x-auto border-b border-white/[0.07] px-3 pt-3 sm:px-5" aria-label={`${instrument.name} bot sections`}>{VIEWS.map(([key, label]) => { const count = key === "positions" ? positions.length : key === "deals" ? deals.length : key === "activity" ? events.length : null; return <button key={key} type="button" onClick={() => setView(key)} className={`shrink-0 rounded-t-lg border-b-2 px-4 py-3 text-sm font-medium transition ${view === key ? "border-amber-300 bg-amber-300/[0.05] text-white" : "border-transparent text-white/45 hover:text-white/75"}`}>{label}{count != null && <span className="ml-2 rounded-full bg-white/[0.07] px-2 py-0.5 font-mono text-[10px]">{count}</span>}</button>; })}</nav>
    <div className="p-4 sm:p-5">{view === "overview" && <Overview instrument={instrument} bot={bot} status={status} />}{view === "positions" && <PositionsView positions={positions} instrument={instrument} />}{view === "deals" && <DealsView deals={deals} instrument={instrument} />}{view === "activity" && <ActivityView events={events} instrument={instrument} />}</div>
    <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.07] px-4 py-4 sm:px-5"><div><p className="text-xs font-medium text-white/65">Agent control</p><p className="mt-0.5 text-[10px] text-white/35">Changes apply only to the verified MT5 demo EA.</p>{error && <p role="alert" className="mt-1 text-xs text-rose-300">{error}</p>}</div><button type="button" disabled={busy || (!bot?.enabled && !verifiedDemo)} onClick={() => bot?.enabled ? configure(false) : setConfirmingEnable(true)} className={`min-h-10 min-w-36 rounded-lg border px-4 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-40 ${bot?.enabled ? "border-rose-300/20 bg-rose-300/[0.07] text-rose-200" : "border-emerald-300/20 bg-emerald-300/[0.07] text-emerald-200"}`}>{busy ? "Updating…" : bot?.enabled ? "Pause bot" : verifiedDemo ? "Enable demo bot" : "EA unavailable"}</button></footer>
    {confirmingEnable && <div className="fixed inset-0 z-50 grid place-items-center bg-black/75 p-4"><section role="alertdialog" aria-modal="true" className="w-full max-w-lg rounded-2xl border border-amber-300/25 bg-[#111923] p-6 shadow-2xl"><h3 className="text-lg font-semibold text-white">Enable {instrument.name} demo agent?</h3><p className="mt-3 text-sm leading-6 text-white/65">The attached M15 EA may send Vantage demo orders on its next setup.</p><ul className="mt-3 space-y-1 text-xs text-amber-100/75"><li>{bot?.riskPercent ?? 0.25}% maximum risk per trade</li><li>{bot?.maxDailyLossPercent ?? 1}% daily loss stop</li><li>{bot?.maxTradesPerDay ?? 3} entries per day; one open bot position</li></ul><div className="mt-5 flex justify-end gap-2"><button type="button" onClick={() => setConfirmingEnable(false)} className="min-h-10 rounded-lg border border-white/10 px-4 text-sm text-white/65">Cancel</button><button type="button" disabled={busy || !verifiedDemo} onClick={() => { setConfirmingEnable(false); configure(true); }} className="min-h-10 rounded-lg border border-emerald-300/25 bg-emerald-300/[0.08] px-4 text-sm font-semibold text-emerald-100 disabled:opacity-50">Confirm enable</button></div></section></div>}
  </article>;
}

export default function BotDesk() {
  const { authFetch } = useAuth();
  const [bots, setBots] = useState(null);
  const [selected, setSelected] = useState("GOLD");
  const [error, setError] = useState("");
  const refresh = useCallback(async () => {
    try { const response = await authFetch("/api/bots/status"); const data = await response.json(); if (!response.ok) throw new Error(data.error || "Could not read bot status"); setBots(data); setError(""); }
    catch (err) { setError(err.message); }
  }, [authFetch]);
  useEffect(() => { refresh(); const timer = setInterval(refresh, 3000); return () => clearInterval(timer); }, [refresh]);
  const instrument = INSTRUMENTS.find((item) => item.key === selected) || INSTRUMENTS[0];

  return <main className="w-full min-w-0 space-y-5 sm:space-y-6">
    <header className="flex flex-wrap items-end justify-between gap-4"><div><p className="font-mono text-xs font-semibold uppercase tracking-[0.18em] text-amber-300">Vantage MT5 · demo controls</p><h1 className="mt-2 text-3xl font-bold text-white sm:text-4xl">Bot desk</h1><p className="mt-2 max-w-3xl text-sm leading-6 text-white/55">Monitor one instrument at a time. Positions, completed deals, and agent events have separate views.</p></div><Link href="/simulations" className="rounded-lg border border-white/10 px-3 py-2 text-xs text-white/60 hover:text-white">Open simulations</Link></header>
    <div className="grid gap-3 sm:grid-cols-2" role="tablist" aria-label="Choose bot instrument">{INSTRUMENTS.map((item) => { const itemBot = bots?.[item.key]; const connected = isConnected(itemBot?.status); const active = item.key === selected; return <button key={item.key} type="button" role="tab" aria-selected={active} onClick={() => setSelected(item.key)} className={`flex items-center gap-4 rounded-2xl border p-4 text-left transition sm:p-5 ${active ? "border-amber-300/30 bg-amber-300/[0.07]" : "border-white/[0.08] bg-[var(--bg-card)] hover:border-white/15"}`}><span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl font-mono font-bold ${active ? "bg-amber-300 text-[#111923]" : "bg-white/[0.06] text-white/65"}`}>{item.icon}</span><span className="min-w-0 flex-1"><span className="block text-base font-semibold text-white">{item.name}</span><span className="mt-1 block text-xs text-white/40">{item.symbol} · {itemBot?.enabled ? "Running" : "Paused"}</span></span><span className={`h-2.5 w-2.5 rounded-full ${connected ? "bg-emerald-300 shadow-[0_0_12px_rgba(110,231,183,.55)]" : "bg-amber-300/60"}`} /></button>; })}</div>
    <details className="rounded-xl border border-white/[0.08] bg-[var(--bg-card)]"><summary className="cursor-pointer list-none px-4 py-3 text-sm font-medium text-white/60 marker:content-none">EA setup and downloads <span className="ml-2 text-white/25">▾</span></summary><div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.07] p-4"><p className="max-w-3xl text-xs leading-5 text-white/45">The quote bridge supplies charts. The separate execution EA belongs on each Vantage M15 chart with Algo Trading and localhost WebRequest enabled.</p><div className="flex gap-2"><a href="/mt5/AcmeDemoBot.ex5" download className="rounded-lg border border-emerald-300/20 px-3 py-2 text-xs font-semibold text-emerald-200">Compiled EA</a><a href="/mt5/AcmeDemoBot.mq5" download className="rounded-lg border border-amber-300/20 px-3 py-2 text-xs font-semibold text-amber-200">EA source</a></div></div></details>
    {error && <p role="alert" className="rounded-lg border border-rose-300/15 bg-rose-300/[0.04] p-3 text-sm text-rose-200">{error}</p>}
    <BotWorkspace key={instrument.key} instrument={instrument} bot={bots?.[instrument.key]} refresh={refresh} />
    <p className="rounded-xl border border-amber-300/15 bg-amber-300/[0.035] px-4 py-3 text-xs leading-5 text-amber-100/65">The MT5 EA rules and broker smoke tests remain separate from the longer scanner research. Demo results do not establish suitability for live trading.</p>
  </main>;
}
