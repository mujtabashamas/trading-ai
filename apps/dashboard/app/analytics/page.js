"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../components/PasswordGate";

const INSTRUMENTS = [
  { key: "zec", name: "ZEC paper results", product: "Binance USDⓈ-M Futures · ZECUSDT", href: "/simulations", color: "text-amber-300" },
  { key: "gold", name: "Gold paper results", product: "Vantage XAUUSD quote · GC=F scanner context kept separate", href: "/simulations", color: "text-yellow-300" },
];
const fmtR = (value) => Number.isFinite(value) ? `${value >= 0 ? "+" : ""}${value.toFixed(2)}R` : "—";
const fmtPct = (value) => Number.isFinite(value) ? `${value.toFixed(1)}%` : "—";
const setupName = (value) => String(value || "uncategorized").replaceAll("_", " ");

function InstrumentCard({ instrument, data }) {
  const byPlan = Object.fromEntries((data.by_plan || []).map((group) => [String(group.followed_plan), group]));
  const setupSamples = (data.by_setup || []).filter((group) => group.count >= 5 && Number.isFinite(group.avg_r))
    .sort((left, right) => left.avg_r - right.avg_r);
  const followed = byPlan.true;
  const deviated = byPlan.false;
  const canComparePlan = followed?.count >= 5 && deviated?.count >= 5;
  const setupReview = setupSamples.length >= 2
    ? `Your records range from ${setupName(setupSamples[0].setup_type)} at ${fmtR(setupSamples[0].avg_r)} average (${setupSamples[0].count} closes) to ${setupName(setupSamples.at(-1).setup_type)} at ${fmtR(setupSamples.at(-1).avg_r)} (${setupSamples.at(-1).count} closes). Ask what timeframe, regime, or execution differences explain the spread before changing a rule.`
    : setupSamples.length === 1
      ? `${setupName(setupSamples[0].setup_type)} has ${setupSamples[0].count} logged closes averaging ${fmtR(setupSamples[0].avg_r)}. Treat this as a prompt to review the trades, not evidence of an edge.`
      : "No setup group has five closed records with valid R yet, so setup comparisons are hidden.";
  return (
    <section className="rounded-2xl border border-white/10 bg-[var(--bg-card)] p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className={`font-mono text-[10px] uppercase tracking-[0.18em] ${instrument.color}`}>{instrument.product}</p>
          <h2 className="mt-1 text-xl font-semibold text-white">{instrument.name}</h2>
        </div>
        <Link href={instrument.href} className="rounded-lg border border-white/15 px-3 py-2 text-xs text-white/65 hover:text-white">Open simulation desk ↗</Link>
      </div>
      <div className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          ["Open paper entries", data.open_count],
          ["Closed with R", data.closed_count],
          ["Win rate", fmtPct(data.win_rate_pct)],
          ["Average realized", fmtR(data.expectancy_r)],
          ["Profit factor · R", Number.isFinite(data.profit_factor_r) ? data.profit_factor_r.toFixed(2) : "—"],
        ].map(([label, value]) => (
          <div key={label} className="rounded-lg border border-white/5 bg-white/[0.02] px-3 py-3">
            <p className="text-[10px] uppercase tracking-wide text-white/40">{label}</p>
            <p className="mt-1 font-mono text-lg font-semibold text-white/85">{value}</p>
          </div>
        ))}
      </div>
      {data.by_setup?.length > 0 ? (
        <div className="mt-5">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-white/50">Closed results by setup</h3>
          <div className="mt-2 flex flex-wrap gap-2">{data.by_setup.map((group) => (
            <span key={group.setup_type || "other"} className="rounded-md border border-white/10 px-2.5 py-1.5 text-xs text-white/65">
              {(group.setup_type || "uncategorized").replaceAll("_", " ")} · {group.count} · {fmtR(group.avg_r)} avg
            </span>
          ))}</div>
        </div>
      ) : <p className="mt-5 rounded-lg border border-dashed border-white/10 px-3 py-4 text-sm text-white/45">No closed paper entries with a calculated R yet. Use the separate simulations desk to log and review a setup.</p>}
      {(byPlan.true || byPlan.false) && <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-xs text-white/50">
        <span>Plan followed: {byPlan.true?.count || 0} · {fmtR(byPlan.true?.avg_r)} average</span>
        <span>Plan deviation: {byPlan.false?.count || 0} · {fmtR(byPlan.false?.avg_r)} average</span>
      </div>}
      <div className="mt-5 rounded-xl border border-sky-300/15 bg-sky-300/[0.035] p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-sky-100/75">Learning review · {data.closed_count} closed records</h3>
        <p className="mt-2 text-xs leading-5 text-white/65">{setupReview}</p>
        <p className="mt-2 text-xs leading-5 text-white/65">{canComparePlan
          ? `Plan-followed records average ${fmtR(followed.avg_r)} (${followed.count}); deviations average ${fmtR(deviated.avg_r)} (${deviated.count}). This is a self-recorded association, not proof that adherence caused the difference.`
          : `Plan-adherence comparison needs at least five closed records in each group; currently ${followed?.count || 0} followed-plan and ${deviated?.count || 0} deviation records qualify.`}</p>
        <p className="mt-2 text-[10px] leading-4 text-white/40">Small, self-selected paper samples can mislead. Review market context and costs; don’t change rules from this summary alone.</p>
      </div>
      <p className="mt-4 text-[10px] leading-4 text-white/35">Manual practice records only. R uses the entry-to-stop distance; costs and broker contract sizing are excluded. Small samples do not establish an edge.</p>
    </section>
  );
}

