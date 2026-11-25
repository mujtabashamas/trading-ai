"""Walk-forward edge search on gold M15.
Pick the best config of each idea on the TRAIN period, then report it on the untouched TEST period,
next to its mirror (opposite direction) and drift baselines. Usage: python3 edge-search.py [split-date]"""
import warnings; warnings.filterwarnings('ignore')
import json, sys, random, datetime as dt, itertools
from collections import defaultdict

D = '/home/dev/acme/trading-ai/trading-crew/workspace/data/'
bars = {}
for f in ['xauusd-m15.json', 'gold-m15-6wk.json', 'gold-m15-24nov.json', 'gold-m15-25nov.json']:
    for r in json.load(open(D + f)):
        bars[r['time']] = r
B = [bars[t] for t in sorted(bars)]
N = len(B)
T = [dt.datetime.fromtimestamp(b['time'], dt.UTC) for b in B]
O = [b['open'] for b in B]; H = [b['high'] for b in B]; L = [b['low'] for b in B]; C = [b['close'] for b in B]
SPLIT_DT = dt.datetime.fromisoformat(sys.argv[1] if len(sys.argv) > 1 else '2026-09-25').replace(tzinfo=dt.UTC)
SPLIT = next(i for i in range(N) if T[i] >= SPLIT_DT)
COST = 0.35
HOLD = 32
print(f'bars {N}  {T[0].date()} -> {T[-1].strftime("%Y-%m-%d %H:%M")}  split at {T[SPLIT].date()} (train {SPLIT} bars, test {N-SPLIT} bars)')
print(f'price move: train {C[0]:.0f} -> {C[SPLIT]:.0f}, test {C[SPLIT]:.0f} -> {C[-1]:.0f}')

def ema(span):
    k = 2 / (span + 1); out = [C[0]]
    for x in C[1:]: out.append(out[-1] + k * (x - out[-1]))
    return out
EMA = {20: ema(20), 50: ema(50)}

def rsi14():
    g = l = 0; out = [50.0] * N
    for i in range(1, N):
        ch = C[i] - C[i-1]; up = max(ch, 0); dn = max(-ch, 0)
        if i <= 14: g += up / 14; l += dn / 14
        else: g = (g * 13 + up) / 14; l = (l * 13 + dn) / 14
        out[i] = 100 - 100 / (1 + g / l) if l else 100
    return out
RSI = rsi14()

def in_win(t):
    m = t.hour * 60 + t.minute
    return 12 * 60 <= m < 16 * 60 or 30 <= m < 120

def trend(i):
    return 1 if C[i] > C[i-96] else -1

def sim(i, d, stop, tp):
    e = C[i]; sl = e - d * stop; tpp = e + d * stop * tp
    for j in range(i + 1, min(i + 1 + HOLD, N)):
        if (L[j] <= sl) if d > 0 else (H[j] >= sl): return -1 - COST / stop, j
        if (H[j] >= tpp) if d > 0 else (L[j] <= tpp): return tp - COST / stop, j
    jj = min(i + HOLD, N - 1)
    return d * (C[jj] - e) / stop - COST / stop, jj

def run(sigs, stop, tp, flip=False):
    busy = -1; out = []
    for i, d in sigs:
        if i <= busy: continue
        r, j = sim(i, -d if flip else d, stop, tp)
        busy = j; out.append((i, r))
    return out

def stat(tr):
    n = len(tr)
    if not n: return (0, 0.0, 0.0)
    rs = [r for _, r in tr]
    return (n, sum(rs) / n, sum(1 for r in rs if r > 0) / n * 100)

def split(tr): return [x for x in tr if x[0] < SPLIT], [x for x in tr if x[0] >= SPLIT]

# ---- signal families ----
RNG = range(100, N - HOLD - 1)
def fam_pullback(span, win):
    s = []; E = EMA[span]
    for i in RNG:
        if win and not in_win(T[i]): continue
        tr = trend(i)
        if tr > 0 and L[i] <= E[i] and C[i] > E[i] and C[i] > O[i]: s.append((i, 1))
        elif tr < 0 and H[i] >= E[i] and C[i] < E[i] and C[i] < O[i]: s.append((i, -1))
    return s

def fam_donchian(lb, with_trend, win):
    s = []
    for i in RNG:
        if win and not in_win(T[i]): continue
        hi = max(H[i-lb:i]); lo = min(L[i-lb:i]); tr = trend(i)
        if C[i] > hi and C[i-1] <= hi and (not with_trend or tr > 0): s.append((i, 1))
        elif C[i] < lo and C[i-1] >= lo and (not with_trend or tr < 0): s.append((i, -1))
    return s

def fam_rsi(lo, hi, with_trend, win):
    s = []
    for i in RNG:
        if win and not in_win(T[i]): continue
        tr = trend(i)
        if RSI[i-1] < lo <= RSI[i] and (not with_trend or tr > 0): s.append((i, 1))
        elif RSI[i-1] > hi >= RSI[i] and (not with_trend or tr < 0): s.append((i, -1))
    return s

def fam_orb(start_min, with_trend):
    s = []; by = defaultdict(list)
    for i in RNG: by[T[i].date()].append(i)
    for dte, idx in by.items():
        rng = [i for i in idx if T[i].hour * 60 + T[i].minute in (start_min, start_min + 15)]
        if len(rng) < 2: continue
        hi = max(H[i] for i in rng); lo = min(L[i] for i in rng)
        for i in idx:
            m = T[i].hour * 60 + T[i].minute
            if not (start_min + 30 <= m < start_min + 180): continue
            tr = trend(i)
            if C[i] > hi and (not with_trend or tr > 0): s.append((i, 1)); break
            if C[i] < lo and (not with_trend or tr < 0): s.append((i, -1)); break
    return s

