"""Helpers for building complete higher-timeframe Gold candles."""

import pandas as pd


def resample_complete_4h(hourly):
    """Aggregate only bins containing four consecutive UTC hourly bars.

    Yahoo can omit hours around the GC=F maintenance break. A plain OHLC
    resample silently treats those partial blocks as full 4h candles, distorting
    both indicators and the session strategy. Bins are UTC aligned to match the
    dashboard's candle timestamps.
    """
    if hourly.empty:
        return hourly.copy()

    data = hourly.sort_index().loc[~hourly.index.duplicated(keep="last")].copy()
    data["_bar_time"] = data.index
    result = data.resample("4h", origin="epoch", label="left", closed="left").agg(
        Open=("Open", "first"), High=("High", "max"), Low=("Low", "min"),
        Close=("Close", "last"), Volume=("Volume", "sum"),
        _count=("Close", "count"), _first=("_bar_time", "min"), _last=("_bar_time", "max"),
    )
    complete = (
        (result["_count"] == 4) & (result["_first"] == result.index) &
        (result["_last"] - result["_first"] == pd.Timedelta(hours=3))
    )
    return result.loc[complete, ["Open", "High", "Low", "Close", "Volume"]].dropna()
