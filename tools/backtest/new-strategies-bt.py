"""Four candidates for a new overall strategy, same rules as the earlier tests (closed candles, next-open or limit fills,
stop before target in a candle, spread cost, periods kept apart).
 1. Tori trend-line break: break of an unbroken falling/rising line, stop beyond the opposite line, exit when it breaks.
 2. H1 close beyond yesterday's or the 5-day high/low with a fixed stop and target (what a close-based alert would carry).
 3. Sweep, break of structure, then a limit order at the gap left behind, stop beyond the sweep.
 4. Range scalps on M5 and M1.
Usage: python3 new-strategies-bt.py [1|2|3|4]   (no argument runs all)"""
import json, sys, bisect, random, statistics as st, datetime as dt
from pathlib import Path
D = Path(__file__).resolve().parents[2] / 'trading-crew/workspace/data'
U = lambda t: dt.datetime.fromtimestamp(t, dt.UTC)
utc = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=dt.UTC).timestamp()
COST = 0.35

class X:
    def __init__(s, name):
        B = sorted(json.load(open(D / f'bt-{name}.json')), key=lambda r: r['time'])[:-1]
        s.N = len(B); s.t, s.O, s.H, s.L, s.C = ([b[k] for b in B] for k in ('time', 'open', 'high', 'low', 'close'))
        s.atr = [s.H[0] - s.L[0]]
        for i in range(1, s.N):
            tr = max(s.H[i] - s.L[i], abs(s.H[i] - s.C[i-1]), abs(s.L[i] - s.C[i-1]))
            s.atr.append((s.atr[-1] * 13 + tr) / 14)
        s.pkt = [U(t + 18000) for t in s.t]
        e = [s.C[0]]
        for c in s.C[1:]: e.append(e[-1] + (c - e[-1]) * 2 / 201)
        s.e200 = e

def stat(v):
    if not v: return 'none'
    w = sum(x > 0 for x in v)
    return f'n={len(v):4d} win {100*w/len(v):3.0f}% avg {sum(v)/len(v):+.2f}R'

# ---------------------------------------------------------------- 1. trend-line break
def pivots(x, s=3):
    hi, lo = [], []
    for j in range(s, x.N - s):
        if all(x.H[j] > x.H[k] for k in range(j-s, j)) and all(x.H[j] >= x.H[k] for k in range(j+1, j+s+1)): hi.append((j, j + s, x.H[j]))
        if all(x.L[j] < x.L[k] for k in range(j-s, j)) and all(x.L[j] <= x.L[k] for k in range(j+1, j+s+1)): lo.append((j, j + s, x.L[j]))
    return hi, lo

def best_line(x, piv, i, falling, K=6):
    """most recent line through two of the last K confirmed pivots, with no close beyond it since its first point"""
    known = [p for p in piv if p[1] <= i - 1][-K:]
    best = None
    for a in range(len(known)):
        for b in range(a + 1, len(known)):
            (ja, _, pa), (jb, _, pb) = known[a], known[b]
            if jb - ja < 6 or jb - ja > 200: continue
            if falling and pb >= pa: continue
            if not falling and pb <= pa: continue
            m = (pb - pa) / (jb - ja)
            tol = 0.15 * x.atr[i]
            ok = all((x.C[k] <= pa + m * (k - ja) + tol) if falling else (x.C[k] >= pa + m * (k - ja) - tol) for k in range(ja, i))
            if ok and (best is None or jb > best[1]): best = (ja, jb, pa, m)
    return best

