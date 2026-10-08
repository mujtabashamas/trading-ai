"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { useAuth } from "./PasswordGate";
import SignalBadge from "./SignalBadge";
import { formatPrice } from "@/lib/format";

function MetricCard({ label, value, valueColor = "text-white", sub, desc }) {
  return (
    <div className="bg-[var(--bg-secondary)] rounded-lg px-3 py-3 border border-white/10">
      <span className="text-white/60 text-xs font-medium block mb-1">{label}</span>
      <span className={`font-mono text-lg font-bold block ${valueColor}`}>{value}</span>
      {sub && <span className="text-xs text-white/60 block mt-0.5">{sub}</span>}
      {desc && <p className="text-[11px] text-white/50 mt-1 leading-snug">{desc}</p>}
    </div>
  );
}

function computeIndicators(candles) {
  if (!candles || candles.length < 55) return null;
  const closes = candles.map((c) => c.close);
  const highs = candles.map((c) => c.high);
  const lows = candles.map((c) => c.low);

  const window = 14;
  const alpha = 1 / window;
  let avgGain = 0, avgLoss = 0;
  for (let i = 0; i < closes.length; i++) {
    const change = i === 0 ? 0 : closes[i] - closes[i - 1];
    avgGain = alpha * Math.max(change, 0) + (1 - alpha) * avgGain;
    avgLoss = alpha * Math.max(-change, 0) + (1 - alpha) * avgLoss;
  }
  const rsi = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);

  const ema = (data, period) => {
    const k = 2 / (period + 1);
    let val = data[0];
    for (let i = 1; i < data.length; i++) {
      val = data[i] * k + val * (1 - k);
    }
    return val;
  };
  const ema8 = ema(closes, 8);
  const ema21 = ema(closes, 21);
  const ema55 = ema(closes, 55);

  // Match ta.ADXIndicator's Wilder smoothing used by the scanner. A single
  // unsmoothed DX value is not ADX and can substantially misstate trend strength.
  const trueRanges = [], positiveDm = [], negativeDm = [];
  for (let i = 1; i < closes.length; i++) {
    trueRanges.push(Math.max(highs[i], closes[i - 1]) - Math.min(lows[i], closes[i - 1]));
    const up = highs[i] - highs[i - 1];
    const down = lows[i - 1] - lows[i];
    positiveDm.push(up > down && up > 0 ? up : 0);
    negativeDm.push(down > up && down > 0 ? down : 0);
  }
  const smooth = (values) => {
    // Match ta.ADXIndicator's index alignment (one trailing zero slot is kept;
    // its final ADX update consumes the preceding DX value).
    const result = Array(values.length - window + 2).fill(0);
    result[0] = values.slice(0, window).reduce((sum, value) => sum + value, 0);
    for (let i = 1; i < result.length - 1; i++) {
      result[i] = result[i - 1] - result[i - 1] / window + values[window + i - 1];
    }
    return result;
  };
  const smoothedTr = smooth(trueRanges);
  const smoothedPositive = smooth(positiveDm);
  const smoothedNegative = smooth(negativeDm);
  const dx = smoothedTr.map((tr, i) => {
    const plus = tr ? 100 * smoothedPositive[i] / tr : 0;
    const minus = tr ? 100 * smoothedNegative[i] / tr : 0;
    return plus + minus ? 100 * Math.abs(plus - minus) / (plus + minus) : 0;
  });
  const adxSeries = Array(dx.length).fill(0);
  adxSeries[window] = dx.slice(0, window).reduce((sum, value) => sum + value, 0) / window;
  for (let i = window + 1; i < adxSeries.length; i++) {
    adxSeries[i] = (adxSeries[i - 1] * (window - 1) + dx[i - 1]) / window;
  }
  const adx = adxSeries[adxSeries.length - 1];

  return { rsi, adx, ema8, ema21, ema55 };
}

