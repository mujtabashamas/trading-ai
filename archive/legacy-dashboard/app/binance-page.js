"use client";

import { useState, useEffect, useCallback, useMemo, useRef } from "react";
import { useAuth } from "../components/PasswordGate";
import FilterBar from "../components/FilterBar";
import SignalBadge from "../components/SignalBadge";
import SortHeader from "../components/SortHeader";
import Pagination from "../components/Pagination";
import MarketContextBar from "../components/MarketContextBar";
import GlobalMacroBar from "../components/GlobalMacroBar";
import LiquidationsWidget from "../components/LiquidationsWidget";
import { formatPrice, formatTime, formatPnl } from "@/lib/format";
import { useLivePrices } from "@/app/contexts/LivePricesContext";

function TooltipTh({ label, tooltip, className = "px-4 py-3" }) {
  return (
    <th className={className} title={tooltip}>
      <span className="flex items-center gap-1">
        {label}
        <span className="text-white/40 text-[9px]">ⓘ</span>
      </span>
    </th>
  );
}

const COLUMN_TOOLTIPS = {
  strength: "Signal confidence score (0-100). Red ≥70 = strong, amber ≥40 = moderate. Higher = more indicator agreement.",
  regime: "Market regime detected by ADX. TRENDING = directional move, RANGING = sideways, VOLATILE = spike/breakdown.",
  adx: "Average Directional Index (0-100). >35 = strong trend, <25 = ranging. Used for regime classification.",
  rsi: "Relative Strength Index (0-100). >65 = overbought (short bias), <35 = oversold (long bias). Standard 14-period.",
  vwap: "Volume Weighted Average Price. Price above VWAP = bullish bias; below = bearish. Resets daily.",
  oi_trend: "Open Interest trend over 8h. Rising OI + price up = real buying. Falling OI = position unwinding.",
  fg_avg: "Fear & Greed Index 7-day average (0-100). <25 = extreme fear (buy signal), >75 = extreme greed (sell signal).",
  mkt_adj: "Market context strength adjustment applied to this signal. Positive = market confirmed direction, negative = market warned against.",
  type: "Signal strategy. TRENDING = EMA cross, EXHAUSTION = reversal/mean-reversion, VOL_WINDOW = short-TF volatility spike.",
};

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
  { key: "alerts", label: "Alerts" },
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

