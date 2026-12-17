# 손절선을 실제로 걸었을 때(10일선 매수, 익절 +10%, 최대 20일): 익절 도달·손절·만기 비율과 건당 평균
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "ma.py"), encoding="utf-8").read().split("\nSL = [")[0])
def outcome(P, sl, tp, hd=20):
    o, h, l, c = (P[q][:, :hd] for q in range(4)); n = len(o); INF = 99
    hs = l <= 1 - sl; ht = h >= 1 + tp
    fs = np.where(hs.any(1), hs.argmax(1), INF); ft = np.where(ht.any(1), ht.argmax(1), INF)
    stop = (fs <= ft) & (fs < INF); take = (ft < fs) & (ft < INF)
    r, _ = sim(P, sl, tp, hd)
    return take.mean()*100, stop.mean()*100, (~stop & ~take).mean()*100, r.mean()*100
for label, start, g in [("하락장 전체", "0", "bear"), ("2023~ 하락장", "20230101", "bear"), ("2023~ 그 외", "20230101", "nonbear")]:
    ent2 = ent[ent.d >= start].sort_values("d", kind="stable")
    A = fills(10); A = A[A.g == "bear"] if g == "bear" else A[A.g != "bear"]
    F = A.dropna(subset=["t"]).copy(); F["t"] = F.t.astype(int); P = mkpaths(F)
    reach = ((P[1][:, :20].max(1) - 1) >= 0.10).mean()*100
    print(f"== {label} 10일선 {len(F)}건 · 손절 없이 +10% 찍은 비율 {reach:.0f}%")
    for sl in (0.035, 0.05, 0.08, 0.12, 0.20):
        t, s, n_, r = outcome(P, sl, 0.10)
        print(f"  손절 {sl*100:.1f}% 익절 10%: 익절 {t:.0f}% 손절 {s:.0f}% 20일 만기 {n_:.0f}% | 건당 {r:+.2f}%")
