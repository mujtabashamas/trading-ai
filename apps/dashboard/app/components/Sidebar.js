"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV_ITEMS = [
  { href: "/", label: "Overview", detail: "Choose a market", icon: "⌂" },
  { href: "/gold", label: "Gold", detail: "Vantage XAUUSD · MT5 demo", icon: "Au" },
  { href: "/binance/zec", label: "ZEC", detail: "Vantage chart · Binance research", icon: "Z" },
  { href: "/bots", label: "Bot desk", detail: "Vantage MT5 demo agents", icon: "⌁" },
  { href: "/simulations", label: "Simulations", detail: "Separate Gold and ZEC practice", icon: "◉" },
  { href: "/analytics", label: "Journal results", detail: "Paper trade performance review", icon: "↗" },
  { href: "/research", label: "Strategy research", detail: "Backtests and validation", icon: "∑" },
];

export default function Sidebar({ collapsed, onToggle, widthClass = "w-56", onNavigate }) {
  const pathname = usePathname();
  return (
    <aside className={`h-full ${widthClass} bg-[var(--bg-secondary)] border-r border-white/10 flex flex-col transition-all duration-200`}>
      <Link href="/" onClick={onNavigate} className={`min-h-24 border-b border-white/10 flex items-center ${collapsed ? "flex-col justify-center gap-1" : "px-5 gap-3"}`}>
        <div className={`${collapsed ? "h-9 w-9" : "h-11 w-11 shrink-0"} overflow-hidden rounded-xl`}>
          <img src="/brand-mark.svg" alt="Acme Market Desk" className="h-full w-full object-contain" />
        </div>
        {!collapsed && <div className="flex flex-col leading-tight"><span className="text-lg font-bold font-display text-white">Acme</span><span className="mt-1 text-[10px] font-mono font-semibold tracking-[0.16em] uppercase text-amber-300">Market Desk</span></div>}
      </Link>

      {!collapsed && <p className="px-5 pt-6 pb-2 text-[10px] font-mono font-semibold tracking-[0.18em] uppercase text-white/35">Workspace</p>}
      <nav aria-label="Main navigation" className="flex-1 py-2 space-y-1.5 px-3">
        {NAV_ITEMS.map((item) => {
          const active = item.href === "/" ? pathname === "/" : pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link key={item.href} href={item.href} onClick={onNavigate} title={item.label}
              className={`flex min-h-[58px] items-center gap-3 rounded-xl border px-3 transition ${active ? "border-amber-300/20 bg-amber-300/[0.08] text-white" : "border-transparent text-white/65 hover:border-white/10 hover:bg-white/[0.035] hover:text-white"}`}>
              <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg font-mono text-sm font-bold ${active ? "bg-amber-300 text-[#111923]" : "bg-white/[0.06] text-white/70"}`}>{item.icon}</span>
              {!collapsed && <span className="min-w-0"><span className="block text-sm font-semibold">{item.label}</span><span className="mt-0.5 block truncate text-[11px] text-white/40">{item.detail}</span></span>}
            </Link>
          );
        })}
      </nav>

      {!collapsed && <div className="mx-4 mb-3 rounded-xl border border-amber-300/15 bg-amber-300/[0.04] p-3"><p className="text-[10px] font-mono font-semibold uppercase tracking-wide text-amber-200">Demo mode</p><p className="mt-1 text-[11px] leading-4 text-white/45">Bot orders require MT5 demo verification and an enabled agent.</p></div>}
      <div className="px-3 py-4 border-t border-white/10">
        <button type="button" onClick={onToggle} className="w-full rounded-lg px-3 py-2.5 text-left text-xs text-white/45 transition hover:bg-white/[0.04] hover:text-white" aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}>
          {collapsed ? "›" : "Collapse"}
        </button>
      </div>
    </aside>
  );
}
