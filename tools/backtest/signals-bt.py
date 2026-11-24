import warnings; warnings.filterwarnings('ignore')
import json, datetime as dt, statistics as st, collections
D="/home/dev/acme/trading-ai/trading-crew/workspace/data/"
bars={}
for f in ["xauusd-m15.json","gold-m15-6wk.json","gold-m15-24nov.json"]:
    for b in json.load(open(D+f)): bars[b["time"]]=b
B=[bars[t] for t in sorted(bars)]
print("bars",len(B), dt.datetime.utcfromtimestamp(B[0]["time"]), dt.datetime.utcfromtimestamp(B[-1]["time"]))
def utc(b): return dt.datetime.utcfromtimestamp(b["time"])
# previous UTC-day high/low
day={}
for b in B:
    d=utc(b).date(); h,l=day.get(d,(-1e9,1e9)); day[d]=(max(h,b["high"]),min(l,b["low"]))
def pdl(b):
    d=utc(b).date()-dt.timedelta(days=1)
    while d not in day and d>dt.date(2026,1,1): d-=dt.timedelta(days=1)
    return day.get(d)
def sim(i,direction,entry,stop,tp_r,maxbars=32):
    risk=abs(entry-stop)
    tp=entry+direction*risk*tp_r
    for j in range(i+1,min(i+1+maxbars,len(B))):
        b=B[j]
        hit_stop = b["low"]<=stop if direction>0 else b["high"]>=stop
        hit_tp = b["high"]>=tp if direction>0 else b["low"]<=tp
        if hit_stop: return -1.0   # stop first when both in same bar
        if hit_tp: return tp_r
    # time out: mark to market
    last=B[min(i+maxbars,len(B)-1)]["close"]
    return max(-1,min(tp_r,(last-entry)*direction/risk))
sigs=[]
for i in range(20,len(B)-40):
    prev,cur=B[i-1],B[i]
    levels=set()
    # round levels every 50 and 100
    base=int(prev["close"]//50)*50
    for k in (-100,-50,0,50,100): levels.add(base+k)
    p=pdl(cur)
    lv=[(x,"round") for x in levels]
    if p: lv+= [(p[0],"pdh"),(p[1],"pdl")]
    for L,kind in lv:
        # rejection sell: prev wicked above L (high>=L) closed < L-? ; cur closes <= L-6 and below prev close
        if prev["high"]>=L and prev["close"]<L and cur["close"]<=L-3 and cur["close"]<prev["close"] and prev["open"]<L+15:
            stop=max(prev["high"],cur["high"])+1
            sigs.append((i,-1,cur["close"],stop,"reject_sell",kind))
        if prev["low"]<=L and prev["close"]>L and cur["close"]>=L+3 and cur["close"]>prev["close"] and prev["open"]>L-15:
            stop=min(prev["low"],cur["low"])-1
            sigs.append((i,1,cur["close"],stop,"reject_buy",kind))
        # close-through breakdown: prev close above L, cur close below L-3
        if prev["close"]>L and cur["close"]<L-3 and cur["open"]>=L-2:
            stop=cur["high"]+1
            sigs.append((i,-1,cur["close"],stop,"close_below",kind))
        if prev["close"]<L and cur["close"]>L+3 and cur["open"]<=L+2:
            stop=cur["low"]-1
            sigs.append((i,1,cur["close"],stop,"close_above",kind))
# dedupe: one signal per bar per type
seen=set(); S=[]
for s in sigs:
    k=(s[0],s[4])
    if k in seen: continue
    seen.add(k); S.append(s)
def window(b):
    h=utc(b).hour+utc(b).minute/60
    if 12<=h<16: return "NY"
    if 0.5<=h<2: return "Tokyo"
    return "other"
def report(name,rows,mirror=False):
    out=[]
    for (i,d,e,s,t,k) in rows:
        risk=abs(e-s)
        if risk<2 or risk>20: continue
        if mirror:
            d2=-d; s2=e+d2*-1*0; # mirror: same risk, opposite direction
            s=e-d2*risk*-1  # stop on other side
            # opposite direction stop sits risk away against new direction
            s=e - d2*risk
            r1=sim(i,d2,e,s,1); r2=sim(i,d2,e,s,2)
        else:
            r1=sim(i,d,e,s,1); r2=sim(i,d,e,s,2)
        out.append((r1,r2,risk))
    n=len(out)
    if n==0: print(name,"none"); return
    print(f"{name:34s} n={n:5d}  win@1R {sum(o[0]>0 for o in out)/n*100:4.0f}%  avgR@1R {st.mean(o[0] for o in out):+.2f}  win@2R {sum(o[1]>1 for o in out)/n*100:4.0f}%  avgR@2R {st.mean(o[1] for o in out):+.2f}  med risk {st.median(o[2] for o in out):.1f}")
print("ALL signals (risk 2-20 pts)")
for t in ["reject_sell","reject_buy","close_below","close_above"]:
    rows=[s for s in S if s[4]==t]
    report(t,rows); 
print("\nMirror (opposite direction, same risk) = baseline")
for t in ["reject_sell","reject_buy","close_below","close_above"]:
    rows=[s for s in S if s[4]==t]
    report("mirror "+t,rows,True)
print("\nBy window, rejection signals only")
for w in ["NY","Tokyo","other"]:
    for t in ["reject_sell","reject_buy"]:
        rows=[s for s in S if s[4]==t and window(B[s[0]])==w]
        report(f"{w} {t}",rows)
print("\nFiltered: risk 6-10 pts only")
def rr(rows):
    return [s for s in rows if 6<=abs(s[2]-s[3])<=10]
for t in ["reject_sell","reject_buy","close_below","close_above"]:
    report("6-10pt "+t, rr([s for s in S if s[4]==t]))
# split by period: first half vs second half
half=len(B)//2
print("\nFirst vs second half, all four types, 2R")
for nm,rows in [("first half",[s for s in S if s[0]<half]),("second half",[s for s in S if s[0]>=half])]:
    report(nm,rows)
