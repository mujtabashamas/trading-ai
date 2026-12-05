"""The full manipulation model: a stop hunt, then within a few candles a CLOSE past the last small swing the
other way (structure shift). Entry at that close, or a limit halfway back; stop beyond the hunt wick.
Also counts how often hunts happen and what follows. M15 Jun-Nov, M30 and H1 for older unseen data.
Usage: python3 manip-bt.py"""
from pathlib import Path
src = Path(__file__).with_name('zones-bt.py').read_text().split("TPS = (0.5")[0]
exec(src)
JUN = dt.datetime(2026, 6, 1, tzinfo=dt.UTC).timestamp()
SEP = dt.datetime(2026, 9, 1, tzinfo=dt.UTC).timestamp()

def levels_hit(X):
    """(i, reversal direction, tags, wick extreme)"""
    for i, m in X.sweeps.items():
        for d, tags in m.items():
            yield i, d, tags, (X.L[i] if d == 1 else X.H[i])

def shift(X, i, d, within):
    """first close within `within` candles beyond the last small (2 each side) swing against the hunt"""
    ref = None
    for j in range(i - 2, max(4, i - 40), -1):
        v = X.H if d == 1 else X.L
        if all(d * v[j] > d * v[j+s] for s in (-2, -1, 1, 2)): ref = v[j]; break
    if ref is None: return None
    ext = X.L[i] if d == 1 else X.H[i]
    for k in range(i, min(i + within, len(X.B) - 2)):
        ext = min(ext, X.L[k]) if d == 1 else max(ext, X.H[k])
        if d * (X.C[k] - ref) > 0: return k, ext
    return None

def enter(X, k, d, ext, mode, tp):
    c = X.C[k]; a = X.atr[k]
    p = X.B[k+1:]
    if mode == 'close':
        e = p[0]['open']; risk = max(d * (e - ext), 0.5 * a) + 0.1 * a
        return p[0]['time'], manage(p, 0, d, e, risk, tp, 96, False)
    e = (c + ext) / 2
    for n, b in enumerate(p[:24]):
        if (b['low'] <= e) if d == 1 else (b['high'] >= e):
            risk = max(d * (e - ext), 0.25 * a) + 0.1 * a
            return b['time'], manage(p, n, d, e, risk, tp, 96, True)
    return None

TAGS = (('day', "yesterday's high/low"), ('asia', 'Asian high/low'), ('equal', 'equal highs/lows'), ('swing', 'any old swing'))
for name, step in (('m15', 900), ('m30', 1800), ('h1', 3600)):
    X = TF(name, step); X.path = lambda i, X=X: X.B[i+1:]
    N = len(X.B)
    H_, L_, C_, V = X.H, X.L, X.C, [b['volume'] for b in X.B]
    avgv = lambda i: sum(V[i-50:i]) / 50
    hits = [(i, d, t, e) for i, d, t, e in levels_hit(X) if 100 <= i < N - 100]
    print(f'\n################ {name.upper()} from {U(X.T[100]).date()}')
    print('  WHAT FOLLOWS A HUNT: next 4 hours, which comes first - 1 normal range in the reversal direction, or a new extreme past the wick?')
    for tag, label in TAGS:
        sel = [(i, d, e) for i, d, t, e in hits if tag in t and X.T[i] >= JUN]
        rev = fail = 0
        for i, d, e in sel:
            goal = C_[i] + d * 2 * X.atr[i]
            for j in range(i + 1, min(i + 1 + 14400 // step, N)):
                if (L_[j] < e) if d == 1 else (H_[j] > e): fail += 1; break
                if (H_[j] >= goal) if d == 1 else (L_[j] <= goal): rev += 1; break
        if sel: print(f'    {label:22s} {len(sel):4d} hunts Jun-Nov | ran 2x ATR the other way first: {100*rev/len(sel):3.0f}% | wick broken first: {100*fail/len(sel):3.0f}% | neither: {100*(len(sel)-rev-fail)/len(sel):3.0f}%')

    variants = {
        'any hunt': lambda i, d, t, e: True,
        "yesterday's high/low": lambda i, d, t, e: 'day' in t,
        'Asian high/low': lambda i, d, t, e: 'asia' in t,
        'equal highs/lows': lambda i, d, t, e: 'equal' in t,
        'long wick (>half candle)': lambda i, d, t, e: d * (min(C_[i], X.O[i]) - L_[i] if d == 1 else max(C_[i], X.O[i]) - H_[i]) > 0.5 * (H_[i] - L_[i]),
        'high volume (>1.5x)': lambda i, d, t, e: V[i] > 1.5 * avgv(i),
        'London hours 12-17 PKT': lambda i, d, t, e: 7 <= U(X.T[i]).hour < 12,
        'New York 17-02 PKT': lambda i, d, t, e: 12 <= U(X.T[i]).hour < 21,
        'day/Asian level + high volume': lambda i, d, t, e: ('day' in t or 'asia' in t) and V[i] > 1.5 * avgv(i),
    }
    print('\n  HUNT -> STRUCTURE SHIFT -> ENTRY   (periods: before June [unseen] | Jun-Aug | Sep-Nov)')
    tested = good = 0; best = []
    for vn, f in variants.items():
        trig = {}
        for i, d, t, e in hits:
            if f(i, d, t, e):
                s = shift(X, i, d, 8)
                if s: trig[(s[0], d)] = s[1]
        for mode in ('close', 'halfway'):
            for tp in (1, 2, 3):
                res = [(x, d) for (k, d), ext in sorted(trig.items()) for x in [enter(X, k, d, ext, mode, tp)] if x]
                per = [[x[1] for x, d in res if x[0] < JUN], [x[1] for x, d in res if JUN <= x[0] < SEP], [x[1] for x, d in res if x[0] >= SEP]]
                use = [p for p in per if len(p) >= 15]
                if len(use) < 2: continue
                tested += 1
                ok = all(stat(p)[2] > 0.05 for p in use)
                good += ok
                buys = [x[1] for x, d in res if d == 1]; sells = [x[1] for x, d in res if d == -1]
                row = f'    {vn:30s} {mode:7s} {tp}R | ' + ' | '.join(txt(p) if p else '      -' for p in per) + f' || buys {stat(buys)[2]:+.2f} sells {stat(sells)[2]:+.2f}'
                if (mode, tp) == ('close', 2) or ok: print(row + ('   <-- positive every period' if ok else ''))
    print(f'  combinations {tested}, positive in every period: {good}')
