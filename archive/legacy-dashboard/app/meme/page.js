"use client";

import { useState, useEffect, useCallback, useMemo } from "react";
import { useAuth } from "../components/PasswordGate";
import FilterBar from "../components/FilterBar";
import SignalBadge from "../components/SignalBadge";
import SortHeader from "../components/SortHeader";
import Pagination from "../components/Pagination";
import { formatPrice, formatUsd, formatTime } from "@/lib/format";

function pctChange(from, to) {
  if (!from || !to) return null;
  return ((to - from) / from) * 100;
}

// Columns that are computed client-side (not in DB)
const CLIENT_SORT_FIELDS = new Set(["peakGain", "exitPnl"]);

const ALL_COLUMNS = [
  { key: "token", label: "Token" },
  { key: "network", label: "Network" },
  { key: "entry", label: "Entry Price" },
  { key: "highest", label: "Highest Price" },
  { key: "exitPrice", label: "Exit Price" },
  { key: "peakGain", label: "Peak Gain", sortable: true, field: "peakGain" },
  { key: "exitPnl", label: "Exit P&L", sortable: true, field: "exitPnl" },
  { key: "marketCap", label: "Market Cap", sortable: true, field: "market_cap" },
  { key: "liquidity", label: "Liquidity", sortable: true, field: "liquidity" },
  { key: "volume", label: "Vol 24h", sortable: true, field: "volume_24h" },
  { key: "age", label: "Age", sortable: true, field: "age_hours" },
  { key: "time", label: "Time", sortable: true, field: "time" },
  { key: "status", label: "Status" },
  { key: "reason", label: "Reason" },
];

