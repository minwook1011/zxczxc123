import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "ma.py"), encoding="utf-8").read().split("\nSL = [")[0])
def stat(F, P):
    h, c = P[1], P[3]
    mfe = h[:, :20].max(1) - 1
    fin = c[:, 19] - 1 - COST
    return [len(F)] + [round((mfe >= t).mean() * 100) for t in (0.05, 0.10, 0.20, 0.30)] + [round(np.median(mfe) * 100, 1), round(fin.mean() * 100, 1)]
print("set              n  ≥5% ≥10% ≥20% ≥30% MFE중앙 20일평균")
base = ent[ent.g == "bear"]
for k in (0, 10):
    for name, E in [("추천", base)] + [(f"무작위{s}", rand(base, s).assign(g="bear")) for s in (1, 2, 3)]:
        ent2 = E.sort_values("d", kind="stable")
        A = fills(k); F = A.dropna(subset=["t"]).copy(); F["t"] = F.t.astype(int)
        print(f"MA{k:<2} {name:6}", stat(F, mkpaths(F)))