export default function BinancePage() {
  const { authFetch } = useAuth();
  const { prices: livePrices } = useLivePrices();
  const [signals, setSignals] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [hiddenColumns, setHiddenColumns] = useState(DEFAULT_HIDDEN);
  const [marketData, setMarketData] = useState({});

  const [view, setView] = useState("tracker");
  const [filters, setFilters] = useState({
    q: "", coin: "", timeframe: "", signal: "", regime: "",
    signalType: "", status: "", alertType: "", limit: 20,
  });
  const [sortBy, setSortBy] = useState("time");
  const [sortDir, setSortDir] = useState("desc");
  const [coins, setCoins] = useState([]);
  const [timeframes, setTimeframes] = useState([]);
  const [alertTypes, setAlertTypes] = useState([]);
  const isFetchingRef = useRef(false);
  const [alerts, setAlerts] = useState([]);
  const [alertsTotal, setAlertsTotal] = useState(0);
  const [alertCoins, setAlertCoins] = useState([]);

  const fetchMarket = useCallback(async () => {
    try {
      const res = await authFetch("/api/binance/market");
      const data = await res.json();
      if (data.coins) setMarketData(data.coins);
    } catch { /* ignore */ }
  }, [authFetch]);

  const fetchData = useCallback(async (silent = false) => {
    if (isFetchingRef.current) return;
    isFetchingRef.current = true;
    if (!silent) setLoading(true);
    try {
      if (view === "alerts") {
        const params = new URLSearchParams({ limit: "50" });
        if (filters.coin) params.set("coin", filters.coin);
        if (filters.alertType) params.set("alertType", filters.alertType);
        const res = await authFetch(`/api/binance/alerts?${params}`);
        const data = await res.json();
        setAlerts(data.alerts || []);
        setAlertsTotal(data.total || 0);
        setAlertCoins(data.coins || []);
        setAlertTypes(data.alertTypes || []);
      } else {
        const params = new URLSearchParams({ page: String(page), limit: String(filters.limit), sortBy, sortDir });
        if (filters.q) params.set("q", filters.q);
        if (filters.coin) params.set("coin", filters.coin);
        if (filters.timeframe) params.set("timeframe", filters.timeframe);
        if (filters.signal) params.set("signal", filters.signal);
        if (filters.regime) params.set("regime", filters.regime);
        if (filters.signalType) params.set("signalType", filters.signalType);
        if (filters.status) params.set("status", filters.status);
        params.set("view", view);
        const res = await authFetch(`/api/binance/signals?${params}`);
        const data = await res.json();
        setSignals(data.signals || []);
        setTotal(data.total || 0);
        setTotalPages(data.totalPages || 1);
        setCoins(data.coins || []);
        setTimeframes(data.timeframes || []);
      }
    } catch { /* auth error handled by PasswordGate */ }
    finally { isFetchingRef.current = false; if (!silent) setLoading(false); }
  }, [authFetch, page, filters, sortBy, sortDir, view]);

  useEffect(() => { fetchData(); fetchMarket(); }, [fetchData, fetchMarket]);
  useEffect(() => {
    const iv = setInterval(() => { if (!isFetchingRef.current) fetchData(true); }, 15000);
    return () => clearInterval(iv);
  }, [fetchData]);
  useEffect(() => {
    const iv = setInterval(() => { fetchMarket(); }, 60000);
    return () => clearInterval(iv);
  }, [fetchMarket]);

  const handleFilterChange = (key, value) => { setFilters((prev) => ({ ...prev, [key]: value })); setPage(1); };
  const handleSort = (field) => {
    if (sortBy === field) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else { setSortBy(field); setSortDir("desc"); }
    setPage(1);
  };
  const toggleColumn = (key) => setHiddenColumns((prev) => { const next = new Set(prev); if (next.has(key)) next.delete(key); else next.add(key); return next; });
  const show = (key) => !hiddenColumns.has(key);

  const filterConfig = useMemo(() => {
    if (view === "alerts") return [
      { type: "select", key: "coin", placeholder: "All Coins", options: alertCoins },
      { type: "select", key: "alertType", placeholder: "All Types", options: alertTypes },
    ];
    const base = [
      { type: "search", key: "q", placeholder: "Search coin..." },
      { type: "select", key: "coin", placeholder: "All Coins", options: coins },
      { type: "select", key: "timeframe", placeholder: "All TFs", options: timeframes },
      { type: "select", key: "signal", placeholder: "All Signals", options: ["LONG", "SHORT"] },
      { type: "select", key: "regime", placeholder: "All Regimes", options: ["TRENDING", "RANGING", "VOLATILE"] },
    ];
    if (view === "tracker") base.push({ type: "select", key: "signalType", placeholder: "All Types", options: ["TRENDING", "EXHAUSTION", "VOL_WINDOW"] });
    if (view === "trades") base.push({ type: "select", key: "status", placeholder: "All Status", options: ["open", "closed"] });
    return base;
  }, [coins, timeframes, view, alertCoins, alertTypes]);

  const visibleCount = ALL_COLUMNS.filter(
    (c) => show(c.key) &&
      (c.key !== "status" || view === "trades") &&
      (c.key !== "alerts" || view === "trades") &&
      (c.key !== "type" || view !== "trades") &&
      ((c.key !== "pnl" && c.key !== "peak_pnl" && c.key !== "highest") || view === "trades")
  ).length;

  const handleViewChange = (v) => { setView(v); setPage(1); };

  const tfBadge = "px-2 py-0.5 bg-white/[0.04] border border-white/10 rounded text-xs text-[#ff1a1a]";

  return (
    <div className="min-w-0">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-4 sm:mb-6">
        <h1 className="text-xl sm:text-2xl font-bold text-white">Binance</h1>
        <div className="flex rounded-lg border border-white/15 p-0.5 bg-white/[0.03]">
          {[{ key: "tracker", label: "Signals" }, { key: "trades", label: "Trades" }, { key: "alerts", label: "Alerts" }].map((tab) => (
            <button key={tab.key} type="button" onClick={() => handleViewChange(tab.key)}
              className={`px-4 py-2 text-sm font-medium rounded-md transition ${view === tab.key ? "bg-white/[0.08] text-[#ff1a1a] border border-white/20" : "text-white/60 hover:text-white"}`}>
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <GlobalMacroBar />
      <MarketContextBar coins={marketData} loading={loading} />

      <FilterBar filters={filterConfig} values={filters} onChange={handleFilterChange}
        total={view === "alerts" ? alertsTotal : total}
        columns={view === "alerts" ? [] : ALL_COLUMNS} hiddenColumns={hiddenColumns} onToggleColumn={toggleColumn} />

      {view === "alerts" ? (
        <div className="overflow-x-auto -mx-4 sm:mx-0 rounded-none sm:rounded-xl border-y sm:border border-white/10">
          <table className="w-full text-xs sm:text-sm">
            <thead className="bg-[var(--bg-card)] text-white/60 text-left">
              <tr>
                <th className="px-4 py-3">Time</th><th className="px-4 py-3">Coin</th>
                <th className="px-4 py-3">TF</th><th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Level</th><th className="px-4 py-3">Direction</th>
                <th className="px-4 py-3">Message</th><th className="px-4 py-3">Price</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr><td colSpan={8} className="px-4 py-12 text-center text-white/50">
                  <div className="flex items-center justify-center gap-2">
                    <div className="w-4 h-4 border-2 border-white/30 border-t-[#ff1a1a] rounded-full animate-spin" />Loading...
                  </div>
                </td></tr>
              ) : alerts.length === 0 ? (
                <tr><td colSpan={8} className="px-4 py-12 text-center text-white/50">No alerts found</td></tr>
              ) : alerts.map((a) => (
                <tr key={a._id} className="hover:bg-white/[0.03] even:bg-[var(--bg-secondary)]">
                  <td className="px-4 py-3 text-white/60 text-xs whitespace-nowrap">{formatTime(a.time)}</td>
                  <td className="px-4 py-3 font-bold text-amber-300">{a.coin}</td>
                  <td className="px-4 py-3"><span className={tfBadge}>{a.timeframe}</span></td>
                  <td className="px-4 py-3"><SignalBadge value={a.alert_type} /></td>
                  <td className="px-4 py-3"><SignalBadge value={a.level} /></td>
                  <td className="px-4 py-3">{a.direction ? <SignalBadge value={a.direction} /> : "\u2014"}</td>
                  <td className="px-4 py-3 text-white/80 max-w-xs truncate">{a.message}</td>
                  <td className="px-4 py-3 font-mono text-xs">{a.close_price != null ? formatPrice(a.close_price) : "\u2014"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <>
          <div className="overflow-x-auto -mx-4 sm:mx-0 rounded-none sm:rounded-xl border-y sm:border border-white/10">
            <table className="w-full text-xs sm:text-sm">
              <thead className="bg-[var(--bg-card)] text-white/60 text-left">
                <tr>
                  {show("coin") && <th className="px-4 py-3">Coin</th>}
                  {show("tf") && <th className="px-4 py-3">TF</th>}
                  {show("type") && view !== "trades" && <TooltipTh label="Type" tooltip={COLUMN_TOOLTIPS.type} />}
                  {show("signal") && <th className="px-4 py-3">Signal</th>}
                  {show("strength") && <SortHeader label="Strength" field="strength" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} tooltip={COLUMN_TOOLTIPS.strength} />}
                  {show("regime") && <TooltipTh label="Regime" tooltip={COLUMN_TOOLTIPS.regime} />}
                  {show("entry") && <SortHeader label="Entry $" field="close" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
                  {show("sl") && <th className="px-4 py-3">SL</th>}
                  {show("tp") && <th className="px-4 py-3">TP</th>}
                  {show("highest") && view === "trades" && <th className="px-4 py-3">Highest $</th>}
                  {show("pnl") && view === "trades" && <th className="px-4 py-3">PnL</th>}
                  {show("live_pnl") && <th className="px-4 py-3">Live PnL</th>}
                  {show("peak_pnl") && view === "trades" && <th className="px-4 py-3">Peak PnL</th>}
                  {show("alerts") && view === "trades" && <th className="px-4 py-3">Alerts</th>}
                  {show("adx") && <SortHeader label="ADX" field="adx" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} tooltip={COLUMN_TOOLTIPS.adx} />}
                  {show("rsi") && <SortHeader label="RSI" field="rsi" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} tooltip={COLUMN_TOOLTIPS.rsi} />}
                  {show("vwap") && <SortHeader label="VWAP" field="vwap" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} tooltip={COLUMN_TOOLTIPS.vwap} />}
                  {show("oi_trend") && <TooltipTh label="OI Trend" tooltip={COLUMN_TOOLTIPS.oi_trend} />}
                  {show("fg_avg") && <TooltipTh label="F&G 7d" tooltip={COLUMN_TOOLTIPS.fg_avg} />}
                  {show("mkt_adj") && <TooltipTh label="Mkt Adj" tooltip={COLUMN_TOOLTIPS.mkt_adj} />}
                  {show("time") && <SortHeader label="Time" field="time" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
                  {show("status") && view === "trades" && <th className="px-4 py-3">Status</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr><td colSpan={visibleCount} className="px-4 py-12 text-center text-white/50">
                    <div className="flex items-center justify-center gap-2">
                      <div className="w-4 h-4 border-2 border-white/30 border-t-[#ff1a1a] rounded-full animate-spin" />Loading...
                    </div>
                  </td></tr>
                ) : signals.length === 0 ? (
                  <tr><td colSpan={visibleCount} className="px-4 py-12 text-center text-white/50">No signals found</td></tr>
                ) : signals.map((s) => {
                  const isOpen = s.exit_price == null;
                  const rsiVal = s.rsi;
                  const rsiColor = rsiVal != null ? (rsiVal >= 65 ? "text-red-400" : rsiVal <= 35 ? "text-emerald-400" : "text-white/80") : "text-white/50";
                  const oiArrow = s.oi_trend === "rising" ? "↑" : s.oi_trend === "falling" ? "↓" : "→";
                  const oiCls = s.oi_trend === "rising" ? "text-emerald-400" : s.oi_trend === "falling" ? "text-red-400" : "text-white/60";
                  const fgAvgVal = s.fg_avg_7d;
                  const fgAvgColor = fgAvgVal == null ? "text-white/50" : fgAvgVal < 20 || fgAvgVal > 80 ? "text-red-400" : fgAvgVal < 40 || fgAvgVal > 60 ? "text-amber-400" : "text-white/80";
                  return (
                    <tr key={s._id} className="hover:bg-white/[0.03] even:bg-[var(--bg-secondary)]">
                      {show("coin") && <td className="px-4 py-3 font-bold text-amber-300">{s.coin}</td>}
                      {show("tf") && <td className="px-4 py-3"><span className={tfBadge}>{s.timeframe}</span></td>}
                      {show("type") && view !== "trades" && <td className="px-4 py-3"><SignalBadge value={s.signal_type || "TRENDING"} size="small" /></td>}
                      {show("signal") && <td className="px-4 py-3"><span className="inline-flex items-center gap-1"><SignalBadge value={s.signal} />{s.late_entry && <SignalBadge value="LATE" size="small" />}</span></td>}
                      {show("strength") && <td className="px-4 py-3 font-mono">{(s.strength != null && s.strength > 0) ? (<span className={s.strength >= 70 ? "text-[#ff1a1a]" : s.strength >= 40 ? "text-amber-400" : "text-white/50"}>{s.strength}</span>) : "\u2014"}</td>}
                      {show("regime") && <td className="px-4 py-3 text-xs text-white/50">{s.regime}</td>}
                      {show("entry") && <td className="px-4 py-3 font-mono">{formatPrice(s.close)}</td>}
                      {show("sl") && <td className="px-4 py-3 font-mono text-red-400 text-xs">{s.stop_loss != null ? formatPrice(s.stop_loss) : "\u2014"}</td>}
                      {show("tp") && <td className="px-4 py-3 font-mono text-emerald-400 text-xs">{s.take_profit != null ? formatPrice(s.take_profit) : "\u2014"}</td>}
                      {show("highest") && view === "trades" && <td className="px-4 py-3 font-mono text-xs text-amber-400">{s.highest_price != null ? formatPrice(s.highest_price) : "\u2014"}</td>}
                      {show("pnl") && view === "trades" && (() => {
                        const pnlVal = !isOpen ? s.pnl : (s.size != null && s.entry_price != null) ? (s.signal === "LONG" ? ((s.current_price ?? s.entry_price) - s.entry_price) * s.size : (s.entry_price - (s.current_price ?? s.entry_price)) * s.size) : null;
                        return <td className={`px-4 py-3 font-mono text-xs ${pnlVal != null ? (pnlVal >= 0 ? "text-emerald-400" : "text-red-400") : "text-white/50"}`}>{formatPnl(pnlVal, s.entry_price, s.size)}</td>;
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
                        const peakVal = (s.size != null && s.entry_price != null && h != null) ? (s.signal === "LONG" ? (h - s.entry_price) * s.size : (s.entry_price - h) * s.size) : null;
                        return <td className={`px-4 py-3 font-mono text-xs ${peakVal != null ? (peakVal >= 0 ? "text-emerald-400" : "text-red-400") : "text-white/50"}`}>{formatPnl(peakVal, s.entry_price, s.size)}</td>;
                      })()}
                      {show("alerts") && view === "trades" && <td className="px-4 py-3"><span className="inline-flex items-center gap-1 flex-wrap">{s.caution_level && <SignalBadge value={s.caution_level} size="small" />}{s.trailing_active && <SignalBadge value="TRAILING" size="small" />}{s.late_entry && <SignalBadge value="LATE" size="small" />}{!s.caution_level && !s.trailing_active && !s.late_entry && "\u2014"}</span></td>}
                      {show("adx") && <td className="px-4 py-3 font-mono text-xs">{(s.adx != null && !Number.isNaN(s.adx)) ? s.adx.toFixed(1) : "\u2014"}</td>}
                      {show("rsi") && <td className={`px-4 py-3 font-mono text-xs ${rsiColor}`}>{(rsiVal != null && !Number.isNaN(rsiVal)) ? rsiVal.toFixed(1) : "\u2014"}</td>}
                      {show("vwap") && <td className="px-4 py-3 font-mono text-xs text-white/80">{s.vwap != null ? formatPrice(s.vwap) : "\u2014"}</td>}
                      {show("oi_trend") && <td className={`px-4 py-3 text-xs ${oiCls}`}>{s.oi_trend ? `${oiArrow} ${s.oi_trend}` : "\u2014"}{s.oi_change_8h_pct != null ? <span className="ml-1 text-white/50">({s.oi_change_8h_pct > 0 ? "+" : ""}{s.oi_change_8h_pct.toFixed(1)}%)</span> : null}</td>}
                      {show("fg_avg") && <td className={`px-4 py-3 font-mono text-xs ${fgAvgColor}`}>{fgAvgVal != null ? fgAvgVal : "\u2014"}</td>}
                      {show("mkt_adj") && <td className="px-4 py-3 font-mono text-xs text-white/80">{s.market_strength_adj != null ? s.market_strength_adj.toFixed(2) : "\u2014"}</td>}
                      {show("time") && <td className="px-4 py-3 text-white/60 text-xs whitespace-nowrap">{formatTime(s.time)}</td>}
                      {show("status") && view === "trades" && <td className="px-4 py-3"><SignalBadge value={isOpen ? "Open" : "Closed"} /></td>}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Pagination page={page} totalPages={totalPages} onPageChange={setPage} />
          <LiquidationsWidget />
        </>
      )}
    </div>
  );
}
