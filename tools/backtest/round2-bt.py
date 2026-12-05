"""Round 2 on gold: (A) which candle close confirms the yesterday high/low break, (B) filters on the H1 version,
(C) new setup families. Same rules as smc-bt.py: closed candles, next-open entry, stop before target,
0.35 cost, TRAIN/CHECK/FINAL periods, and random entries through the same gate. Usage: python3 round2-bt.py"""
import json, random, datetime as dt
from pathlib import Path
D = Path(__file__).resolve().parents[2] / 'trading-crew/workspace/data'
COST = 0.35
utc = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=dt.UTC)
C1, C2 = utc('2025-11-01'), utc('2026-06-01')

class Data:
    def __init__(s, name, step):
        B = sorted(json.load(open(D / f'bt-{name}.json')), key=lambda r: r['time'])[:-1]
        s.step, s.N = step, len(B)
        s.T = [dt.datetime.fromtimestamp(b['time'], dt.UTC) for b in B]
        s.O, s.H, s.L, s.C = ([b[k] for b in B] for k in ('open', 'high', 'low', 'close'))
        s.atr = [s.H[0] - s.L[0]]
        for i in range(1, s.N):
            tr = max(s.H[i] - s.L[i], abs(s.H[i] - s.C[i-1]), abs(s.L[i] - s.C[i-1]))
            s.atr.append((s.atr[-1] * 13 + tr) / 14)
        def ema(n):
            o = [s.C[0]]
            for x in s.C[1:]: o.append(o[-1] + (x - o[-1]) * 2 / (n + 1))
            return o
        s.e50, s.e200 = ema(50), ema(200)
        s.day = [(t + dt.timedelta(hours=2)).date() for t in s.T]
        s.days = {}
        for i in range(s.N):
            k = s.day[i]
            if k not in s.days: s.days[k] = dict(o=s.O[i], h=s.H[i], l=s.L[i], c=s.C[i], first=i, last=i)
            x = s.days[k]; x['h'] = max(x['h'], s.H[i]); x['l'] = min(x['l'], s.L[i]); x['c'] = s.C[i]; x['last'] = i
        s.keys = list(s.days); s.pos = {k: n for n, k in enumerate(s.keys)}
        s.cache = {}
    def prior(s, i, n=1):
        p = s.pos[s.day[i]]
        return [s.days[k] for k in s.keys[p-n:p]] if p >= n else []
    def level_break(s, levels):
        """levels(i) -> (key, high, low). First candle per key and side to trade past it; kept only if it closes past."""
        used, out = set(), []
        for i in range(200, s.N - 1):
            lv = levels(i)
            if not lv: continue
            k, hi, lo = lv
            for d, v, ext in ((1, hi, s.H[i]), (-1, lo, s.L[i])):
                if d * ext > d * v and (k, d) not in used:
                    used.add((k, d))
                    if d * s.C[i] > d * v: out.append((i, d, v))
        return out
    def pdays(s, n):
        def f(i):
            p = s.prior(i, n)
            return (s.day[i], max(x['h'] for x in p), min(x['l'] for x in p)) if p else None
        return s.level_break(f)
    def sim(s, i, d, stop, tp, hold=48):
        key = (i, d, stop, tp, hold)
        if key in s.cache: return s.cache[key]
        e = s.O[i+1]
        if stop == 'candle': risk = max((e - s.L[i]) if d == 1 else (s.H[i] - e), 0.5 * s.atr[i]) + 0.1 * s.atr[i]
        else: risk = float(stop.split('x')[0]) * s.atr[i]
        sl, t = e - d * risk, e + d * risk * (tp or 99)
        res = None
        end = min(i + 1 + hold, s.N)
        if tp is None: end = min(end, s.days[s.day[i+1]]['last'] + 1)   # exit at the day's close
        for j in range(i + 1, end):
            if (s.L[j] <= sl) if d == 1 else (s.H[j] >= sl): res = -1.0; break
            if (s.H[j] >= t) if d == 1 else (s.L[j] <= t): res = tp; break
        if res is None: res = d * (s.C[end-1] - e) / risk
        s.cache[key] = (res - COST / risk, j)
        return s.cache[key]
    def period(s, i): return 0 if s.T[i] < C1 else 1 if s.T[i] < C2 else 2
    def evaluate(s, sigs, stop, tp):
        out = ([], [], []); busy = -1
        for x in sigs:
            i, d = x[0], x[1]
            if i < 200 or i + 2 >= s.N or i <= busy: continue
            r, busy = s.sim(i, d, stop, tp)
            out[s.period(i)].append(r)
        return out

def stat(x): return (len(x), 100 * sum(v > 0 for v in x) / len(x), sum(x) / len(x)) if x else (0, 0, 0)
def txt(x): n, w, a = stat(x); return f'n={n:3d} win {w:3.0f}% {a:+.2f}R'
EXITS3 = [('candle', 0.5), ('1xATR', 1), ('1xATR', 3)]

H1 = Data('h1', 3600)
sets = {n: Data(f, st) for n, f, st in (('M15', 'm15', 900), ('M30', 'm30', 1800), ('H1', 'h1', 3600), ('H2', 'h2', 7200))}

