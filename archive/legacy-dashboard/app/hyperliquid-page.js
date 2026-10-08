"use client";

import { useState, useEffect, useCallback, useMemo, useRef } from "react";
import { useAuth } from "../components/PasswordGate";
import FilterBar from "../components/FilterBar";
import SignalBadge from "../components/SignalBadge";
import SortHeader from "../components/SortHeader";
import Pagination from "../components/Pagination";
import MarketContextBar from "../components/MarketContextBar";
import GlobalMacroBar from "../components/GlobalMacroBar";
import { formatPrice, formatTime, formatPnl } from "@/lib/format";
import { useLivePrices } from "@/app/contexts/LivePricesContext";

const ALL_COLUMNS = [
  { key: "coin", label: "Coin" },
  { key: "tf", label: "Timeframe" },
  { key: "type", label: "Type" },
  { key: "signal", label: "Signal" },
  { key: "strength", label: "Strength", sortable: true, field: "strength" },
  { key: "regime", label: "Regime" },
  { key: "entry", label: "Entry $", sortable: true, field: "close" },
  { key: "sl", label: "SL" },
  { key: "tp", label: "TP" },
  { key: "highest", label: "Highest $" },
  { key: "pnl", label: "PnL" },
  { key: "live_pnl", label: "Live PnL" },
  { key: "peak_pnl", label: "Peak PnL" },
  { key: "adx", label: "ADX", sortable: true, field: "adx" },
  { key: "rsi", label: "RSI", sortable: true, field: "rsi" },
  { key: "vwap", label: "VWAP", sortable: true, field: "vwap" },
  { key: "oi_trend", label: "OI Trend" },
  { key: "fg_avg", label: "F&G 7d" },
  { key: "mkt_adj", label: "Mkt Adj" },
  { key: "time", label: "Time", sortable: true, field: "time" },
  { key: "status", label: "Status" },
];

const DEFAULT_HIDDEN = new Set(["vwap", "oi_trend", "fg_avg", "mkt_adj"]);

