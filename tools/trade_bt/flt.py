import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import runpy,sys,io,numpy as np,pandas as pd
_e=sys.stderr; sys.stderr=io.StringIO()
G=runpy.run_path('bt.py'); sys.stderr=_e
dates,ent,ctl,paths,sim,KQ,w1,fi_s,didx,ci0,off=[G[k] for k in "dates ent ctl paths sim KQ w1 fi_s didx ci0 off".split()]
kq=KQ['c'].reindex(dates); ma20=kq.rolling(20).mean(); above=(kq>ma20).values
r5=(kq/kq.shift(5)-1).values
def feat(E):
    E=E[E.g=='bear'].copy()
    E['kqup']=[above[didx[d]] for d in E.d]
    E['w1']=[w1.values[didx[d],ci0[c]] for d,c in zip(E.d,E.c)]
    E['fi']=[fi_s.values[didx[d],ci0[c]] for d,c in zip(E.d,E.c)]
    E['off']=[off.values[didx[d],ci0[c]] for d,c in zip(E.d,E.c)]
    return E
E=feat(ent); R=feat(ctl.assign(t='rand'))
cfg=[(None,None,20),(None,None,40),(0.15,0.30,40),(0.10,0.20,20),(0.07,0.15,20),(0.05,0.10,10)]
def show(nm,X):
    if len(X)<50: print(nm,'표본 부족',len(X)); return
    P=paths(X); out=[]
    for sl,tp,hd in cfg:
        x=sim(P,sl,tp,hd); w=x[x>0]; l=x[x<=0]
        out.append(f"{'-' if sl is None else int(sl*100)}/{'-' if tp is None else int(tp*100)}/{hd}: {x.mean()*100:+.2f}% 승{(x>0).mean()*100:.0f} 손익비{(w.mean()/-l.mean()):.2f}")
    print(f"{nm} n={P.shape[1]} | "+" | ".join(out))
for nm,X in (("대장",E),("무작위",R)):
    print("\n==",nm)
    show("전체",X)
    show("코스닥 20일선 위",X[X.kqup]); show("코스닥 20일선 아래",X[~X.kqup])
    show("1주 +10% 이상 추격",X[X.w1>=0.10]); show("1주 0~10%",X[(X.w1>=0)&(X.w1<0.10)]); show("1주 마이너스(눌림)",X[X.w1<0])
    show("고점 -15% 이내",X[X.off>-0.15]); show("고점 -15~-40%",X[(X.off<=-0.15)&(X.off>-0.40)]); show("고점 -40% 넘게",X[X.off<=-0.40])
    q=X.fi.quantile([.2,.8]).values
    show("수급 상위20%",X[X.fi>=q[1]]); show("수급 중간",X[(X.fi>q[0])&(X.fi<q[1])]); show("수급 하위20%",X[X.fi<=q[0]])
