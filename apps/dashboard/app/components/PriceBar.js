"use client";

import { formatPrice } from "@/lib/format";
import { useLivePrices } from "@/app/contexts/LivePricesContext";
import { useAuth } from "./PasswordGate";

const TOKENS = [
  { symbol: "ZEC", label: "ZEC · BINANCE", color: "text-amber-300" },
  { symbol: "GOLD", label: "GOLD · XAUUSD", color: "text-yellow-400" },
];

export default function PriceBar() {
  const { prices } = useLivePrices();
  const { logout } = useAuth();

  return (
    <div className="sticky top-0 z-30 flex min-h-16 flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[var(--bg-page)]/95 px-4 py-2.5 backdrop-blur sm:px-7">
      <div className="flex flex-wrap items-center gap-2 sm:gap-3">
        <span className="mr-1 hidden text-[10px] font-mono font-semibold uppercase tracking-[0.16em] text-white/35 lg:inline">Market snapshot</span>
        {TOKENS.map(({ symbol: t, label, color }) => {
          const data = prices[t];
          const change = data?.change24h;
          return (
            <div key={t} className="flex min-h-10 items-center gap-2 rounded-lg border border-white/[0.07] bg-white/[0.025] px-3">
              <span className={`${color} font-semibold text-xs font-display`}>{label}</span>
              <span className="font-mono text-sm text-white/85">
                {data?.price != null ? formatPrice(data.price) : "\u2014"}
              </span>
              {change != null && (
                <span className={`text-xs font-mono ${change >= 0 ? "text-emerald-300" : "text-rose-300"}`}>
                  {change >= 0 ? "+" : ""}{change.toFixed(2)}%{t === "GOLD" ? " sess" : ""}
                </span>
              )}
            </div>
          );
        })}
      </div>

      <div className="ml-auto flex items-center gap-3">
        <span className="hidden rounded-full border border-amber-300/15 bg-amber-300/[0.05] px-3 py-1.5 text-[10px] font-mono uppercase tracking-wide text-amber-200/80 sm:inline-flex">MT5 demo · see Bot Desk</span>
        <button
          type="button"
          onClick={logout}
          className="flex h-10 items-center gap-2 rounded-lg border border-white/10 px-3 text-xs text-white/55 transition hover:bg-white/[0.05] hover:text-white"
          title="Lock dashboard"
        >
          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0013.5 3h-6a2.25 2.25 0 00-2.25 2.25v13.5A2.25 2.25 0 007.5 21h6a2.25 2.25 0 002.25-2.25V15m3 0l3-3m0 0l-3-3m3 3H9" />
          </svg>
          <span>Lock</span>
        </button>
      </div>
    </div>
  );
}