print('(A) WHICH CLOSE CONFIRMS THE BREAK? same dates for all (Jun-Nov 2026), then each file\'s full history')
for name, d in sets.items():
    sig = d.pdays(1)
    for stop, tp in EXITS3:
        full = [r for p in d.evaluate(sig, stop, tp) for r in p]
        same = [r for p in d.evaluate([x for x in sig if d.T[x[0]] >= utc('2026-06-01')], stop, tp) for r in p]
        print(f'  {name:3s} {stop:6s} {tp}R | same dates {txt(same)} | full from {d.T[200].date()} {txt(full)}')

print('\n(B) FILTERS on the H1 break (TRAIN | CHECK | FINAL). A filter helps only if it beats "no filter" in all three.')
S = H1.pdays(1)
def body(i): return abs(H1.C[i] - H1.O[i]) / max(H1.H[i] - H1.L[i], 1e-9)
def prange(i): p = H1.prior(i, 11); r = [x['h'] - x['l'] for x in p]; return (r[-1] / (sum(r[:-1]) / len(r[:-1]))) if len(r) > 1 else 1
filters = {
    'no filter': lambda i, d, v: True,
    'strong body (>60% of candle)': lambda i, d, v: body(i) > 0.6,
    'weak body (<60%)': lambda i, d, v: body(i) <= 0.6,
    'closes far past level (>0.3 ATR)': lambda i, d, v: d * (H1.C[i] - v) > 0.3 * H1.atr[i],
    'closes just past level': lambda i, d, v: d * (H1.C[i] - v) <= 0.3 * H1.atr[i],
    'big candle (>1.3 ATR)': lambda i, d, v: H1.H[i] - H1.L[i] > 1.3 * H1.atr[i],
    'normal candle': lambda i, d, v: H1.H[i] - H1.L[i] <= 1.3 * H1.atr[i],
    'Asian hours 23-07 UTC': lambda i, d, v: H1.T[i].hour >= 22 or H1.T[i].hour < 7,
    'London 07-12 UTC': lambda i, d, v: 7 <= H1.T[i].hour < 12,
    'New York 12-21 UTC': lambda i, d, v: 12 <= H1.T[i].hour < 21,
    'yesterday range small': lambda i, d, v: prange(i) < 1,
    'yesterday range big': lambda i, d, v: prange(i) >= 1,
    'yesterday closed same way': lambda i, d, v: d * (H1.prior(i)[0]['c'] - H1.prior(i)[0]['o']) > 0,
    'yesterday closed other way': lambda i, d, v: d * (H1.prior(i)[0]['c'] - H1.prior(i)[0]['o']) <= 0,
    'with H1 EMA200': lambda i, d, v: d * (H1.C[i] - H1.e200[i]) > 0,
    'with 5-day direction': lambda i, d, v: len(H1.prior(i, 5)) == 5 and d * (H1.prior(i)[0]['c'] - H1.prior(i, 5)[0]['c']) > 0,
    'Tue-Thu': lambda i, d, v: H1.T[i].weekday() in (1, 2, 3),
    'Mon or Fri': lambda i, d, v: H1.T[i].weekday() in (0, 4),
}
for stop, tp in EXITS3:
    print(f'\n  stop {stop}, target {tp}R')
    base = [stat(x) for x in H1.evaluate(S, stop, tp)]
    for name, f in filters.items():
        res = H1.evaluate([x for x in S if f(*x)], stop, tp)
        better = name != 'no filter' and all(len(r) >= 15 and stat(r)[2] > b[2] for r, b in zip(res, base))
        print(f'    {name:34s}' + ' | '.join(txt(r) for r in res) + ('   <-- better in all three' if better else ''))

print('\n(C) NEW SETUP FAMILIES on H1')
H, L, O, C, A, T, N = H1.H, H1.L, H1.O, H1.C, H1.atr, H1.T, H1.N
fam = {}
def add(k, i, d): fam.setdefault(k, []).append((i, d))
for n in (2, 3, 5):
    for i, d, v in H1.pdays(n): add(f'{n}-day high/low break', i, d)
def h4(i):
    k = (T[i] + dt.timedelta(hours=1)).timestamp() // 14400
    if not hasattr(h4, 'm'):
        h4.m = {}
        for j in range(N):
            q = (T[j] + dt.timedelta(hours=1)).timestamp() // 14400
            hi, lo = h4.m.get(q, (-1e9, 1e9)); h4.m[q] = (max(hi, H[j]), min(lo, L[j]))
        h4.k = list(h4.m); h4.p = {q: n for n, q in enumerate(h4.k)}
    p = h4.p[k]
    return (k, *h4.m[h4.k[p-1]]) if p else None
for i, d, v in H1.level_break(h4): add('previous H4 candle high/low break', i, d)
for hrs in (3, 6, 9):
    def rng_(i, hrs=hrs):
        first = H1.days[H1.day[i]]['first']
        if i < first + hrs: return None
        return (H1.day[i], max(H[first:first+hrs]), min(L[first:first+hrs]))
    for i, d, v in H1.level_break(rng_): add(f'first {hrs}h of day range break', i, d)
