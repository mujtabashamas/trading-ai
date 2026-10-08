"use client";

import { createContext, useContext, useState, useEffect, useRef } from "react";
import { useAuth } from "@/app/components/PasswordGate";

const BINANCE_TOKENS = ["ZEC"];
const BINANCE_24HR_URL = "https://fapi.binance.com/fapi/v1/ticker/24hr";
const REFRESH_MS = 15000;

const LivePricesContext = createContext({ prices: {} });

export function LivePricesProvider({ children }) {
  const [prices, setPrices] = useState({});
  const fetchingRef = useRef(false);
  const { authFetch } = useAuth();

  useEffect(() => {
    const fetchPrices = async () => {
      if (fetchingRef.current) return;
      fetchingRef.current = true;
      try {
        const next = {};

        // Fetch Binance prices
        const binanceResults = await Promise.all(
          BINANCE_TOKENS.map((t) =>
            fetch(`${BINANCE_24HR_URL}?symbol=${t}USDT`).then((r) => r.json()).catch(() => null)
          )
        );
        BINANCE_TOKENS.forEach((t, i) => {
          const p = binanceResults[i];
          if (p) {
            next[t] = {
              price: p?.lastPrice != null ? parseFloat(p.lastPrice) : null,
              change24h: p?.priceChangePercent != null ? parseFloat(p.priceChangePercent) : null,
              high24h: p?.highPrice != null ? parseFloat(p.highPrice) : null,
              low24h: p?.lowPrice != null ? parseFloat(p.lowPrice) : null,
              volume24h: p?.quoteVolume != null ? parseFloat(p.quoteVolume) : null,
              lastUpdated: p?.closeTime ? new Date(p.closeTime).toISOString() : null,
              source: "Binance USDⓈ-M Futures ZECUSDT",
            };
          }
        });

        setPrices((current) => ({ ...current, ...next }));
      } catch {
        // silent fail
      } finally {
        fetchingRef.current = false;
      }
    };
    fetchPrices();
    const iv = setInterval(fetchPrices, REFRESH_MS);
    return () => clearInterval(iv);
  }, [authFetch]);

  useEffect(() => {
    let active = true;
    let busy = false;
    const fetchGold = async () => {
      if (busy) return;
      busy = true;
      try {
        const response = await authFetch("/api/mt5/market?interval=1m&limit=1");
        const market = await response.json();
        if (!response.ok) throw new Error("MT5 quote unavailable");
        const quote = market.quote;
        const latest = quote ? (quote.last > 0 ? quote.last : (quote.bid + quote.ask) / 2) : null;
        if (active) setPrices((current) => ({ ...current, GOLD: {
          ...current.GOLD,
          price: market.connected ? latest : null,
          bid: quote?.bid ?? null,
          ask: quote?.ask ?? null,
          spread: market.connected && quote ? quote.ask - quote.bid : null,
          high24h: market.stats24h?.high ?? null,
          low24h: market.stats24h?.low ?? null,
          source: market.source || "Vantage Markets MT5 demo · XAUUSD",
          connected: market.connected,
          bridgeConnected: Boolean(market.lastReceived && Date.now() - new Date(market.lastReceived).getTime() < 6000),
          lastUpdated: market.lastUpdated,
        } }));
      } catch {
        if (active) setPrices((current) => ({ ...current, GOLD: { ...current.GOLD, price: null, spread: null, connected: false, bridgeConnected: false } }));
      } finally { busy = false; }
    };
    fetchGold();
    const timer = setInterval(fetchGold, 1000);
    return () => { active = false; clearInterval(timer); };
  }, [authFetch]);

  return (
    <LivePricesContext.Provider value={{ prices }}>
      {children}
    </LivePricesContext.Provider>
  );
}

export function useLivePrices() {
  return useContext(LivePricesContext);
}
