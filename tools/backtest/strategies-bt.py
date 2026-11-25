import warnings; warnings.filterwarnings('ignore')
import json, glob, datetime as dt, sys
from collections import defaultdict

D = '/home/dev/acme/trading-ai/trading-crew/workspace/data/'
bars = {}
for f in ['xauusd-m15.json', 'gold-m15-6wk.json', 'gold-m15-24nov.json', 'gold-m15-25nov.json']:
    try:
        for r in json.load(open(D + f)):
            bars[r['time']] = r
    except Exception as e:
        print('skip', f, e)
B = [bars[t] for t in sorted(bars)]
T = [dt.datetime.fromtimestamp(b['time'], dt.UTC) for b in B]
print('bars', len(B), T[0].date(), T[-1].strftime('%Y-%m-%d %H:%M'))

START = dt.datetime.fromisoformat(sys.argv[1]).replace(tzinfo=dt.UTC) if len(sys.argv) > 1 else None
COST = 0.35   # points per trade (spread)
HOLD = 32     # bars before timeout

# previous UTC-day high / low
day = defaultdict(lambda: [-1e9, 1e9])
for b, t in zip(B, T):
    d = day[t.date()]; d[0] = max(d[0], b['high']); d[1] = min(d[1], b['low'])
dates = sorted(day)
prev = {dates[i]: day[dates[i-1]] for i in range(1, len(dates))}

def window(t):
    m = t.hour * 60 + t.minute
    if 12*60 <= m < 16*60: return 'NY'
    if 30 <= m < 120: return 'Tokyo'
    return 'other'

def trade(i, direction, stop_pts):
    """enter at close of bar i. returns (R1, R2) with stop-first on same bar and timeout at close."""
    e = B[i]['close']
    risk = stop_pts + COST
    out = []
    for tp_r in (1, 2):
        tp = e + direction * stop_pts * tp_r
        sl = e - direction * stop_pts
        res = None
        for j in range(i + 1, min(i + 1 + HOLD, len(B))):
            hi, lo = B[j]['high'], B[j]['low']
            hit_sl = lo <= sl if direction > 0 else hi >= sl
            hit_tp = hi >= tp if direction > 0 else lo <= tp
            if hit_sl: res = -1.0; break
            if hit_tp: res = float(tp_r); break
        if res is None:
            last = B[min(i + HOLD, len(B) - 1)]['close']
            res = (direction * (last - e)) / stop_pts
        out.append(res - COST / stop_pts)
    return out

def signals(kind):
    """yield (i, direction, stop_pts, tag)"""
    seen = set()
    for i in range(100, len(B) - HOLD - 1):
        t = T[i]; p = prev.get(t.date())
        if not p: continue
        ph, pl = p
        b, pb = B[i], B[i-1]
        trend = -1 if b['close'] < B[i-96]['close'] else 1
        if kind == 'breakdown':       # close through previous-day low/high
            if pb['close'] >= pl and b['close'] < pl and ('L', t.date()) not in seen:
                seen.add(('L', t.date())); yield i, -1, 8.0, trend
            if pb['close'] <= ph and b['close'] > ph and ('H', t.date()) not in seen:
                seen.add(('H', t.date())); yield i, +1, 8.0, trend
        elif kind == 'sweep':          # wick through, close back, stop beyond the wick (6-10 pts only)
            if b['low'] < pl and b['close'] > pl and ('L', t.date()) not in seen:
                s = b['close'] - b['low'] + 1
                if 6 <= s <= 10:
                    seen.add(('L', t.date())); yield i, +1, s, trend
            if b['high'] > ph and b['close'] < ph and ('H', t.date()) not in seen:
                s = b['high'] - b['close'] + 1
                if 6 <= s <= 10:
                    seen.add(('H', t.date())); yield i, -1, s, trend

def stats(rows, label):
    if not rows:
        print(f'{label:46s} n=0'); return
    n = len(rows)
    r1 = sum(r[0] for r in rows) / n; r2 = sum(r[1] for r in rows) / n
    w1 = sum(1 for r in rows if r[0] > 0) / n * 100
    w2 = sum(1 for r in rows if r[1] > 0) / n * 100
    # worst losing streak at 2R
    streak = cur = 0
    for r in rows:
        cur = cur + 1 if r[1] < 0 else 0; streak = max(streak, cur)
    print(f'{label:46s} n={n:4d} win@1R {w1:3.0f}% avg {r1:+.2f}R | win@2R {w2:3.0f}% avg {r2:+.2f}R | worst loss streak {streak}')

for kind in ('breakdown', 'sweep'):
    print('\n=====', kind.upper(), '=====')
    S = [x for x in signals(kind) if START is None or T[x[0]] >= START]
    sets = {
        'all hours': lambda s: True,
        'in windows (NY+Tokyo)': lambda s: window(T[s[0]]) != 'other',
        'with 24h trend': lambda s: s[1] == s[3],
        'windows + with trend': lambda s: window(T[s[0]]) != 'other' and s[1] == s[3],
    }
    for name, f in sets.items():
        sel = [s for s in S if f(s)]
        stats([trade(i, d, st) for i, d, st, _ in sel], kind + ' | ' + name)
        stats([trade(i, -d, st) for i, d, st, _ in sel], 'MIRROR ' + kind + ' | ' + name)
    # first vs second half
    half = (S[len(S)//2][0] if S else 0)
    a = [s for s in S if s[0] < half]; b = [s for s in S if s[0] >= half]
    stats([trade(i, d, st) for i, d, st, _ in a], kind + ' | first half')
    stats([trade(i, d, st) for i, d, st, _ in b], kind + ' | second half')
    # month by month at 2R
    by = defaultdict(list)
    for i, d, st, _ in S: by[T[i].strftime('%Y-%m')].append(trade(i, d, st))
    print('by month (n, avg R @2R):', ', '.join(f'{m}: {len(v)}, {sum(x[1] for x in v)/len(v):+.2f}' for m, v in sorted(by.items())))
