"""Same strategies, six timeframes. The signal comes from each timeframe's closed candle; the trade is then
managed on the SAME fine candles for every timeframe, with the SAME stop size in points (H1 ATR at that moment),
so only the signal candle differs. A second table uses each timeframe's own ATR for the stop.
Usage: python3 timeframes-bt.py"""
import json, bisect, datetime as dt
from pathlib import Path
D = Path(__file__).resolve().parents[2] / 'trading-crew/workspace/data'
COST = 0.35
utc = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=dt.UTC).timestamp()
STEP = {'m5': 300, 'm15': 900, 'm30': 1800, 'h1': 3600, 'h2': 7200, 'h4': 14400}

class X:
    def __init__(s, n):
        s.step = STEP[n]
        B = sorted(json.load(open(D / f'bt-{n}.json')), key=lambda r: r['time'])[:-1]
        assert B[2]['time'] - B[1]['time'] == s.step or B[-1]['time'] - B[-2]['time'] == s.step
        s.N = len(B)
        s.t, s.O, s.H, s.L, s.C = ([b[k] for b in B] for k in ('time', 'open', 'high', 'low', 'close'))
        s.atr = [s.H[0] - s.L[0]]
        for i in range(1, s.N):
            tr = max(s.H[i] - s.L[i], abs(s.H[i] - s.C[i-1]), abs(s.L[i] - s.C[i-1]))
            s.atr.append((s.atr[-1] * 13 + tr) / 14)
        T = [dt.datetime.fromtimestamp(t, dt.UTC) for t in s.t]
        s.hour = [x.hour for x in T]
        s.day = [(x + dt.timedelta(hours=2)).date() for x in T]
        s.days = {}
        for i in range(s.N):
            hi, lo = s.days.get(s.day[i], (-1e9, 1e9)); s.days[s.day[i]] = (max(hi, s.H[i]), min(lo, s.L[i]))
        s.keys = list(s.days); s.pos = {k: n for n, k in enumerate(s.keys)}
    start = 120

    def daybreak(s, n):
        used, out = set(), []
        for i in range(s.start, s.N):
            p = s.pos[s.day[i]]
            if p < n: continue
            hi = max(s.days[k][0] for k in s.keys[p-n:p]); lo = min(s.days[k][1] for k in s.keys[p-n:p])
            for d, v, ext in ((1, hi, s.H[i]), (-1, lo, s.L[i])):
                if d * ext > d * v and (s.day[i], d) not in used:
                    used.add((s.day[i], d))
                    if d * s.C[i] > d * v: out.append((i, d))
        return out

    def hardbreak(s):
        out = []
        for i in range(s.start, s.N):
            rng = s.H[i] - s.L[i]; d = 1 if s.C[i] > s.O[i] else -1
            if rng > 2 * s.atr[i-1] and abs(s.C[i] - s.O[i]) > 0.6 * rng and (s.C[i] > max(s.H[i-20:i]) if d == 1 else s.C[i] < min(s.L[i-20:i])):
                out.append((i, d))
        return out

    def asianshift(s):
        asia = {}
        for i in range(s.N):
            if s.hour[i] < 7 or s.hour[i] >= 22:
                hi, lo = asia.get(s.day[i], (-1e9, 1e9)); asia[s.day[i]] = (max(hi, s.H[i]), min(lo, s.L[i]))
        out = {}
        for i in range(s.start, s.N):
            if not 7 <= s.hour[i] < 22 or s.day[i] not in asia: continue
            hi, lo = asia[s.day[i]]
            for d, v, ext in ((-1, hi, s.H), (1, lo, s.L)):
                g = -d
                if g * ext[i] > g * v and g * s.C[i] < g * v and g * s.O[i] < g * v:
                    arr = s.H if d == 1 else s.L
                    ref = next((arr[j] for j in range(i - 2, i - 40, -1) if all(d * arr[j] > d * arr[j+k] for k in (-2, -1, 1, 2))), None)
                    if ref is None: continue
                    for k in range(i, min(i + 8, s.N)):
                        if d * (s.C[k] - ref) > 0: out[(k, d)] = 1; break
        return sorted(out)

    def bos(s):
        ema = s.C[0]; E = []
        for c in s.C: ema += (c - ema) * 2 / 201; E.append(ema)
        H = L = None; trend = 0; out = []
        for i in range(8, s.N):
            j = i - 4
            if s.H[j] > max(s.H[j-3:j]) and s.H[j] >= max(s.H[j+1:j+4]): H = s.H[j]
            if s.L[j] < min(s.L[j-3:j]) and s.L[j] <= min(s.L[j+1:j+4]): L = s.L[j]
            if H and s.C[i] > H:
                if trend == 1 and s.C[i] > E[i] and i >= s.start: out.append((i, 1))
                trend = 1; H = None
            elif L and s.C[i] < L:
                if trend == -1 and s.C[i] < E[i] and i >= s.start: out.append((i, -1))
                trend = -1; L = None
        return out

