"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { useAuth } from "../components/PasswordGate";

const INTERVALS = ["1S", "5S", "15S", "1m", "5m", "15m", "1h", "4h", "1d"];

export default function TradingChart({ coin, interval: defaultInterval = "1h", trades = [], exchange = "binance" }) {
  const { authFetch } = useAuth();
  const containerRef = useRef(null);
  const widgetRef = useRef(null);
  const [interval, setInterval_] = useState(defaultInterval);
  const [ready, setReady] = useState(false);
  const scriptLoadedRef = useRef(false);
  const authFetchRef = useRef(authFetch);
  const tradesRef = useRef(trades);
  const bridgeReadyRef = useRef(false);
  const initialMt5RangeSetRef = useRef(false);

  useEffect(() => { authFetchRef.current = authFetch; }, [authFetch]);
  useEffect(() => { tradesRef.current = trades; }, [trades]);
  useEffect(() => { initialMt5RangeSetRef.current = false; }, [coin, exchange, interval]);

  const isGold = exchange === "gold";
  const isMt5 = isGold || exchange === "mt5";
  const klineEndpoint = isMt5 ? "/api/mt5/market" : "/api/binance/klines";
  const symbolSuffix = isMt5 ? "" : "/USDT";

  const getPriceScale = () => {
    if (isGold) return 100;
    return 10000;
  };
  const displayCoin = isGold ? "XAUUSD" : isMt5 ? "ZECUSD" : coin;

  const createDatafeed = useCallback(() => {
    bridgeReadyRef.current = false;
    return {
      onReady: (cb) => {
        setTimeout(() => cb({
          supported_resolutions: isMt5 ? ["1S", "5S", "15S", "1", "5", "15", "60", "240", "1D"] : ["1", "5", "15", "60", "240", "1D"],
          supports_marks: true,
          supports_time: false,
        }), 0);
      },
      getServerTime: (callback) => callback(Math.floor(Date.now() / 1000)),
      searchSymbols: () => {},
      resolveSymbol: (symbolName, onResolve) => {
        setTimeout(() => onResolve({
          name: `${displayCoin}${symbolSuffix}`,
          full_name: `${displayCoin}${symbolSuffix}`,
          description: isMt5 ? `Vantage Markets ${displayCoin} CFD · MT5 demo feed` : `${displayCoin} Binance USDⓈ-M perpetual`,
          type: isGold ? "commodity" : "crypto",
          // The library recognizes 24x7 as the continuous-session shorthand;
          // MT5 itself supplies no candles while these CFD/crypto markets are closed.
          session: "24x7",
          timezone: "Etc/UTC",
          ticker: isMt5 ? displayCoin : `${displayCoin}USDT`,
          minmov: 1,
          pricescale: getPriceScale(),
          has_intraday: true,
          has_daily: true,
          has_seconds: isMt5,
          seconds_multipliers: isMt5 ? ["1", "5", "15"] : [],
          supported_resolutions: isMt5 ? ["1S", "5S", "15S", "1", "5", "15", "60", "240", "1D"] : ["1", "5", "15", "60", "240", "1D"],
          volume_precision: 2,
          data_status: "streaming",
        }), 0);
      },
      getBars: async (symbolInfo, resolution, periodParams, onResult, onError) => {
        const { from, to, countBack } = periodParams;
        const intervalMap = { "1S": "1S", "5S": "5S", "15S": "15S", "1": "1m", "5": "5m", "15": "15m", "60": "1h", "240": "4h", "1D": "1d", "D": "1d" };
        const apiInterval = intervalMap[resolution] || "1h";
        try {
          const query = new URLSearchParams({
            coin: String(coin),
            interval: apiInterval,
            limit: String(isMt5 ? Math.min(5000, Math.max(500, Number(countBack) || 0)) : 500),
          });
          // The broker feed may have shorter retained history than TradingView's
          // requested window (especially after weekends). Give it the newest
          // available bars so the chart can anchor on the last MT5 candle.
          if (!isMt5) {
            query.set("from", String(Math.floor(from)));
            query.set("to", String(Math.ceil(to)));
          } else {
            query.set("from", String(Math.floor(from)));
            query.set("to", String(Math.ceil(to)));
          }
          let res = await authFetchRef.current(`${klineEndpoint}?${query}`);
          let data = await res.json();
          if (!res.ok) throw new Error(data.error || "Could not load chart history");
          if (!data.candles || data.candles.length === 0) {
            onResult([], { noData: true });
            return;
          }
          let selectedCandles = data.candles.filter((c) => c.time >= from && c.time < to);
          // MT5 history is finite. When TradingView asks for an older window than
          // the bridge retained, return its newest bars so the series can anchor.
          if (isMt5 && selectedCandles.length === 0 && data.candles.length > 0) selectedCandles = data.candles;
          const bars = selectedCandles
            .map((c) => ({
              time: c.time * 1000,
              open: c.open,
              high: c.high,
              low: c.low,
              close: c.close,
              volume: c.volume,
            }));
          onResult(bars, { noData: bars.length === 0 });
          if (isMt5 && bars.length > 0 && !initialMt5RangeSetRef.current) {
            // Fit only the first successful history load. Reapplying a range for
            // every pagination request fights user pan/zoom and can blank the view.
            initialMt5RangeSetRef.current = true;
            window.setTimeout(() => {
              try {
                const intervalSeconds = { "1S": 1, "5S": 5, "15S": 15, "1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400 }[apiInterval] || 3600;
                widgetRef.current?.activeChart().setVisibleRange({
                  from: Math.floor(bars[0].time / 1000),
                  to: Math.floor(bars[bars.length - 1].time / 1000) + intervalSeconds * 2,
                });
              } catch { initialMt5RangeSetRef.current = false; }
            }, 350);
          }
        } catch (e) {
          onError(e);
        }
      },
      subscribeBars: (symbolInfo, resolution, onTick) => {
        const intervalMap = { "1S": "1S", "5S": "5S", "15S": "15S", "1": "1m", "5": "5m", "15": "15m", "60": "1h", "240": "4h", "1D": "1d", "D": "1d" };
        const apiInterval = intervalMap[resolution] || "1h";
        const iv = window.setInterval(async () => {
          try {
            const res = await authFetchRef.current(`${klineEndpoint}?coin=${encodeURIComponent(coin)}&interval=${apiInterval}&limit=2`);
            const data = await res.json();
            if (isMt5 && data.connected && !bridgeReadyRef.current) {
              bridgeReadyRef.current = true;
              window.setTimeout(() => {
                try { widgetRef.current?.activeChart().resetData(); } catch { /* chart not ready */ }
              }, 0);
              return;
            }
            if (data.candles?.length > 0) {
              const last = data.candles[data.candles.length - 1];
              onTick({
                time: last.time * 1000,
                open: last.open,
                high: last.high,
                low: last.low,
                close: last.close,
                volume: last.volume,
              });
            }
          } catch { /* silent */ }
        }, isMt5 && apiInterval.endsWith("S") ? 1000 : isMt5 ? 1500 : 15000);
        return String(iv);
      },
      unsubscribeBars: (listenerGuid) => {
        window.clearInterval(Number(listenerGuid));
      },
      getMarks: (symbolInfo, from, to, onDataCallback) => {
        const currentTrades = tradesRef.current;
        if (!currentTrades?.length) { onDataCallback([]); return; }
        const marks = currentTrades
          .filter((t) => {
            const ts = new Date(t.time).getTime() / 1000;
            return ts >= from && ts <= to;
          })
          .map((t, i) => {
            const isLong = t.signal === "LONG";
            const pnl = t.pnl;
            const hasExit = t.exit_price != null;
            let color, label, tooltip;
            if (!hasExit) {
              color = isLong ? "#34d399" : "#f87171";
              label = isLong ? "SIM L" : "SIM S";
              tooltip = `Scanner simulation ${isLong ? "LONG" : "SHORT"} reference @ $${(t.close || t.entry_price)?.toLocaleString()} | Stop reference: $${t.stop_loss?.toLocaleString() || "\u2014"} | Target reference: $${t.take_profit?.toLocaleString() || "\u2014"} · Not a broker fill`;
            } else {
              const hasPnl = Number.isFinite(pnl);
              const won = hasPnl && pnl >= 0;
              color = !hasPnl ? "#9ca3af" : won ? "#34d399" : "#f87171";
              label = hasPnl ? (won ? "SIM +" : "SIM −") : "SIM EXIT";
              tooltip = `Recorded scanner simulation exit | Estimated PnL: ${hasPnl ? `${pnl >= 0 ? "+" : ""}$${pnl.toFixed(2)}` : "unavailable"} | Reference entry: $${t.entry_price?.toLocaleString()} exit: $${t.exit_price?.toLocaleString()} · Not a broker fill`;
            }
            return {
              id: i,
              time: Math.floor(new Date(t.time).getTime() / 1000),
              color,
              text: tooltip,
              label,
              labelFontColor: "#000",
              minSize: 22,
            };
          });
        onDataCallback(marks);
      },
    };
  }, [coin, klineEndpoint, isGold, isMt5, symbolSuffix]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (window.TradingView) { scriptLoadedRef.current = true; setReady(true); return; }
    if (scriptLoadedRef.current) return;
    const script = document.createElement("script");
    script.src = "/static/charting_library/charting_library.standalone.js";
    script.async = true;
    script.onload = () => { scriptLoadedRef.current = true; setReady(true); };
    document.head.appendChild(script);
  }, []);

  useEffect(() => {
    if (!ready || !containerRef.current || typeof window === "undefined" || !window.TradingView) return;

    if (widgetRef.current) {
      try { widgetRef.current.remove(); } catch { /* */ }
      widgetRef.current = null;
    }

    const intervalMap = { "1S": "1S", "5S": "5S", "15S": "15S", "1m": "1", "5m": "5", "15m": "15", "1h": "60", "4h": "240", "1d": "1D" };

    const widget = new window.TradingView.widget({
      container: containerRef.current,
      datafeed: createDatafeed(),
      symbol: isMt5 ? displayCoin : `${displayCoin}USDT`,
      interval: intervalMap[interval] || "60",
      library_path: "/static/charting_library/",
      locale: "en",
      fullscreen: false,
      autosize: true,
      theme: "dark",
      overrides: {
        "paneProperties.background": "#111923",
        "paneProperties.backgroundType": "solid",
        "paneProperties.vertGridProperties.color": "#202c38",
        "paneProperties.horzGridProperties.color": "#202c38",
        "scalesProperties.backgroundColor": "#111923",
        "scalesProperties.textColor": "#91a0af",
        "scalesProperties.fontSize": 13,
        "mainSeriesProperties.candleStyle.upColor": "#34d399",
        "mainSeriesProperties.candleStyle.downColor": "#ef4444",
        "mainSeriesProperties.candleStyle.borderUpColor": "#34d399",
        "mainSeriesProperties.candleStyle.borderDownColor": "#ef4444",
        "mainSeriesProperties.candleStyle.wickUpColor": "rgba(52, 211, 153, 0.5)",
        "mainSeriesProperties.candleStyle.wickDownColor": "rgba(239, 68, 68, 0.5)",
      },
      disabled_features: [
        "use_localstorage_for_settings",
        "header_symbol_search",
        "header_compare",
        "display_market_status",
        "symbol_search_hot_key",
        "create_volume_indicator_by_default",
      ],
      enabled_features: [
        "hide_left_toolbar_by_default",
        ...(isMt5 ? ["seconds_resolution"] : []),
      ],
      loading_screen: { backgroundColor: "#111923", foregroundColor: "#e7c878" },
      studies_overrides: {
        "bollinger bands.upper.color": "#34d399",
        "bollinger bands.upper.linewidth": 2,
        "bollinger bands.lower.color": "#34d399",
        "bollinger bands.lower.linewidth": 2,
        "bollinger bands.median.color": "#ff1a1a",
        "bollinger bands.median.linewidth": 2,
        "bollinger bands.plot.color": "#34d399",
      },
    });

    widgetRef.current = widget;

    widget.onChartReady(() => {
      const chart = widget.activeChart();
      chart.getAllStudies().forEach((s) => {
        if (s.name.toLowerCase().includes("volume")) {
          chart.removeEntity(s.entityId);
        }
      });
      // Bollinger Bands — add without style overrides first, then style via entity
      try {
        chart.createStudy("Bollinger Bands", false, false, { length: 20, mult: 2 });
      } catch {}
      // RSI in separate pane
      try {
        chart.createStudy("Relative Strength Index", false, false, { length: 14 });
      } catch {}
    });

    return () => {
      if (widgetRef.current) {
        try { widgetRef.current.remove(); } catch { /* */ }
        widgetRef.current = null;
      }
    };
  }, [ready, coin, interval, createDatafeed, isGold, isMt5]);

  return (
    <div className="min-w-0 max-w-full overflow-hidden rounded-xl border border-white/10 bg-[var(--bg-secondary)]">
      <div className="flex items-center gap-1 sm:gap-2 px-3 sm:px-4 py-2 border-b border-white/10 bg-[var(--bg-card)] overflow-x-auto">
        <span className="text-xs sm:text-sm text-white/50 mr-1 font-medium shrink-0">TF</span>
        {(isMt5 ? INTERVALS : INTERVALS.filter((iv) => !iv.endsWith("S"))).map((iv) => (
          <button
            key={iv}
            type="button"
            onClick={() => setInterval_(iv)}
            className={`px-3 sm:px-4 py-1 sm:py-1.5 text-xs sm:text-sm font-semibold rounded-lg transition shrink-0 ${
              interval === iv
                ? "bg-white/[0.08] text-[#ff1a1a] border border-[#ff1a1a]/40"
                : "text-white/50 hover:text-white/80 hover:bg-white/[0.04]"
            }`}
          >
            {iv.toUpperCase()}
          </button>
        ))}
      </div>
      <div ref={containerRef} className="h-[380px] sm:h-[500px] lg:h-[620px] 2xl:h-[720px]" />
      {!ready && (
        <div className="flex items-center justify-center h-[380px] sm:h-[500px] lg:h-[620px] 2xl:h-[720px]">
          <div className="text-white/50 flex items-center gap-3">
            <div className="w-6 h-6 border-2 border-white/30 border-t-[#ff1a1a] rounded-full animate-spin" />
            <span className="text-base">Loading chart...</span>
          </div>
        </div>
      )}
    </div>
  );
}
