"""Score gold price alerts: after a level is touched, which branch happened (rejection or break) and did the
alert's call come true?  Same rule for (1) alerts that really fired, (2) the same kinds of levels on 6 months of
M15 history, (3) random levels as a chance baseline.

Rule (M15 closes):
  touch -> within 16 bars, first close MARGIN pts back on the original side = REJECT call (price moves back),
           first close MARGIN pts beyond the level = BREAK call (price continues).
  entry at that close; CORRECT if price travels X pts in the called direction before X pts against, within 16 bars.
Usage: python3 alert-score.py"""
import warnings; warnings.filterwarnings('ignore')
import json, csv, bisect, random, datetime as dt
from collections import defaultdict, Counter

W = '/home/dev/acme/trading-ai/trading-crew/workspace/'
bars = {}
for f in ['xauusd-m15.json', 'gold-m15-6wk.json', 'gold-m15-24nov.json', 'gold-m15-25nov.json']:
    for r in json.load(open(W + 'data/' + f)):
        bars[r['time']] = r
B = [bars[t] for t in sorted(bars)]
TM = [b['time'] for b in B]
C = [b['close'] for b in B]; H = [b['high'] for b in B]; L = [b['low'] for b in B]
N = len(B)
MARGIN, X, WIN = 5.0, 10.0, 16
print(f'bars {N}, last bar {dt.datetime.fromtimestamp(TM[-1], dt.UTC):%Y-%m-%d %H:%M} UTC')

def score(i0, level, d):
    """d = +1 if price was travelling up into the level, -1 if down. returns (branch, outcome)"""
    for k in range(i0, min(i0 + WIN, N)):
        beyond = C[k] > level + MARGIN if d > 0 else C[k] < level - MARGIN
        back = C[k] < level - MARGIN if d > 0 else C[k] > level + MARGIN
        if beyond or back:
            branch = 'BREAK' if beyond else 'REJECT'
            call = d if beyond else -d
            e = C[k]
            for j in range(k + 1, min(k + 1 + WIN, N)):
                up = H[j] >= e + X; dn = L[j] <= e - X
                hit_call = up if call > 0 else dn; hit_against = dn if call > 0 else up
                if hit_call and hit_against: return branch, 'WRONG'          # same bar: count against us
                if hit_call: return branch, 'CORRECT'
                if hit_against: return branch, 'WRONG'
            return branch, 'FLAT' if k + WIN < N else 'PENDING'
    return 'NONE', 'NONE' if i0 + WIN < N else 'PENDING'

def table(title, res):
    print(f'\n{title}')
    c = Counter(res)
    for br in ('REJECT', 'BREAK'):
        ok = c[(br, 'CORRECT')]; bad = c[(br, 'WRONG')]; fl = c[(br, 'FLAT')]
        tot = ok + bad
        pct = f'{ok / tot * 100:3.0f}% correct' if tot else 'n/a'
        print(f'  {br:7s} calls: {tot + fl:4d}  correct {ok:4d}  wrong {bad:4d}  flat {fl:3d}   -> {pct} of decided')
    ok = sum(c[(b, 'CORRECT')] for b in ('REJECT', 'BREAK')); bad = sum(c[(b, 'WRONG')] for b in ('REJECT', 'BREAK'))
    print(f'  NO clear call within 4h: {c[("NONE", "NONE")]}   pending (too recent): {sum(v for (b, o), v in c.items() if o == "PENDING")}')
    print(f'  TOTAL correct {ok}  wrong {bad}  -> {ok / (ok + bad) * 100 if ok + bad else 0:.0f}% correct')
    return ok, bad