S = {n: X(n) for n in STEP}
H1 = S['h1']
def h1atr(t): return H1.atr[max(bisect.bisect_right(H1.t, t - 3600) - 1, 0)]

def trade(x, i, d, path, mode, risk):
    close_t = x.t[i] + x.step
    k = bisect.bisect_left(path.t, close_t)
    if k >= path.N: return None
    e = path.O[k]; sl = e - d * risk; best = e
    tp = {'1R': 1, '3R': 3}.get(mode)
    end_t = path.t[k] + 48 * 3600 * 1.0
    j = k
    for j in range(k, min(k + 48 * 3600 // path.step, path.N)):
        if (path.L[j] <= sl) if d == 1 else (path.H[j] >= sl): return path.t[k], d * (sl - e) / risk - COST / risk, path.t[j]
        if tp and ((path.H[j] >= e + risk * tp) if d == 1 else (path.L[j] <= e - risk * tp)): return path.t[k], tp - COST / risk, path.t[j]
        if mode == 'trail':
            best = max(best, path.H[j]) if d == 1 else min(best, path.L[j])
            sl = max(sl, best - 3 * risk) if d == 1 else min(sl, best + 3 * risk)
    return path.t[k], d * (path.C[j] - e) / risk - COST / risk, path.t[j]

def run(n, sig, pathname, mode, since, own_stop=False):
    x, path = S[n], S[pathname]; out = []; busy = 0
    for i, d in sig:
        t = x.t[i] + x.step
        if t < since or t < busy or t < path.t[0] + 3600: continue
        r = trade(x, i, d, path, mode, x.atr[i] if own_stop else h1atr(t))
        if r: out.append(r[1]); busy = r[2]
    return out
def cell(x):
    if not x: return '      -        '
    return f'{len(x):4d} {100*sum(v > 0 for v in x)/len(x):3.0f}% {sum(x)/len(x):+.2f}'

STRATS = {'yesterday high/low break': lambda x: x.daybreak(1), '5-day high/low break': lambda x: x.daybreak(5),
          'hard candle breaking 20 candles': X.hardbreak, 'Asian hunt + structure shift': X.asianshift, 'BOS with trend': X.bos}
SIG = {(k, n): f(S[n]) for k, f in STRATS.items() for n in STEP}

def table(title, ns, path, since, own=False):
    print(f'\n################ {title}   (each cell: trades, win%, average R)')
    for k in STRATS:
        print(f'\n  {k}')
        print('    signal candle   ' + ''.join(f'{m:>20s}' for m in ('target 1R', 'target 3R', 'trail 3x')))
        for n in ns:
            print(f'    {n.upper():8s}        ' + ''.join(f'{cell(run(n, SIG[(k, n)], path, m, since, own)):>20s}' for m in ('1R', '3R', 'trail')))

table('SAME DATES 12 Oct - 27 Nov 2026, same stop, managed on M5', ('m5', 'm15', 'm30', 'h1', 'h2', 'h4'), 'm5', utc('2026-10-12'))
table('SAME DATES 5 Jun - 27 Nov 2026, same stop, managed on M15', ('m15', 'm30', 'h1', 'h2', 'h4'), 'm15', utc('2026-06-05'))
table('LONG HISTORY Feb 2025 - Nov 2026, same stop, managed on H1', ('h1', 'h2', 'h4'), 'h1', utc('2025-02-01'))
table('5 Jun - 27 Nov 2026, each timeframe with ITS OWN stop size (1x its ATR)', ('m15', 'm30', 'h1', 'h2', 'h4'), 'm15', utc('2026-06-05'), True)
print('\n  typical stop in points since June: ' + ', '.join(f"{n.upper()} {sorted(a for a, t in zip(S[n].atr, S[n].t) if t >= utc('2026-06-05'))[len([t for t in S[n].t if t >= utc('2026-06-05')])//2]:.0f}" for n in STEP if n != 'm5'))
