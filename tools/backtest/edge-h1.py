"""Rolling walk-forward on 22 months of gold H1 (rally AND fall).
For each fold: pick the best config on 6 months of TRAIN, then trade it on the next 3 months it has never seen.
Pooled test results over all folds are the honest numbers. Stops are ATR-based so 2025 and 2026 prices compare.
Usage: python3 edge-h1.py"""
import warnings; warnings.filterwarnings('ignore')
import json, random, itertools, datetime as dt
from collections import defaultdict

C0 = json.load(open('/home/dev/acme/trading-ai/trading-crew/workspace/data/gold-h1-long.json'))
B = sorted(C0, key=lambda r: r['time']); N = len(B)
TS = [dt.datetime.fromtimestamp(b['time'], dt.UTC) for b in B]
O = [b['open'] for b in B]; H = [b['high'] for b in B]; L = [b['low'] for b in B]; C = [b['close'] for b in B]
COST = 0.35; HOLD = 24

def ema(span):
    k = 2 / (span + 1); o = [C[0]]
    for x in C[1:]: o.append(o[-1] + k * (x - o[-1]))
    return o
E = {20: ema(20), 50: ema(50)}
ATR = [0.0] * N
for i in range(1, N):
    tr = max(H[i] - L[i], abs(H[i] - C[i-1]), abs(L[i] - C[i-1]))
    ATR[i] = tr if i < 15 else (ATR[i-1] * 13 + tr) / 14
RSI = [50.0] * N; g = l = 0
for i in range(1, N):
    ch = C[i] - C[i-1]; u = max(ch, 0); d = max(-ch, 0)
    if i <= 14: g += u / 14; l += d / 14
    else: g = (g * 13 + u) / 14; l = (l * 13 + d) / 14
    RSI[i] = 100 - 100 / (1 + g / l) if l else 100
def trend(i, lb): return 1 if C[i] > C[i-lb] else -1

# previous-day high / low for each bar
dh = {}; dl = {}
for i in range(N):
    k = TS[i].date(); dh[k] = max(dh.get(k, -1e9), H[i]); dl[k] = min(dl.get(k, 1e9), L[i])
days = sorted(dh); pd = {days[j]: (dh[days[j-1]], dl[days[j-1]]) for j in range(1, len(days))}

R0 = range(120, N - HOLD - 1)
def f_pull(span, lb):
    s = []; e = E[span]
    for i in R0:
        t = trend(i, lb)
        if t > 0 and L[i] <= e[i] < C[i] and C[i] > O[i]: s.append((i, 1))
        elif t < 0 and H[i] >= e[i] > C[i] and C[i] < O[i]: s.append((i, -1))
    return s
def f_don(lb, wt):
    s = []
    for i in R0:
        hi = max(H[i-lb:i]); lo = min(L[i-lb:i]); t = trend(i, 24)
        if C[i] > hi and C[i-1] <= hi and (not wt or t > 0): s.append((i, 1))
        elif C[i] < lo and C[i-1] >= lo and (not wt or t < 0): s.append((i, -1))
    return s
def f_rsi(lo, hi, wt):
    s = []
    for i in R0:
        t = trend(i, 24)
        if RSI[i-1] < lo <= RSI[i] and (not wt or t > 0): s.append((i, 1))
        elif RSI[i-1] > hi >= RSI[i] and (not wt or t < 0): s.append((i, -1))
    return s
def f_cross(wt):
    s = []
    for i in R0:
        if C[i-1] <= E[50][i-1] and C[i] > E[50][i] and E[20][i] > E[50][i]: s.append((i, 1))
        elif C[i-1] >= E[50][i-1] and C[i] < E[50][i] and E[20][i] < E[50][i]: s.append((i, -1))
    return s
def f_orb(wt):
    s = []; seen = set()
    for i in R0:
        if TS[i].hour == 12: rng = (H[i], L[i]); key = TS[i].date(); cur = (key, rng)
        if TS[i].hour in (13, 14, 15) and 'cur' in dir() and cur[0] == TS[i].date() and TS[i].date() not in seen:
            hi, lo = cur[1]; t = trend(i, 24)
            if C[i] > hi and (not wt or t > 0): s.append((i, 1)); seen.add(TS[i].date())
            elif C[i] < lo and (not wt or t < 0): s.append((i, -1)); seen.add(TS[i].date())
    return s
