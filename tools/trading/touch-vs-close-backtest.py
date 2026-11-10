"""Touch entry versus close entry on a rolling high/low breakout, gold futures 15m (Yahoo GC=F, last 60 days).

Usage: python3 -I tools/trading/touch-vs-close-backtest.py [channel_bars] [stop_atr] [target_R]
Defaults: 32 16/32 1.0 1.5. Downloads the data to /tmp/gc15.json on first run.
Not the Vantage CFD feed. Fills are idealised (no spread or slippage). If stop and target are in one bar, the stop wins.
"""
import json, os, urllib.request

DATA = "/tmp/gc15.json"
if not os.path.exists(DATA):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval=15m&range=60d"
    r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    json.dump({"t": r["timestamp"], "o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"]}, open(DATA, "w"))

import statistics as st, math, sys

d = json.load(open(DATA))
bars = [(t, o, h, l, c) for t, o, h, l, c in zip(d["t"], d["o"], d["h"], d["l"], d["c"]) if None not in (o, h, l, c)]
T = [b[0] for b in bars]; O = [b[1] for b in bars]; H = [b[2] for b in bars]; L = [b[3] for b in bars]; C = [b[4] for b in bars]
n = len(bars)

N = int(sys.argv[1]) if len(sys.argv) > 1 else 32      # channel length in bars (32 = 8 hours)
SL_ATR = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
TP_R = float(sys.argv[3]) if len(sys.argv) > 3 else 1.5
MAXH = 32                                               # max holding bars

# ATR(14), simple mean of true range of the previous 14 bars
tr = [0.0] * n
for i in range(1, n):
    tr[i] = max(H[i] - L[i], abs(H[i] - C[i - 1]), abs(L[i] - C[i - 1]))
def atr(i):  # uses bars up to i-1
    return sum(tr[i - 14:i]) / 14

def simulate(entry_i, entry_px, side, a):
    """Walk forward from the bar AFTER entry_i (or the entry bar itself when entry is intrabar)."""
    risk = SL_ATR * a
    sl = entry_px - risk if side == 1 else entry_px + risk
    tp = entry_px + TP_R * risk * side
    for j in range(entry_i + 1, min(entry_i + 1 + MAXH, n)):
        hit_sl = L[j] <= sl if side == 1 else H[j] >= sl
        hit_tp = H[j] >= tp if side == 1 else L[j] <= tp
        if hit_sl:            # conservative: stop first if both in one bar
            return -1.0, j
        if hit_tp:
            return TP_R, j
    j = min(entry_i + MAXH, n - 1)
    return (C[j] - entry_px) * side / risk, j

def run(mode):
    trades = []
    i = N + 14
    while i < n - MAXH - 2:
        hi = max(H[i - N:i]); lo = min(L[i - N:i]); a = atr(i)
        side = 0; px = None; ei = i
        if mode == "touch":
            if H[i] >= hi:
                side, px = 1, max(hi, O[i])
            elif L[i] <= lo:
                side, px = -1, min(lo, O[i])
            ei = i  # intrabar fill, walk from next bar
        else:  # close beyond the level
            if C[i] > hi:
                side, px = 1, C[i]
            elif C[i] < lo:
                side, px = -1, C[i]
        if side:
            r, j = simulate(ei, px, side, a)
            trades.append((i, side, r))
            i = j + 1       # one trade at a time
        else:
            i += 1
    return trades

def report(name, tr_):
    rs = [r for _, _, r in tr_]
    if not rs:
        print(name, "no trades"); return
    w = sum(1 for r in rs if r > 0)
    m = st.mean(rs); sd = st.pstdev(rs); se = sd / math.sqrt(len(rs))
    print(f"{name:<22} n={len(rs):<4} win%={100*w/len(rs):4.1f} avgR={m:+.3f} (95% CI {m-1.96*se:+.3f} to {m+1.96*se:+.3f}) total={sum(rs):+.1f}R")
    after_loss = [rs[k] for k in range(1, len(rs)) if rs[k - 1] < 0]
    after_win = [rs[k] for k in range(1, len(rs)) if rs[k - 1] > 0]
    if after_loss and after_win:
        print(f"{'':<22} after loss: n={len(after_loss)} avgR={st.mean(after_loss):+.3f} | after win: n={len(after_win)} avgR={st.mean(after_win):+.3f}")

print(f"GC=F 15m, {n} bars, channel={N} bars, stop={SL_ATR} ATR, target={TP_R}R, max hold={MAXH} bars")
touch = run("touch"); close = run("close")
report("touch entry", touch)
report("close entry", close)
# how often is a touch a fake? (touch of the channel level but the bar closes back inside)
fake = tot = 0
for i in range(N + 14, n):
    hi = max(H[i - N:i]); lo = min(L[i - N:i])
    if H[i] >= hi:
        tot += 1; fake += C[i] <= hi
    if L[i] <= lo:
        tot += 1; fake += C[i] >= lo
print(f"touches of the {N}-bar high/low: {tot}, of which the same candle closed back inside: {fake} ({100*fake/tot:.0f}%)")