fams = {}
for span, win in itertools.product((20, 50), (False, True)):
    fams[f'pullback ema{span} win={win}'] = fam_pullback(span, win)
for lb, wt, win in itertools.product((20, 40, 80), (False, True), (False, True)):
    fams[f'donchian{lb} trend={wt} win={win}'] = fam_donchian(lb, wt, win)
for (lo, hi), wt, win in itertools.product(((20, 80), (25, 75), (30, 70)), (False, True), (False, True)):
    fams[f'rsi{lo}/{hi} trend={wt} win={win}'] = fam_rsi(lo, hi, wt, win)
for sm, wt in itertools.product((12 * 60, 30), (False, True)):
    fams[f'orb@{sm//60:02d}:{sm%60:02d}UTC trend={wt}'] = fam_orb(sm, wt)

STOPS = (6, 8, 10); TPS = (1, 2)
rows = []
for name, sigs in fams.items():
    for stop, tp in itertools.product(STOPS, TPS):
        tr = run(sigs, stop, tp); mi = run(sigs, stop, tp, flip=True)
        a, b = split(tr); ma, mb = split(mi)
        rows.append(dict(name=name, stop=stop, tp=tp, train=stat(a), test=stat(b), mtrain=stat(ma), mtest=stat(mb), testtr=b))
print(f'\nconfigs tested: {len(rows)}  (families {len(fams)} x stops {len(STOPS)} x targets {len(TPS)})')

# ---- drift baselines (no skill): trade every 24 bars in one fixed direction ----
print('\nDRIFT BASELINES (always short / always long, every 6 hours, stop 8, 2R):')
sig_s = [(i, -1) for i in range(100, N - HOLD - 1, 24)]
sig_l = [(i, 1) for i in range(100, N - HOLD - 1, 24)]
for nm, sg in (('always SHORT', sig_s), ('always LONG', sig_l)):
    a, b = split(run(sg, 8, 2))
    print(f'  {nm:14s} train n={stat(a)[0]:3d} avg {stat(a)[1]:+.2f}R | test n={stat(b)[0]:3d} avg {stat(b)[1]:+.2f}R')

# ---- best of each family on TRAIN, shown on TEST ----
print('\nBEST CONFIG PER IDEA, CHOSEN ON TRAIN ONLY (n_train >= 30), THEN SHOWN ON UNTOUCHED TEST')
print(f'{"idea / stop / target":44s} | {"TRAIN n  avgR  win":22s} | {"TEST n  avgR  win":20s} | mirror TEST avgR')
byfam = defaultdict(list)
for r in rows:
    key = r['name'].split(' ')[0]
    if r['train'][0] >= 30: byfam[key].append(r)
picks = []
for key, rs in byfam.items():
    best = max(rs, key=lambda r: r['train'][1]); picks.append(best)
    tn, ta, tw = best['train']; en, ea, ew = best['test']
    print(f'{best["name"][:34]:34s} {best["stop"]:2d}pt {best["tp"]}R | {tn:4d} {ta:+.2f} {tw:3.0f}%      | {en:4d} {ea:+.2f} {ew:3.0f}%   | {best["mtest"][1]:+.2f}')

# ---- how many configs pass both periods vs. chance ----
ok = [r for r in rows if r['train'][0] >= 30 and r['test'][0] >= 20 and r['train'][1] > 0.05 and r['test'][1] > 0.05]
okm = [r for r in rows if r['train'][0] >= 30 and r['test'][0] >= 20 and r['mtrain'][1] > 0.05 and r['mtest'][1] > 0.05]
print(f'\nconfigs positive (> +0.05R) in BOTH train and test: {len(ok)} of {len(rows)};  their MIRRORS positive in both: {len(okm)}')
print('(if the two counts are similar, passing is luck, not edge)')

def boot(tr, n=3000):
    rs = [r for _, r in tr]
    if len(rs) < 10: return float('nan')
    random.seed(1); c = 0
    for _ in range(n):
        if sum(random.choice(rs) for _ in rs) / len(rs) <= 0: c += 1
    return c / n

print('\nSURVIVORS (positive in both periods), sorted by test avgR, with bootstrap chance that the true edge is <= 0:')
for r in sorted(ok, key=lambda r: -r['test'][1])[:10]:
    tn, ta, tw = r['train']; en, ea, ew = r['test']
    print(f'  {r["name"][:34]:34s} {r["stop"]:2d}pt {r["tp"]}R | train n={tn:3d} {ta:+.2f} | test n={en:3d} {ea:+.2f} win {ew:3.0f}% | p(<=0)={boot(r["testtr"]):.2f} | mirror test {r["mtest"][1]:+.2f}')

print('\nMIRROR SURVIVORS (the OPPOSITE of the idea was positive in both periods) - a lead to test on new data, not an edge:')
for r in sorted(okm, key=lambda r: -r['mtest'][1])[:13]:
    print(f'  MIRROR of {r["name"][:34]:34s} {r["stop"]:2d}pt {r["tp"]}R | train n={r["train"][0]:3d} {r["mtrain"][1]:+.2f} | test n={r["test"][0]:3d} {r["mtest"][1]:+.2f}')
