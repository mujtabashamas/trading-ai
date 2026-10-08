"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { useAuth } from "./PasswordGate";

function timeAgo(isoString) {
  const diff = Date.now() - new Date(isoString).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  return `${hrs}h ${mins % 60}m ago`;
}

export default function AIAnalysis({ coin, exchange = "binance" }) {
  const { authFetch } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);
  const fetchingRef = useRef(false);

  const fetchAnalysis = useCallback(async (force = false) => {
    if (fetchingRef.current) return;
    fetchingRef.current = true;
    if (!force) setLoading(true);
    else setRefreshing(true);
    setError(null);
    try {
      const encodedCoin = encodeURIComponent(coin);
      const apiBase = exchange === "gold" ? "/api/gold/ai-analysis" : "/api/binance/ai-analysis";
      const res = await authFetch(`${apiBase}?coin=${encodedCoin}${force ? "&force=true" : ""}`);
      const json = await res.json();
      if (json.error) throw new Error(json.error);
      setData(json);
    } catch (e) {
      setError(e.message);
    } finally {
      fetchingRef.current = false;
      setLoading(false);
      setRefreshing(false);
    }
  }, [authFetch, coin, exchange]);

  useEffect(() => { setData(null); setError(null); }, [coin]);

  if (loading) {
    return (
      <div className="rounded-2xl border border-white/10 bg-[var(--bg-card)] p-8">
        <div className="flex items-center gap-3">
          <div className="w-6 h-6 border-2 border-white/20 border-t-[#ff1a1a] rounded-full animate-spin" />
          <span className="text-white/60 text-base font-body">Generating AI analysis...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-2xl border border-red-900/30 bg-[var(--bg-card)] p-8">
        <div className="flex items-center justify-between">
          <span className="text-red-400">AI analysis failed: {error}</span>
          <button onClick={() => fetchAnalysis(true)} className="text-sm text-[#ff1a1a] hover:text-white transition">Retry</button>
        </div>
      </div>
    );
  }

  if (!data?.analysis) {
    return (
      <div className="rounded-2xl border border-white/10 bg-[var(--bg-card)] p-8">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#ff1a1a]/10 flex items-center justify-center">
              <svg className="w-5 h-5 text-[#ff1a1a]" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" />
              </svg>
            </div>
            <div>
              <span className="text-base font-semibold font-display text-white block">AI Trading Analysis</span>
      <span className="text-sm text-white/50">Generate an evidence-based market read and learning notes</span>
            </div>
          </div>
          <button
            onClick={() => fetchAnalysis(false)}
            className="flex items-center gap-2 px-5 py-2.5 rounded-full bg-[#ff1a1a] text-white font-mono text-sm tracking-[0.1em] uppercase hover:bg-[#cc0000] transition"
          >
            Generate
          </button>
        </div>
      </div>
    );
  }

  const a = data.analysis;
  const dir = a.direction || (a.bias === "BULLISH" ? "LONG" : a.bias === "BEARISH" ? "SHORT" : "WAIT");
  const scenarioLabel = dir === "LONG" ? "LONG-SIDE SCENARIO" : dir === "SHORT" ? "SHORT-SIDE SCENARIO" : "WAIT / MIXED";
  const dirColor = dir === "LONG" ? "text-emerald-400" : dir === "SHORT" ? "text-red-400" : "text-amber-400";
  const dirBg = dir === "LONG" ? "bg-emerald-500/15 border-emerald-500/25" : dir === "SHORT" ? "bg-red-500/15 border-red-500/25" : "bg-amber-500/15 border-amber-500/25";
  const biasColor = a.bias === "BULLISH" ? "text-emerald-400" : a.bias === "BEARISH" ? "text-red-400" : "text-amber-400";
  const confPct = Math.min(a.confidence || 0, 100);

  return (
    <div className="rounded-2xl border border-white/10 bg-[var(--bg-card)] overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-white/5">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-[#ff1a1a]/10 flex items-center justify-center">
            <svg className="w-4 h-4 text-[#ff1a1a]" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" />
            </svg>
          </div>
          <div>
            <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/50">AI Analysis</span>
            <span className="text-white/30 mx-2">·</span>
            <span className="text-[10px] text-white/40 font-mono">{data.model}</span>
            {exchange === "gold" && <span className="ml-2 rounded border border-amber-300/15 bg-amber-300/[0.04] px-2 py-1 text-[9px] font-mono uppercase tracking-wide text-amber-200/70">{data.researchProxy ? "GC=F fallback" : "Vantage XAUUSD"}</span>}
          </div>
        </div>
        <div className="flex items-center gap-3">
          {data.generated_at && (
            <span className="text-xs text-white/40 font-mono">{timeAgo(data.generated_at)}</span>
          )}
          <button
            onClick={() => fetchAnalysis(true)}
            disabled={refreshing}
            className="px-3 py-1.5 rounded-full border border-white/15 text-white/50 hover:text-white hover:border-white/30 text-xs font-mono tracking-[0.1em] uppercase transition disabled:opacity-50"
          >
            {refreshing ? "..." : "Refresh"}
          </button>
        </div>
      </div>

      {/* Separate rule-based scanner context; it is not an order signal. */}
      {data.strategy_context && (
        <div className="border-b border-white/5 px-6 py-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-white/65">Rule scanner snapshot</h3>
              <p className="mt-1 text-[10px] text-white/40">{data.strategy_context.source || data.source} · hypothesis only</p>
            </div>
            {data.strategy_context.status !== "available" && <span className="text-[10px] text-amber-300">{data.strategy_context.status === "unavailable" ? "Scanner data unavailable" : "No scanner records"}</span>}
          </div>
          {data.strategy_context.signals?.length > 0 && <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
            {data.strategy_context.signals.map((signal) => (
              <div key={signal.timeframe} className="rounded-lg border border-white/8 bg-white/[0.02] p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs text-white/55">{signal.timeframe}</span>
                  <span className={`font-mono text-xs font-semibold ${signal.stale ? "text-amber-300" : signal.signal === "LONG" ? "text-emerald-300" : signal.signal === "SHORT" ? "text-red-300" : "text-white/60"}`}>{signal.stale ? "STALE · " : ""}{signal.signal}</span>
                </div>
                <p className="mt-1 text-[10px] text-white/40">{signal.regime}{signal.strength != null ? ` · ${signal.strength}/100` : ""}{signal.scanned_at ? ` · ${new Date(signal.scanned_at).toLocaleString()}` : ""}</p>
                {signal.reason && <p className="mt-2 line-clamp-2 text-[11px] leading-4 text-white/55">{signal.reason}</p>}
              </div>
            ))}
          </div>}
        </div>
      )}

      {/* Direction hero */}
      <div className="px-6 py-6 flex flex-col sm:flex-row sm:items-center gap-4 sm:gap-8">
        <div className={`inline-flex items-center gap-3 px-5 py-3 rounded-xl border ${dirBg}`}>
          <span className={`text-xl sm:text-2xl font-bold font-mono ${dirColor}`}>{scenarioLabel}</span>
          <div className="flex flex-col">
            <span className={`text-sm font-semibold ${biasColor}`}>{a.bias}</span>
            <span className="text-xs text-white/40">Scenario bias · not an order</span>
          </div>
        </div>

        {/* Confidence */}
        <div className="flex items-center gap-3">
          <div className="flex flex-col">
            <span className="font-mono text-2xl font-bold text-white">{confPct}%</span>
            <span className="text-xs text-white/40">Read confidence · not win odds</span>
          </div>
          <div className="w-24 h-2 bg-white/10 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all ${confPct >= 70 ? "bg-[#ff1a1a]" : confPct >= 40 ? "bg-amber-500" : "bg-white/20"}`}
              style={{ width: `${confPct}%` }}
            />
          </div>
        </div>

        {/* Regime */}
        {a.regime && (
          <div className="flex flex-col">
            <span className="font-mono text-sm font-semibold text-white/80">{a.regime}</span>
            <span className="text-xs text-white/40">Regime</span>
          </div>
        )}

        {/* R:R */}
        {a.risk_reward && (
          <div className="flex flex-col">
            <span className="font-mono text-sm font-semibold text-white/80">{a.risk_reward}</span>
            <span className="text-xs text-white/40">Risk/Reward · no order plan</span>
          </div>
        )}
      </div>

      {/* Summary */}
      <div className="px-6 pb-5">
        <p className="text-base text-white/80 leading-relaxed">{a.summary}</p>
        {(data.source || data.data_as_of) && <p className="mt-2 text-xs text-white/40 font-mono">Source: {data.source || "not specified"}{data.data_as_of ? ` · Completed data through ${new Date(data.data_as_of).toLocaleString()}` : ""}</p>}
        {exchange === "gold" && data.daily_history_available === false && <p className="mt-2 text-xs leading-5 text-amber-200/70">This run used completed hourly candles and separate scanner context; daily history was unavailable.</p>}
        {a.learning_note && <p className="mt-3 rounded-lg border border-white/10 bg-white/[0.03] p-3 text-sm leading-relaxed text-white/65"><span className="font-semibold text-white/85">Learning note:</span> {a.learning_note}</p>}
      </div>

      {a.debate && (
        <section className="border-t border-white/5 px-6 py-5" aria-label="Independent market review">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-white">Bull / Bear / Judge review</h3>
              <p className="mt-1 text-xs text-white/40">Separate AI reviews of the same completed data · research context only</p>
            </div>
            <span className="rounded-full border border-amber-400/20 bg-amber-400/5 px-3 py-1 text-[10px] font-mono uppercase tracking-wide text-amber-200/80">Not a trade signal</span>
          </div>
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            {[
              ["Bull case", a.debate.bull, "text-emerald-300"],
              ["Bear case", a.debate.bear, "text-red-300"],
            ].map(([title, side, color]) => side && (
              <article key={title} className="rounded-xl border border-white/10 bg-white/[0.02] p-4">
                <div className="flex items-center justify-between gap-3">
                  <h4 className={`text-xs font-semibold uppercase tracking-wide ${color}`}>{title}</h4>
                  {Number.isFinite(side.confidence) && <span className="text-[10px] font-mono text-white/40">Read confidence {side.confidence}%</span>}
                </div>
                <p className="mt-2 text-sm leading-5 text-white/75">{side.case}</p>
                {side.evidence?.length > 0 && <ul className="mt-3 space-y-1 text-xs leading-5 text-white/55">{side.evidence.map((item, i) => <li key={i}>• {item}</li>)}</ul>}
                {side.counterpoints?.length > 0 && <p className="mt-3 text-xs leading-5 text-white/45"><span className="text-white/60">Counterpoints:</span> {side.counterpoints.join(" · ")}</p>}
              </article>
            ))}
          </div>
          <div className="mt-3 rounded-xl border border-[#ff1a1a]/15 bg-[#ff1a1a]/[0.035] p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wide text-white/80">Judge</h4>
            {a.debate.verdict && <p className="mt-2 text-sm leading-5 text-white/75">{a.debate.verdict}</p>}
            {a.debate.disagreement && <p className="mt-2 text-xs leading-5 text-white/50"><span className="text-white/70">Main disagreement:</span> {a.debate.disagreement}</p>}
          </div>
        </section>
      )}

      {/* Conditional observation references */}
      <div className="grid grid-cols-1 sm:grid-cols-3 border-t border-white/5">
        {/* Entry */}
        <div className="px-6 py-4 border-b sm:border-b-0 sm:border-r border-white/5">
          <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/40 block mb-1.5">Observation Area · Not an Entry</span>
          <span className="font-mono text-lg font-bold text-white">{a.entry_zone || "—"}</span>
        </div>
        {/* Stop Loss */}
        <div className="px-6 py-4 border-b sm:border-b-0 sm:border-r border-white/5">
          <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/40 block mb-1.5">Order Stop · Not Defined</span>
          <span className="font-mono text-lg font-bold text-red-400">{a.stop_loss || "—"}</span>
        </div>
        {/* Take Profit */}
        <div className="px-6 py-4">
          <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/40 block mb-1.5">Order Targets · Not Defined</span>
          {Array.isArray(a.take_profit) && a.take_profit.length > 0 ? (
            <div className="flex gap-3">
              {a.take_profit.map((tp, i) => (
                <span key={i} className="font-mono text-lg font-bold text-emerald-400">{tp}</span>
              ))}
            </div>
          ) : (
            <span className="font-mono text-lg font-bold text-white/50">{Array.isArray(a.take_profit) ? "—" : (a.take_profit || "—")}</span>
          )}
        </div>
      </div>

      {/* Key Levels */}
      {a.key_levels && (a.key_levels.support?.length > 0 || a.key_levels.resistance?.length > 0) && (
        <div className="grid grid-cols-2 border-t border-white/5">
          <div className="px-6 py-4 border-r border-white/5">
            <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/40 block mb-2">Support</span>
            <div className="flex gap-4">
              {(a.key_levels.support || []).map((lvl, i) => (
                <span key={i} className="font-mono text-base font-semibold text-emerald-400">${typeof lvl === "number" ? lvl.toLocaleString() : lvl}</span>
              ))}
            </div>
          </div>
          <div className="px-6 py-4">
            <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/40 block mb-2">Resistance</span>
            <div className="flex gap-4">
              {(a.key_levels.resistance || []).map((lvl, i) => (
                <span key={i} className="font-mono text-base font-semibold text-red-400">${typeof lvl === "number" ? lvl.toLocaleString() : lvl}</span>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Outlooks */}
      <div className="grid grid-cols-1 sm:grid-cols-2 border-t border-white/5">
        {a.short_term && (
          <div className="px-6 py-4 border-b sm:border-b-0 sm:border-r border-white/5">
            <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/40 block mb-2">Short Term · 1-4h</span>
            <p className="text-sm text-white/75 leading-relaxed">{a.short_term}</p>
          </div>
        )}
        {a.medium_term && (
          <div className="px-6 py-4">
            <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/40 block mb-2">Medium Term · 1-3d</span>
            <p className="text-sm text-white/75 leading-relaxed">{a.medium_term}</p>
          </div>
        )}
      </div>

      {/* Conditions + Invalidation */}
      {(a.conditions?.length > 0 || a.invalidation) && (
        <div className="grid grid-cols-1 sm:grid-cols-2 border-t border-white/5">
          {a.conditions?.length > 0 && (
            <div className="px-6 py-4 border-b sm:border-b-0 sm:border-r border-white/5">
              <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/40 block mb-2">Conditions</span>
              <ul className="space-y-1.5">
                {a.conditions.map((c, i) => (
                  <li key={i} className="text-sm text-white/70 flex items-start gap-2">
                    <span className="text-emerald-400 mt-0.5 shrink-0">✓</span>
                    {c}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {a.invalidation && (
            <div className="px-6 py-4">
              <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/40 block mb-2">Invalidation</span>
              <p className="text-sm text-red-400/80 leading-relaxed">{a.invalidation}</p>
            </div>
          )}
        </div>
      )}

      {/* Risk Factors */}
      {a.risk_factors?.length > 0 && (
        <div className="px-6 py-4 border-t border-white/5">
          <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/40 block mb-2">Risk Factors</span>
          <div className="flex flex-wrap gap-2">
            {a.risk_factors.map((risk, i) => (
              <span key={i} className="text-xs font-mono bg-red-900/15 text-red-400 border border-red-900/25 px-3 py-1.5 rounded-full">{risk}</span>
            ))}
          </div>
        </div>
      )}

      {/* Action bar */}
      {a.action && (() => {
        const act = typeof a.action === "string" ? { do: dir, reason: a.action, steps: [] } : a.action;
        const actColor = (act.do || "").includes("LONG") || (act.do || "").includes("SCALE IN")
          ? "text-emerald-400" : (act.do || "").includes("SHORT")
          ? "text-red-400" : "text-amber-400";
        const actBorder = (act.do || "").includes("LONG") || (act.do || "").includes("SCALE IN")
          ? "border-emerald-500/20" : (act.do || "").includes("SHORT")
          ? "border-red-500/20" : "border-[#ff1a1a]/20";
        const actBg = (act.do || "").includes("LONG") || (act.do || "").includes("SCALE IN")
          ? "bg-emerald-500/[0.04]" : (act.do || "").includes("SHORT")
          ? "bg-red-500/[0.04]" : "bg-[#ff1a1a]/[0.04]";

        return (
          <div className={`px-6 py-5 border-t ${actBorder} ${actBg}`}>
            <div className="flex flex-col sm:flex-row sm:items-start gap-4">
              {/* Action label */}
              <div className="flex items-center gap-3 shrink-0">
                <div className="w-10 h-10 rounded-xl bg-white/[0.06] border border-white/10 flex items-center justify-center">
                  <svg className="w-5 h-5 text-[#ff1a1a]" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M13 7l5 5m0 0l-5 5m5-5H6" />
                  </svg>
                </div>
                <div>
                  <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-white/40 block">What to Watch</span>
                  <span className={`font-mono text-xl font-bold ${actColor}`}>{act.do === "MONITOR" ? "MONITOR" : "WAIT"}</span>
                </div>
              </div>

              {/* Reason + Steps */}
              <div className="flex-1 space-y-3">
                {act.reason && (
                  <p className="text-base text-white/80 font-medium">{act.reason}</p>
                )}
                {act.steps?.length > 0 && (
                  <div className="space-y-2">
                    {act.steps.map((step, i) => (
                      <div key={i} className="flex items-start gap-3">
                        <span className="font-mono text-xs text-[#ff1a1a] bg-[#ff1a1a]/10 w-6 h-6 rounded-lg flex items-center justify-center shrink-0 mt-0.5">{i + 1}</span>
                        <span className="text-sm text-white/70 leading-relaxed">{step}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        );
      })()}
    </div>
  );
}