export default function AnalyticsPage() {
  const { authFetch } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  const fetchData = useCallback(async () => {
    try {
      const response = await authFetch("/api/analytics");
      const json = await response.json();
      if (!response.ok) throw new Error(json.error || "Could not load journal analytics");
      setData(json);
      setLastUpdated(new Date());
      setError("");
    } catch (err) { setError(err.message); }
    finally { setLoading(false); }
  }, [authFetch]);

  useEffect(() => { fetchData(); }, [fetchData]);
  useEffect(() => {
    const interval = setInterval(fetchData, 60_000);
    return () => clearInterval(interval);
  }, [fetchData]);

  return (
    <div className="mx-auto min-w-0 max-w-6xl space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-white/40">Manual practice · paper only</p>
          <h1 className="mt-1 text-2xl font-bold text-white">Journal analytics</h1>
          <p className="mt-1 text-sm text-white/50">ZEC and Gold results stay separate; quote P&amp;L and instrument sizes are not combined.</p>
        </div>
        <div className="flex items-center gap-3">
          {lastUpdated && <span className="text-xs text-white/35">Updated {lastUpdated.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span>}
          <button type="button" onClick={fetchData} className="rounded-lg border border-white/15 px-3 py-2 text-xs text-white/65 hover:text-white">Refresh</button>
        </div>
      </header>
      {error && <p role="alert" className="rounded-lg border border-red-400/20 bg-red-400/[0.05] p-3 text-sm text-red-200">{error}</p>}
      {loading ? <div className="grid gap-4 lg:grid-cols-2">{[0, 1].map((key) => <div key={key} className="h-72 animate-pulse rounded-2xl border border-white/10 bg-[var(--bg-card)]" />)}</div> : (
        <div className="grid items-start gap-4 lg:grid-cols-2">
          {INSTRUMENTS.map((instrument) => data?.[instrument.key]
            ? <InstrumentCard key={instrument.key} instrument={instrument} data={data[instrument.key]} />
            : <section key={instrument.key} className="rounded-xl border border-amber-400/20 bg-[var(--bg-card)] p-5 text-sm text-amber-100/70">{instrument.name}: data unavailable. Retry to refresh the paper journal summary.</section>)}
        </div>
      )}
    </div>
  );
}
