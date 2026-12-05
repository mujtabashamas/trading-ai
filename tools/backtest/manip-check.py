"""Two checks on manip-bt: (1) fair version of 'what follows a hunt' (equal distance each way);
(2) hunt + structure shift only WITH the 5-day direction, against the 5-day direction, and with random entries.
Usage: python3 manip-check.py"""
import random
from pathlib import Path
src = Path(__file__).with_name('manip-bt.py').read_text().split("TAGS = (")[0]
exec(src)
for name, step in (('m15', 900), ('m30', 1800), ('h1', 3600)):
    X = TF(name, step); X.path = lambda i, X=X: X.B[i+1:]
    N = len(X.B)
    daylast = {}
    for i in range(N): daylast[X.day[i]] = X.C[i]
    keys = list(daylast); pos = {k: n for n, k in enumerate(keys)}
    def d5(i):
        p = pos[X.day[i]]
        return 0 if p < 6 else (1 if daylast[keys[p-1]] > daylast[keys[p-6]] else -1)
    print(f'\n######## {name.upper()}')
    print('  after a hunt, equal distance each way (distance = hunt wick to close): reversal wins how often?')
    for tag in ('day', 'asia', 'equal', 'swing'):
        res = []
        for i, d, tags, ext in levels_hit(X):
            if tag in tags and 100 <= i < N - 100:
                c = X.C[i]; dist = max(d * (c - ext), 0.5 * X.atr[i])
                for j in range(i + 1, i + 97):
                    if (X.L[j] <= c - dist) if d == 1 else (X.H[j] >= c + dist): res.append(0); break
                    if (X.H[j] >= c + dist) if d == 1 else (X.L[j] <= c - dist): res.append(1); break
        print(f'    {tag:6s} n={len(res):4d}  {100*sum(res)/len(res):.0f}%')
    trig = {}
    for i, d, tags, ext in levels_hit(X):
        if 'asia' in tags and 100 <= i < N - 100:
            s = shift(X, i, d, 8)
            if s: trig[(s[0], d)] = s[1]
    for label, f in (('WITH 5-day direction', 1), ('AGAINST 5-day direction', -1)):
        sel = [(k, d, e) for (k, d), e in sorted(trig.items()) if d * d5(k) == f]
        print(f'  Asian hunt + shift, {label}: n={len(sel)}')
        for tp in (1, 2, 3):
            res = [(enter(X, k, d, e, 'close', tp)[1], d) for k, d, e in sel]
            r = [x for x, d in res]
            line = f'    {tp}R  {txt(r)} | buys {txt([x for x, d in res if d == 1])} | sells {txt([x for x, d in res if d == -1])}'
            # random: same direction, same hour, same distance to stop in ATRs
            pool = {}
            for j in range(100, N - 100):
                if d5(j) != 0: pool.setdefault((U(X.T[j]).hour, d5(j), U(X.T[j]).month // 3), []).append(j)
            av = []
            for seed in range(100):
                rg = random.Random(seed); out = []
                for k, d, e in sel:
                    c = pool.get((U(X.T[k]).hour, d5(k), U(X.T[k]).month // 3))
                    if not c: continue
                    j = rg.choice(c); mult = d * (X.O[k+1] - e) / X.atr[k]
                    out.append(enter(X, j, d, X.O[j+1] - d * mult * X.atr[j], 'close', tp)[1])
                av.append(sum(out) / len(out))
            print(line + f'\n         random same direction: avg {sum(av)/len(av):+.2f}R, beat the real one in {sum(v >= sum(r)/len(r) for v in av)}/100')
