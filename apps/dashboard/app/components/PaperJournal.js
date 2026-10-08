"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "./PasswordGate";
import { formatPrice, formatTime } from "@/lib/format";

const EMPTY_FORM = { side: "LONG", timeframe: "1h", entry_price: "", stop_loss: "", take_profit: "", quantity: "1", notes: "" };
const SETUPS = {
  ZEC: [["breakout", "Breakout"], ["trend_continuation", "Trend continuation"], ["range_reversion", "Range reversion"], ["other", "Other / discretionary"]],
  GOLD: [["session_pullback", "Session trend pullback"], ["other", "Other / discretionary"]],
};
const EXIT_REASONS = [["STOP", "Stop hit"], ["TARGET", "Target hit"], ["TRAILING_STOP", "Trailing stop"], ["TIME_EXIT", "Time exit"], ["RULE_INVALIDATION", "Setup invalidated"], ["MANUAL", "Manual close"]];
const SETUP_LABELS = Object.fromEntries(Object.values(SETUPS).flat());
const formatR = (value) => Number.isFinite(value) ? `${value >= 0 ? "+" : ""}${value.toFixed(2)}R` : "—";

export default function PaperJournal({ instrument, currentPrice, latestSignal }) {
  const { authFetch } = useAuth();
  const [trades, setTrades] = useState([]);
  const setupOptions = SETUPS[instrument] || SETUPS.ZEC;
  const [form, setForm] = useState({ ...EMPTY_FORM, setup_type: setupOptions[0][0], followed_plan: false });
  const [learningStats, setLearningStats] = useState({ closed_count: 0, win_rate_pct: null, expectancy_r: null, profit_factor_r: null });
  const [setupStats, setSetupStats] = useState([]);
  const [planStats, setPlanStats] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(0);
  const [exitPrices, setExitPrices] = useState({});
  const [exitReasons, setExitReasons] = useState({});
  const [exitNotes, setExitNotes] = useState({});
  const [accountEquity, setAccountEquity] = useState("");
  const [riskPercent, setRiskPercent] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const url = `/api/journal/${instrument.toLowerCase()}`;

  const refresh = useCallback(async () => {
    const response = await authFetch(`${url}?page=${page}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not load paper journal");
    setTrades(data.trades || []);
    setLearningStats(data.summary || { closed_count: 0, win_rate_pct: null, expectancy_r: null, profit_factor_r: null });
    setSetupStats(data.by_setup || []);
    setPlanStats(data.by_plan || []);
    setTotalCount(data.total_count || 0);
  }, [authFetch, url, page]);

  useEffect(() => { refresh().catch((e) => setError(e.message)); }, [refresh]);
  useEffect(() => {
    setForm((old) => old.entry_price || currentPrice == null ? old : { ...old, entry_price: String(currentPrice) });
  }, [currentPrice]);

  const preview = useMemo(() => {
    const entry = Number(form.entry_price), stop = Number(form.stop_loss), target = Number(form.take_profit), quantity = Number(form.quantity);
    const risk = Number.isFinite(stop) && stop > 0 && Number.isFinite(entry) ? Math.abs(entry - stop) * quantity : null;
    const reward = Number.isFinite(target) && target > 0 && Number.isFinite(entry) ? Math.abs(target - entry) * quantity : null;
    const equity = Number(accountEquity), percent = Number(riskPercent);
    const validBudget = accountEquity !== "" && riskPercent !== "" && Number.isFinite(equity) && equity > 0 && Number.isFinite(percent) && percent > 0 && percent <= 100;
    const riskBudget = validBudget ? equity * percent / 100 : null;
    const stopDistance = Number.isFinite(entry) && entry > 0 && Number.isFinite(stop) && stop > 0 ? Math.abs(entry - stop) : null;
    const isLong = form.side === "LONG";
    const stopIsValid = stopDistance > 0 && (isLong ? stop < entry : stop > entry);
    const suggestedQuantity = riskBudget != null && stopIsValid ? riskBudget / stopDistance : null;
    return { risk, reward, rr: risk > 0 && reward > 0 ? reward / risk : null, riskBudget, suggestedQuantity };
  }, [form, accountEquity, riskPercent]);

  const planFollowed = planStats.find((group) => group.followed_plan === true);
  const planDeviation = planStats.find((group) => group.followed_plan === false);

  async function submit(event) {
    event.preventDefault(); setError(""); setMessage(""); setBusy(true);
    try {
      const response = await authFetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Could not save paper setup");
      setForm({ ...EMPTY_FORM, setup_type: setupOptions[0][0], followed_plan: false, entry_price: currentPrice == null ? "" : String(currentPrice) });
      setMessage("Paper trade saved to your journal.");
      if (page === 0) await refresh();
      else setPage(0);
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function closeTrade(trade) {
    const exit = exitPrices[trade._id] ?? (currentPrice == null ? "" : String(currentPrice));
    if (!exit) { setError("Enter an exit price before closing this paper trade."); return; }
    setError(""); setMessage(""); setBusy(true);
    try {
      const response = await authFetch(url, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
        id: trade._id,
        exit_price: exit,
        exit_reason: exitReasons[trade._id] || "MANUAL",
        exit_notes: exitNotes[trade._id] || "",
      }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Could not close paper trade");
      setMessage("Paper trade closed and saved.");
      await refresh();
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  function prefillFromSignal() {
    if (!latestSignal || !["LONG", "SHORT"].includes(String(latestSignal.signal).toUpperCase())) return;
    const side = String(latestSignal.signal).toUpperCase();
    const signalEntry = Number(latestSignal.close);
    const entry = Number(currentPrice ?? latestSignal.close);
    const stop = latestSignal.stop_loss == null ? Number.NaN : Number(latestSignal.stop_loss);
    const target = latestSignal.take_profit == null ? Number.NaN : Number(latestSignal.take_profit);
    const canRebase = Number.isFinite(signalEntry) && signalEntry > 0 && Number.isFinite(entry) && entry > 0;
    const stopDistance = canRebase && Number.isFinite(stop) ? Math.abs(signalEntry - stop) : null;
    const targetDistance = canRebase && Number.isFinite(target) ? Math.abs(target - signalEntry) : null;
    const rebasedStop = stopDistance > 0 ? entry + (side === "LONG" ? -stopDistance : stopDistance) : null;
    const rebasedTarget = targetDistance > 0 ? entry + (side === "LONG" ? targetDistance : -targetDistance) : null;
    const signalType = String(latestSignal.signal_type || "").toLowerCase();
    let setupType = instrument === "GOLD" ? "session_pullback" : "other";
    if (instrument === "ZEC") {
      if (signalType.includes("breakout")) setupType = "breakout";
      else if (signalType.includes("range")) setupType = "range_reversion";
      else if (signalType.includes("trend")) setupType = "trend_continuation";
    }
    setForm((old) => ({
      ...old,
      side,
      timeframe: latestSignal.timeframe || old.timeframe,
      setup_type: setupType,
      entry_price: canRebase ? String(entry) : String(old.entry_price || ""),
      stop_loss: rebasedStop == null ? "" : String(rebasedStop),
      take_profit: rebasedTarget == null ? "" : String(rebasedTarget),
      followed_plan: false,
      notes: [
        latestSignal.reason || "Prefilled from the latest strategy signal.",
        `Paper entry reference: ${canRebase ? entry : "not available"}; scanner close: ${Number.isFinite(signalEntry) ? signalEntry : "not available"}.`,
        "Stop and target distances were carried from the scanner reference to the paper entry price. Recheck the setup and risk before saving.",
      ].join(" "),
    }));
    setMessage(currentPrice != null
      ? "Signal setup prefilled at the current paper quote; stop/target distances were carried over. Review before saving."
      : "Signal setup prefilled at the scanner close because no current quote is available. Review before saving.");
    setError("");
  }

  return (
    <section className="rounded-xl border border-white/10 bg-[var(--bg-card)] p-4 sm:p-5" aria-labelledby={`paper-journal-${instrument}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id={`paper-journal-${instrument}`} className="text-base font-semibold text-white">Paper trade journal</h2>
          <p className="mt-1 text-xs text-white/50">Manual practice only. This never sends broker or exchange orders.</p>
        </div>
        <span className="rounded-full border border-sky-400/20 bg-sky-400/[0.05] px-2.5 py-1 text-[10px] font-mono uppercase tracking-wide text-sky-200">Paper only</span>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {[
          ["Closed trades", learningStats.closed_count],
          ["Win rate", learningStats.win_rate_pct == null ? "—" : `${learningStats.win_rate_pct.toFixed(1)}%`],
          ["Average realized R", formatR(learningStats.expectancy_r)],
          ["Profit factor · R", learningStats.profit_factor_r == null ? "—" : learningStats.profit_factor_r.toFixed(2)],
        ].map(([label, value]) => <div key={label} className="rounded-lg border border-white/5 bg-white/[0.02] px-3 py-2"><p className="text-[10px] uppercase tracking-wide text-white/40">{label}</p><p className="mt-1 font-mono text-sm text-white/80">{value}</p></div>)}
      </div>
      {learningStats.closed_count > 0 && <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-[11px] text-white/50">
        <span>Followed plan: {planFollowed?.count || 0} trades · {formatR(planFollowed ? planFollowed.avg_r : null)} average</span>
        <span>Plan deviation: {planDeviation?.count || 0} trades · {formatR(planDeviation ? planDeviation.avg_r : null)} average</span>
      </div>}
      {setupStats.length > 0 && <div className="mt-3 flex flex-wrap gap-2">{setupStats.map((group) => <span key={group.setup_type || "unknown"} className="rounded-md border border-white/10 px-2 py-1 text-[11px] text-white/55">{SETUP_LABELS[group.setup_type] || group.setup_type || "Uncategorized"}: {group.count} · {formatR(group.avg_r)}</span>)}</div>}
      <p className="mt-2 text-[10px] leading-4 text-white/35">Summary covers all closed journal trades for this instrument. R uses entry-to-stop distance and does not require broker lot or contract-size assumptions. Results are gross, self-entered practice data; small samples are not evidence of an edge.</p>

      {instrument !== "GOLD" && latestSignal && ["LONG", "SHORT"].includes(String(latestSignal.signal).toUpperCase()) && <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg border border-white/5 bg-white/[0.02] p-3">
        <button type="button" onClick={prefillFromSignal} className="rounded-md border border-sky-300/20 px-3 py-1.5 text-xs font-medium text-sky-200 hover:bg-sky-300/[0.06]">Prefill {latestSignal.signal} · {latestSignal.timeframe} signal</button>
        <span className="text-[11px] text-white/40">Copies this instrument’s latest strategy setup into the form. It does not submit a trade.</span>
      </div>}

      <div className="mt-4 rounded-lg border border-sky-300/10 bg-sky-300/[0.025] p-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-xs text-white/55">Account equity · {instrument === "ZEC" ? "USDT" : "USD"}
            <input aria-label={`Account equity in ${instrument === "ZEC" ? "USDT" : "USD"} for position size estimate`} type="number" min="0" step="any" value={accountEquity} onChange={(e) => setAccountEquity(e.target.value)} placeholder="Enter your own account value" className="mt-1 w-full rounded-md border border-white/10 bg-[#111] px-3 py-2 font-mono text-sm text-white placeholder:text-white/25" />
          </label>
          <label className="text-xs text-white/55">Risk budget · % of equity
            <input aria-label="Risk budget percentage for position size estimate" type="number" min="0" max="100" step="any" value={riskPercent} onChange={(e) => setRiskPercent(e.target.value)} placeholder="Enter your own limit" className="mt-1 w-full rounded-md border border-white/10 bg-[#111] px-3 py-2 font-mono text-sm text-white placeholder:text-white/25" />
          </label>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-xs">
          {preview.suggestedQuantity != null ? <>
            <span className="text-white/55">Stop risk budget <span className="font-mono text-red-300">{instrument === "ZEC" ? "USDT" : "USD"} {preview.riskBudget.toFixed(2)}</span></span>
            <span className="text-white/55">Estimated size <span className="font-mono text-white/80">{preview.suggestedQuantity.toFixed(instrument === "ZEC" ? 4 : 3)} {instrument === "ZEC" ? "ZEC" : "price units"}</span></span>
            <button type="button" onClick={() => setForm((old) => ({ ...old, quantity: String(preview.suggestedQuantity) }))} className="rounded-md border border-sky-300/20 px-2.5 py-1.5 text-sky-200 hover:bg-sky-300/[0.06]">Use this size</button>
          </> : <span className="text-white/45">Enter equity, a risk percentage, entry, and stop to estimate units.</span>}
        </div>
        <p className="mt-2 text-[10px] leading-4 text-white/35">Estimate = equity × your risk % ÷ entry-to-stop distance. Before costs and slippage. Gold price units are a simplified journal measure, not Vantage lots or contract sizing; verify the MT5 product multiplier and costs separately.</p>
      </div>

      <form onSubmit={submit} className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-6">
        <label className="text-xs text-white/55">Side<select value={form.side} onChange={(e) => setForm({ ...form, side: e.target.value })} className="mt-1 w-full rounded-md border border-white/10 bg-[#111] px-3 py-2 text-sm text-white"><option>LONG</option><option>SHORT</option></select></label>
        <label className="text-xs text-white/55">Timeframe<select value={form.timeframe} onChange={(e) => setForm({ ...form, timeframe: e.target.value })} className="mt-1 w-full rounded-md border border-white/10 bg-[#111] px-3 py-2 text-sm text-white">{["5m", "15m", "1h", "4h", "1d"].map((tf) => <option key={tf}>{tf}</option>)}</select></label>
        <label className="text-xs text-white/55">Setup type<select value={form.setup_type} onChange={(e) => setForm({ ...form, setup_type: e.target.value })} className="mt-1 w-full rounded-md border border-white/10 bg-[#111] px-3 py-2 text-sm text-white">{setupOptions.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        <label className="text-xs text-white/55">Entry price<input required type="number" min="0" step="any" value={form.entry_price} onChange={(e) => setForm({ ...form, entry_price: e.target.value })} className="mt-1 w-full rounded-md border border-white/10 bg-[#111] px-3 py-2 font-mono text-sm text-white" /></label>
        <label className="text-xs text-white/55">Stop loss · required<input required type="number" min="0" step="any" value={form.stop_loss} onChange={(e) => setForm({ ...form, stop_loss: e.target.value })} className="mt-1 w-full rounded-md border border-white/10 bg-[#111] px-3 py-2 font-mono text-sm text-white" /></label>
        <label className="text-xs text-white/55">Take profit<input type="number" min="0" step="any" value={form.take_profit} onChange={(e) => setForm({ ...form, take_profit: e.target.value })} className="mt-1 w-full rounded-md border border-white/10 bg-[#111] px-3 py-2 font-mono text-sm text-white" /></label>
        <label className="text-xs text-white/55">{instrument === "ZEC" ? "Size (ZEC coins)" : "Size (price units)"}<input required type="number" min="0" step="any" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} className="mt-1 w-full rounded-md border border-white/10 bg-[#111] px-3 py-2 font-mono text-sm text-white" /></label>
        <label className="text-xs text-white/55 sm:col-span-2 xl:col-span-4">Entry reason / invalidation<textarea maxLength={1500} rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} placeholder="Why does this match the setup? What would invalidate it?" className="mt-1 w-full resize-y rounded-md border border-white/10 bg-[#111] px-3 py-2 text-sm text-white placeholder:text-white/25" /></label>
        <label className="flex items-center gap-2 text-xs text-white/60 sm:col-span-2 xl:col-span-3"><input type="checkbox" checked={form.followed_plan} onChange={(e) => setForm({ ...form, followed_plan: e.target.checked })} className="accent-[#ff1a1a]" />I followed my written entry, stop, and sizing plan</label>
        <div className="flex items-end gap-4 sm:col-span-2 xl:col-span-3">
          <div className="text-xs leading-5 text-white/50">{preview.risk != null ? <>Planned price risk: <span className="font-mono text-red-300">{formatPrice(preview.risk)}</span>{preview.rr != null && <> · R:R <span className="font-mono text-white/75">1:{preview.rr.toFixed(2)}</span></>}</> : "Enter a valid stop to calculate planned risk."}</div>
          <button disabled={busy} className="ml-auto shrink-0 rounded-lg bg-[#ff1a1a] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#cc0000] disabled:opacity-50">{busy ? "Saving…" : "Log paper trade"}</button>
        </div>
      </form>
      <p className="mt-3 text-[11px] leading-5 text-white/40">ZEC size is entered in coins. Gold size is an abstract price unit; this journal estimate is not MT5 lots and does not multiply by contract size. Quote P&amp;L excludes fees, spread, slippage, leverage, swaps, and funding.</p>
      {(error || message) && <p role="status" className={`mt-3 text-sm ${error ? "text-red-300" : "text-emerald-300"}`}>{error || message}</p>}

      <div className="mt-4 space-y-2">
        <div className="flex items-center justify-between text-xs text-white/40"><span>Recent entries · {Math.min(totalCount, page * 100 + 1)}–{Math.min(totalCount, page * 100 + trades.length)} of {totalCount}</span><div className="flex gap-2"><button type="button" disabled={page === 0 || busy} onClick={() => setPage((value) => value - 1)} className="rounded border border-white/10 px-2 py-1 disabled:opacity-30">Newer</button><button type="button" disabled={(page + 1) * 100 >= totalCount || busy} onClick={() => setPage((value) => value + 1)} className="rounded border border-white/10 px-2 py-1 disabled:opacity-30">Older</button></div></div>
        {trades.length === 0 ? <p className="rounded-lg border border-dashed border-white/10 px-3 py-5 text-center text-sm text-white/40">No paper trades yet. Log a setup above to start reviewing your decisions.</p> : trades.map((trade, index) => {
          const livePnl = trade.status === "OPEN" && currentPrice != null ? (trade.side === "LONG" ? currentPrice - trade.entry_price : trade.entry_price - currentPrice) * trade.quantity : null;
          const shownPnl = trade.status === "CLOSED" ? trade.pnl_quote_estimate : livePnl;
          return <article key={trade._id} className="motion-enter grid gap-3 rounded-lg border border-white/8 bg-white/[0.02] p-3 sm:grid-cols-[1fr_auto] sm:items-center" style={{ "--motion-delay": `${Math.min(index, 8) * 55}ms` }}>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className={`font-mono font-bold ${trade.side === "LONG" ? "text-emerald-300" : "text-red-300"}`}>{trade.side}</span>
                <span className="rounded bg-white/[0.05] px-1.5 py-0.5 text-white/55">{trade.timeframe}</span>
                <span className="text-white/50">{SETUP_LABELS[trade.setup_type] || trade.setup_type || "Uncategorized"}</span>
                {trade.followed_plan != null && <span className={trade.followed_plan ? "text-emerald-300/60" : "text-amber-300/70"}>{trade.followed_plan ? "Plan followed" : "Plan deviation"}</span>}
                <span className="text-white/40">{trade.status === "OPEN" ? "OPEN PAPER" : "CLOSED PAPER"}</span>
                <span className="text-white/35">{formatTime(trade.opened_at)}</span>
              </div>
              <p className="mt-1 font-mono text-xs text-white/70">Entry {formatPrice(trade.entry_price)} · SL {trade.stop_loss ? formatPrice(trade.stop_loss) : "—"} · TP {trade.take_profit ? formatPrice(trade.take_profit) : "—"} · size {trade.quantity}</p>
              {trade.notes && <p className="mt-1 break-words text-xs leading-5 text-white/45">{trade.notes}</p>}
              {trade.status === "CLOSED" && <p className="mt-1 text-xs text-white/50">Exit: {EXIT_REASONS.find(([key]) => key === trade.exit_reason)?.[1] || trade.exit_reason || "—"}{trade.exit_notes ? ` · ${trade.exit_notes}` : ""}</p>}
            </div>
            <div className="flex flex-wrap items-center gap-2 sm:justify-end">
              {shownPnl != null && <span className={`font-mono text-xs ${shownPnl >= 0 ? "text-emerald-300" : "text-red-300"}`}>{shownPnl >= 0 ? "+" : ""}{shownPnl.toFixed(2)} gross quote est.</span>}
              {trade.status === "CLOSED" && trade.r_multiple_estimate != null && <span className={`font-mono text-xs ${trade.r_multiple_estimate >= 0 ? "text-emerald-300" : "text-red-300"}`}>{formatR(trade.r_multiple_estimate)}</span>}
              {trade.status === "OPEN" && <>
                <input aria-label="Exit price" type="number" min="0" step="any" placeholder="Exit price" value={exitPrices[trade._id] ?? (currentPrice == null ? "" : String(currentPrice))} onChange={(e) => setExitPrices({ ...exitPrices, [trade._id]: e.target.value })} className="w-28 rounded-md border border-white/10 bg-[#111] px-2 py-1.5 font-mono text-xs text-white" />
                <select aria-label="Exit reason" value={exitReasons[trade._id] || "MANUAL"} onChange={(e) => setExitReasons({ ...exitReasons, [trade._id]: e.target.value })} className="rounded-md border border-white/10 bg-[#111] px-2 py-1.5 text-xs text-white">{EXIT_REASONS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
                <input aria-label="Exit lesson" maxLength={1000} placeholder="What did you learn?" value={exitNotes[trade._id] || ""} onChange={(e) => setExitNotes({ ...exitNotes, [trade._id]: e.target.value })} className="min-w-36 flex-1 rounded-md border border-white/10 bg-[#111] px-2 py-1.5 text-xs text-white placeholder:text-white/30" />
                <button type="button" disabled={busy} onClick={() => closeTrade(trade)} className="rounded-md border border-white/15 px-2.5 py-1.5 text-xs text-white/70 hover:text-white disabled:opacity-50">Close paper</button>
              </>}
            </div>
          </article>;
        })}
      </div>
    </section>
  );
}
