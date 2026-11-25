"""Higher-timeframe study + backtest on ~27 years of daily gold (OANDA feed, 1999 -> now).
A) today's daily/weekly picture and history of look-alike situations
B) swing/trend strategies, rolling walk-forward (10y train -> 3y test) and results per market era
Usage: python3 htf-study.py"""
import warnings; warnings.filterwarnings('ignore')
import json, math, itertools, datetime as dt
from collections import defaultdict

raw = json.load(open('/home/dev/acme/trading-ai/trading-crew/workspace/data/gold-d1-oanda.json'))
raw = [r for r in sorted(raw, key=lambda r: r['time']) if r['time'] >= dt.datetime(1999, 1, 1, tzinfo=dt.UTC).timestamp()]
D = [dt.datetime.fromtimestamp(r['time'], dt.UTC) for r in raw]
O = [r['open'] for r in raw]; H = [r['high'] for r in raw]; L = [r['low'] for r in raw]; C = [r['close'] for r in raw]
N = len(C)
RET = [0.0] + [C[i] / C[i-1] - 1 for i in range(1, N)]
print(f'daily bars {N}: {D[0].date()} -> {D[-1].date()}   price {C[0]:.0f} -> {C[-1]:.0f}')

def ema(span, x=C):
    k = 2 / (span + 1); o = [x[0]]
    for v in x[1:]: o.append(o[-1] + k * (v - o[-1]))
    return o
def rsi(n=14, x=C):
    o = [50.0] * len(x); g = l = 0
    for i in range(1, len(x)):
        ch = x[i] - x[i-1]; u = max(ch, 0); d = max(-ch, 0)
        if i <= n: g += u / n; l += d / n
        else: g = (g * (n - 1) + u) / n; l = (l * (n - 1) + d) / n
        o[i] = 100 - 100 / (1 + g / l) if l else 100
    return o
def atr(n=14):
    o = [0.0] * N
    for i in range(1, N):
        tr = max(H[i] - L[i], abs(H[i] - C[i-1]), abs(L[i] - C[i-1])); o[i] = tr if i < n else (o[i-1] * (n - 1) + tr) / n
    return o
E = {s: ema(s) for s in (10, 20, 40, 50, 100, 200)}
RSI14 = rsi(14); ATR14 = atr(14)

# ---------------- A) today ----------------
print('\n==== A) WHERE GOLD IS TODAY (higher timeframes) ====')
i = N - 1
wk = []                                                                     # weekly closes: last bar of each ISO week (bars are stamped 22:00 UTC the evening before, so shift +3h)
for j in range(N):
    k = (D[j] + dt.timedelta(hours=3)).isocalendar()[:2]
    if j == N - 1 or (D[j + 1] + dt.timedelta(hours=3)).isocalendar()[:2] != k: wk.append((D[j], C[j]))
wc = [c for _, c in wk]; wr = rsi(14, wc); we = ema(10, wc); we40 = ema(40, wc)
hi250 = max(H[i-250:i+1]); lo250 = min(L[i-250:i+1]); athi = max(H)
print(f'price {C[i]:.0f} | 52-week high {hi250:.0f}  low {lo250:.0f} | all-time high {athi:.0f}')
print(f'drawdown from 52-week high: {(C[i]/hi250-1)*100:.1f}%   position in 52-week range: {(C[i]-lo250)/(hi250-lo250)*100:.0f}%')
print(f'daily: EMA50 {E[50][i]:.0f} ({(C[i]/E[50][i]-1)*100:+.1f}%)  EMA200 {E[200][i]:.0f} ({(C[i]/E[200][i]-1)*100:+.1f}%)  RSI14 {RSI14[i]:.0f}  ATR14 {ATR14[i]:.0f} pts')
print(f'weekly: RSI14 {wr[-1]:.0f}  close vs 10wk EMA {(wc[-1]/we[-1]-1)*100:+.1f}%  vs 40wk EMA {(wc[-1]/we40[-1]-1)*100:+.1f}%')
print(f'20-day return {(C[i]/C[i-20]-1)*100:+.1f}%   60-day {(C[i]/C[i-60]-1)*100:+.1f}%   120-day {(C[i]/C[i-120]-1)*100:+.1f}%')

print('\nLOOK-ALIKES: days when gold was BELOW its 50 and 200-day averages, fell >= 15% from the 120-day high, and daily RSI < 40')
eps = []; last = -99
for t in range(250, N - 21):
    dd = C[t] / max(H[t-120:t+1]) - 1
    if C[t] < E[50][t] < E[200][t] * 1.5 and C[t] < E[200][t] and C[t] < E[50][t] and dd <= -0.15 and RSI14[t] < 40:
        if t - last >= 20: eps.append(t)
        last = t