export default function MemePage() {
  const { authFetch } = useAuth();
  const [signals, setSignals] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [hiddenColumns, setHiddenColumns] = useState(new Set());

  const [filters, setFilters] = useState({
    q: "",
    network: "",
    status: "",
    limit: 20,
  });

  const [sortBy, setSortBy] = useState("time");
  const [sortDir, setSortDir] = useState("desc");
  const [networks, setNetworks] = useState([]);

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({
        page: String(page),
        limit: String(filters.limit),
      });
      // Only pass server-side sorts to API
      if (!CLIENT_SORT_FIELDS.has(sortBy)) {
        params.set("sortBy", sortBy);
        params.set("sortDir", sortDir);
      }
      if (filters.q) params.set("q", filters.q);
      if (filters.network) params.set("network", filters.network);
      if (filters.status) params.set("status", filters.status);

      const res = await authFetch(`/api/meme/signals?${params}`);
      const data = await res.json();
      setSignals(data.signals || []);
      setTotal(data.total || 0);
      setTotalPages(data.totalPages || 1);
      setNetworks(data.networks || []);
    } catch {
      // auth error handled
    } finally {
      setLoading(false);
    }
  }, [authFetch, page, filters, sortBy, sortDir]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  // Client-side sort for computed columns
  const sortedSignals = useMemo(() => {
    if (!CLIENT_SORT_FIELDS.has(sortBy)) return signals;

    return [...signals].sort((a, b) => {
      let aVal, bVal;
      if (sortBy === "peakGain") {
        aVal = pctChange(a.price_at_entry, a.highest_high_since_entry) ?? -Infinity;
        bVal = pctChange(b.price_at_entry, b.highest_high_since_entry) ?? -Infinity;
      } else if (sortBy === "exitPnl") {
        aVal = a.closed_at_price ? (pctChange(a.price_at_entry, a.closed_at_price) ?? -Infinity) : -Infinity;
        bVal = b.closed_at_price ? (pctChange(b.price_at_entry, b.closed_at_price) ?? -Infinity) : -Infinity;
      }
      return sortDir === "asc" ? aVal - bVal : bVal - aVal;
    });
  }, [signals, sortBy, sortDir]);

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
    () => [
      { type: "search", key: "q", placeholder: "Search token..." },
      { type: "select", key: "network", placeholder: "All Networks", options: networks },
      { type: "select", key: "status", placeholder: "All Status", options: ["active", "closed"] },
    ],
    [networks]
  );

  const visibleCount = ALL_COLUMNS.filter((c) => show(c.key)).length;

  function GainCell({ value }) {
    if (value == null) return <span className="text-white/50">{"\u2014"}</span>;
    const color = value >= 0 ? "text-emerald-400" : "text-red-400";
    return <span className={`font-medium ${color}`}>{value >= 0 ? "+" : ""}{value.toFixed(2)}%</span>;
  }

  return (
    <div className="min-w-0">
      <h1 className="text-xl sm:text-2xl font-bold mb-4 sm:mb-6 text-white">Meme Coins</h1>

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
            <tr>
              {show("token") && <th className="px-3 sm:px-4 py-2 sm:py-3">Token</th>}
              {show("network") && <th className="px-3 sm:px-4 py-2 sm:py-3">Network</th>}
              {show("entry") && <th className="px-3 sm:px-4 py-2 sm:py-3">Entry</th>}
              {show("highest") && <th className="px-3 sm:px-4 py-2 sm:py-3">Highest</th>}
              {show("exitPrice") && <th className="px-3 sm:px-4 py-2 sm:py-3">Exit</th>}
              {show("peakGain") && <SortHeader label="Peak" field="peakGain" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
              {show("exitPnl") && <SortHeader label="Exit P&L" field="exitPnl" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
              {show("marketCap") && <SortHeader label="Mkt Cap" field="market_cap" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
              {show("liquidity") && <SortHeader label="Liq" field="liquidity" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
              {show("volume") && <SortHeader label="Vol 24h" field="volume_24h" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
              {show("age") && <SortHeader label="Age" field="age_hours" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
              {show("time") && <SortHeader label="Time" field="time" sortBy={sortBy} sortDir={sortDir} onSort={handleSort} />}
              {show("status") && <th className="px-3 sm:px-4 py-2 sm:py-3">Status</th>}
              {show("reason") && <th className="px-3 sm:px-4 py-2 sm:py-3">Reason</th>}
            </tr>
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
            ) : sortedSignals.length === 0 ? (
              <tr>
                <td colSpan={visibleCount} className="px-4 py-12 text-center text-white/50">
                  No signals found
                </td>
              </tr>
            ) : (
              sortedSignals.map((s) => {
                const isOpen = !s.closed_at_time;
                const peakGain = pctChange(s.price_at_entry, s.highest_high_since_entry);
                const exitPnl = s.closed_at_price ? pctChange(s.price_at_entry, s.closed_at_price) : null;
                const ageStr =
                  s.age_hours != null
                    ? s.age_hours >= 24
                      ? `${(s.age_hours / 24).toFixed(1)}d`
                      : `${s.age_hours.toFixed(1)}h`
                    : "\u2014";

                return (
                  <tr key={s._id} className="hover:bg-white/[0.03] even:bg-[var(--bg-secondary)]">
                    {show("token") && (
                      <td className="px-3 sm:px-4 py-2 sm:py-3">
                        {s.pool_address ? (
                          <a
                            href={`https://www.geckoterminal.com/${s.network}/pools/${s.pool_address}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-[#ff1a1a] hover:text-[#ff1a1a]/80 hover:underline font-medium"
                          >
                            {s.token_name || "Unknown"}
                          </a>
                        ) : (
                          <span className="font-medium text-[#ff1a1a]">{s.token_name || "Unknown"}</span>
                        )}
                      </td>
                    )}
                    {show("network") && <td className="px-3 sm:px-4 py-2 sm:py-3 text-white/50">{s.network}</td>}
                    {show("entry") && <td className="px-3 sm:px-4 py-2 sm:py-3 font-mono">{formatPrice(s.price_at_entry)}</td>}
                    {show("highest") && (
                      <td className="px-3 sm:px-4 py-2 sm:py-3 font-mono text-emerald-400">
                        {formatPrice(s.highest_high_since_entry)}
                      </td>
                    )}
                    {show("exitPrice") && (
                      <td className="px-3 sm:px-4 py-2 sm:py-3 font-mono">
                        {s.closed_at_price ? formatPrice(s.closed_at_price) : "\u2014"}
                      </td>
                    )}
                    {show("peakGain") && <td className="px-3 sm:px-4 py-2 sm:py-3"><GainCell value={peakGain} /></td>}
                    {show("exitPnl") && (
                      <td className="px-3 sm:px-4 py-2 sm:py-3">
                        {isOpen ? <span className="text-white/50">{"\u2014"}</span> : <GainCell value={exitPnl} />}
                      </td>
                    )}
                    {show("marketCap") && <td className="px-3 sm:px-4 py-2 sm:py-3 text-white/60">{formatUsd(s.market_cap)}</td>}
                    {show("liquidity") && <td className="px-3 sm:px-4 py-2 sm:py-3 text-white/60">{formatUsd(s.liquidity)}</td>}
                    {show("volume") && <td className="px-3 sm:px-4 py-2 sm:py-3 text-white/60">{formatUsd(s.volume_24h)}</td>}
                    {show("age") && <td className="px-3 sm:px-4 py-2 sm:py-3 text-white/60">{ageStr}</td>}
                    {show("time") && <td className="px-3 sm:px-4 py-2 sm:py-3 text-white/60 whitespace-nowrap">{formatTime(s.time)}</td>}
                    {show("status") && <td className="px-3 sm:px-4 py-2 sm:py-3"><SignalBadge value={isOpen ? "Active" : "Closed"} /></td>}
                    {show("reason") && <td className="px-3 sm:px-4 py-2 sm:py-3 text-white/50 max-w-[150px] truncate">{s.signal_reason || "\u2014"}</td>}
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
