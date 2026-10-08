import Link from "next/link";
import { formatPrice, formatTime } from "@/lib/format";
import SignalBadge from "./SignalBadge";

export default function SignalHistory({ signals = [], loading, price, sourceNote }) {
  return (
    <section className="min-w-0" aria-labelledby="signal-history-title">
      <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 id="signal-history-title" className="text-lg font-semibold text-white">Signal history</h2>
          <p className="mt-1 text-xs text-white/45">{sourceNote || "Strategy setups and their current price context."}</p>
        </div>
        <div className="flex items-center gap-3"><span className="text-xs text-white/45">{signals.length} signals</span><Link href="/simulations" className="text-xs font-medium text-amber-200 hover:text-amber-100">Open simulations ↗</Link></div>
      </div>
      <div className="overflow-x-auto rounded-xl border border-white/10">
        <table className="w-full min-w-[760px] text-sm">
          <thead className="bg-[var(--bg-card)] text-left text-white/55">
            <tr>{["TF", "Signal", "Type", "Entry", "Stop loss", "Take profit", "Move", "Strength", "ADX", "RSI", "Time"].map((label) => <th key={label} className="px-3 py-3 font-medium">{label}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-white/5">
            {loading ? <tr><td colSpan={11} className="px-4 py-12 text-center text-white/45">Loading signal history…</td></tr>
              : signals.length === 0 ? <tr><td colSpan={11} className="px-4 py-12 text-center text-white/45">No strategy signals recorded yet.</td></tr>
                : signals.map((signal) => {
                  const entry = signal.close ?? signal.entry_price;
                  const move = Number.isFinite(price) && Number.isFinite(entry) && entry !== 0
                    ? (signal.signal === "SHORT" ? -1 : 1) * (price - entry) / entry * 100
                    : null;
                  return <tr key={signal._id} className="even:bg-[var(--bg-secondary)] hover:bg-white/[0.03]">
                    <td className="px-3 py-3 font-mono text-white/60">{signal.timeframe || "—"}</td>
                    <td className="px-3 py-3"><SignalBadge value={signal.signal} /></td>
                    <td className="px-3 py-3"><SignalBadge value={signal.signal_type || "TRENDING"} size="small" /></td>
                    <td className="px-3 py-3 font-mono">{entry != null ? formatPrice(entry) : "—"}</td>
                    <td className="px-3 py-3 font-mono text-rose-300">{signal.stop_loss != null ? formatPrice(signal.stop_loss) : "—"}</td>
                    <td className="px-3 py-3 font-mono text-emerald-300">{signal.take_profit != null ? formatPrice(signal.take_profit) : "—"}</td>
                    <td className={`px-3 py-3 font-mono ${move == null ? "text-white/40" : move >= 0 ? "text-emerald-300" : "text-rose-300"}`}>{move == null ? "—" : `${move >= 0 ? "+" : ""}${move.toFixed(2)}%`}</td>
                    <td className="px-3 py-3 font-mono">{signal.strength > 0 ? signal.strength : "—"}</td>
                    <td className="px-3 py-3 font-mono">{signal.adx != null ? signal.adx.toFixed(1) : "—"}</td>
                    <td className="px-3 py-3 font-mono">{signal.rsi != null ? signal.rsi.toFixed(1) : "—"}</td>
                    <td className="whitespace-nowrap px-3 py-3 text-xs text-white/55">{formatTime(signal.time)}</td>
                  </tr>;
                })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