def f_pd(kind, wt):
    s = []; seen = set()
    for i in R0:
        p = pd.get(TS[i].date())
        if not p: continue
        ph, pl = p; t = trend(i, 24)
        for key, cond, dr in (('H', kind == 'break' and C[i] > ph and C[i-1] <= ph or kind == 'reject' and H[i] > ph and C[i] < ph, 1 if kind == 'break' else -1),
                              ('L', kind == 'break' and C[i] < pl and C[i-1] >= pl or kind == 'reject' and L[i] < pl and C[i] > pl, -1 if kind == 'break' else 1)):
            if cond and (TS[i].date(), key) not in seen and (not wt or dr == t):
                seen.add((TS[i].date(), key)); s.append((i, dr))
    return s

CFG = {}
for sp, lb in itertools.product((20, 50), (24, 72)): CFG[f'pullback ema{sp} trend{lb}h'] = f_pull(sp, lb)
for lb, wt in itertools.product((12, 24, 48), (False, True)): CFG[f'breakout {lb}h-high/low with_trend={wt}'] = f_don(lb, wt)
for (lo, hi), wt in itertools.product(((20, 80), (25, 75), (30, 70)), (False, True)): CFG[f'rsi {lo}/{hi} with_trend={wt}'] = f_rsi(lo, hi, wt)
CFG['ema20/50 cross'] = f_cross(False)
for wt in (False, True): CFG[f'NY opening-range break with_trend={wt}'] = f_orb(wt)
for kind, wt in itertools.product(('break', 'reject'), (False, True)): CFG[f'prev-day {kind} with_trend={wt}'] = f_pd(kind, wt)
print(f'bars {N}  {TS[0].date()} -> {TS[-1].date()}   idea-configs {len(CFG)}')

def sim(i, d, sm, tp):
    st = sm * ATR[i]; e = C[i]; sl = e - d * st; tpp = e + d * st * tp; cr = COST / st
    for j in range(i + 1, min(i + 1 + HOLD, N)):
        if (L[j] <= sl) if d > 0 else (H[j] >= sl): return -1 - cr, j
        if (H[j] >= tpp) if d > 0 else (L[j] <= tpp): return tp - cr, j
    jj = min(i + HOLD, N - 1); return d * (C[jj] - e) / st - cr, jj
def run(sigs, sm, tp, flip=False):
    busy = -1; out = []
    for i, d in sigs:
        if i <= busy: continue
        r, j = sim(i, -d if flip else d, sm, tp); busy = j; out.append((i, r))
    return out

GRID = list(itertools.product((1.0, 1.5), (0.5, 1, 2)))
TR = {}; MI = {}
for name, sg in CFG.items():
    for sm, tp in GRID:
        TR[(name, sm, tp)] = run(sg, sm, tp); MI[(name, sm, tp)] = run(sg, sm, tp, True)

def stat(tr):
    n = len(tr)
    if not n: return dict(n=0, avg=0.0, win=0.0, pf=0.0)
    rs = [r for _, r in tr]; w = sum(r for r in rs if r > 0); lo = -sum(r for r in rs if r < 0)
    return dict(n=n, avg=sum(rs) / n, win=sum(1 for r in rs if r > 0) / n * 100, pf=w / lo if lo else 9.99)
def sl(tr, a, b): return [x for x in tr if a <= x[0] < b]
def boot(tr, n=2000):
    rs = [r for _, r in tr]
    if len(rs) < 20: return float('nan')
    random.seed(3); c = 0
    for _ in range(n):
        if sum(random.choice(rs) for _ in rs) / len(rs) <= 0: c += 1
    return c / n

# rolling folds: 6 months train, 3 months test, slide 3 months
def idx_at(d):
    for i in range(N):
        if TS[i] >= d: return i
    return N
start = TS[0].replace(hour=0, minute=0, second=0)
def addm(d, m):
    y = d.year + (d.month - 1 + m) // 12; mo = (d.month - 1 + m) % 12 + 1; return d.replace(year=y, month=mo)
folds = []
k = 0
while True:
    a = addm(start, 3 * k); b = addm(a, 6); c = addm(b, 3)
    if idx_at(b) >= N - 50: break
    folds.append((idx_at(a), idx_at(b), min(idx_at(c), N))); k += 1
print(f'folds: {len(folds)}  (train 6 months -> test next 3 months, sliding)')

