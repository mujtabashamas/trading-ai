export const metadata = { title: "Strategy research | Trading Helper" };

const rows = [
  ["ZEC 5m + 1h filter", "364", "+0.127R", "+0.077R", "Training: +0.034R before costs, −0.023R at 5 bps; 45.43% zero-cost drawdown at assumed 1% risk/trade."],
  ["ZEC 15m + 4h filter", "140", "+0.333R", "+0.304R", "Training: −0.130R before costs, −0.157R at 5 bps."],
  ["ZEC 1h", "189", "+0.184R", "+0.168R", "Training: +0.009R and profit factor below 1."],
  ["Gold 15m", "18", "−0.005R", "−0.176R", "Training: 43 trades, +0.153R before costs and −0.016R at 5 bps."],
  ["Gold 1h", "53", "+0.203R", "+0.131R", "Training: 163 trades, +0.033R before costs and −0.087R at 5 bps. Holdout is only the later 2026 period."],
  ["Gold 4h", "12", "−0.256R", "−0.290R", "Training: 30 trades, +0.078R before costs and +0.036R at 5 bps. Holdout is small and negative."],
];

const WALK_FORWARD = {
  ZEC: [
    ["2024-12-31–2025-03-30", "210", "+0.036R", "60", "+0.080R", "+0.063R"],
    ["2025-03-31–2025-06-29", "218", "+0.028R", "54", "−0.235R", "−0.252R"],
    ["2025-06-30–2025-09-29", "224", "+0.030R", "61", "−0.013R", "−0.032R"],
    ["2025-09-30–2025-12-29", "236", "+0.037R", "61", "−0.095R", "−0.104R"],
    ["2025-12-30–2026-03-29", "250", "−0.031R", "54", "+0.430R", "+0.415R"],
    ["2026-03-30–2026-06-29", "245", "+0.049R", "54", "+0.192R", "+0.178R"],
    ["2026-06-30–2026-09-23", "246", "+0.133R", "55", "+0.056R", "+0.037R"],
  ],
  GOLD: [
    ["2025-09-26–2025-12-26", "121", "−0.077R", "27", "−0.134R", "−0.357R"],
    ["2025-12-26–2026-03-26", "116", "−0.096R", "21", "+0.337R", "+0.279R"],
    ["2026-03-26–2026-06-26", "106", "−0.002R", "22", "+0.062R", "−0.010R"],
    ["2026-06-26–2026-09-23", "104", "+0.004R", "21", "−0.225R", "−0.307R"],
  ],
};

function FoldTable({ name, rows }) {
  return (
    <section className="rounded-xl border border-white/10 bg-[var(--bg-card)] p-4">
      <h3 className="font-semibold text-white">{name} 1h · {rows.length} quarterly test folds</h3>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[640px] text-left text-xs">
          <thead className="text-white/50"><tr><th className="px-2 py-2">Test period</th><th className="px-2 py-2">Train trades</th><th className="px-2 py-2">Train @5 bps</th><th className="px-2 py-2">Test trades</th><th className="px-2 py-2">Test @5 bps</th><th className="px-2 py-2">Test @10 bps</th></tr></thead>
          <tbody className="divide-y divide-white/5 text-white/70">{rows.map((row) => <tr key={row[0]}>{row.map((cell, index) => <td key={index} className={`px-2 py-2 ${index === 0 ? "whitespace-nowrap" : "font-mono"}`}>{cell}</td>)}</tr>)}</tbody>
        </table>
      </div>
    </section>
  );
}

