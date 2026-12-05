"""Last 6 months of gold (Jun-Nov 2026): hard (displacement) candles, the zones they leave, and stop hunts.
Zone = the last opposite candle before the hard candle. Entries: limit at the zone edge (stop beyond the zone),
or wait for a candle to react and close. H1 zones are filled and managed on M15 candles.
Control: the same zone rules built on ordinary candles. Two halves: Jun-Aug and Sep-Nov must both work.
Usage: python3 zones-bt.py"""
import json, random, datetime as dt
from pathlib import Path
D = Path(__file__).resolve().parents[2] / 'trading-crew/workspace/data'
COST = 0.35
START = dt.datetime(2026, 6, 1, tzinfo=dt.UTC).timestamp()
HALF = dt.datetime(2026, 9, 1, tzinfo=dt.UTC).timestamp()
U = lambda t: dt.datetime.fromtimestamp(t, dt.UTC)
PKT = lambda t: U(t + 18000).strftime('%d %b %H:%M')

def load(n):
    B = sorted(json.load(open(D / f'bt-{n}.json')), key=lambda r: r['time'])[:-1]
    atr = [B[0]['high'] - B[0]['low']]
    for i in range(1, len(B)):
        tr = max(B[i]['high'] - B[i]['low'], abs(B[i]['high'] - B[i-1]['close']), abs(B[i]['low'] - B[i-1]['close']))
        atr.append((atr[-1] * 13 + tr) / 14)
    return B, atr

M15, _ = load('m15')
mt = [b['time'] for b in M15]
import bisect

class TF:
    def __init__(s, name, step):
        s.B, s.atr = load(name); s.step = step; N = len(s.B)
        s.O, s.H, s.L, s.C, s.T = ([b[k] for b in s.B] for k in ('open', 'high', 'low', 'close', 'time'))
        e = [s.C[0]]
        for x in s.C[1:]: e.append(e[-1] + (x - e[-1]) * 2 / 201)
        s.e200 = e
        days, asia = {}, {}
        s.day = [(U(t) + dt.timedelta(hours=2)).date() for t in s.T]
        for i in range(N):
            k = s.day[i]; hi, lo = days.get(k, (-1e9, 1e9)); days[k] = (max(hi, s.H[i]), min(lo, s.L[i]))
        s.PD = dict(zip(list(days)[1:], list(days.values())[:-1]))
        for i in range(N):
            if U(s.T[i]).hour < 7:
                k = s.day[i]; hi, lo = asia.get(k, (-1e9, 1e9)); asia[k] = (max(hi, s.H[i]), min(lo, s.L[i]))
        # sweeps (stop hunts): index -> {direction of reversal: set of what was swept}
        s.sweeps = {}
        swH, swL = [], []
        for i in range(8, N):
            j = i - 4
            if s.H[j] > max(s.H[j-3:j]) and s.H[j] >= max(s.H[j+1:j+4]): swH.append(s.H[j])
            if s.L[j] < min(s.L[j-3:j]) and s.L[j] <= min(s.L[j+1:j+4]): swL.append(s.L[j])
            for d, sw, ext, side in ((-1, swH, s.H, 0), (1, swL, s.L, 1)):
                g = -d
                hit = [v for v in sw if g * ext[i] > g * v]
                for v in hit: sw.remove(v)
                tags = set()
                if any(g * s.C[i] < g * v for v in hit): tags.add('swing')
                if len(hit) > 1 and max(hit) - min(hit) <= 0.35 * s.atr[i] and tags: tags.add('equal')
                for label, lv in (('day', s.PD.get(s.day[i])), ('asia', asia.get(s.day[i]) if U(s.T[i]).hour >= 7 else None)):
                    if lv and g * ext[i] > g * lv[side] and g * s.C[i] < g * lv[side] and g * s.O[i] < g * lv[side]: tags.add(label)
                if tags: s.sweeps.setdefault(i, {})[d] = tags
        s.swept_before = lambda i, d, tag=None, n=6: any(d in s.sweeps.get(j, {}) and (tag is None or tag in s.sweeps[j][d]) for j in range(i - n, i + 1))

    def hard(s, k):
        out = []
        for i in range(200, len(s.B) - 2):
            rng = s.H[i] - s.L[i]
            if s.T[i] >= START and rng > k * s.atr[i-1] and abs(s.C[i] - s.O[i]) > 0.6 * rng:
                out.append((i, 1 if s.C[i] > s.O[i] else -1))
        return out

    def zone(s, i, d):
        for q in range(i - 1, max(0, i - 6), -1):
            if d * (s.C[q] - s.O[q]) < 0: return s.L[q], s.H[q]
        return s.L[i-1], s.H[i-1]

    def path(s, i):
        """candles after candle i closes: M15 for H1, else own candles"""
        if s.step == 3600:
            a = bisect.bisect_left(mt, s.T[i] + s.step)
            return M15[a:]
        return s.B[i+1:]