export default function HyperliquidPage() {
  const { authFetch } = useAuth();
  const { prices: livePrices } = useLivePrices();
  const [signals, setSignals] = useState([]);
  const [bots, setBots] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [hiddenColumns, setHiddenColumns] = useState(DEFAULT_HIDDEN);
  const [marketData, setMarketData] = useState({});

  const [view, setView] = useState("tracker");
  const [filters, setFilters] = useState({
    q: "",
    coin: "",
    timeframe: "",
    signal: "",
    regime: "",
    signalType: "",
    status: "",
    limit: 20,
  });

  const [sortBy, setSortBy] = useState("time");
  const [sortDir, setSortDir] = useState("desc");

  const [coins, setCoins] = useState([]);
  const [timeframes, setTimeframes] = useState([]);
  const isFetchingRef = useRef(false);

  const fetchMarket = useCallback(async () => {
    try {
      const res = await authFetch("/api/hyperliquid/market");
      const data = await res.json();
      if (data.coins) setMarketData(data.coins);
    } catch { /* ignore */ }
  }, [authFetch]);

  const fetchData = useCallback(async (silent = false) => {
    if (isFetchingRef.current) return;
    isFetchingRef.current = true;
    if (!silent) setLoading(true);
    try {
      if (view === "bots") {
        const params = new URLSearchParams({
          page: String(page),
          limit: String(filters.limit),
          sortBy,
          sortDir,
        });
        const res = await authFetch(`/api/hyperliquid/bots?${params}`);
        const data = await res.json();
        setBots(data.bots || []);
        setTotal(data.total || 0);
        setTotalPages(data.totalPages || 1);
      } else {
        const params = new URLSearchParams({
          page: String(page),
          limit: String(filters.limit),
          sortBy,
          sortDir,
        });
        if (filters.q) params.set("q", filters.q);
        if (filters.coin) params.set("coin", filters.coin);
        if (filters.timeframe) params.set("timeframe", filters.timeframe);
        if (filters.signal) params.set("signal", filters.signal);
        if (filters.regime) params.set("regime", filters.regime);
        if (filters.signalType) params.set("signalType", filters.signalType);
        if (filters.status) params.set("status", filters.status);
        params.set("view", view);

        const res = await authFetch(`/api/hyperliquid/signals?${params}`);
        const data = await res.json();
        setSignals(data.signals || []);
        setTotal(data.total || 0);
        setTotalPages(data.totalPages || 1);
        setCoins(data.coins || []);
        setTimeframes(data.timeframes || []);
      }
    } catch {
      // auth error handled by PasswordGate
    } finally {
      isFetchingRef.current = false;
      if (!silent) setLoading(false);
    }
  }, [authFetch, page, filters, sortBy, sortDir, view]);

  useEffect(() => {
    fetchData();
    fetchMarket();
  }, [fetchData, fetchMarket]);

  useEffect(() => {
    const iv = setInterval(() => {
      if (!isFetchingRef.current) fetchData(true);
    }, 15000);
    return () => clearInterval(iv);
  }, [fetchData]);

  useEffect(() => {
    const iv = setInterval(() => { fetchMarket(); }, 60000);
    return () => clearInterval(iv);
  }, [fetchMarket]);

  const handleFilterChange = (key, value) => {
    setFilters((prev) => ({ ...prev, [key]: value }));
    setPage(1);
  };

  const handleSort = (field) => {
    if (sortBy === field) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortBy(field);
      setSortDir("desc");
    }
    setPage(1);
  };

  const toggleColumn = (key) => {
    setHiddenColumns((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const show = (key) => !hiddenColumns.has(key);

  const filterConfig = useMemo(
    () => {
      if (view === "bots") return [];
      const base = [
        { type: "select", key: "coin", placeholder: "All Coins", options: coins },
        { type: "select", key: "timeframe", placeholder: "All TFs", options: timeframes },
        { type: "select", key: "signal", placeholder: "All Signals", options: ["LONG", "SHORT"] },
        { type: "select", key: "regime", placeholder: "All Regimes", options: ["TRENDING", "RANGING"] },
      ];
      if (view === "tracker") {
        base.push({ type: "select", key: "signalType", placeholder: "All Types", options: ["TRENDING", "VOL_WINDOW"] });
      }
      if (view === "trades") {
        base.push({ type: "select", key: "status", placeholder: "All Status", options: ["open", "closed"] });
      }
      return base;
    },
    [coins, timeframes, view]
  );

  const BOTS_COLUMNS = ["wallet", "bot_score", "trades_day", "win_rate", "total_pnl", "avg_size", "pattern", "last_active"];
  const visibleCount = view === "bots"
    ? BOTS_COLUMNS.length
    : ALL_COLUMNS.filter(
        (c) => show(c.key) &&
          (c.key !== "status" || view === "trades") &&
          (c.key !== "type" || view !== "trades") &&
          ((c.key !== "pnl" && c.key !== "peak_pnl" && c.key !== "highest") || view === "trades")
      ).length;

  const handleViewChange = (v) => {
    setView(v);
    setPage(1);
  };

  return (
    <div className="min-w-0">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-4 sm:mb-6">
        <h1 className="text-xl sm:text-2xl font-bold text-white">
          <span className="text-[#ff1a1a]">Hyperliquid</span> — Gold & Silver
        </h1>
        <div className="flex rounded-lg border border-white/15 p-0.5 bg-white/[0.03]">
          {[
            { key: "tracker", label: "Signals" },
            { key: "trades", label: "Trades" },
            { key: "bots", label: "ZEC Bots" },
          ].map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => handleViewChange(tab.key)}
              className={`px-4 py-2 text-sm font-medium rounded-md transition ${
                view === tab.key
                  ? "bg-white/[0.08] text-[#ff1a1a] border border-white/20"
                  : "text-white/60 hover:text-white"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <GlobalMacroBar />
      <MarketContextBar coins={marketData} loading={loading} />

      <FilterBar
        filters={filterConfig}
        values={filters}
        onChange={handleFilterChange}
        total={total}
        columns={ALL_COLUMNS}
        hiddenColumns={hiddenColumns}
        onToggleColumn={toggleColumn}
      />

      <div className="overflow-x-auto -mx-4 sm:mx-0 rounded-none sm:rounded-xl border-y sm:border border-white/10">
        <table className="w-full text-xs sm:text-sm">
          <thead className="bg-[var(--bg-card)] text-white/60 text-left">
            {view === "bots" ? (
              <tr>
                <th className="px-4 py-3">Wallet</th>
                <SortHeader label="Bot Score" field="bot_score" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />
                <SortHeader label="Trades/Day" field="trades_per_day" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />
                <SortHeader label="Win Rate" field="win_rate" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />
                <SortHeader label="Total PnL" field="total_pnl" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />
                <th className="px-4 py-3">Avg Size</th>
                <th className="px-4 py-3">Pattern</th>
                <SortHeader label="Last Active" field="last_seen" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />
              </tr>
            ) : (
              <tr>
                {show("coin") && <th className="px-4 py-3">Coin</th>}
                {show("tf") && <th className="px-4 py-3">TF</th>}
                {show("type") && view !== "trades" && <th className="px-4 py-3">Type</th>}
                {show("signal") && <th className="px-4 py-3">Signal</th>}
                {show("strength") && <SortHeader label="Strength" field="strength" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
                {show("regime") && <th className="px-4 py-3">Regime</th>}
                {show("entry") && <SortHeader label="Entry $" field="close" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
                {show("sl") && <th className="px-4 py-3">SL</th>}
                {show("tp") && <th className="px-4 py-3">TP</th>}
                {show("highest") && view === "trades" && <th className="px-4 py-3">Highest $</th>}
                {show("pnl") && view === "trades" && <th className="px-4 py-3">PnL</th>}
                {show("live_pnl") && <th className="px-4 py-3">Live PnL</th>}
                {show("peak_pnl") && view === "trades" && <th className="px-4 py-3">Peak PnL</th>}
                {show("adx") && <SortHeader label="ADX" field="adx" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
                {show("rsi") && <SortHeader label="RSI" field="rsi" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
                {show("vwap") && <SortHeader label="VWAP" field="vwap" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
                {show("oi_trend") && <th className="px-4 py-3">OI Trend</th>}
                {show("fg_avg") && <th className="px-4 py-3">F&G 7d</th>}
                {show("mkt_adj") && <th className="px-4 py-3">Mkt Adj</th>}
                {show("time") && <SortHeader label="Time" field="time" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
                {show("status") && view === "trades" && <th className="px-4 py-3">Status</th>}
              </tr>
            )}
          </thead>
          <tbody className="divide-y divide-white/5">
            {loading ? (
              <tr>
                <td colSpan={visibleCount} className="px-4 py-12 text-center text-white/50">
                  <div className="flex items-center justify-center gap-2">
                    <div className="w-4 h-4 border-2 border-white/30 border-t-[#ff1a1a] rounded-full animate-spin" />
                    Loading...
                  </div>
                </td>
              </tr>
            ) : view === "bots" ? (
              bots.length === 0 ? (
                <tr>
                  <td colSpan={visibleCount} className="px-4 py-12 text-center text-white/50">
                    No bots found
                  </td>
                </tr>
              ) : (
                bots.map((b) => (
                  <tr key={b._id} className="hover:bg-white/[0.03] even:bg-[var(--bg-secondary)]">
                    <td className="px-4 py-3 text-[#ff1a1a] font-mono text-xs">{b.wallet.slice(0, 6)}...{b.wallet.slice(-4)}</td>
                    <td className="px-4 py-3 font-mono">
                      <span className={b.bot_score >= 70 ? "text-[#ff1a1a]" : b.bot_score >= 40 ? "text-amber-400" : "text-white/50"}>
                        {b.bot_score?.toFixed(1)}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs">{b.trades_per_day?.toFixed(1)}</td>
                    <td className="px-4 py-3 font-mono text-xs">{(b.win_rate * 100).toFixed(1)}%</td>
                    <td className={`px-4 py-3 font-mono text-xs ${b.total_pnl >= 0 ? "text-emerald-400" : "text-red-400"}`}>
                      ${b.total_pnl?.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs">{b.avg_trade_size?.toFixed(2)}</td>
                    <td className="px-4 py-3">
                      <span className="px-2 py-0.5 bg-white/[0.04] border border-white/10 rounded text-xs text-[#ff1a1a]">
                        {b.pattern_type}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-white/60 text-xs whitespace-nowrap">{formatTime(new Date(b.last_seen).getTime())}</td>
                  </tr>
                ))
              )
            ) : signals.length === 0 ? (
              <tr>
                <td colSpan={visibleCount} className="px-4 py-12 text-center text-white/50">
                  No signals found
                </td>
              </tr>
            ) : (
              signals.map((s) => {
                const isOpen = s.exit_price == null;
                const rsiVal = s.rsi;
                const rsiColor =
                  rsiVal != null
                    ? rsiVal >= 65
                      ? "text-red-400"
                      : rsiVal <= 35
                        ? "text-emerald-400"
                        : "text-white/80"
                    : "text-white/50";
                const oiArrow = s.oi_trend === "rising" ? "↑" : s.oi_trend === "falling" ? "↓" : "→";
                const oiCls = s.oi_trend === "rising" ? "text-emerald-400" : s.oi_trend === "falling" ? "text-red-400" : "text-white/60";
                const fgAvgVal = s.fg_avg_7d;
                const fgAvgColor = fgAvgVal == null ? "text-white/50" : fgAvgVal < 20 || fgAvgVal > 80 ? "text-red-400" : fgAvgVal < 40 || fgAvgVal > 60 ? "text-amber-400" : "text-white/80";
                return (
                  <tr key={s._id} className="hover:bg-white/[0.03] even:bg-[var(--bg-secondary)]">
                    {show("coin") && (
                      <td className="px-4 py-3 font-bold text-[#ff1a1a]">
                        {s.coin === "flx:GOLD" ? "Gold" : s.coin === "flx:SILVER" ? "Silver" : s.coin}
                      </td>
                    )}
                    {show("tf") && (
                      <td className="px-4 py-3">
                        <span className="px-2 py-0.5 bg-white/[0.04] border border-white/10 rounded text-xs text-[#ff1a1a]">{s.timeframe}</span>
                      </td>
                    )}
                    {show("type") && view !== "trades" && (
                      <td className="px-4 py-3">
                        <SignalBadge value={s.signal_type || "TRENDING"} size="small" />
                      </td>
                    )}
                    {show("signal") && (
                      <td className="px-4 py-3"><SignalBadge value={s.signal} /></td>
                    )}
                    {show("strength") && (
                      <td className="px-4 py-3 font-mono">
                        {(s.strength != null && s.strength > 0) ? (
                          <span className={s.strength >= 70 ? "text-[#ff1a1a]" : s.strength >= 40 ? "text-amber-400" : "text-white/50"}>
                            {s.strength}
                          </span>
                        ) : "\u2014"}
                      </td>
                    )}
                    {show("regime") && <td className="px-4 py-3 text-xs text-white/50">{s.regime}</td>}
                    {show("entry") && <td className="px-4 py-3 font-mono">{formatPrice(s.close)}</td>}
                    {show("sl") && <td className="px-4 py-3 font-mono text-red-400 text-xs">{s.stop_loss != null ? formatPrice(s.stop_loss) : "\u2014"}</td>}
                    {show("tp") && <td className="px-4 py-3 font-mono text-emerald-400 text-xs">{s.take_profit != null ? formatPrice(s.take_profit) : "\u2014"}</td>}
                    {show("highest") && view === "trades" && (
                      <td className="px-4 py-3 font-mono text-xs text-white/80">{s.highest_price != null ? formatPrice(s.highest_price) : "\u2014"}</td>
                    )}
                    {show("pnl") && view === "trades" && (() => {
                      const pnlVal = !isOpen
                        ? s.pnl
                        : (s.size != null && s.entry_price != null)
                          ? (s.signal === "LONG"
                            ? ((s.current_price ?? s.entry_price) - s.entry_price) * s.size
                            : (s.entry_price - (s.current_price ?? s.entry_price)) * s.size)
                          : null;
                      const pnlColor = pnlVal != null ? (pnlVal >= 0 ? "text-emerald-400" : "text-red-400") : "text-white/50";
                      return <td className={`px-4 py-3 font-mono text-xs ${pnlColor}`}>{formatPnl(pnlVal, s.entry_price, s.size)}</td>;
                    })()}
                    {show("live_pnl") && (() => {
                      const livePrice = livePrices?.[s.coin]?.price;
                      const entryPx = s.entry_price ?? s.close;
                      let display = "\u2014";
                      let colorCls = "text-white/50";
                      if (!isOpen && s.pnl != null) {
                        display = formatPnl(s.pnl, entryPx, s.size);
                        colorCls = s.pnl >= 0 ? "text-emerald-400" : "text-red-400";
                      } else if (livePrice != null && entryPx != null) {
                        const dir = s.signal === "LONG" ? 1 : -1;
                        const pct = dir * (livePrice - entryPx) / entryPx * 100;
                        if (s.size != null) {
                          const dollarPnl = dir * (livePrice - entryPx) * s.size;
                          display = formatPnl(dollarPnl, entryPx, s.size);
                          colorCls = dollarPnl >= 0 ? "text-emerald-400" : "text-red-400";
                        } else {
                          display = `${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%`;
                          colorCls = pct >= 0 ? "text-emerald-400" : "text-red-400";
                        }
                      }
                      return <td className={`px-4 py-3 font-mono text-xs ${colorCls}`}>{display}</td>;
                    })()}
                    {show("peak_pnl") && view === "trades" && (() => {
                      const h = s.highest_price ?? s.entry_price;
                      const peakVal = (s.size != null && s.entry_price != null && h != null)
                        ? (s.signal === "LONG"
                          ? (h - s.entry_price) * s.size
                          : (s.entry_price - h) * s.size)
                        : null;
                      const peakColor = peakVal != null ? (peakVal >= 0 ? "text-emerald-400" : "text-red-400") : "text-white/50";
                      return <td className={`px-4 py-3 font-mono text-xs ${peakColor}`}>{formatPnl(peakVal, s.entry_price, s.size)}</td>;
                    })()}
                    {show("adx") && <td className="px-4 py-3 font-mono text-xs">{(s.adx != null && !Number.isNaN(s.adx)) ? s.adx.toFixed(1) : "\u2014"}</td>}
                    {show("rsi") && <td className={`px-4 py-3 font-mono text-xs ${rsiColor}`}>{(rsiVal != null && !Number.isNaN(rsiVal)) ? rsiVal.toFixed(1) : "\u2014"}</td>}
                    {show("vwap") && <td className="px-4 py-3 font-mono text-xs text-white/80">{s.vwap != null ? formatPrice(s.vwap) : "\u2014"}</td>}
                    {show("oi_trend") && <td className={`px-4 py-3 text-xs ${oiCls}`}>{s.oi_trend ? `${oiArrow} ${s.oi_trend}` : "\u2014"}{s.oi_change_8h_pct != null ? <span className="ml-1 text-white/50">({s.oi_change_8h_pct > 0 ? "+" : ""}{s.oi_change_8h_pct.toFixed(1)}%)</span> : null}</td>}
                    {show("fg_avg") && <td className={`px-4 py-3 font-mono text-xs ${fgAvgColor}`}>{fgAvgVal != null ? fgAvgVal : "\u2014"}</td>}
                    {show("mkt_adj") && <td className="px-4 py-3 font-mono text-xs text-white/80">{s.market_strength_adj != null ? s.market_strength_adj.toFixed(2) : "\u2014"}</td>}
                    {show("time") && <td className="px-4 py-3 text-white/60 text-xs whitespace-nowrap">{formatTime(s.time)}</td>}
                    {show("status") && view === "trades" && (
                      <td className="px-4 py-3"><SignalBadge value={isOpen ? "Open" : "Closed"} /></td>
                    )}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      <Pagination page={page} totalPages={totalPages} onPageChange={setPage} />
    </div>
  );
}