def tori(x, hi, lo, since, until, maxd, exit_mode, trend_filter):
    out = []; busy = -1; line = lambda b, k: b[2] + b[3] * (k - b[0])
    for i in range(210, x.N - 2):
        if i <= busy or not since <= x.t[i] < until: continue
        for falling, d in ((True, 1), (False, -1)):
            br = best_line(x, hi if falling else lo, i, falling)
            if not br: continue
            prev, now = x.C[i-1], x.C[i]
            vp, vn = line(br, i - 1), line(br, i)
            if not ((prev <= vp and now > vn) if falling else (prev >= vp and now < vn)): continue
            if trend_filter and d * (x.C[i] - x.e200[i]) <= 0: continue
            sb = best_line(x, lo if falling else hi, i, not falling)       # safety line = the opposite type
            if not sb: continue
            sv = line(sb, i)
            if (d == 1 and sv >= x.C[i]) or (d == -1 and sv <= x.C[i]): continue
            e = x.O[i+1]; stop = sv - d * 0.1 * x.atr[i]; risk = d * (e - stop)
            if not (0.5 * x.atr[i] <= risk <= maxd * x.atr[i]): continue
            res = None
            for j in range(i + 1, min(i + 101, x.N)):
                s_now = line(sb, j) - d * 0.1 * x.atr[j]
                if (x.L[j] <= (stop if exit_mode == 'fixed' else s_now)) if d == 1 else (x.H[j] >= (stop if exit_mode == 'fixed' else s_now)):
                    res = d * ((stop if exit_mode == 'fixed' else s_now) - e); break
                if exit_mode == '2R' and ((x.H[j] >= e + 2 * risk) if d == 1 else (x.L[j] <= e - 2 * risk)): res = 2 * risk; break
                if exit_mode == 'line' and d * (x.C[j] - line(sb, j)) < 0: res = d * (x.C[j] - e); break
            if res is None: j = min(i + 100, x.N - 1); res = d * (x.C[j] - e)
            out.append((res - COST) / risk); busy = j
            break
    return out

def run1():
    print('=== 1. TORI TREND-LINE BREAK (stop beyond the opposite line, exit when it breaks)')
    for name, periods in (('h1', (('2025 Feb-Oct', '2025-02-01', '2025-11-01'), ('2025 Nov-2026 May', '2025-11-01', '2026-06-01'), ('2026 Jun-Dec 3', '2026-06-01', '2027-01-01'))),
                          ('m15', (('Jul-Sep 2026', '2026-07-05', '2026-10-01'), ('Oct-Dec 3 2026', '2026-10-01', '2027-01-01')))):
        x = X(name); hi, lo = pivots(x)
        print(f'\n {name.upper()}   columns: ' + ' | '.join(p[0] for p in periods))
        for exit_mode, label in (('line', 'exit when the safety line breaks'), ('2R', 'fixed stop, 2R target'), ('fixed', 'fixed stop, no target (100 bars)')):
            for maxd in (1.5, 3):
                for tf in (False, True):
                    cells = [stat(tori(x, hi, lo, utc(a), utc(b), maxd, exit_mode, tf)) for _, a, b in periods]
                    print(f'  {label:34s} stop<={maxd}xATR {"with trend" if tf else "any      "} | ' + ' | '.join(cells))

# ---------------------------------------------------------------- 2. H1 close beyond day levels
def run2():
    print('\n=== 2. H1 CLOSE BEYOND YESTERDAY / 5-DAY HIGH OR LOW, stop 1xATR, fixed target (alert with SL and TP)')
    x = X('h1'); N = x.N
    day = [(U(t) + dt.timedelta(hours=2)).date() for t in x.t]
    days = {}
    for i in range(N):
        hi, lo = days.get(day[i], (-1e9, 1e9)); days[day[i]] = (max(hi, x.H[i]), min(lo, x.L[i]))
    keys = list(days); pos = {k: n for n, k in enumerate(keys)}
    for n in (1, 5):
        used = set(); sig = []
        for i in range(210, N - 1):
            p = pos[day[i]]
            if p < n: continue
            hi = max(days[k][0] for k in keys[p-n:p]); lo = min(days[k][1] for k in keys[p-n:p])
            for d, v, ext in ((1, hi, x.H[i]), (-1, lo, x.L[i])):
                if d * ext > d * v and (day[i], d) not in used:
                    used.add((day[i], d))
                    if d * x.C[i] > d * v: sig.append((i, d, v))
        print(f'\n {n}-day break: {len(sig)} signals')
        for tp in (1, 2, 3):
            def run(sel):
                out = []; busy = -1
                for i, d, v in sel:
                    if i <= busy: continue
                    e = x.O[i+1]; r = x.atr[i]; sl, t = e - d * r, e + d * r * tp; res = None
                    for j in range(i + 1, min(i + 49, N)):
                        if (x.L[j] <= sl) if d == 1 else (x.H[j] >= sl): res = -1; break
                        if (x.H[j] >= t) if d == 1 else (x.L[j] <= t): res = tp; break
                    if res is None: j = min(i + 48, N - 1); res = d * (x.C[j] - e) / r
                    out.append(res - COST / r); busy = j
                return out
            per = [('2025', '2025-02-01', '2026-01-01'), ('Jan-May 2026', '2026-01-01', '2026-06-01'), ('Jun-Nov 22 2026', '2026-06-01', '2026-11-23'), ('Nov 23-Dec 3 (the range)', '2026-11-23', '2027-01-01')]
            print(f'  target {tp}R | ' + ' | '.join(f'{nm}: ' + stat(run([s for s in sig if utc(a) <= x.t[s[0]] < utc(b)])) for nm, a, b in per))
    print('\n recent signals (H1 close beyond the level, PKT):')
    for n in (1, 5):
        pass