def manage(path, k, d, entry, risk, tp, bars, filled_this_bar):
    sl, t = entry - d * risk, entry + d * risk * tp
    for n, b in enumerate(path[k:k+bars]):
        if (b['low'] <= sl) if d == 1 else (b['high'] >= sl): return -1 - COST / risk
        if not (filled_this_bar and n == 0) and ((b['high'] >= t) if d == 1 else (b['low'] <= t)): return tp - COST / risk
    last = path[min(k + bars, len(path)) - 1]['close']
    return d * (last - entry) / risk - COST / risk

def trade(X, i, d, entry_kind, tp):
    """returns (time, R) or None if never filled / no reaction"""
    lo, hi = X.zone(i, d)
    edge, far = (hi, lo) if d == 1 else (lo, hi)
    if d * (X.C[i] - edge) <= 0: return None
    a = X.atr[i]; scale = X.step // 900 if X.step == 3600 else 1
    p = X.path(i)
    wait, hold = 96 * scale, 48 * scale
    for k, b in enumerate(p[:wait]):
        touched = b['low'] <= edge if d == 1 else b['high'] >= edge
        if not touched: continue
        if entry_kind == 'limit':
            risk = max(abs(edge - far), 0.5 * a) + 0.1 * a
            return b['time'], manage(p, k, d, edge, risk, tp, hold, True)
        # reaction close: first touching candle on the signal timeframe must close back out of the zone
        j = bisect.bisect_right(X.T, b['time']) - 1
        if not (X.C[j] > edge if d == 1 else X.C[j] < edge) or j + 1 >= len(X.B): return None
        q = X.path(j)
        if not q: return None
        e = q[0]['open']
        risk = max(d * (e - (min(X.L[j], far) if d == 1 else max(X.H[j], far))), 0.5 * a) + 0.1 * a
        return q[0]['time'], manage(q, 0, d, e, risk, tp, hold, False)
    return None

def market(X, i, d, tp):
    p = X.path(i)
    if not p: return None
    e = p[0]['open']; a = X.atr[i]
    risk = max(d * (e - (min(X.L[i-2:i+1]) if d == 1 else max(X.H[i-2:i+1]))), 0.5 * a) + 0.1 * a
    return p[0]['time'], manage(p, 0, d, e, risk, tp, 48 * (4 if X.step == 3600 else 1), False)

def split(res): return [r for t, r in res if t < HALF], [r for t, r in res if t >= HALF]
def stat(x): return (len(x), 100 * sum(v > 0 for v in x) / len(x), sum(x) / len(x)) if x else (0, 0, 0)
def txt(x): n, w, a = stat(x); return f'n={n:4d} win {w:3.0f}% {a:+.2f}R'

def conditions(X):
    C, T, e = X.C, X.T, X.e200
    return {'all': lambda i, d: True,
            'after a stop hunt (any)': lambda i, d: X.swept_before(i, d),
            'after yesterday high/low hunt': lambda i, d: X.swept_before(i, d, 'day'),
            'after Asian high/low hunt': lambda i, d: X.swept_before(i, d, 'asia', 12),
            'after equal highs/lows hunt': lambda i, d: X.swept_before(i, d, 'equal'),
            'broke 20-candle high/low': lambda i, d: C[i] > max(X.H[i-20:i]) if d == 1 else C[i] < min(X.L[i-20:i]),
            'leaves a gap (FVG)': lambda i, d: X.L[i+1] > X.H[i-1] if d == 1 else X.H[i+1] < X.L[i-1],
            'with trend': lambda i, d: d * (C[i] - e[i]) > 0,
            'against trend': lambda i, d: d * (C[i] - e[i]) < 0,
            'London 12-17 PKT': lambda i, d: 7 <= U(T[i]).hour < 12,
            'New York 17-02 PKT': lambda i, d: 12 <= U(T[i]).hour < 21,
            'Asia 04-12 PKT': lambda i, d: U(T[i]).hour >= 23 or U(T[i]).hour < 7,
            'sell zones only': lambda i, d: d == -1,
            'buy zones only': lambda i, d: d == 1}