for i, d, v in S:
    p = H1.prior(i, 7)
    if len(p) == 7:
        if p[-1]['h'] < p[-2]['h'] and p[-1]['l'] > p[-2]['l']: add('inside-day break', i, d)
        if p[-1]['h'] - p[-1]['l'] == min(x['h'] - x['l'] for x in p): add('narrowest-of-7-days break', i, d)
for i in range(200, N - 2):
    rng = H[i] - L[i]; d = 1 if C[i] > O[i] else -1
    if rng > 2 * A[i-1] and abs(C[i] - O[i]) > 0.6 * rng: add('big candle: follow', i, d); add('big candle: fade', i, -d)
    if all(d * (C[j] - O[j]) > 0 for j in (i-2, i-1)) and d * (C[i-3] - O[i-3]) <= 0: add('3 candles same way: follow', i, d); add('3 candles same way: fade', i, -d)
    m = sum(C[i-19:i+1]) / 20; sd = (sum((x - m) ** 2 for x in C[i-19:i+1]) / 20) ** 0.5
    pm = sum(C[i-20:i]) / 20; psd = (sum((x - pm) ** 2 for x in C[i-20:i]) / 20) ** 0.5
    if C[i] > m + 2 * sd and C[i-1] <= pm + 2 * psd: add('Bollinger close outside: follow', i, 1); add('Bollinger close outside: fade', i, -1)
    if C[i] < m - 2 * sd and C[i-1] >= pm - 2 * psd: add('Bollinger close outside: follow', i, -1); add('Bollinger close outside: fade', i, 1)
    first = H1.days[H1.day[i]]['first']; move = C[i] - O[first]
    for hr, label in ((6, 'London open'), (12, 'New York open')):
        if T[i].hour == hr and abs(move) > 2 * A[i]:
            d2 = 1 if move > 0 else -1
            add(f'{label}: follow the day so far', i, d2); add(f'{label}: fade the day so far', i, -d2)
    if i == first and H1.prior(i):
        y = H1.prior(i)[0]; d3 = 1 if y['c'] > y['o'] else -1
        add('day open: same way as yesterday', i, d3); add('day open: against yesterday', i, -d3)
    for hr in range(0, 22, 2):
        if T[i].hour == hr: add(f'buy at {hr:02d}:00 UTC', i, 1); add(f'sell at {hr:02d}:00 UTC', i, -1)

F = {'any': lambda i, d: True,
     'with trend': lambda i, d: d * (C[i] - H1.e200[i]) > 0,
     'against trend': lambda i, d: d * (C[i] - H1.e200[i]) < 0}
EXITS = [(s, t) for s in ('1xATR', '1.5xATR', '3xATR', 'candle') for t in (0.5, 1, 2, 3, None)]

def gate(sets_):
    tested = passed = 0; held = []
    for k, sg in sets_.items():
        for fn, f in F.items():
            sel = [x for x in sg if f(*x)]
            for stop, tp in EXITS:
                a, b, c = (stat(x) for x in H1.evaluate(sel, stop, tp))
                if a[0] < 30 or b[0] < 20: continue
                tested += 1
                if a[2] > 0.05 and b[2] > 0.05:
                    passed += 1
                    if c[0] >= 15 and c[2] > 0.05: held.append((k, fn, stop, tp, a, b, c))
    return tested, passed, held

print('  plain, stop 1xATR target 1R, whole period:')
for k, sg in fam.items():
    if not k.startswith(('buy at', 'sell at')):
        print(f'    {k:38s}' + txt([r for p in H1.evaluate(sg, '1xATR', 1) for r in p]))
tested, passed, held = gate(fam)
rp = rh = 0; best = []
for seed in range(3):
    r = random.Random(seed)
    t, p, h = gate({k: sorted((r.randrange(200, N - 2), d) for _, d in s) for k, s in fam.items()})
    rp += p; rh += len(h); best.append(max((min(x[4][2], x[5][2], x[6][2]) for x in h), default=0))
print(f'\n  configs {tested}; passed TRAIN+CHECK {passed}; held in FINAL {len(held)}')
print(f'  random entries (avg of 3): passed {rp/3:.0f}; held {rh/3:.0f}; best weakest-period result by luck {max(best):+.2f}R')
count = {}
for x in held: count[x[0]] = count.get(x[0], 0) + 1
print('  held configs per family:', dict(sorted(count.items(), key=lambda x: -x[1])[:12]))
def show(rows):
    for k, fn, stop, tp, a, b, c in rows:
        print(f'    {k} | {fn} | {stop} | target {tp or "day close"} || ' + ' || '.join(f'n={x[0]} win {x[1]:.0f}% {x[2]:+.2f}R' for x in (a, b, c)))
print('  best weakest-period result:'); show(sorted(held, key=lambda x: -min(x[4][2], x[5][2], x[6][2]))[:10])
print('  highest win rate in the weakest period:'); show(sorted(held, key=lambda x: -min(x[4][1], x[5][1], x[6][1]))[:8])
