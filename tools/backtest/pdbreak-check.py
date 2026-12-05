"""Stress test of one lead from smc-bt.py: the first candle of the day that goes past yesterday's high or low
AND closes beyond it; trade in that direction at the next open.
Checks: unseen 2024 data (H2 candles), buy vs sell, quarters, higher cost, exits replayed on M15,
and a control with the same direction and hour on random days. Usage: python3 pdbreak-check.py"""
import json, random, datetime as dt
from pathlib import Path
D = Path(__file__).resolve().parents[2] / 'trading-crew/workspace/data'
load = lambda n: sorted(json.load(open(D / f'bt-{n}.json')), key=lambda r: r['time'])[:-1]
T = lambda b: dt.datetime.fromtimestamp(b['time'], dt.UTC)

def prep(B):
    atr = [B[0]['high'] - B[0]['low']]
    for i in range(1, len(B)):
        tr = max(B[i]['high'] - B[i]['low'], abs(B[i]['high'] - B[i-1]['close']), abs(B[i]['low'] - B[i-1]['close']))
        atr.append((atr[-1] * 13 + tr) / 14)
    e = [B[0]['close']]
    for b in B[1:]: e.append(e[-1] + (b['close'] - e[-1]) * 2 / 201)
    return atr, e

def signals(B):
    days = {}
    key = lambda i: (T(B[i]) + dt.timedelta(hours=2)).date()
    for i in range(len(B)):
        hi, lo = days.get(key(i), (-1e9, 1e9)); days[key(i)] = (max(hi, B[i]['high']), min(lo, B[i]['low']))
    prev = dict(zip(list(days)[1:], list(days.values())[:-1]))
    used, out = set(), []
    for i in range(200, len(B) - 1):
        k = key(i)
        if k not in prev: continue
        for d, v, f in ((1, prev[k][0], 'high'), (-1, prev[k][1], 'low')):
            if d * B[i][f] > d * v and (k, d) not in used:
                used.add((k, d))
                if d * B[i]['close'] > d * v: out.append((i, d))
    return out

def sim(B, atr, i, d, stop, tp, cost, hours=48, fine=None, step=3600):
    e = B[i+1]['open']
    if stop == 'candle': risk = max(d * (e - (B[i]['low'] if d == 1 else B[i]['high'])), 0.5 * atr[i]) + 0.1 * atr[i]
    else: risk = atr[i]
    sl, t = e - d * risk, e + d * risk * tp
    path = B[i+1:i+1+hours]
    if fine:
        t0, t1 = B[i+1]['time'], path[-1]['time'] + step
        path = [b for b in fine if t0 <= b['time'] < t1]
    for b in path:
        if (b['low'] <= sl) if d == 1 else (b['high'] >= sl): return -1 - cost / risk
        if (b['high'] >= t) if d == 1 else (b['low'] <= t): return tp - cost / risk
    return d * (path[-1]['close'] - e) / risk - cost / risk

def line(label, x):
    if not x: print(f'  {label:34s} none'); return
    print(f'  {label:34s} n={len(x):4d}  win {100*sum(v > 0 for v in x)/len(x):3.0f}%  avg {sum(x)/len(x):+.2f}R  total {sum(x):+.1f}R')

EXITS = [('candle', 0.5), ('atr', 1), ('atr', 3)]
H1 = load('h1'); atr, ema = prep(H1); S = signals(H1)
H2 = load('h2'); atr2, ema2 = prep(H2); S2 = [(i, d) for i, d in signals(H2) if T(H2[i]).year == 2024]
M15 = load('m15')
for stop, tp in EXITS:
    for flt in ('all', 'with trend'):
        keep = lambda B, e, i, d: flt == 'all' or d * (B[i]['close'] - e[i]) > 0
        s = [(i, d) for i, d in S if keep(H1, ema, i, d)]
        run = lambda sel, cost=0.35: [sim(H1, atr, i, d, stop, tp, cost) for i, d in sel]
        print(f'\n===== stop {stop}, target {tp}R, {flt} =====')
        line('H1 2025-26 all', run(s))
        line('  buys only', run([x for x in s if x[1] == 1]))
        line('  sells only', run([x for x in s if x[1] == -1]))
        line('  cost 0.70 instead of 0.35', run(s, 0.7))
        q = {}
        for i, d in s: q.setdefault(f'{T(H1[i]).year}Q{(T(H1[i]).month-1)//3+1}', []).append((i, d))
        print('  by quarter (avg R): ' + '  '.join(f'{k} {sum(run(v))/len(v):+.2f}' for k, v in q.items()))
        line('UNSEEN 2024 Jun-Dec (H2 candles)', [sim(H2, atr2, i, d, stop, tp, 0.35, hours=24) for i, d in S2 if keep(H2, ema2, i, d)])
        recent = [(i, d) for i, d in s if H1[i+1]['time'] >= M15[0]['time'] and i + 48 < len(H1)]
        line('Jun-Nov 2026, exits on H1', run(recent))
        line('Jun-Nov 2026, exits on M15', [sim(H1, atr, i, d, stop, tp, 0.35, fine=M15) for i, d in recent])
        # control: same direction and hour, random candle from the same quarter
        pool = {}
        for j in range(200, len(H1) - 49): pool.setdefault((T(H1[j]).year, (T(H1[j]).month-1)//3, T(H1[j]).hour), []).append(j)
        avgs, wins = [], []
        for seed in range(200):
            rng = random.Random(seed)
            x = run([(rng.choice(pool[(T(H1[i]).year, (T(H1[i]).month-1)//3, T(H1[i]).hour)]), d) for i, d in s if i < len(H1) - 49])
            avgs.append(sum(x) / len(x)); wins.append(100 * sum(v > 0 for v in x) / len(x))
        real = run(s); a = sum(real) / len(real)
        print(f'  random entries, same direction+hour: win {sum(wins)/200:.0f}%  avg {sum(avgs)/200:+.2f}R; beat the real result in {sum(v >= a for v in avgs)}/200 runs')