function LiveIndicators({ coin, exchange }) {
  const { authFetch } = useAuth();
  const indicatorInterval = exchange === "gold" || exchange === "mt5" ? "15m" : "1h";
  const [indicators, setIndicators] = useState(null);
  const [message, setMessage] = useState("");
  const fetchingRef = useRef(false);

  const fetchLive = useCallback(async () => {
    if (fetchingRef.current) return;
    fetchingRef.current = true;
    try {
      const endpoint = exchange === "gold" || exchange === "mt5" ? "/api/mt5/market" : "/api/binance/klines";
      setMessage("");
      const res = await authFetch(`${endpoint}?coin=${encodeURIComponent(coin)}&interval=${indicatorInterval}&limit=300`);
      if (!res.ok) throw new Error(`Market history request failed (${res.status})`);
      const data = await res.json();
      const computed = computeIndicators(data.candles);
      if (computed) setIndicators(computed);
      else { setIndicators(null); setMessage(`Need at least 55 ${indicatorInterval} candles; received ${data.candles?.length || 0}.`); }
    } catch (error) { setIndicators(null); setMessage(error.message || "Could not load market history."); }
    finally { fetchingRef.current = false; }
  }, [authFetch, coin, exchange, indicatorInterval]);

  useEffect(() => { fetchLive(); }, [fetchLive]);
  useEffect(() => {
    const iv = setInterval(fetchLive, 60000);
    return () => clearInterval(iv);
  }, [fetchLive]);

  if (!indicators) {
    return (
      <div className="rounded-xl border border-white/10 bg-[var(--bg-card)] p-5">
        <h3 className="text-sm font-semibold text-white/80 mb-2">Technical Indicators</h3>
        <div className="text-white/60 text-sm" role={message ? "status" : undefined}>
          {message || (exchange === "gold" || exchange === "mt5" ? `Loading Vantage MT5 ${coin === "GOLD" ? "XAUUSD" : "ZECUSD"} ${indicatorInterval} history…` : "Loading live hourly data…")}
        </div>
      </div>
    );
  }

  const { rsi, adx, ema8, ema21, ema55 } = indicators;
  const rsiColor = rsi >= 70 ? "text-red-400" : rsi <= 30 ? "text-emerald-400" : "text-white";
  const adxColor = adx >= 25 ? "text-[#ff1a1a]" : "text-white";
  const emaTrendUp = coin === "GOLD" ? ema21 > ema55 : ema8 > ema21 && ema21 > ema55;
  const emaColor = emaTrendUp ? "text-emerald-400" : "text-red-400";

  return (
    <div className="min-w-0 overflow-hidden rounded-xl border border-white/10 bg-[var(--bg-card)] p-4 sm:p-5">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-semibold text-white/80">Technical Indicators</h3>
        <span className="text-[10px] text-white/50 bg-white/[0.06] px-1.5 py-0.5 rounded">{exchange === "gold" || exchange === "mt5" ? `Vantage MT5 · ${indicatorInterval.toUpperCase()}` : "Binance · 1H"}</span>
      </div>
      <div className="grid grid-cols-2 gap-2">
        <MetricCard label="ADX" value={adx.toFixed(1)} valueColor={adxColor}
          sub={adx >= 25 ? "Strong trend" : "Weak / ranging"} desc="Trend strength. >25 = trending" />
        <MetricCard label="RSI" value={rsi.toFixed(1)} valueColor={rsiColor}
          sub={rsi >= 70 ? "Overbought zone" : rsi <= 30 ? "Oversold zone" : "Neutral zone"} desc="14-period Wilder RSI · 70/30 reference" />
        {coin !== "GOLD" && <MetricCard label="EMA 8" value={formatPrice(ema8)} valueColor={ema8 > ema21 ? "text-emerald-400" : "text-red-400"}
          sub={ema8 > ema21 ? "Above EMA 21" : "Below EMA 21"} desc="Fast moving average" />}
        <MetricCard label="EMA 21" value={formatPrice(ema21)} valueColor={ema21 > ema55 ? "text-emerald-400" : "text-red-400"}
          sub={ema21 > ema55 ? "Above EMA 55" : "Below EMA 55"} desc="Medium moving average" />
        <MetricCard label="EMA 55" value={formatPrice(ema55)} valueColor={emaColor}
          sub={emaTrendUp ? "EMA trend aligned up" : "EMA trend not aligned up"} desc="Slow trend reference" />
      </div>
    </div>
  );
}

