"""Check of the zones-bt lead (Asian high/low hunted, then a hard candle the other way; enter after it)
on candles before June 2026, plus a control: hard candles with no hunt. Usage: python3 zones-check.py"""
from pathlib import Path
src = Path(__file__).with_name('zones-bt.py').read_text().split("TPS = (0.5")[0]
exec(src)
OLD = dt.datetime(2020, 1, 1, tzinfo=dt.UTC).timestamp()
JUN = dt.datetime(2026, 6, 1, tzinfo=dt.UTC).timestamp()
START = OLD
def show(label, res):
    print(f'    {label:44s}' + txt([r for t, r in res]))
for name, step in (('m15', 900), ('m30', 1800), ('h1', 3600)):
    X = TF(name, step)
    if step == 3600:           # before June there is no M15, so manage H1 trades on H1 candles
        X.path = lambda i, X=X: X.B[i+1:]
    S = X.hard(1.5)
    hunted = [(i, d) for i, d in S if X.swept_before(i, d, 'asia', 12 if step == 900 else 6 if step == 1800 else 3)]
    plain = [(i, d) for i, d in S if not X.swept_before(i, d, None, 12)]
    for tp in (0.5, 1, 2, 3):
        print(f'\n  {name.upper()} target {tp}R')
        for label, sel in (('after Asian hunt', hunted), ('hard candle with no hunt before it', plain)):
            r = [x for x in (market(X, i, d, tp) for i, d in sel) if x]
            old = [x for x in r if x[0] < JUN]; new = [x for x in r if x[0] >= JUN]
            if old: show(f'{label}, BEFORE June (unseen) from {U(old[0][0]).date()}', old)
            show(f'{label}, June-Nov', new)
            if label == 'after Asian hunt':
                for dd, w in ((1, 'buys'), (-1, 'sells')):
                    show(f'      {w}, all periods', [x for x in (market(X, i, d, tp) for i, d in sel if d == dd) if x])
