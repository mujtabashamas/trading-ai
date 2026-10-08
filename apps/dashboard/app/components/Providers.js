"use client";

import { useState, useEffect } from "react";
import PasswordGate from "./PasswordGate";
import Sidebar from "./Sidebar";
import PriceBar from "./PriceBar";
import { LivePricesProvider } from "@/app/contexts/LivePricesContext";

export default function Providers({ children }) {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const onResize = () => { if (window.innerWidth >= 768) setMobileOpen(false); };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  useEffect(() => {
    // Older versions of this layout could leave the document scrolled sideways.
    // Reset that persisted position now that the desktop shell is viewport-bound.
    const resetHorizontalScroll = () => {
      window.scrollTo({ left: 0, top: window.scrollY, behavior: "instant" });
      if (document.scrollingElement) document.scrollingElement.scrollLeft = 0;
    };
    resetHorizontalScroll();
    window.addEventListener("resize", resetHorizontalScroll);
    return () => window.removeEventListener("resize", resetHorizontalScroll);
  }, []);

  const sidebarW = sidebarCollapsed ? "w-20" : "w-72";
  const mainPl = sidebarCollapsed ? "md:pl-20" : "md:pl-72";

  return (
    <PasswordGate>
      <LivePricesProvider>
        <div className="min-h-screen w-full max-w-[100vw] overflow-x-clip">
          {/* Mobile overlay */}
          {mobileOpen && (
            <div
              className="fixed inset-0 bg-black/60 z-40 md:hidden"
              onClick={() => setMobileOpen(false)}
            />
          )}

          {/* Sidebar */}
          <div className={`
            fixed z-50 top-0 left-0 h-full transition-transform duration-200
            md:translate-x-0
            ${mobileOpen ? "translate-x-0" : "-translate-x-full"}
          `}>
            <Sidebar
              collapsed={sidebarCollapsed}
              onToggle={() => setSidebarCollapsed((c) => !c)}
              widthClass={sidebarW}
              onNavigate={() => setMobileOpen(false)}
            />
          </div>

          <div className={`flex min-h-screen w-full min-w-0 max-w-[100vw] flex-col ${mainPl}`}>
            {/* Mobile header */}
            <div className="md:hidden flex items-center gap-3 px-4 py-3 border-b border-white/10 bg-[var(--bg-card)]">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="text-white/50 hover:text-white transition"
                aria-label="Open menu"
              >
                <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5" />
                </svg>
              </button>
              <div className="flex items-center gap-2">
                <div className="h-9 w-9 overflow-hidden rounded-lg">
                  <img src="/brand-mark.svg" alt="Acme Market Desk" className="h-full w-full object-contain" />
                </div>
                <div className="flex flex-col leading-tight">
                  <span className="text-sm font-bold font-display text-white">Acme</span>
                  <span className="text-[9px] font-mono font-semibold tracking-[0.16em] uppercase text-amber-300">Market Desk</span>
                </div>
              </div>
            </div>

            <PriceBar />
            <main className="min-w-0 flex-1 overflow-x-hidden overflow-y-auto px-4 py-5 sm:px-7 sm:py-7 xl:px-10">{children}</main>
          </div>
        </div>
      </LivePricesProvider>
    </PasswordGate>
  );
}