TPS = (0.5, 1, 2, 3)
for name, step, ks in (('m15', 900, (1.5, 2, 2.5, 3)), ('h1', 3600, (1.5, 2, 2.5))):
    X = TF(name, step); F = conditions(X)
    print(f'\n################ {name.upper()} hard candles, June to November 2026')
    # note: the FVG condition needs candle i+1, so zone entries below only look at candles after i+1 for it
    def results(sig, kind, tp):
        out = []
        for i, d in sig:
            r = trade(X, i + (0), d, kind, tp) if kind != 'now' else market(X, i, d, tp)
            if r: out.append(r)
        return out
    for k in ks:
        S = X.hard(k)
        if len(S) < 20: continue
        hours = [U(X.T[i] + 18000).hour for i, d in S]
        top = sorted(range(24), key=lambda h: -hours.count(h))[:4]
        print(f'\n--- candle bigger than {k} x normal: {len(S)} of them ({sum(d == 1 for i, d in S)} up, {sum(d == -1 for i, d in S)} down); busiest hours PKT: ' + ', '.join(f'{h:02d}:00 ({hours.count(h)})' for h in top))
        for kind, label in (('limit', 'limit at zone edge'), ('react', 'wait for reaction close'), ('now', 'enter right after the hard candle')):
            for tp in (1, 2):
                a, b = split(results(S, kind, tp))
                print(f'    {label:34s} {tp}R | Jun-Aug {txt(a)} | Sep-Nov {txt(b)}')

    # full gate over conditions, real hard candles vs ordinary candles
    def gate(sets):
        tested = passed = 0; rows = []
        for k, S in sets.items():
            for cn, f in F.items():
                sel = [(i, d) for i, d in S if f(i, d)]
                if len(sel) < 25: continue
                for kind in ('limit', 'react', 'now'):
                    for tp in TPS:
                        # FVG is only known one candle later, so no market entry for it
                        if cn == 'leaves a gap (FVG)' and kind == 'now': continue
                        a, b = split(results(sel, kind, tp))
                        if len(a) < 20 or len(b) < 20: continue
                        tested += 1
                        if stat(a)[2] > 0.05 and stat(b)[2] > 0.05: passed += 1; rows.append((k, cn, kind, tp, stat(a), stat(b)))
        return tested, passed, rows
    real = {k: X.hard(k) for k in ks}
    t, p, rows = gate(real)
    ordinary = [(i, 1 if X.C[i] > X.O[i] else -1) for i in range(200, len(X.B) - 2)
                if X.T[i] >= START and 0.5 * X.atr[i-1] < X.H[i] - X.L[i] < 1.2 * X.atr[i-1] and X.C[i] != X.O[i]]
    cp = []; cbest = []
    for seed in range(3):
        r = random.Random(seed)
        fake = {k: sorted(r.sample(ordinary, min(len(S), len(ordinary)))) for k, S in real.items()}
        ft, fp, frows = gate(fake); cp.append(fp / max(ft, 1)); cbest.append(max((min(x[4][2], x[5][2]) for x in frows), default=0))
    print(f'\n  combinations {t}; positive in both halves {p} ({100*p/max(t,1):.0f}%). Zones from ORDINARY candles: {100*sum(cp)/3:.0f}% positive in both; best by luck {max(cbest):+.2f}R')
    def show(rr):
        for k, cn, kind, tp, a, b in rr:
            print(f'    >{k}x | {cn:30s} | {kind:5s} | {tp}R || n={a[0]:3d} win {a[1]:.0f}% {a[2]:+.2f}R || n={b[0]:3d} win {b[1]:.0f}% {b[2]:+.2f}R')
    print('  best weaker half:'); show(sorted(rows, key=lambda x: -min(x[4][2], x[5][2]))[:10])
    print('  highest win rate in the weaker half:'); show(sorted(rows, key=lambda x: -min(x[4][1], x[5][1]))[:8])
    c = {}
    for x in rows: c[x[1]] = c.get(x[1], 0) + 1
    print('  how often each condition shows up among winners:', dict(sorted(c.items(), key=lambda x: -x[1])))

    # stop hunts alone
    print('\n  STOP HUNTS alone (enter after the candle that hunted and closed back):')
    for tag, label in (('swing', 'old swing high/low'), ('equal', 'equal highs/lows'), ('day', "yesterday's high/low"), ('asia', 'Asian high/low')):
        S = [(i, d) for i, m in X.sweeps.items() for d, tags in m.items() if tag in tags and X.T[i] >= START and i + 2 < len(X.B)]
        for tp in (1, 2):
            a, b = split(results(S, 'now', tp))
            print(f'    {label:24s} {tp}R | Jun-Aug {txt(a)} | Sep-Nov {txt(b)}')

    # zones from hard candles still untouched near price
    last = X.C[-1]
    live = []
    for i, d in X.hard(2):
        lo, hi = X.zone(i, d)
        later = range(i + 1, len(X.B))
        if abs((lo + hi) / 2 - last) < 250 and not any((X.L[j] <= hi) if d == 1 else (X.H[j] >= lo) for j in range(i + 2, len(X.B))):
            live.append((lo, hi, d, X.T[i], (X.H[i] - X.L[i]) / X.atr[i-1]))
    print(f'\n  UNTOUCHED zones from candles >2x normal, near {last}:')
    for lo, hi, d, t, size in sorted(live, key=lambda z: -z[1]):
        print(f"    {'BUY ' if d == 1 else 'SELL'} {lo:.0f}-{hi:.0f}  from {PKT(t)} PKT, candle {size:.1f}x normal")