# ---------------------------------------------------------------- 3. sweep, shift, return to the gap
def run3():
    print('\n=== 3. SWEEP, BREAK OF STRUCTURE, LIMIT AT THE GAP (stop beyond the sweep wick)')
    for name, step, since in (('m15', 15, '2026-07-05'), ('h1', 60, '2025-02-01')):
        x = X(name); N = x.N; S = 3
        swH, swL, sweeps = [], [], []
        for i in range(8, N):
            j = i - S - 1
            if x.H[j] > max(x.H[j-3:j]) and x.H[j] >= max(x.H[j+1:j+4]): swH.append(x.H[j])
            if x.L[j] < min(x.L[j-3:j]) and x.L[j] <= min(x.L[j+1:j+4]): swL.append(x.L[j])
            for d, sw, ext, g in ((-1, swH, x.H, 1), (1, swL, x.L, -1)):
                hit = [v for v in sw if g * ext[i] > g * v]
                for v in hit: sw.remove(v)
                if any(g * x.C[i] < g * v for v in hit): sweeps.append((i, d))
        setups = []
        for i, d in sweeps:
            ref = None
            for j in range(i - 2, max(4, i - 40), -1):
                arr = x.H if d == 1 else x.L
                if all(d * arr[j] > d * arr[j+q] for q in (-2, -1, 1, 2)): ref = arr[j]; break
            if ref is None: continue
            k = next((k for k in range(i, min(i + 8, N - 3)) if d * (x.C[k] - ref) > 0), None)
            if k is None: continue
            ext = min(x.L[i:k+1]) if d == 1 else max(x.H[i:k+1])
            gap = None
            for j in range(i + 1, k + 1):
                if d == 1 and x.L[j+1] > x.H[j-1]: gap = (x.H[j-1], x.L[j+1]); break
                if d == -1 and x.H[j+1] < x.L[j-1]: gap = (x.H[j+1], x.L[j-1]); break
            if gap and j + 1 <= k + 1: setups.append((k, d, ext, gap))
        print(f'\n {name.upper()}: {len(sweeps)} sweeps, {len(setups)} with a break of structure and a gap')
        per = [('first half', since, '2026-03-01' if name == 'h1' else '2026-09-15'), ('second half', '2026-03-01' if name == 'h1' else '2026-09-15', '2027-01-01')]
        for entry in ('edge of gap', 'middle of gap'):
            for tp in (1.5, 2, 3):
                cells = []
                for nm, a, b in per:
                    out = []
                    for k, d, ext, gap in setups:
                        if not utc(a) <= x.t[k] < utc(b): continue
                        e = (gap[1] if d == 1 else gap[0]) if entry == 'edge of gap' else (gap[0] + gap[1]) / 2
                        stop = ext - d * 0.1 * x.atr[k]; risk = d * (e - stop)
                        if risk < 0.3 * x.atr[k] or d * (x.C[k] - e) <= 0: continue
                        fill = next((q for q in range(k + 1, min(k + 17, N)) if (x.L[q] <= e if d == 1 else x.H[q] >= e)), None)
                        if fill is None: continue
                        res = None
                        for q in range(fill, min(fill + 49, N)):
                            if (x.L[q] <= stop) if d == 1 else (x.H[q] >= stop): res = -1; break
                            if q > fill and ((x.H[q] >= e + d * risk * tp) if d == 1 else (x.L[q] <= e - risk * tp)): res = tp; break
                        if res is None: q = min(fill + 48, N - 1); res = d * (x.C[q] - e) / risk
                        out.append(res - COST / risk)
                    cells.append(stat(out))
                print(f'  limit at {entry:14s} target {tp}R | ' + ' | '.join(f'{nm}: {c}' for (nm, _, _), c in zip(per, cells)))

