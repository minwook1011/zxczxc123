import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import runpy,sys,io,numpy as np,pandas as pd
_e=sys.stderr; sys.stderr=io.StringIO()
G=runpy.run_path('bt.py'); sys.stderr=_e
dates,REG,TSa,tids,FW,ent,ctl,paths,sim,mi,KQ,KP=[G[k] for k in "dates REG TSa tids FW ent ctl paths sim mi KQ KP".split()]
# 하락장 구간 나누기(20거래일 넘게 끊기면 새 구간)
bi=[i for i,g in enumerate(REG) if g=='bear']
eps=[];s=bi[0];p=bi[0]
for i in bi[1:]:
    if i-p>20: eps.append((s,p)); s=i
    p=i
eps.append((s,p))
eps=[(a,b) for a,b in eps if b-a>=15]
def lab(a,b): return f"{dates[a][:6]}~{dates[b][:6]}"
kq=KQ['c'].reindex(dates).values
print("하락장 구간:",[(lab(a,b),b-a+1) for a,b in eps])
# 테마 추천 상위3 / 하위3 초과수익(20일, 10일)
for h in (10,20):
    Fa=FW[h].values
    TR_=np.column_stack([np.nanmean(Fa[:,mi[t]],1) for t in tids])
    print(f"\n[테마 {h}일] 구간 | 상위3 초과 | 하위3 초과 | 코스닥 {h}일")
    for a,b in eps+[("all",None)]:
        rng=range(260,len(dates)-h-1) if a=="all" else range(a,min(b+1,len(dates)-h-1))
        top=[];bot=[];kx=[]
        for i in rng:
            if REG[i]!='bear': continue
            s_=TSa[i]; ok=np.isfinite(s_)&np.isfinite(TR_[i])
            if ok.sum()<5: continue
            base=TR_[i][ok].mean(); o=[k for k in np.argsort(-np.where(ok,s_,-1e9)) if ok[k]]
            top+= [TR_[i,k]-base for k in o[:3]]; bot+=[TR_[i,k]-base for k in o[-3:]]
            if i+h<len(kq): kx.append(kq[i+h]/kq[i]-1)
        if not top: continue
        nm="전체 하락장" if a=="all" else lab(a,b)
        print(f"{nm} | {np.mean(top)*100:+.2f}% (이긴 비율 {np.mean(np.array(top)>0)*100:.0f}%) | {np.mean(bot)*100:+.2f}% | {np.mean(kx)*100:+.2f}%")
# 매매 규칙 구간별
cfg=[(None,None,40),(None,None,20),(None,None,10),(0.10,None,40),(0.15,0.30,40),(0.07,0.15,20),(0.05,0.10,10),(0.03,0.05,5)]
print("\n[대장 vs 무작위, 하락장 구간별 기대수익%/승률%]")
for a,b in eps:
    da=set(dates[a:b+1])
    e=ent[ent.d.isin(da)&(ent.g=='bear')]; c=ctl[ctl.d.isin(da)&(ctl.g=='bear')]
    if len(e)<20: continue
    Pe,Pc=paths(e),paths(c)
    row=[]
    for sl,tp,hd in cfg:
        xe,xc=sim(Pe,sl,tp,hd),sim(Pc,sl,tp,hd)
        row.append(f"{'없음' if sl is None else int(sl*100)}/{'없음' if tp is None else int(tp*100)}/{hd}일: 대장 {xe.mean()*100:+.1f}({(xe>0).mean()*100:.0f}) 무작위 {xc.mean()*100:+.1f}")
    print(lab(a,b),f"n={Pe.shape[1]}"); [print("   ",r) for r in row]
