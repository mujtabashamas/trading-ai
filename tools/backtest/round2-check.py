"""Checks on the round-2 leads: unseen 2024 (H2 candles, stop scaled to H1 size), buys/sells, quarters,
random entries with the same direction and hour. Usage: python3 round2-check.py"""
import random, statistics as st
from pathlib import Path
src = Path(__file__).with_name('round2-bt.py').read_text().split("H1 = Data('h1'")[0]
exec(src)
H1, H2 = Data('h1', 3600), Data('h2', 7200)

def sim2(d_, i, d, stop, tp, hold, scale):
    e = d_.O[i+1]; risk = stop * d_.atr[i] * scale
    sl, t = e - d * risk, e + d * risk * tp
    end = min(i + 1 + hold, d_.N)
    for j in range(i + 1, end):
        if (d_.L[j] <= sl) if d == 1 else (d_.H[j] >= sl): return -1 - COST / risk
        if (d_.H[j] >= t) if d == 1 else (d_.L[j] <= t): return tp - COST / risk
    return d * (d_.C[end-1] - e) / risk - COST / risk

def london(X, atr_scale):
    out = []
    for i in range(200, X.N - 1):
        if (X.T[i] + dt.timedelta(seconds=X.step)).hour == 7:
            m = X.C[i] - X.O[X.days[X.day[i]]['first']]
            d = 1 if m > 0 else -1
            if abs(m) > 2 * X.atr[i] * atr_scale and d * (X.C[i] - X.e200[i]) > 0: out.append((i, d))
    return out

def make(X, kind, scale):
    if kind == 'London': return london(X, scale)
    n = int(kind.split('-')[0])
    s = [(i, d) for i, d, v in X.pdays(n)]
    if '5d-dir' in kind:
        s = [(i, d) for i, d in s if len(X.prior(i, 5)) == 5 and d * (X.prior(i)[0]['c'] - X.prior(i, 5)[0]['c']) > 0]
    return s

def line(label, x):
    if not x: print(f'  {label:28s} none'); return
    print(f'  {label:28s} n={len(x):4d}  win {100*sum(v > 0 for v in x)/len(x):3.0f}%  avg {sum(x)/len(x):+.2f}R')

for kind, name in (('1-day', 'yesterday high/low break'), ('1-day 5d-dir', 'yesterday break, same way as the 5-day move'),
                   ('3-day', '3-day high/low break'), ('5-day', '5-day high/low break'), ('London', 'London open follows the Asian move, with trend')):
    S = make(H1, kind, 1); S2 = [(i, d) for i, d in make(H2, kind, 0.707) if H2.T[i].year == 2024]
    for stop, tp in ((1, 1), (1, 3), (3, 1)):
        print(f'\n== {name} | stop {stop}xATR target {tp}R')
        real = [sim2(H1, i, d, stop, tp, 48, 1) for i, d in S]
        line('2025-26 (H1)', real)
        line('  buys', [v for v, (i, d) in zip(real, S) if d == 1]); line('  sells', [v for v, (i, d) in zip(real, S) if d == -1])
        line('unseen 2024 (H2)', [sim2(H2, i, d, stop, tp, 24, 0.707) for i, d in S2])
        pool = {}
        for j in range(200, H1.N - 49): pool.setdefault((H1.T[j].year, (H1.T[j].month - 1) // 3, H1.T[j].hour), []).append(j)
        sel = [(i, d) for i, d in S if i < H1.N - 49]
        av, wn = [], []
        for seed in range(200):
            r = random.Random(seed)
            x = [sim2(H1, r.choice(pool[(H1.T[i].year, (H1.T[i].month - 1) // 3, H1.T[i].hour)]), d, stop, tp, 48, 1) for i, d in sel]
            av.append(sum(x) / len(x)); wn.append(100 * sum(v > 0 for v in x) / len(x))
        a = sum(real) / len(real)
        print(f'  random: win {st.mean(wn):.0f}% avg {st.mean(av):+.2f}R; beat real in {sum(v >= a for v in av)}/200')
        streak = m = 0
        for v in real:
            streak = streak + 1 if v < 0 else 0; m = max(m, streak)
        print(f'  per month {len(S)/22.4:.1f}; longest losing run {m}; stop now about {stop*st.median(H1.atr[i] for i, d in S[-30:]):.0f} pts')
