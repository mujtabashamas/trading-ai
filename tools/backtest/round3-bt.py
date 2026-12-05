"""Round 3: entry and exit tweaks on the day-level breaks (H1 close), news days, and past Decembers.
Usage: python3 round3-bt.py"""
import json, statistics as st, datetime as dt
from pathlib import Path
exec(Path(__file__).with_name('round2-bt.py').read_text().split("H1 = Data('h1'")[0])
H1, H2 = Data('h1', 3600), Data('h2', 7200)

def trade(X, i, d, v, entry, exit_, scale=1.0, hs=1):
    """scale shrinks ATR for 2h candles; hs = hours per candle. returns R or None if not filled"""
    a = X.atr[i] * scale
    k = i + 1
    if entry == 'next open': e = X.O[k]
    else:
        lim = v if entry == 'limit back at the broken level' else X.C[i] - d * 0.5 * a
        for k in range(i + 1, min(i + 1 + 12 // hs, X.N)):
            if (X.L[k] <= lim) if d == 1 else (X.H[k] >= lim): e = lim; break
        else: return None
    risk = a; sl = e - d * risk
    hold = {'hold 24h': 24, 'hold 96h': 96}.get(exit_, 48) // hs
    tp = {'target 1R': 1, 'target 2R': 2, 'target 3R': 3, 'hold 24h': 3, 'hold 96h': 3, 'breakeven at 1R, target 3R': 3,
          'half off at 1R, rest to 3R at breakeven': 3, 'target 5R': 5}.get(exit_, 99)
    booked, size, best = 0.0, 1.0, e
    end = min(k + hold, X.N)
    if exit_ == 'close at end of day': end = X.days[X.day[k]]['last'] + 1
    for j in range(k, end):
        hi, lo = X.H[j], X.L[j]
        if (lo <= sl) if d == 1 else (hi >= sl): return booked + size * d * (sl - e) / risk - COST / risk
        if j == k and entry != 'next open': continue
        t = e + d * risk * tp
        if size == 1 and exit_.startswith('half') and ((hi >= e + risk) if d == 1 else (lo <= e - risk)): booked, size, sl = 0.5, 0.5, e
        if (hi >= t) if d == 1 else (lo <= t): return booked + size * tp - COST / risk
        best = max(best, hi) if d == 1 else min(best, lo)
        if exit_.startswith('breakeven') and d * (best - e) >= risk: sl = e
        if exit_.startswith('trail'):
            n = float(exit_.split()[1].split('x')[0])
            sl = max(sl, best - n * a) if d == 1 else min(sl, best + n * a)
    return booked + size * d * (X.C[end-1] - e) / risk - COST / risk

def run(X, sig, entry, exit_, scale=1.0, hs=1):
    return [(i, d, r) for i, d, v in sig for r in [trade(X, i, d, v, entry, exit_, scale, hs)] if r is not None]

SIG = {n: H1.pdays(n) for n in (1, 5)}
SIG2 = {n: [x for x in H2.pdays(n) if H2.T[x[0]].year == 2024] for n in (1, 5)}
EXITS = ['target 1R', 'target 2R', 'target 3R', 'target 5R', 'breakeven at 1R, target 3R', 'half off at 1R, rest to 3R at breakeven',
         'trail 1.5xATR', 'trail 3xATR', 'close at end of day', 'hold 24h', 'hold 96h']
def row(label, res, res2, X=H1):
    p = [[r for i, d, r in res if X.period(i) == q] for q in range(3)]
    al = [r for i, d, r in res]; b = [r for i, d, r in res2]
    streak = m = 0
    for r in al:
        streak = streak + 1 if r < 0 else 0; m = max(m, streak)
    print(f'  {label:42s} n={len(al):3d} win {stat(al)[1]:3.0f}% {stat(al)[2]:+.2f}R | periods ' + ' '.join(f'{stat(x)[2]:+.2f}' for x in p)
          + f' | 2024 {stat(b)[2]:+.2f} (win {stat(b)[1]:.0f}%) | losing run {m}')

for n in (1, 5):
    print(f'\n##### {n}-day break. Stop 1x ATR. All 2025-26, three periods, unseen 2024')
    print(' EXIT TWEAKS (entry at next open)')
    for ex in EXITS: row(ex, run(H1, SIG[n], 'next open', ex), run(H2, SIG2[n], 'next open', ex, 0.707, 2))
    print(' ENTRY TWEAKS (target 3R)')
    for en in ('next open', 'limit half an ATR back', 'limit back at the broken level'):
        row(en, run(H1, SIG[n], en, 'target 3R'), run(H2, SIG2[n], en, 'target 3R', 0.707, 2))

print('\n##### NEWS DAYS (1-day break, next open): average R by kind of day, 2025-26')
fomc = {dt.date.fromisoformat(x) for x in ('2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 2025-10-29 2025-12-10 '
        '2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28').split()}
for ex in ('target 1R', 'target 3R'):
    g = {'first Friday (jobs report)': [], 'Fed decision day': [], 'all other days': []}
    for i, d, r in run(H1, SIG[1], 'next open', ex):
        day = H1.day[i]
        k = 'first Friday (jobs report)' if day.weekday() == 4 and day.day <= 7 else 'Fed decision day' if day in fomc else 'all other days'
        g[k].append(r)
    print(f'  {ex}: ' + ' | '.join(f'{k}: {txt(v)}' for k, v in g.items()))
rng = {}
for k, x in H1.days.items():
    kind = 'jobs Friday' if k.weekday() == 4 and k.day <= 7 else 'Fed day' if k in fomc else 'other'
    rng.setdefault(kind, []).append(100 * (x['h'] - x['l']) / x['o'])
print('  typical day range as % of price: ' + ', '.join(f'{k} {st.median(v):.2f}% (n={len(v)})' for k, v in rng.items()))

print('\n##### DECEMBERS')
for label, X, year, scale, hs in (('Dec 2024 (2h candles)', H2, 2024, 0.707, 2), ('Dec 2025 (H1)', H1, 2025, 1, 1)):
    for n in (1, 5):
        sig = [x for x in X.pdays(n) if X.T[x[0]].year == year and X.T[x[0]].month == 12]
        for ex in ('target 1R', 'target 3R'):
            al = [r for i, d, r in run(X, sig, 'next open', ex, scale, hs)]
            print(f'  {label:22s} {n}-day break {ex}: {txt(al)} total {sum(al):+.1f}R')
D = H1
months = {}
for k, x in D.days.items(): months.setdefault((k.year, k.month), []).append(x)
raw = json.load(open(D / 'gold-d1-oanda.json'))
dd = {}
for b in sorted(raw, key=lambda r: r['time']):
    t = dt.datetime.fromtimestamp(b['time'], dt.UTC) + dt.timedelta(hours=3)
    if t.year >= 2000 and b['time'] > 0: dd.setdefault((t.year, t.month), []).append(b)
dd = {k: v for k, v in dd.items() if len(v) > 15}
ret = {k: 100 * (v[-1]['close'] / v[0]['open'] - 1) for k, v in dd.items()}
rg = {k: st.mean(100 * (b['high'] - b['low']) / b['open'] for b in v) for k, v in dd.items()}
dec = [k for k in dd if k[1] == 12]
print(f'  {len(dec)} Decembers from 2000: up {sum(ret[k] > 0 for k in dec)}, average month move {st.mean(ret[k] for k in dec):+.1f}%; daily range {st.mean(rg[k] for k in dec):.2f}% vs all months {st.mean(rg.values()):.2f}%')
print('  last 8: ' + ', '.join(f'{y} {ret[(y, 12)]:+.1f}%' for y, m in dec[-8:]))
def half(k, first): v = [b for b in dd[k] if ((dt.datetime.fromtimestamp(b['time'], dt.UTC) + dt.timedelta(hours=3)).day <= 15) == first]; return v
for first, label in ((True, 'Dec 1-15'), (False, 'Dec 16-31')):
    print(f'  {label}: daily range {st.mean(100*(b["high"]-b["low"])/b["open"] for k in dec for b in half(k, first)):.2f}%, up in {sum(half(k, first)[-1]["close"] > half(k, first)[0]["open"] for k in dec)}/{len(dec)}')

print('\n##### MONTH BY MONTH, 5-day break, target 3R (R = amount risked per trade)')
m = {}
for i, d, r in run(H1, SIG[5], 'next open', 'target 3R'): m.setdefault(H1.T[i].strftime('%y-%m'), []).append(r)
print('  ' + '  '.join(f'{k}:{sum(v):+.1f}({len(v)})' for k, v in m.items()))
