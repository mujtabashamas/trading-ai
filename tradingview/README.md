# TradingView studies

These are two independent Pine Script v6 **indicators**. They draw confirmed research conditions and expose selectable alert conditions. They contain no `strategy.*` order calls, broker credentials, webhooks, or live order logic.

| Script | Intended chart | Supported chart timeframes | Rule hypothesis |
| --- | --- | --- | --- |
| [`zec/acme_zec_study.pine`](zec/acme_zec_study.pine) | Binance USDⓈ-M ZECUSDT perpetual | 5m, 15m, 1h, 4h | 5m/15m volatility-volume breakouts with confirmed 1h/4h EMA filter; 1h/4h trend continuation or low-ADX Bollinger/RSI range hypothesis |
| [`gold/acme_gold_study.pine`](gold/acme_gold_study.pine) | Gold chart for study; Python research uses Yahoo `GC=F` | 15m, 1h, 4h | London/New York local session EMA21/55 trend pullback with ADX, RSI band, and Supertrend confirmation |

## Add to TradingView

1. Open the matching instrument chart and confirm its symbol and feed. For ZEC, select Binance USDⓈ-M Futures ZECUSDT perpetual. Gold's current results use Yahoo COMEX `GC=F`; your later Vantage XAUUSD CFD feed is not interchangeable with it.
2. Open Pine Editor, paste the matching `.pine` file, save it, and choose **Add to chart**.
3. Use one of the supported chart timeframes listed above. The on-chart status panel flags unsupported timeframes.
4. Compare marker locations and indicator values with the dashboard's scanner snapshot and the page's source label. Feed, session, indicator initialization, and chart history can differ from the Python scanner.
5. If you want notifications, create them manually in TradingView by selecting the study's long-side or short-side condition. Set alert frequency to **Once Per Bar Close**. The script only defines alert events; it does not create a running alert.
6. Recreate an alert after changing the script, its inputs, chart symbol, or timeframe. TradingView keeps the settings captured when an alert is created.

## Evidence limits

The conditions are study markers, not trade recommendations. Bar-close confirmation reduces intrabar signal flicker, but does not prove non-repainting behavior for all data contexts or equivalence to the Python calculations. ZEC's higher-timeframe EMA filter uses the previous confirmed HTF bar; Gold's session filter uses each bar's close time and IANA zones so daylight-saving changes are represented. The built-in TradingView Supertrend can differ from the Python `ta` package implementation, and Gold's GC=F proxy may differ materially from a CFD feed.

These files have **not** been compiled or observed in TradingView. The installed Pine Script Agent Kit references TradingView's official guidance on [alerts](https://www.tradingview.com/pine-script-docs/concepts/alerts/), [confirmed higher-timeframe data](https://www.tradingview.com/pine-script-docs/concepts/other-timeframes-and-data/), [bar states](https://www.tradingview.com/pine-script-docs/concepts/bar-states/), and [time zones](https://www.tradingview.com/pine-script-docs/concepts/time/). Repository review cannot establish chart behavior, alert delivery, profitability, or live suitability; complete the manual checklist above in the TradingView Pine Editor and chart.