# ---------------------------------------------------------------- 4. scalping
def run4():
    print('\n=== 4. SCALPING (cost 0.4 pt per trade; $ at 0.1 lot = 10 per point)')
    SC = 0.4
    for name, mins, N_look in (('m5', 5, 72), ('m1', 1, 360)):
        x = X(name); N = x.N
        n1 = 60 // mins; n4 = 240 // mins
        HI = [None] * N; LO = [None] * N; HI1 = [None] * N; LO1 = [None] * N
        for i in range(N_look + 1, N):
            HI[i] = max(x.H[i-N_look:i]); LO[i] = min(x.L[i-N_look:i]); HI1[i] = max(x.H[i-n1:i]); LO1[i] = min(x.L[i-n1:i])
        print(f'\n {name.upper()}: {U(x.t[0]).date()} -> {U(x.t[-1]).date()}, {N} candles, range = last {N_look*mins/60:.0f} h')
        win = lambda i: 4 <= x.pkt[i].hour < 9 or 17 <= x.pkt[i].hour < 22
        def sim(i, d, stop_pts, tp_pts, hold):
            e = x.O[i+1]; sl, t = e - d * stop_pts, e + d * tp_pts
            for j in range(i + 1, min(i + 1 + hold, N)):
                if (x.L[j] <= sl) if d == 1 else (x.H[j] >= sl): return -stop_pts - SC, j
                if (x.H[j] >= t) if d == 1 else (x.L[j] <= t): return tp_pts - SC, j
            j = min(i + hold, N - 1); return d * (x.C[j] - e) - SC, j
        sigs = {'fade': [], 'edge': [], 'mom': []}
        for i in range(N_look + 2, N - 2):
            w = HI[i] - LO[i]
            if 12 <= w <= 80:
                if x.H[i] > HI[i] and x.C[i] < HI[i]: sigs['fade'].append((i, -1, x.H[i] - x.C[i]))
                elif x.L[i] < LO[i] and x.C[i] > LO[i]: sigs['fade'].append((i, 1, x.C[i] - x.L[i]))
                if x.C[i] >= HI[i] - 0.1 * w and x.C[i] < x.O[i]: sigs['edge'].append((i, -1, max(x.H[i] - x.C[i], 0.06 * w)))
                elif x.C[i] <= LO[i] + 0.1 * w and x.C[i] > x.O[i]: sigs['edge'].append((i, 1, max(x.C[i] - x.L[i], 0.06 * w)))
            tr = 1 if x.C[i] > x.C[i - n4] else -1
            if x.C[i] > HI1[i] and tr == 1: sigs['mom'].append((i, 1, x.atr[i] * 1.2))
            elif x.C[i] < LO1[i] and tr == -1: sigs['mom'].append((i, -1, x.atr[i] * 1.2))
        def run(key, rr, win_only, since, until):
            out = []; busy = -1; days = {}
            for i, d, base in sigs[key]:
                if i <= busy or not since <= x.t[i] < until: continue
                if win_only and not win(i): continue
                stop = max(base + 1.0, 3.0); r, busy = sim(i, d, stop, stop * rr, 24 * 5 // mins * 2)
                out.append(r); days[x.pkt[i].date()] = days.get(x.pkt[i].date(), 0) + r
            return out, days
        def summ(out, days):
            if not out: return 'none'
            return (f'n={len(out):4d} win {100*sum(r > 0 for r in out)/len(out):3.0f}% avg {sum(out)/len(out):+.2f}pt  '
                    f'${10*sum(out)/max(len(days),1):+6.0f}/day  green {sum(v > 0 for v in days.values())}/{len(days)}')
        t0, t1 = x.t[0], x.t[-1] + 1; mid = (t0 + t1) / 2; last7 = t1 - 7 * 86400
        names = {'fade': 'fade a failed break of the range edge', 'edge': 'reject at the top/bottom 10% of the range', 'mom': 'break of the 1h high/low with the 4h move'}
        for key in ('fade', 'edge', 'mom'):
            print(f'  {names[key]}: {len(sigs[key])} signals')
            for rr in (1.0, 1.5, 2.0):
                for win_only in (False, True):
                    a = run(key, rr, win_only, t0, mid); b = run(key, rr, win_only, mid, t1); c = run(key, rr, win_only, last7, t1)
                    print(f'    {rr}R {"your windows" if win_only else "all hours   "} | 1st half {summ(*a)} | 2nd half {summ(*b)} | LAST 7 DAYS {summ(*c)}')

if __name__ == '__main__':
    which = sys.argv[1:] or ['1', '2', '3', '4']
    for w in which: {'1': run1, '2': run2, '3': run3, '4': run4}[w]()
