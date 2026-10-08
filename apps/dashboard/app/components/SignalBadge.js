"use client";

const BADGE_STYLES = {
  // Signal directions
  LONG: "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30",
  SHORT: "bg-red-500/20 text-red-400 border border-red-500/30",
  BUY: "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30",
  SELL: "bg-red-500/20 text-red-400 border border-red-500/30",
  NEUTRAL: "bg-white/[0.06] text-white/50 border border-white/10",
  // Trade status
  Active: "bg-emerald-500/15 text-emerald-400 border border-emerald-500/20",
  Open: "bg-amber-500/15 text-amber-400 border border-amber-500/20",
  Closed: "bg-white/[0.06] text-white/50 border border-white/10",
  // Signal types
  TRENDING: "bg-blue-500/20 text-blue-400 border border-blue-500/30",
  EXHAUSTION: "bg-purple-500/20 text-purple-400 border border-purple-500/30",
  VOL_WINDOW: "bg-amber-500/20 text-amber-400 border border-amber-500/30",
  BREAKOUT: "bg-amber-500/20 text-amber-300 border border-amber-500/30",
  RANGE_REVERSION: "bg-purple-500/20 text-purple-300 border border-purple-500/30",
  TREND_CONTINUATION: "bg-blue-500/20 text-blue-300 border border-blue-500/30",
  GOLD_SESSION: "bg-yellow-500/20 text-yellow-300 border border-yellow-500/30",
  // Alert levels
  WARNING: "bg-yellow-500/20 text-yellow-400 border border-yellow-500/30",
  DANGER: "bg-red-500/20 text-red-400 border border-red-500/30",
  INFO: "bg-white/[0.06] text-white/60 border border-white/10",
  // Indicators
  TRAILING: "bg-cyan-500/20 text-cyan-400 border border-cyan-500/30",
  LATE: "bg-yellow-500/20 text-yellow-400 border border-yellow-500/30",
  // Alert types
  caution_exit: "bg-orange-500/20 text-orange-400 border border-orange-500/30",
  late_entry: "bg-yellow-500/20 text-yellow-400 border border-yellow-500/30",
  trailing_stop: "bg-cyan-500/20 text-cyan-400 border border-cyan-500/30",
};

export default function SignalBadge({ value, size = "default" }) {
  const style = BADGE_STYLES[value] || "bg-white/[0.06] text-white/50 border border-white/10";
  const sizeClass = size === "small" ? "px-1.5 py-0 text-[10px]" : "px-2 py-0.5 text-xs";
  return (
    <span className={`${sizeClass} rounded-full font-mono font-medium tracking-wide uppercase whitespace-nowrap ${style}`}>
      {value}
    </span>
  );
}
