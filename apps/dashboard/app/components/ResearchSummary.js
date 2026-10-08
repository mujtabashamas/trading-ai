const RESULTS = {
  ZEC: {
    title: "ZECUSDT · exploratory holdout",
    rows: [
      ["5m + 1h filter", "364", "+0.127R", "+0.077R"],
      ["15m + 4h filter", "140", "+0.333R", "+0.304R"],
      ["1h", "189", "+0.184R", "+0.168R"],
    ],
    takeaway: "Every holdout was positive in this first split, but training was weak or negative on all three variants. The 5m training path had a 45.43% drawdown before modeled costs at the assumed 1% risk per trade; annual expectancy shifted from −0.114R in 2024 to +0.202R in 2025. This is a regime warning, not evidence of a durable edge.",
    sensitivity: "1h exit-distance sweep at 5 bps: training expectancy ranged from −0.026R to +0.037R; holdout ranged from +0.068R to +0.184R across nine nearby stop/target combinations.",
    walkForward: "Separate 1h rolling study: 7 quarterly test folds; 4/7 positive at 5 bps, with roughly +0.056R pooled expectancy across 399 trades. Four negative folds show the edge is not consistent quarter to quarter.",
  },
  GOLD: {
    title: "Gold GC=F · exploratory holdout",
    rows: [
      ["15m", "18", "−0.005R", "−0.176R"],
      ["1h", "53", "+0.203R", "+0.131R"],
      ["4h", "12", "−0.256R", "−0.290R"],
    ],
    takeaway: "The 1h holdout is positive, but its earlier training period was negative after the cost stress. The 15m holdout is weak and 4h is negative after an embargo and removal of partial bars. Samples are limited and regime-dependent. GC=F is a futures proxy, not a broker XAUUSD CFD feed.",
    sensitivity: "1h exit-distance sweep at 5 bps: training expectancy ranged from −0.087R to +1.016R, while holdout ranged from +0.010R to +0.178R across nine nearby stop/target combinations. That wide training swing is a fragility warning.",
    walkForward: "Separate 1h rolling study: 4 quarterly test folds; 2/4 positive at 5 bps and roughly +0.001R pooled expectancy across 91 trades. At 10 bps it falls to roughly −0.115R.",
  },
};

export default function ResearchSummary({ instrument }) {
  const result = RESULTS[instrument];
  if (!result) return null;

  return (
    <section className="rounded-xl border border-white/10 bg-[var(--bg-card)] p-4 sm:p-5" aria-labelledby={`research-${instrument}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-[10px] font-mono uppercase tracking-[0.18em] text-white/45">First chronological 70/30 split · instrument/timeframe data windows vary</p>
          <h2 id={`research-${instrument}`} className="mt-1 text-base font-semibold text-white">{result.title}</h2>
        </div>
        <span className="rounded-full border border-amber-400/20 bg-amber-400/[0.06] px-2.5 py-1 text-[10px] font-mono uppercase tracking-wide text-amber-200">Research only</span>
      </div>
      <div className="mt-4 overflow-x-auto rounded-lg border border-white/10">
        <table className="w-full min-w-[440px] text-left text-xs">
          <thead className="bg-white/[0.03] text-white/50">
            <tr><th className="px-3 py-2 font-medium">Variant</th><th className="px-3 py-2 font-medium">Holdout trades</th><th className="px-3 py-2 font-medium">Expectancy · 0 bps</th><th className="px-3 py-2 font-medium">Expectancy · 5 bps</th></tr>
          </thead>
          <tbody className="divide-y divide-white/5 text-white/75">
            {result.rows.map(([variant, trades, zero, five]) => <tr key={variant}><td className="px-3 py-2">{variant}</td><td className="px-3 py-2 font-mono">{trades}</td><td className="px-3 py-2 font-mono">{zero}</td><td className="px-3 py-2 font-mono">{five}</td></tr>)}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-xs leading-5 text-white/60">{result.takeaway}</p>
      <p className="mt-2 text-xs leading-5 text-white/60"><span className="text-white/80">Exit sensitivity:</span> {result.sensitivity}</p>
      <p className="mt-2 text-xs leading-5 text-white/60"><span className="text-white/80">Rolling walk-forward:</span> {result.walkForward} <a className="underline underline-offset-2 hover:text-white/80" href="/research#walk-forward">Fold details</a>.</p>
      <p className="mt-2 text-[10px] leading-4 text-white/40">R = initial stop risk. The 5 bps row is a stress scenario, not an actual fee quote. Test assumes next-bar-open entry, stop-first same-bar collisions, and does not model broker-specific contract costs, funding, swap, slippage, or liquidation. See <a className="underline underline-offset-2 hover:text-white/70" href="/research">method and complete findings</a>.</p>
    </section>
  );
}
