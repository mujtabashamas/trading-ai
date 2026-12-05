"""Market structure from saved candles (money-d, money-h4, money-h1, money-m15): swings, BOS/CHoCH,
liquidity, equal highs/lows, fair value gaps, order blocks, sweeps, day/week levels. Times printed in PKT."""
import json, collections, datetime as dt
from pathlib import Path
D = Path(__file__).resolve().parents[2] / 'trading-crew/workspace/data'
load = lambda n: json.load(open(D / f'money-{n}.json'))
U = lambda t: dt.datetime.fromtimestamp(t, dt.UTC)
P = lambda t: U(t + 18000).strftime('%d%b %H:%M')
d = load('d'); m15 = load('m15'); px = m15[-1]['close']
day = lambda b: (U(b['time']) + dt.timedelta(hours=3)).date()
wk = collections.OrderedDict(); mo = collections.OrderedDict()
for b in d:
    for dic, k in ((wk, day(b).isocalendar()[:2]), (mo, (day(b).year, day(b).month))):
        if k not in dic: dic[k] = {a: b[a] for a in ('time', 'open', 'high', 'low', 'close')}
        else:
            x = dic[k]; x['high'] = max(x['high'], b['high']); x['low'] = min(x['low'], b['low']); x['close'] = b['close']
ohlc = lambda x: {a: x[a] for a in ('open', 'high', 'low', 'close')}
print('now', px, P(m15[-1]['time']))
print('today', day(d[-1]), ohlc(d[-1])); print('prev day', day(d[-2]), ohlc(d[-2]))
for k, v in list(wk.items())[-2:]: print('week', k, ohlc(v))
for k, v in list(mo.items())[-2:]: print('month', k, ohlc(v))
print('ADR14', round(sum(b['high'] - b['low'] for b in d[-15:-1]) / 14), 'used', round(d[-1]['high'] - d[-1]['low']))
asia = [b for b in m15 if U(b['time'] + 18000).date() == U(m15[-1]['time'] + 18000).date() and 4 <= U(b['time'] + 18000).hour < 12]
if asia: print('asian 04-12 PKT', max(b['high'] for b in asia), min(b['low'] for b in asia))

def swings(B, s=3):
    out = []
    for i in range(s, len(B) - s):
        for k, g, key in (('H', 1, 'high'), ('L', -1, 'low')):
            v = B[i][key]
            if all(g*v > g*B[j][key] for j in range(i-s, i)) and all(g*v >= g*B[j][key] for j in range(i+1, i+s+1)):
                out.append((i, k, v))
    return sorted(out)

def structure(B, s=3):
    sw = swings(B, s); ev = []; H = L = None; trend = 0; p = 0
    for i in range(len(B)):
        while p < len(sw) and sw[p][0] + s < i:
            j, k, v = sw[p]
            if k == 'H': H = (j, v)
            else: L = (j, v)
            p += 1
        c = B[i]['close']
        if H and c > H[1]: ev.append(('BOS' if trend == 1 else 'CHoCH', 'up', H, i)); trend = 1; H = None
        elif L and c < L[1]: ev.append(('BOS' if trend == -1 else 'CHoCH', 'down', L, i)); trend = -1; L = None
    return sw, ev

tf = {'M': list(mo.values())[:-1], 'W': list(wk.values())[:-1], 'D': d[:-1],
      'H4': load('h4')[:-1], 'H1': load('h1')[:-1], 'M15': m15[:-1]}
for n, B in tf.items():
    s = 2 if n == 'M' else 3
    sw, ev = structure(B, s); N = len(B)
    print(f'\n== {n} lastclose {B[-1]["close"]}')
    for k in 'HL': print(' swings', k, [(round(v, 1), P(B[i]['time']), B[i]['time']) for i, kk, v in sw if kk == k][-3:])
    for e in ev[-3:]: print(' ', e[0], e[1], e[2][1], 'swing t', B[e[2][0]]['time'], 'broke', P(B[e[3]]['time']), B[e[3]]['time'])
    if n not in ('H4', 'H1', 'M15'): continue
    for i, k, v in sw:
        g, key = (1, 'high') if k == 'H' else (-1, 'low')
        if all(g*B[j][key] < g*v for j in range(i+1, N)) and abs(v - px) < 230: print(' LIQ', k, v, P(B[i]['time']), B[i]['time'])
    rec = [x for x in sw if x[0] > N - 90]
    for a, x in enumerate(rec):
        for y in rec[a+1:]:
            if x[1] == y[1] and abs(x[2] - y[2]) <= 3 and abs(x[2] - px) < 220:
                g, key = (1, 'high') if x[1] == 'H' else (-1, 'low')
                if all(g*B[j][key] <= max(g*x[2], g*y[2]) for j in range(y[0]+1, N)):
                    print(' EQ' + x[1], x[2], y[2], B[x[0]]['time'], B[y[0]]['time'])
    for i in range(max(2, N - 150), N):
        for g in (1, -1):
            lo, hi = (B[i-2]['high'], B[i]['low']) if g == 1 else (B[i]['high'], B[i-2]['low'])
            if hi - lo > (4 if n == 'M15' else 6):
                for j in range(i+1, N):
                    if g == 1: hi = min(hi, B[j]['low'])
                    else: lo = max(lo, B[j]['high'])
                    if hi <= lo: break
                if hi - lo > 3 and abs((hi+lo)/2 - px) < 200: print(' FVG', 'bull' if g == 1 else 'bear', round(lo, 2), round(hi, 2), B[i-1]['time'], P(B[i-1]['time']))
    for e in ev[-14:]:
        g = 1 if e[1] == 'up' else -1; i = e[3]
        for j in range(i, max(0, i-15), -1):
            if g * (B[j]['close'] - B[j]['open']) < 0:
                lo, hi = B[j]['low'], B[j]['high']
                broken = any((B[q]['close'] < lo) if g == 1 else (B[q]['close'] > hi) for q in range(i+1, N))
                tested = sum(1 for q in range(i+1, N) if B[q]['low'] <= hi and B[q]['high'] >= lo)
                if not broken and abs((lo+hi)/2 - px) < 200: print(' OB', 'bull' if g == 1 else 'bear', lo, hi, B[j]['time'], P(B[j]['time']), 'tested', tested)
                break
    for i, k, v in sw:
        g, key = (1, 'high') if k == 'H' else (-1, 'low')
        for j in range(i+4, N):
            if g*B[j][key] > g*v:
                if g*B[j]['close'] < g*v and j > N - 40: print(' SWEEP', k, v, 'at', P(B[j]['time']), B[j][key], B[j]['time'])
                break