export default function IndicatorPanel({ latestSignal, coin, exchange }) {
  if (!latestSignal && coin) {
    return <LiveIndicators coin={coin} exchange={exchange} />;
  }

  if (!latestSignal) {
    return (
      <div className="rounded-xl border border-white/10 bg-[var(--bg-card)] p-5">
        <h3 className="text-sm font-semibold text-white/80 mb-2">Technical Indicators</h3>
        <p className="text-white/60 text-sm">Waiting for signal data...</p>
      </div>
    );
  }

  const s = latestSignal;
  const rsiColor = s.rsi != null ? (s.rsi >= 70 ? "text-red-400" : s.rsi <= 30 ? "text-emerald-400" : "text-white") : "text-white/50";
  const adxColor = s.adx != null && s.adx >= 25 ? "text-[#ff1a1a]" : "text-white";
  const rsiSub = s.rsi != null ? (s.rsi >= 70 ? "Overbought zone" : s.rsi <= 30 ? "Oversold zone" : "Neutral zone") : null;
  const adxSub = s.adx != null ? (s.adx >= 25 ? "Strong trend" : "Weak / ranging") : null;

  const ema8 = s.ema_8 ?? s.ema8;
  const ema21 = s.ema_21 ?? s.ema21;
  const ema55 = s.ema_55 ?? s.ema55;

  const emaAligned = coin === "GOLD" ? ema21 != null && ema55 != null : ema8 != null && ema21 != null && ema55 != null;
  const emaBullish = coin === "GOLD" ? ema21 > ema55 : ema8 > ema21 && ema21 > ema55;
  const emaColor = emaAligned ? (emaBullish ? "text-emerald-400" : "text-red-400") : "text-white";

  return (
    <div className="rounded-xl border border-white/10 bg-[var(--bg-card)] p-4 sm:p-5">
      <h3 className="text-sm font-semibold text-white/80 mb-3">Technical Indicators</h3>

      <div className="flex items-center gap-2 flex-wrap mb-3">
        {s.signal && <SignalBadge value={s.signal} />}
        {s.signal_type && <SignalBadge value={s.signal_type} />}
        {s.regime && <SignalBadge value={s.regime} />}
      </div>

      {s.strength != null && s.strength > 0 && (
        <div className="mb-3">
          <div className="flex justify-between items-center mb-1">
            <span className="text-white/60 text-xs">Signal Strength</span>
            <span className={`font-mono font-bold text-sm ${s.strength >= 70 ? "text-[#ff1a1a]" : s.strength >= 40 ? "text-amber-400" : "text-white/60"}`}>
              {s.strength}/100
            </span>
          </div>
          <div className="h-2 bg-white/10 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-500 ${s.strength >= 70 ? "bg-[#ff1a1a]" : s.strength >= 40 ? "bg-amber-500" : "bg-white/20"}`}
              style={{ width: `${Math.min(s.strength, 100)}%` }}
            />
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-2">
        <MetricCard label="ADX" value={s.adx != null ? s.adx.toFixed(1) : "—"} valueColor={adxColor} sub={adxSub} desc="Trend strength. >25 = trending" />
        <MetricCard label="RSI" value={s.rsi != null ? s.rsi.toFixed(1) : "—"} valueColor={rsiColor} sub={rsiSub} desc="14-period Wilder RSI · 70/30 reference" />
        {coin !== "GOLD" && ema8 != null && (
          <MetricCard label="EMA 8" value={formatPrice(ema8)} valueColor={emaColor}
            sub={emaBullish ? "Above EMA 21 — bullish" : emaAligned ? "Below EMA 21 — bearish" : null} desc="Fast moving average" />
        )}
        {ema21 != null && (
          <MetricCard label="EMA 21" value={formatPrice(ema21)} valueColor={emaColor}
            sub={ema55 != null ? (ema21 > ema55 ? "Above EMA 55 — uptrend" : "Below EMA 55 — downtrend") : null} desc="Medium moving average" />
        )}
        {ema55 != null && (
          <MetricCard label="EMA 55" value={formatPrice(ema55)} valueColor={emaColor}
            sub={emaAligned ? (emaBullish ? "EMA trend aligned up" : "EMA trend not aligned up") : null} desc="Slow trend reference" />
        )}
      </div>

      {(s.fear_greed != null || s.funding_rate != null) && (
        <div className="grid grid-cols-2 gap-2 mt-2 pt-2 border-t border-white/10">
          {s.fear_greed != null && (
            <MetricCard
              label="Fear / Greed"
              value={s.fear_greed}
              valueColor={s.fear_greed >= 60 ? "text-emerald-400" : s.fear_greed <= 40 ? "text-red-400" : "text-amber-400"}
              sub={s.fear_greed >= 75 ? "Extreme greed" : s.fear_greed >= 60 ? "Greed" : s.fear_greed <= 25 ? "Extreme fear" : s.fear_greed <= 40 ? "Fear" : "Neutral"}
              desc="0 = max fear, 100 = max greed"
            />
          )}
          {s.funding_rate != null && (
            <MetricCard
              label="Funding Rate"
              value={`${(s.funding_rate * 100).toFixed(4)}%`}
              valueColor={s.funding_rate >= 0 ? "text-emerald-400" : "text-red-400"}
              sub={s.funding_rate >= 0 ? "Longs pay shorts" : "Shorts pay longs"}
              desc="Perp futures rate"
            />
          )}
        </div>
      )}
    </div>
  );
}