fam = lambda nm: nm.split(' with_trend')[0].split(' trend')[0].split(' ema')[0].split(' 1')[0] if False else nm.split(' ')[0] + (' ' + nm.split(' ')[1] if nm.startswith(('prev-day', 'NY', 'ema20')) else '')
pooled = defaultdict(list); pooled_m = defaultdict(list); fold_pos = defaultdict(list)
overall = []; overall_m = []; pick_log = []
for (a, b, c) in folds:
    best_overall = None
    byfam = {}
    for key in TR:
        trn = sl(TR[key], a, b)
        if len(trn) < 30: continue
        s = stat(trn)['avg']; f = fam(key[0])
        if f not in byfam or s > byfam[f][0]: byfam[f] = (s, key)
        if best_overall is None or s > best_overall[0]: best_overall = (s, key)
    for f, (s, key) in byfam.items():
        t = sl(TR[key], b, c); m = sl(MI[key], b, c)
        pooled[f] += t; pooled_m[f] += m; fold_pos[f].append(stat(t)['avg'] if t else None)
    if best_overall:
        s, key = best_overall; t = sl(TR[key], b, c); m = sl(MI[key], b, c)
        overall += t; overall_m += m
        pick_log.append((TS[b].date(), key, s, stat(t)))

print('\nBEST CONFIG OF EACH IDEA CHOSEN ON TRAIN, TRADED ON UNSEEN TEST, ALL FOLDS POOLED')
print(f'{"idea":34s} {"trades":>6s} {"win%":>5s} {"avgR":>6s} {"profit factor":>13s} {"folds +":>8s} {"p(edge<=0)":>10s} | mirror avgR')
for f in sorted(pooled, key=lambda f: -stat(pooled[f])['avg']):
    s = stat(pooled[f]); fp = [x for x in fold_pos[f] if x is not None]
    print(f'{f[:34]:34s} {s["n"]:6d} {s["win"]:5.0f} {s["avg"]:+6.2f} {s["pf"]:13.2f} {sum(1 for x in fp if x > 0):3d}/{len(fp):<4d} {boot(pooled[f]):10.2f} | {stat(pooled_m[f])["avg"]:+.2f}')

s = stat(overall)
print(f'\nONE SELECTOR (each fold: pick the single best config of all {len(TR)} on train, trade it on test):')
print(f'  trades {s["n"]}  win {s["win"]:.0f}%  avgR {s["avg"]:+.3f}  profit factor {s["pf"]:.2f}  p(edge<=0)={boot(overall):.2f}   mirror avgR {stat(overall_m)["avg"]:+.3f}')
for d, key, trs, ts in pick_log:
    print(f'   from {d}: {key[0][:38]:38s} stop {key[1]}xATR {key[2]}R | train {trs:+.2f}R -> test n={ts["n"]} win {ts["win"]:.0f}% avg {ts["avg"]:+.2f}R')

# the win-rate trap, shown on the data: same entries, different payoff shapes
print('\nWIN-RATE TRAP (all 24 breakout/pullback/rsi configs pooled, all years): higher win rate is not higher profit')
for sm, tp in GRID:
    rs = []
    for key in TR:
        if key[1] == sm and key[2] == tp: rs += TR[key]
    st = stat(rs); print(f'  stop {sm}xATR target {tp}R: win {st["win"]:.0f}%  avgR {st["avg"]:+.3f}  (n={st["n"]})')

# ---- robustness of the NY opening-range idea: every setting, every quarter (no picking) ----
print('\nNY OPENING-RANGE BREAK: ALL SETTINGS, ALL 22 MONTHS (no selection). avgR per quarter:')
qs = []
q = start
while idx_at(q) < N - 5:
    qs.append((q, addm(q, 3))); q = addm(q, 3)
print('  ' + ' ' * 46 + ' '.join(f'{a.strftime("%y-%m"):>6s}' for a, _ in qs) + '   ALL   n    win%  pf')
for wt in (False, True):
    for sm, tp in GRID:
        tr = TR[(f'NY opening-range break with_trend={wt}', sm, tp)]
        cells = []
        for a, b in qs:
            t = sl(tr, idx_at(a), idx_at(b)); cells.append(f'{stat(t)["avg"]:+6.2f}' if len(t) >= 5 else '   n/a')
        s = stat(tr)
        print(f'  with_trend={str(wt):5s} stop {sm}xATR target {tp:<3}R              ' + ' '.join(cells) + f'  {s["avg"]:+.2f} {s["n"]:4d} {s["win"]:4.0f}% {s["pf"]:.2f}')
# direction split of the best-looking setting
tr = TR[('NY opening-range break with_trend=False', 1.5, 2)]
print('\n  direction split (with_trend=False, 1.5xATR, 2R):')
for dname, dd in (('up-breaks (buy)', 1), ('down-breaks (sell)', -1)):
    sig = [(i, d) for i, d in CFG['NY opening-range break with_trend=False'] if d == dd]
    t = run(sig, 1.5, 2); s = stat(t); print(f'   {dname:20s} n={s["n"]:4d} win {s["win"]:3.0f}% avgR {s["avg"]:+.2f} pf {s["pf"]:.2f}')
