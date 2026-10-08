"use client";

function fgColor(val) {
  if (val == null) return "text-white/50";
  if (val < 20 || val > 80) return "text-red-400";
  if (val < 40 || val > 60) return "text-amber-400";
  return "text-white/80";
}

function trendArrow(trend) {
  if (trend === "rising") return { arrow: "↑", cls: "text-emerald-400" };
  if (trend === "falling") return { arrow: "↓", cls: "text-red-400" };
  return { arrow: "→", cls: "text-white/60" };
}

function fundingColor(rate) {
  if (rate == null) return "text-white/60";
  if (rate < 0) return "text-emerald-400";
  if (rate > 0.0005) return "text-red-400";
  return "text-white/60";
}

function lsColor(ratio) {
  if (ratio == null) return "text-white/80";
  if (ratio > 2.0) return "text-red-400";
  if (ratio < 0.5) return "text-emerald-400";
  return "text-white/80";
}

function CoinCard({ coin, data }) {
  const fg = data.fear_greed;
  const fgAvg = data.fg_avg_7d;
  const fgTrend = trendArrow(data.fg_trend);
  const oiTrend = trendArrow(data.oi_trend);
  const fr = data.funding_rate;
  const ls = data.long_short_ratio;
  const oiPct = data.oi_change_8h_pct;

  return (
    <div className="flex-shrink-0 bg-[var(--bg-card)] border border-white/10 rounded-lg px-3 py-2 min-w-[160px]">
      <div className="font-bold text-amber-400 text-xs mb-1.5">{coin}</div>

      {/* Fear & Greed */}
      <div className="flex items-center gap-1 mb-0.5">
        <span className="text-white/50 text-xs">F&G</span>
        <span className={`text-xs font-mono font-bold ${fgColor(fg)}`}>
          {fg != null ? fg : "—"}
        </span>
        {data.fear_greed_label && (
          <span className={`text-xs ${fgColor(fg)}`}>{data.fear_greed_label}</span>
        )}
      </div>
      {fgAvg != null && (
        <div className="text-xs text-white/50 mb-1">
          7d avg{" "}
          <span className="font-mono">{fgAvg}</span>{" "}
          <span className={fgTrend.cls}>{fgTrend.arrow}</span>
        </div>
      )}

      {/* Funding Rate */}
      <div className="flex items-center gap-1 mb-0.5">
        <span className="text-white/50 text-xs">FR</span>
        <span className={`text-xs font-mono ${fundingColor(fr)}`}>
          {fr != null ? (fr * 100).toFixed(4) + "%" : "—"}
        </span>
      </div>

      {/* OI Trend */}
      <div className="flex items-center gap-1 mb-0.5">
        <span className="text-white/50 text-xs">OI</span>
        <span className={`text-xs ${oiTrend.cls}`}>
          {oiTrend.arrow} {data.oi_trend ?? "—"}
        </span>
        {oiPct != null && (
          <span className={`text-xs font-mono ${oiPct >= 0 ? "text-emerald-400" : "text-red-400"}`}>
            ({oiPct > 0 ? "+" : ""}{oiPct.toFixed(1)}%)
          </span>
        )}
      </div>

      {/* L/S Ratio */}
      <div className="flex items-center gap-1">
        <span className="text-white/50 text-xs">L/S</span>
        <span className={`text-xs font-mono ${lsColor(ls)}`}>
          {ls != null ? ls.toFixed(2) : "—"}
        </span>
      </div>
    </div>
  );
}

export default function MarketContextBar({ coins, loading }) {
  const entries = Object.entries(coins || {});

  if (loading && entries.length === 0) {
    return (
      <div className="flex gap-2 overflow-x-auto pb-1 mb-4">
        {[1, 2, 3].map((i) => (
          <div
            key={i}
            className="flex-shrink-0 bg-[var(--bg-card)] border border-white/10 rounded-lg px-3 py-2 min-w-[160px] h-[110px] animate-pulse"
          />
        ))}
      </div>
    );
  }

  if (entries.length === 0) return null;

  return (
    <div className="flex gap-2 overflow-x-auto pb-1 mb-4 scrollbar-thin">
      {entries.map(([coin, data]) => (
        <CoinCard key={coin} coin={coin} data={data} />
      ))}
    </div>
  );
}