export default function ResearchPage() {
  return (
    <main className="mx-auto max-w-6xl space-y-5 p-4 sm:p-6">
      <div>
        <p className="text-xs font-mono uppercase tracking-widest text-white/45">Evidence log · last tested 23 Sep 2026</p>
        <h1 className="mt-2 text-2xl font-bold text-white sm:text-3xl">Strategy research, not a performance promise</h1>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-white/60">This first chronological split evaluates separate hypotheses for Binance ZECUSDT and Yahoo Finance GC=F Gold. No parameter tuning was done. None of these variants is approved for live trading.</p>
      </div>
      <section className="overflow-x-auto rounded-xl border border-white/10 bg-[var(--bg-card)]">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="bg-white/[0.03] text-xs text-white/50"><tr><th className="px-4 py-3">Instrument / variant</th><th className="px-4 py-3">Holdout trades</th><th className="px-4 py-3">Expectancy · 0 bps</th><th className="px-4 py-3">Expectancy · 5 bps</th><th className="px-4 py-3">Training context</th></tr></thead>
          <tbody className="divide-y divide-white/5 text-white/70">{rows.map(([name, count, zero, five, context]) => <tr key={name}><td className="px-4 py-3 font-medium text-white/85">{name}</td><td className="px-4 py-3 font-mono">{count}</td><td className="px-4 py-3 font-mono">{zero}</td><td className="px-4 py-3 font-mono">{five}</td><td className="max-w-md px-4 py-3 text-xs leading-5">{context}</td></tr>)}</tbody>
        </table>
      </section>
      <section className="grid gap-4 lg:grid-cols-2">
        <article className="rounded-xl border border-white/10 bg-[var(--bg-card)] p-4"><h2 className="font-semibold text-white">What this says about ZEC</h2><p className="mt-2 text-sm leading-6 text-white/60">Holdouts were positive across the three tested timeframes, while the earlier training window was weak or negative. In the 1h exit sweep, all nine holdout variants were positive at 5 bps (+0.068R to +0.184R), but training ranged from −0.026R to +0.037R. Together with the regime shifts and severe training drawdown, that is not enough to justify live risk.</p></article>
        <article className="rounded-xl border border-white/10 bg-[var(--bg-card)] p-4"><h2 className="font-semibold text-white">What this says about Gold</h2><p className="mt-2 text-sm leading-6 text-white/60">The 1h holdout is positive after the illustrative cost stress, but training turns negative at the baseline. Across nearby 1h exit settings, training expectancy swings from −0.087R to +1.016R while holdout is only +0.010R to +0.178R. This fragility, weak 15m results, and negative 4h holdout argue against trusting the strategy. Yahoo GC=F is a COMEX futures research proxy, not a retail XAUUSD CFD.</p></article>
      </section>
      <section id="walk-forward" className="space-y-4 scroll-mt-6">
        <div><h2 className="text-xl font-bold text-white">Rolling walk-forward · 1h</h2><p className="mt-1 text-xs leading-5 text-white/50">Fixed current rules; each fold uses a rolling 365-day training window followed by a non-overlapping calendar quarter. A 96-bar embargo separates training and test entries. No parameters are reselected between folds. Cost inputs are illustrative.</p></div>
        <FoldTable name="ZECUSDT" rows={WALK_FORWARD.ZEC} />
        <FoldTable name="Gold GC=F" rows={WALK_FORWARD.GOLD} />
      </section>
      <section className="rounded-xl border border-white/10 bg-[var(--bg-card)] p-4 sm:p-5"><h2 className="font-semibold text-white">How the research was tested</h2><ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-6 text-white/60"><li>Chronological first 70% for training description and final 30% as holdout; thresholds were not tuned. A 96-bar embargo after the split prevents a training position from overlapping test entries.</li><li>The predeclared exit sensitivity grid changes only stop distance (75%, 100%, 125% of baseline) and target distance (80%, 100%, 120%); it does not change entry rules.</li><li>The rolling walk-forward uses a 365-day training window followed by a non-overlapping calendar-quarter test window. Its results are now descriptive only; do not tune rules on these observed folds.</li><li>Completed-bar signal, next-bar-open entry, and stop-first resolution when stop and target touch in the same bar.</li><li>Gold's session filter is evaluated at candle close, when the setup becomes known. Gold 4h candles aggregate only four consecutive hourly bars; partial blocks around market closures are omitted.</li><li>Position risk used 1% of equity at the initial stop; gaps can exceed it. Expectancy is measured in R, where 1R equals initial stop risk.</li><li>5 bps is an illustrative round-trip cost stress, not a broker fee quote.</li><li>The engine does not model actual account contract multipliers, margin/liquidation, partial fills, market impact, ZEC funding, Gold CFD swap, or broker-specific spreads.</li></ul><p className="mt-4 text-xs leading-5 text-white/40">Data windows: Binance USDⓈ-M ZECUSDT from 2024-01-01 to 2026-09-23; Yahoo GC=F from 2024-09-26 for 1h/4h, and 2026-07-26 for 15m. Gold 15m history is especially short.</p></section>
    </main>
  );
}
