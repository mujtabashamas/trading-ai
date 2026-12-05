"""Checks on the H1 trend-line break (with the trend, stop <= 3 ATR): 2024 data it has not seen (2h and 4h candles),
random-entry control (same direction, same stop distance, random hours), and the trades since 23 Nov. Usage: python3 tori-check.py"""
import random
from pathlib import Path
src = Path(__file__).with_name('new-strategies-bt.py').read_text().split("if __name__ == '__main__':")[0]
exec(src)

def trades(x, hi, lo, since, until, maxd=3, trend=True):
    """same as tori() but returns detail"""
    out = []; busy = -1; line = lambda b, k: b[2] + b[3] * (k - b[0])
    for i in range(210, x.N - 2):
        if i <= busy or not since <= x.t[i] < until: continue
        for falling, d in ((True, 1), (False, -1)):
            br = best_line(x, hi if falling else lo, i, falling)
            if not br: continue
            if not ((x.C[i-1] <= line(br, i-1) and x.C[i] > line(br, i)) if falling else (x.C[i-1] >= line(br, i-1) and x.C[i] < line(br, i))): continue
            if trend and d * (x.C[i] - x.e200[i]) <= 0: continue
            sb = best_line(x, lo if falling else hi, i, not falling)
            if not sb: continue
            sv = line(sb, i)
            if (d == 1 and sv >= x.C[i]) or (d == -1 and sv <= x.C[i]): continue
            e = x.O[i+1]; stop = sv - d * 0.1 * x.atr[i]; risk = d * (e - stop)
            if not (0.5 * x.atr[i] <= risk <= maxd * x.atr[i]): continue
            res = None
            for j in range(i + 1, min(i + 101, x.N)):
                s_now = line(sb, j) - d * 0.1 * x.atr[j]
                if (x.L[j] <= s_now) if d == 1 else (x.H[j] >= s_now): res = d * (s_now - e); break
                if d * (x.C[j] - line(sb, j)) < 0: res = d * (x.C[j] - e); break
            if res is None: j = min(i + 100, x.N - 1); res = d * (x.C[j] - e)
            out.append(dict(i=i, d=d, e=e, risk=risk, r=(res - COST) / risk, pts=res - COST, when=x.pkt[i], j=j)); busy = j
            break
    return out

for name in ('h2', 'h4'):
    x = X(name); hi, lo = pivots(x)
    for label, a, b in (('Jun-Dec 2024 (unseen)', '2024-06-01', '2025-02-01'), ('2025', '2025-02-01', '2026-01-01'), ('2026', '2026-01-01', '2027-01-01')):
        t = trades(x, hi, lo, utc(a), utc(b))
        print(f'{name.upper()} {label:24s} {stat([z["r"] for z in t])}')

x = X('h1'); hi, lo = pivots(x)
real = trades(x, hi, lo, utc('2025-02-01'), utc('2027-01-01'))
print('\nH1 all', stat([z['r'] for z in real]), '| buys', stat([z['r'] for z in real if z['d'] == 1]), '| sells', stat([z['r'] for z in real if z['d'] == -1]))
# control: random bar in same quarter and hour, same direction, same risk; same exit idea simplified to risk-based fixed stop and a 1-bar-close-through-line exit is not available, so compare with 2R fixed
def fixed2(x, i, d, risk, tp=2):
    e = x.O[i+1]; sl, t = e - d * risk, e + d * risk * tp
    for j in range(i + 1, min(i + 101, x.N)):
        if (x.L[j] <= sl) if d == 1 else (x.H[j] >= sl): return (-risk - COST) / risk
        if (x.H[j] >= t) if d == 1 else (x.L[j] <= t): return (tp * risk - COST) / risk
    j = min(i + 100, x.N - 1); return (d * (x.C[j] - e) - COST) / risk
pool = {}
for i in range(210, x.N - 120): pool.setdefault((x.pkt[i].year, (x.pkt[i].month - 1) // 3, x.pkt[i].hour), []).append(i)
rl = [fixed2(x, z['i'], z['d'], z['risk']) for z in real]
av = []
for seed in range(300):
    r = random.Random(seed); av.append(sum(fixed2(x, r.choice(pool[(z['when'].year, (z['when'].month - 1) // 3, z['when'].hour)]), z['d'], z['risk']) for z in real) / len(real))
print(f'fixed 2R version: real {sum(rl)/len(rl):+.2f}R | random entries same direction/hour/stop {st.mean(av):+.2f}R; random beat real in {sum(v >= sum(rl)/len(rl) for v in av)}/300 runs')
print('\ntrades since 23 Nov (H1, with trend):')
for z in real:
    if z['when'] >= dt.datetime(2026, 11, 23, tzinfo=dt.UTC):
        print(f"  {z['when']:%d %b %H:%M} {'buy ' if z['d'] == 1 else 'sell'} entry {z['e']:.1f} stop distance {z['risk']:.0f} pts -> {z['pts']:+.1f} pts ({z['r']:+.2f}R)")
mon = {}
for z in real: mon[z['when'].strftime('%y-%m')] = mon.get(z['when'].strftime('%y-%m'), 0) + z['pts']
print('points by month:', ' '.join(f'{k}:{v:+.0f}' for k, v in mon.items()))
print('losing run:', max((len(list(g)) for k, g in __import__('itertools').groupby([z['r'] < 0 for z in real]) if k), default=0), '| avg stop', round(st.mean(z['risk'] for z in real), 1), 'pts, median hold', st.median(z['j'] - z['i'] for z in real), 'candles')
