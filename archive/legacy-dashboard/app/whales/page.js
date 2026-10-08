"use client";

import { useState, useEffect, useCallback } from "react";
import { useAuth } from "../components/PasswordGate";

export default function WhalesPage() {
  const { authFetch } = useAuth();
  const [whales, setWhales] = useState([]);
  const [trades, setTrades] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [selectedWallet, setSelectedWallet] = useState("");
  const [expandedTrade, setExpandedTrade] = useState(null);

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page, limit: 50 });
      if (selectedWallet) params.set("wallet", selectedWallet);
      const res = await authFetch(`/api/whales?${params}`);
      const data = await res.json();
      setWhales(data.whales || []);
      setTrades(data.trades || []);
      setTotal(data.total || 0);
      setTotalPages(data.totalPages || 1);
    } catch (e) {
      console.error("Failed to fetch whale data:", e);
    } finally {
      setLoading(false);
    }
  }, [page, selectedWallet]);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 30000);
    return () => clearInterval(interval);
  }, [fetchData]);

  const formatPnl = (pnl) => {
    const num = parseFloat(pnl || 0);
    if (num > 0) return <span className="text-emerald-400">+${num.toFixed(2)}</span>;
    if (num < 0) return <span className="text-red-400">-${Math.abs(num).toFixed(2)}</span>;
    return <span className="text-white/50">$0.00</span>;
  };

  const formatTime = (ms) => {
    if (!ms) return "-";
    const d = new Date(ms);
    const utc = d.toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit", hour12: true, timeZone: "UTC" });
    const pkt = d.toLocaleString("en-US", { hour: "numeric", minute: "2-digit", hour12: true, timeZone: "Asia/Karachi" });
    return `${utc} UTC / ${pkt} PKT`;
  };

  return (
    <div className="p-4 sm:p-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-[#ff1a1a] mb-1">Whale Tracker</h1>
        <p className="text-sm text-white/50">Monitoring high-value Hyperliquid wallets across all coins</p>
      </div>

      {/* Whale Cards */}
      {whales.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
          {whales.map((w) => (
            <button
              key={w.wallet}
              onClick={() => { setSelectedWallet(selectedWallet === w.wallet ? "" : w.wallet); setPage(1); }}
              className={`text-left p-4 rounded-xl border transition ${
                selectedWallet === w.wallet
                  ? "border-[#ff1a1a] bg-white/[0.06]"
                  : "border-white/10 bg-[var(--bg-card)] hover:border-[#ff1a1a]/40"
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-bold text-[#ff1a1a]">{w.label || "Whale"}</span>
                <span className="text-xs text-white/50">Score: {w.bot_score || "-"}</span>
              </div>
              <div className="text-xs text-white/60 font-mono mb-2">
                {w.wallet.slice(0, 10)}...{w.wallet.slice(-4)}
              </div>
              <div className="flex items-center gap-4 text-xs">
                <span className="text-white/50">PnL: {formatPnl(w.total_pnl)}</span>
                <span className="text-white/50">Trades: {w.total_trades || 0}</span>
              </div>
              <a
                href={`https://app.hyperliquid.xyz/explorer/address/${w.wallet}`}
                target="_blank"
                rel="noopener noreferrer"
                onClick={(e) => e.stopPropagation()}
                className="text-xs text-[#ff1a1a]/60 hover:text-[#ff1a1a] mt-2 inline-block"
              >
                View on Explorer &rarr;
              </a>
            </button>
          ))}
        </div>
      )}

      {/* Filter indicator */}
      {selectedWallet && (
        <div className="mb-4 flex items-center gap-2">
          <span className="text-xs text-white/50">Filtered by:</span>
          <span className="text-xs bg-white/[0.08] text-[#ff1a1a] px-2 py-0.5 rounded">
            {selectedWallet.slice(0, 10)}...{selectedWallet.slice(-4)}
          </span>
          <button onClick={() => { setSelectedWallet(""); setPage(1); }} className="text-xs text-white/50 hover:text-red-400">
            Clear
          </button>
        </div>
      )}

      {/* Trades Table */}
      <div className="bg-[var(--bg-card)] rounded-xl border border-white/10 overflow-hidden">
        <div className="px-4 py-3 border-b border-white/10 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white/80">Recent Trades ({total})</h2>
          <button onClick={fetchData} className="text-xs text-[#ff1a1a] hover:text-[#ff1a1a]/80">Refresh</button>
        </div>

        {loading ? (
          <div className="p-8 text-center">
            <div className="inline-block w-6 h-6 border-2 border-white/20 border-t-[#ff1a1a] rounded-full animate-spin" />
          </div>
        ) : trades.length === 0 ? (
          <div className="p-8 text-center text-white/50 text-sm">
            No whale trades recorded yet. Start the monitor to begin tracking.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-xs text-white/50 border-b border-white/10">
                  <th className="px-4 py-2 text-left">Time</th>
                  <th className="px-4 py-2 text-left">Whale</th>
                  <th className="px-4 py-2 text-left">Coin</th>
                  <th className="px-4 py-2 text-left">Side</th>
                  <th className="px-4 py-2 text-right">Size</th>
                  <th className="px-4 py-2 text-right">Price</th>
                  <th className="px-4 py-2 text-left">Direction</th>
                  <th className="px-4 py-2 text-right">PnL</th>
                </tr>
              </thead>
              <tbody>
                {trades.map((t, i) => {
                  const side = t.side === "B" ? "BUY" : "SELL";
                  const isBuy = side === "BUY";
                  return (
                    <tr
                      key={t._id || i}
                      className="border-b border-white/5 hover:bg-white/[0.03] cursor-pointer transition"
                      onClick={() => setExpandedTrade(expandedTrade === i ? null : i)}
                    >
                      <td className="px-4 py-2.5 text-white/60 text-xs whitespace-nowrap">{formatTime(t.time)}</td>
                      <td className="px-4 py-2.5"><span className="text-[#ff1a1a] text-xs font-medium">{t.label || `${(t.wallet || "").slice(0, 6)}...${(t.wallet || "").slice(-4)}`}</span></td>
                      <td className="px-4 py-2.5 font-medium text-white">{t.coin}</td>
                      <td className="px-4 py-2.5"><span className={isBuy ? "text-emerald-400" : "text-red-400"}>{side}</span></td>
                      <td className="px-4 py-2.5 text-right text-white/80 font-mono text-xs">{t.sz}</td>
                      <td className="px-4 py-2.5 text-right text-white/80 font-mono text-xs">${t.px}</td>
                      <td className="px-4 py-2.5 text-white/60 text-xs">{t.dir || "-"}</td>
                      <td className="px-4 py-2.5 text-right">{formatPnl(t.closedPnl)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {totalPages > 1 && (
          <div className="px-4 py-3 border-t border-white/10 flex items-center justify-between">
            <span className="text-xs text-white/50">Page {page} of {totalPages}</span>
            <div className="flex gap-2">
              <button onClick={() => setPage(Math.max(1, page - 1))} disabled={page <= 1}
                className="px-3 py-1 text-xs rounded bg-[var(--bg-secondary)] text-white/80 hover:bg-white/[0.06] disabled:opacity-30">Prev</button>
              <button onClick={() => setPage(Math.min(totalPages, page + 1))} disabled={page >= totalPages}
                className="px-3 py-1 text-xs rounded bg-[var(--bg-secondary)] text-white/80 hover:bg-white/[0.06] disabled:opacity-30">Next</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
