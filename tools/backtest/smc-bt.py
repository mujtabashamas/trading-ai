"""Backtest the setups behind the gold alerts (liquidity sweeps, BOS/CHoCH, order blocks, FVG, day levels).
No lookahead: a swing counts only 3 candles after it forms, signals use closed candles, entry is the next open.
Stop is checked before target inside a candle. Three periods: pick on TRAIN, must also pass CHECK,
then FINAL is read once. Random entries go through the same gate to show what luck produces.
Usage: python3 smc-bt.py  (reads trading-crew/workspace/data/bt-h1.json and bt-m15.json)"""
import json, random, datetime as dt
from pathlib import Path
D = Path(__file__).resolve().parents[2] / 'trading-crew/workspace/data'
COST = 0.35
S = 3

def run(name, hold, cut1, cut2):
    B = sorted(json.load(open(D / f'bt-{name}.json')), key=lambda r: r['time'])[:-1]
    N = len(B)
    T = [dt.datetime.fromtimestamp(b['time'], dt.UTC) for b in B]
    O, H, L, C = ([b[k] for b in B] for k in ('open', 'high', 'low', 'close'))
    def ema(n):
        k = 2 / (n + 1); o = [C[0]]
        for x in C[1:]: o.append(o[-1] + k * (x - o[-1]))
        return o
    E50, E200 = ema(50), ema(200)
    ATR = [H[0] - L[0]]
    for i in range(1, N):
        tr = max(H[i] - L[i], abs(H[i] - C[i-1]), abs(L[i] - C[i-1]))
        ATR.append((ATR[-1] * 13 + tr) / 14)
    # previous day / previous week levels, and Asian range (00-07 UTC)
    days, weeks, asia = {}, {}, {}
    for i in range(N):
        d = (T[i] + dt.timedelta(hours=2)).date()
        for dic, k in ((days, d), (weeks, d.isocalendar()[:2])):
            hi, lo = dic.get(k, (-1e9, 1e9)); dic[k] = (max(hi, H[i]), min(lo, L[i]))
        if T[i].hour < 7:
            hi, lo = asia.get(T[i].date(), (-1e9, 1e9)); asia[T[i].date()] = (max(hi, H[i]), min(lo, L[i]))
    prev = lambda dic: dict(zip(list(dic)[1:], list(dic.values())[:-1]))
    PD, PW = prev(days), prev(weeks)

    sig = {}
    def add(k, i, d): sig.setdefault(k, []).append((i, d))
    swH, swL = [], []          # untaken confirmed swings: price
    lastH = lastL = None       # last confirmed swing, not yet broken by a close
    trend = 0
    zones, fvgs, retests = [], [], []
    used = set()
    for i in range(max(2 * S, 2), N):
        # confirm swing at i-S-1 (known before candle i)
        j = i - S - 1
        if j >= S:
            if H[j] > max(H[j-S:j]) and H[j] >= max(H[j+1:j+S+1]): swH.append(H[j]); lastH = (j, H[j])
            if L[j] < min(L[j-S:j]) and L[j] <= min(L[j+1:j+S+1]): swL.append(L[j]); lastL = (j, L[j])
        # liquidity sweeps / takes
        for d, sw, ext in ((-1, swH, H), (1, swL, L)):
            g = -d   # +1 for highs
            hit = [v for v in sw if g * ext[i] > g * v]
            if hit:
                if any(g * C[i] < g * v for v in hit): add('sweep of swing liquidity', i, d)
                if len(hit) > 1 and max(hit) - min(hit) <= 0.35 * ATR[i] and any(g * C[i] < g * v for v in hit):
                    add('sweep of equal highs/lows', i, d)
                for v in hit: sw.remove(v)
        # BOS / CHoCH
        for d, last in ((1, lastH), (-1, lastL)):
            if last and d * C[i] > d * last[1]:
                kind = 'BOS (continuation)' if trend == d else 'CHoCH (turn)'
                add(kind, i, d); retests.append((i, d, last[1])); trend = d
                for q in range(i, max(0, i - 15), -1):
                    if d * (C[q] - O[q]) < 0: zones.append((i, d, L[q], H[q])); break
                if d == 1: lastH = None
                else: lastL = None
        # order block first retest (close must hold the zone)
        for z in zones[:]:
            b, d, lo, hi = z
            if i <= b: continue
            if L[i] <= hi and H[i] >= lo:
                if (C[i] > lo if d == 1 else C[i] < hi): add('order block first retest', i, d)
                zones.remove(z)
            elif i - b > 200: zones.remove(z)
        # fair value gap first retest
        for z in fvgs[:]:
            b, d, lo, hi = z
            if L[i] <= hi and H[i] >= lo:
                if (C[i] > lo if d == 1 else C[i] < hi): add('FVG first retest', i, d)
                fvgs.remove(z)
            elif i - b > 200: fvgs.remove(z)
        if L[i] - H[i-2] > 0.25 * ATR[i]: fvgs.append((i, 1, H[i-2], L[i]))
        if L[i-2] - H[i] > 0.25 * ATR[i]: fvgs.append((i, -1, H[i], L[i-2]))
        # break and retest of a broken swing
        for r in retests[:]:
            b, d, lvl = r
            if i <= b: continue
            if (L[i] <= lvl) if d == 1 else (H[i] >= lvl):
                if d * (C[i] - lvl) > 0: add('break then retest', i, d)
                retests.remove(r)
            elif i - b > 48: retests.remove(r)
        # day / week / Asian levels, first event per day
        dkey = (T[i] + dt.timedelta(hours=2)).date()
        for label, lv, key in (('prev-day', PD.get(dkey), dkey), ('prev-week', PW.get(dkey.isocalendar()[:2]), dkey.isocalendar()[:2]),
                               ('Asian', asia.get(T[i].date()) if T[i].hour >= 7 else None, T[i].date())):
            if not lv: continue
            for d, v in ((1, lv[0]), (-1, lv[1])):
                ext = H[i] if d == 1 else L[i]
                if d * ext > d * v and (label, key, d) not in used:
                    used.add((label, key, d))
                    if d * C[i] < d * v: add(f'{label} high/low sweep (reverse)', i, -d)
                    else: add(f'{label} high/low break (follow)', i, d)
        # round 50 rejection
        r = round(C[i] / 50) * 50
        if L[i] < r < C[i] and C[i-1] > r: add('round 50 rejection', i, 1)
        if H[i] > r > C[i] and C[i-1] < r: add('round 50 rejection', i, -1)

    F = {'any': lambda i, d: True,
         'with trend': lambda i, d: d * (C[i] - E200[i]) > 0,
         'against trend': lambda i, d: d * (C[i] - E200[i]) < 0,
         'both trends': lambda i, d: d * (C[i] - E200[i]) > 0 and d * (C[i] - E50[i]) > 0,
         'London/NY hours': lambda i, d: 7 <= T[i].hour < 17,
         'Asian hours': lambda i, d: T[i].hour < 7,
         'trend + London/NY': lambda i, d: d * (C[i] - E200[i]) > 0 and 7 <= T[i].hour < 17}
    EXITS = [(st, tp) for st in ('1xATR', '1.5xATR', 'beyond candle') for tp in (0.5, 1, 1.5, 2, 3)]
    cache = {}
    def sim(i, d, st, tp):
        key = (i, d, st, tp)
        if key in cache: return cache[key]
        e = O[i+1]
        if st == 'beyond candle': risk = max((e - L[i]) if d == 1 else (H[i] - e), 0.5 * ATR[i]) + 0.1 * ATR[i]
        else: risk = float(st.split('x')[0]) * ATR[i]
        sl, t = e - d * risk, e + d * risk * tp
        res = None
        end = min(i + 1 + hold, N)
        for j in range(i + 1, end):
            if (L[j] <= sl) if d == 1 else (H[j] >= sl): res = -1.0; break
            if (H[j] >= t) if d == 1 else (L[j] <= t): res = tp; break
        if res is None: res = d * (C[end-1] - e) / risk
        cache[key] = (res - COST / risk, j)
        return cache[key]
    c1, c2 = (dt.datetime.fromisoformat(x).replace(tzinfo=dt.UTC) for x in (cut1, cut2))
    period = lambda i: 0 if T[i] < c1 else 1 if T[i] < c2 else 2
    def evaluate(signals, flt, st, tp):
        out = ([], [], []); busy = -1
        for i, d in signals:
            if i < 200 or i + 2 >= N or i <= busy or not F[flt](i, d): continue
            r, busy = sim(i, d, st, tp)
            out[period(i)].append(r)
        return out
    stat = lambda x: (len(x), 100 * sum(v > 0 for v in x) / len(x), sum(x) / len(x)) if x else (0, 0, 0)

    def gate(sets):
        total = passed = 0; surv = []
        for k, s in sets.items():
            for flt in F:
                for st, tp in EXITS:
                    a, b, c = map(stat, evaluate(s, flt, st, tp))
                    if a[0] < 30 or b[0] < 20: continue
                    total += 1
                    if a[2] > 0.05 and b[2] > 0.05:
                        passed += 1; surv.append((k, flt, st, tp, a, b, c))
        held = [x for x in surv if x[6][0] >= 15 and x[6][2] > 0.05]
        return total, passed, held, surv

    print(f'\n################ {name.upper()}: {T[0].date()} -> {T[-1].date()}, {N} candles')
    print(f'TRAIN < {cut1} <= CHECK < {cut2} <= FINAL   price {C[0]:.0f} -> {C[sum(t < c1 for t in T)]:.0f} -> {C[sum(t < c2 for t in T)]:.0f} -> {C[-1]:.0f}')
    print('\nEACH SETUP, plain (no filter, stop 1xATR, target 1R), whole period: n, win%, avg R')
    for k, s in sorted(sig.items()):
        x = [v for p in evaluate(s, 'any', '1xATR', 1) for v in p]
        n, w, a = stat(x); print(f'  {k:42s} {n:5d}  {w:3.0f}%  {a:+.2f}')

    total, passed, held, surv = gate(sig)
    print(f'\nconfigs tested {total}; passed TRAIN and CHECK {passed}; of those still positive in FINAL {len(held)}')
    rt = rp = rh = 0; reps = 5
    for seed in range(reps):
        rng = random.Random(seed)
        fake = {k: sorted((rng.randrange(200, N - 2), d) for _, d in s) for k, s in sig.items()}
        t, p, h, _ = gate(fake); rt += t; rp += p; rh += len(h)
    print(f'random entries, average of {reps} runs: tested {rt/reps:.0f}; passed {rp/reps:.0f}; held in FINAL {rh/reps:.0f}')

    def show(rows):
        for k, flt, st, tp, a, b, c in rows:
            print(f'  {k} | {flt} | stop {st} | target {tp}R || ' + ' || '.join(f'n={x[0]} win {x[1]:.0f}% {x[2]:+.2f}R' for x in (a, b, c)))
    print('\nSURVIVORS with the highest WIN RATE (TRAIN || CHECK || FINAL):')
    show(sorted(held, key=lambda x: -min(x[4][1], x[5][1], x[6][1]))[:8])
    print('\nSURVIVORS with the best WEAKEST period (avg R):')
    show(sorted(held, key=lambda x: -min(x[4][2], x[5][2], x[6][2]))[:8])
    fam = {}
    for x in held: fam[x[0]] = fam.get(x[0], 0) + 1
    print('\nsurviving configs per setup:', dict(sorted(fam.items(), key=lambda x: -x[1])))
    print('\nWIN RATE vs TARGET (all setups pooled, stop 1xATR):')
    for tp in (0.5, 1, 1.5, 2, 3):
        x = [v for s in sig.values() for p in evaluate(s, 'any', '1xATR', tp) for v in p]
        n, w, a = stat(x); print(f'  target {tp}R: win {w:.0f}%  avg {a:+.3f}R  n={n}')

run('h1', 48, '2025-11-01', '2026-06-01')
run('m15', 48, '2026-09-01', '2026-10-15')