print(f'independent episodes: {len(eps)}')
for h in (5, 10, 20):
    f = [C[t + h] / C[t] - 1 for t in eps if t + h < N]
    if f: print(f'  next {h:2d} days: up in {sum(1 for x in f if x > 0)}/{len(f)} ({sum(1 for x in f if x > 0)/len(f)*100:.0f}%)  average {sum(f)/len(f)*100:+.1f}%  worst {min(f)*100:+.1f}%  best {max(f)*100:+.1f}%')
print('  episodes:', ', '.join(f'{D[t].date()}' for t in eps))

# ---------------- B) strategies ----------------
COST = 0.0005     # 5 bps per position change (spread + slippage, generous)
def positions_donch(en, ex, ls):
    pos = [0] * N; p = 0
    for t in range(max(en, ex) + 1, N):
        hi_en = max(H[t-en:t]); lo_en = min(L[t-en:t]); hi_ex = max(H[t-ex:t]); lo_ex = min(L[t-ex:t])
        if p == 1 and C[t] < lo_ex: p = 0
        if p == -1 and C[t] > hi_ex: p = 0
        if p == 0:
            if C[t] > hi_en: p = 1
            elif ls and C[t] < lo_en: p = -1
        pos[t] = p
    return pos
def positions_cross(f, s, ls):
    return [(1 if E[f][t] > E[s][t] else (-1 if ls else 0)) if t > 250 else 0 for t in range(N)]
def positions_mom(lb, ls):
    return [(1 if C[t] > C[t-lb] else (-1 if ls else 0)) if t > 260 else 0 for t in range(N)]
def positions_pull(th, ls):
    pos = [0] * N; p = 0; held = 0
    for t in range(251, N):
        up = C[t] > E[200][t] and E[50][t] > E[200][t]; dn = C[t] < E[200][t] and E[50][t] < E[200][t]
        if p == 1:
            held += 1
            if RSI14[t] > 60 or C[t] < E[200][t] or held >= 20: p = 0
        elif p == -1:
            held += 1
            if RSI14[t] < 40 or C[t] > E[200][t] or held >= 20: p = 0
        if p == 0:
            if up and RSI14[t] < th: p = 1; held = 0
            elif ls and dn and RSI14[t] > 100 - th: p = -1; held = 0
        pos[t] = p
    return pos

CFG = {}
for en, ex, ls in itertools.product((20, 55, 100, 200), (10, 20, 50), (False, True)):
    if ex < en: CFG[f'breakout in{en}d out{ex}d {"L/S" if ls else "long"}'] = positions_donch(en, ex, ls)
for (f, s), ls in itertools.product(((20, 50), (50, 200), (20, 100), (10, 40)), (False, True)):
    CFG[f'EMA {f}/{s} cross {"L/S" if ls else "long"}'] = positions_cross(f, s, ls)
for lb, ls in itertools.product((20, 60, 120, 250), (False, True)):
    CFG[f'momentum {lb}d {"L/S" if ls else "long"}'] = positions_mom(lb, ls)
for th, ls in itertools.product((35, 40, 45), (False, True)):
    CFG[f'trend pullback RSI<{th} {"L/S" if ls else "long"}'] = positions_pull(th, ls)
print(f'\nstrategy configs: {len(CFG)}')

def daily_returns(pos):
    out = [0.0] * N
    for t in range(1, N):
        out[t] = pos[t-1] * RET[t] - COST * abs(pos[t-1] - (pos[t-2] if t >= 2 else 0))
    return out
RS = {k: daily_returns(p) for k, p in CFG.items()}
BH = RET[:]

def metrics(r, pos=None):
    n = len(r)
    if n < 20: return dict(sharpe=0, ann=0, dd=0, n=n)
    m = sum(r) / n; sd = math.sqrt(sum((x - m) ** 2 for x in r) / n) or 1e-9
    eq = 1; pk = 1; dd = 0
    for x in r:
        eq *= 1 + x; pk = max(pk, eq); dd = min(dd, eq / pk - 1)
    return dict(sharpe=m / sd * math.sqrt(252), ann=((eq) ** (252 / n) - 1) * 100, dd=dd * 100, n=n)
def episodes(pos, r, a, b):
    ep = []; cur = None
    for t in range(a, b):
        if pos[t-1] != 0:
            if cur is None or cur[0] != pos[t-1]: cur = [pos[t-1], 1.0]; ep.append(cur)
            cur[1] *= 1 + r[t]
        else: cur = None
    return [e[1] - 1 for e in ep]

def idx(y, mth=1):
    for t in range(N):
        if D[t] >= dt.datetime(y, mth, 1, tzinfo=dt.UTC): return t
    return N

# ---- walk-forward: 10y train -> 3y test, slide 3y
folds = []
y = 1999
while y + 10 < 2027:
    folds.append((idx(y), idx(y + 10), min(idx(y + 13), N))); y += 3
