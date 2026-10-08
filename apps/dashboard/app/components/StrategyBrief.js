const BRIEFS = {
  ZEC: {
    title: "Regime filtered breakout and continuation",
    source: "Binance USDⓈ-M ZECUSDT",
    rules: [
      "5m/15m: close beyond the previous 20-bar high or low; require ATR expansion ≥1.25× and volume ≥1.10× its 20-bar average, with EMA21 and Supertrend confirmation.",
      "1h/4h trends: ADX ≥25 with EMA8/21/55, MACD, and Supertrend aligned. Low-ADX ranges (≤20) test Bollinger Band and RSI extremes for mean reversion.",
      "The 1h filter for 5m and 4h filter for 15m block entries against a clearly aligned higher-timeframe EMA trend.",
    ],
    risk: "Candidate stop: 1.8 ATR. Candidate target: 2R. Fees, funding, spread, and execution are not calibrated yet.",
  },
  GOLD: {
    title: "Session aware trend pullback",
    source: "Yahoo Finance GC=F research proxy",
    rules: [
      "15m/1h/4h only; 5m signals are disabled. Consider setups during 08:00–16:00 London or New York local time on weekdays.",
      "Require ADX ≥20 and EMA21/55 trend alignment. Wait for a pullback to EMA21 that closes back with the trend; confirm with the RSI band and Supertrend direction.",
      "Long RSI band: 45–68. Short RSI band: 32–55. No setup is considered outside the session window or with missing timezone data.",
    ],
    risk: "Candidate stop: 1.5 ATR. Candidate target: 2R. GC=F costs and fills do not represent a retail XAUUSD CFD.",
  },
};

export default function StrategyBrief({ instrument }) {
  const brief = BRIEFS[instrument];
  if (!brief) return null;
  return (
    <section className="rounded-xl border border-white/10 bg-[var(--bg-card)] p-4 sm:p-5" aria-labelledby={`strategy-${instrument}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-[10px] font-mono uppercase tracking-[0.18em] text-white/45">Current strategy hypothesis · {brief.source}</p>
          <h2 id={`strategy-${instrument}`} className="mt-1 text-base font-semibold text-white">{brief.title}</h2>
        </div>
        <span className="rounded-full border border-amber-400/20 bg-amber-400/[0.06] px-2.5 py-1 text-[10px] font-mono uppercase tracking-wide text-amber-200">Unvalidated</span>
      </div>
      <ol className="mt-4 grid gap-2 sm:grid-cols-3">
        {brief.rules.map((rule, index) => (
          <li key={index} className="flex gap-2 rounded-lg border border-white/5 bg-white/[0.02] p-3 text-xs leading-5 text-white/65">
            <span className="font-mono text-white/35">0{index + 1}</span><span>{rule}</span>
          </li>
        ))}
      </ol>
      <p className="mt-3 text-xs leading-5 text-white/50">{brief.risk}</p>
    </section>
  );
}