# ---------- (1) alerts that really fired ----------
ev = []
for r in csv.DictReader(open(W + 'alerts-log.csv')):
    k = r['kind']
    if k in ('result', 'trade', 'cleanup', 'check') or k.startswith(('nas', 'NAS', 'eth', 'zec')): continue
    if not (r['alert_id'].isdigit() and r['last_fired_utc'] and r['direction'] in ('up', 'down')): continue
    try:
        lv = float(r['level']); ts = dt.datetime.strptime(r['last_fired_utc'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.UTC).timestamp()
    except Exception: continue
    ev.append((r['alert_id'], lv, 1 if r['direction'] == 'up' else -1, ts, 'log'))
# fires seen live on 24-25 Nov (alerts built after the log stopped)
live = [(3637,-1,'2026-11-24T13:01:08'),(3630,-1,'2026-11-24T13:08:31'),(3611,-1,'2026-11-24T15:02:28'),(3605,-1,'2026-11-24T15:10:43'),
        (3600,-1,'2026-11-24T15:15:24'),(3588,-1,'2026-11-24T15:17:27'),(3567,-1,'2026-11-24T15:57:55'),(3554,-1,'2026-11-24T18:45:37'),
        (3552,-1,'2026-11-24T20:03:02'),(3567,1,'2026-11-24T23:28:19'),(3547,-1,'2026-11-25T00:00:50'),(3537,-1,'2026-11-25T01:10:19'),
        (3567,1,'2026-11-25T02:26:49'),(3575,1,'2026-11-25T02:31:14'),(3527,-1,'2026-11-25T05:48:10'),(3516,-1,'2026-11-25T06:02:17'),
        (3503,-1,'2026-11-25T11:58:48'),(3497,-1,'2026-11-25T11:58:49'),(3490,-1,'2026-11-25T11:59:16')]
for n, (lv, d, s) in enumerate(live):
    ts = dt.datetime.fromisoformat(s).replace(tzinfo=dt.UTC).timestamp()
    ev.append((f'live{n}', float(lv), d, ts, 'live'))

seen = set(); res_log = []; res_live = []; detail = []
for aid, lv, d, ts, src in sorted(ev, key=lambda e: e[3]):
    if aid in seen: continue
    seen.add(aid)
    i = bisect.bisect_right(TM, ts) - 1
    if i < 0 or abs(C[i] - lv) > 40: continue               # not a gold price in this data
    br, out = score(i, lv, d)
    (res_live if src == 'live' else res_log).append((br, out))
    detail.append((ts, lv, d, br, out, src))

table(f'(1a) ALERTS FROM THE LOG, 3-20 Nov (n={len(res_log)})', res_log)
table(f'(1b) ALERTS FIRED 24-25 Nov (n={len(res_live)})', res_live)
print('\n  24-25 Nov one by one:')
for ts, lv, d, br, out, src in detail:
    if src == 'live':
        print(f'   {dt.datetime.fromtimestamp(ts, dt.UTC):%d %H:%M} UTC  {lv:.0f} {"up  " if d > 0 else "down"}  -> {br:6s} {out}')

# ---------- (2) same kinds of levels on 6 months of history ----------
day = defaultdict(lambda: [-1e9, 1e9])
for i in range(N):
    k = dt.datetime.fromtimestamp(TM[i], dt.UTC).date(); day[k][0] = max(day[k][0], H[i]); day[k][1] = min(day[k][1], L[i])
ds = sorted(day)
hist = []
for a in range(7, len(ds)):
    dte = ds[a]; pdh, pdl = day[ds[a-1]]
    wk = [day[x] for x in ds[a-7:a]]; wkh = max(w[0] for w in wk); wkl = min(w[1] for w in wk)
    idx = [i for i in range(N) if dt.datetime.fromtimestamp(TM[i], dt.UTC).date() == dte]
    if len(idx) < 40: continue
    lo, hi = min(L[i] for i in idx), max(H[i] for i in idx)
    levels = {pdh, pdl, wkh, wkl} | {float(x) for x in range(int(lo // 50 * 50), int(hi // 50 * 50) + 51, 50)}
    for lv in levels:
        if not (lo <= lv <= hi): continue
        for i in idx[1:]:                                    # first touch of the level that day
            if C[i-1] < lv <= H[i]: hist.append((i, lv, 1)); break
            if C[i-1] > lv >= L[i]: hist.append((i, lv, -1)); break
res_hist = [score(i, lv, d) for i, lv, d in hist]
table(f'(2) SAME KINDS OF LEVELS ON 6 MONTHS OF HISTORY (previous-day/week high-low and round 50s; n={len(res_hist)} touches)', res_hist)
byd = Counter();
for (i, lv, d), (br, out) in zip(hist, res_hist):
    if out in ('CORRECT', 'WRONG'): byd[(d, br, out)] += 1
print('  by direction (travelling UP into level / DOWN into level):')
for d in (1, -1):
    for br in ('REJECT', 'BREAK'):
        ok = byd[(d, br, 'CORRECT')]; bad = byd[(d, br, 'WRONG')]
        print(f'   {"up  " if d > 0 else "down"} {br:6s}: correct {ok:4d} wrong {bad:4d}  -> {ok / (ok + bad) * 100 if ok + bad else 0:3.0f}%')

# ---------- (3) chance baseline: random levels ----------
random.seed(7); rnd = []
while len(rnd) < 3000:
    i = random.randrange(100, N - 80); d = random.choice((1, -1)); lv = C[i] + d * random.uniform(15, 40)
    for k in range(i + 1, min(i + 33, N)):
        if (d > 0 and H[k] >= lv) or (d < 0 and L[k] <= lv): rnd.append(score(k, lv, d)); break
table('(3) CHANCE BASELINE: RANDOM LEVELS (no meaning at all, n=3000)', rnd)