folds = [f for f in folds if f[1] < N - 100]
print(f'walk-forward folds: {len(folds)}  (' + ', '.join(f'test {D[b].year}-{D[min(c, N-1)].year}' for a, b, c in folds) + ')')
pooled = []; picks = []; pool_pos_ep = []; bh_pool = []
for a, b, c in folds:
    best = None
    for k, r in RS.items():
        tr = r[a:b]; ep = episodes(CFG[k], r, a, b)
        if len(ep) < 8: continue
        s = metrics(tr)['sharpe']
        if best is None or s > best[0]: best = (s, k)
    s, k = best; r = RS[k]
    pooled += r[b:c]; bh_pool += BH[b:c]
    ep = episodes(CFG[k], r, b, c)
    m = metrics(r[b:c]); mb = metrics(BH[b:c])
    picks.append((D[b].year, D[min(c, N-1)].year, k, s, m, mb, ep))
print('\n==== B) WALK-FORWARD: best config on 10 years of TRAIN, traded on the next 3 UNSEEN years ====')
print(f'{"test years":10s} {"chosen on train":34s} {"train Sharpe":>12s} | {"TEST: return/yr":>15s} {"max DD":>7s} {"Sharpe":>7s} {"trades":>6s} {"win%":>5s} | buy&hold ret/yr  DD')
for y0, y1, k, s, m, mb, ep in picks:
    w = sum(1 for e in ep if e > 0) / len(ep) * 100 if ep else 0
    print(f'{y0}-{y1:<5d} {k:34s} {s:12.2f} | {m["ann"]:+14.1f}% {m["dd"]:6.1f}% {m["sharpe"]:7.2f} {len(ep):6d} {w:5.0f} | {mb["ann"]:+8.1f}%  {mb["dd"]:6.1f}%')
mp = metrics(pooled); mb = metrics(bh_pool)
allep = [e for *_, ep in picks for e in ep]
print(f'POOLED TEST ({mp["n"]} days, {mp["n"]/252:.1f} years): strategy {mp["ann"]:+.1f}%/yr, max drawdown {mp["dd"]:.1f}%, Sharpe {mp["sharpe"]:.2f}, trades {len(allep)}, win rate {sum(1 for e in allep if e > 0)/max(len(allep),1)*100:.0f}%, avg trade {sum(allep)/max(len(allep),1)*100:+.2f}%')
print(f'                      buy & hold same years: {mb["ann"]:+.1f}%/yr, max drawdown {mb["dd"]:.1f}%, Sharpe {mb["sharpe"]:.2f}')

# ---- every config, every era (no selection) ----
eras = [(1999, 2008), (2008, 2012), (2012, 2016), (2016, 2020), (2020, 2024), (2024, 2027)]
print('\n==== EVERY STRATEGY IN EVERY MARKET PHASE (no picking). Sharpe ratio per era; 0 = nothing, >0.5 = decent ====')
print(f'{"strategy":34s} ' + ' '.join(f'{a}-{str(b)[2:]:>3s}' for a, b in eras) + '    ALL   trades  win%')
rows = []
for k in list(CFG):
    cells = [metrics(RS[k][idx(a):idx(b)])['sharpe'] for a, b in eras]
    mall = metrics(RS[k][260:]); ep = episodes(CFG[k], RS[k], 260, N)
    rows.append((mall['sharpe'], k, cells, mall, ep))
rows.sort(reverse=True)
for s, k, cells, mall, ep in rows[:12]:
    w = sum(1 for e in ep if e > 0) / max(len(ep), 1) * 100
    print(f'{k:34s} ' + ' '.join(f'{c:8.2f}' for c in cells) + f'  {s:5.2f}  {len(ep):5d}  {w:4.0f}')
cells = [metrics(BH[idx(a):idx(b)])['sharpe'] for a, b in eras]
print(f'{"BUY & HOLD (reference)":34s} ' + ' '.join(f'{c:8.2f}' for c in cells) + f'  {metrics(BH[260:])["sharpe"]:5.2f}')
pos_all = sum(1 for r in rows if all(c > 0 for c in r[2]))
print(f'\nstrategies positive in ALL 6 eras: {pos_all} of {len(rows)}')
for s, k, cells, mall, ep in rows:
    if all(c > 0 for c in cells): print('   ', k, [round(c, 2) for c in cells])

# ---- what it means for your lot size ----
print('\n==== PRACTICAL: what swing stops cost on your account ====')
a = ATR14[-1]
for nm, mult in (('1.5 x daily ATR', 1.5), ('2.5 x daily ATR', 2.5)):
    st = a * mult
    print(f'  stop {nm} = {st:.0f} points -> 0.01 lot risks ${st * 1:.0f}; your $35 limit needs {35 / (st * 100):.4f} lot (the broker minimum is 0.01)')
