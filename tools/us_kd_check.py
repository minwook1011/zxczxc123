# -*- coding: utf-8 -*-
"""미국 데이터 칸 검사 — ① 부문 합 vs 전사 매출 ② 연간 vs 네 분기 합 ③ 앞뒤 분기와 동떨어진 값 ④ 매출이 10년 표와 다른지"""
import glob, json, os, sys
from collections import Counter
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = ["rnd", "sbc", "da", "ocf", "capex", "bb", "div", "nii", "nonii", "prov", "prem", "ninv"]
S = ["cash", "debt_total", "inventory", "ar", "equity", "total_assets", "rpo", "defr", "loans", "deps"]
seg, yq, spk = [], [], []
n1 = n2 = n3 = 0
only = set(sys.argv[1:])
for p in glob.glob(os.path.join(R, "docs/data/us/kd/*.json")):
    t = os.path.basename(p)[:-5]
    if t == "index" or only and t not in only:
        continue
    d = json.load(open(p, encoding="utf-8")); T = d["tables"]
    q = T.get("q", []); by = {r["x"]: r for r in q}; me = {r["e"]: i for i, r in enumerate(q)}
    for c in d["charts"]:
        if "별 매출(분기)" in c["t"] and "겹치" not in c["src"] and "일부 분기" not in c["src"] and "큰 순서" not in c["src"]:
            for r in T[c["d"]]:
                v = [r.get(l["k"]) for l in c["lines"]]; s = by.get(r["x"], {}).get("sales")
                if s and all(x is not None for x in v):
                    n1 += 1
                    if abs(sum(v) / s - 1) > .02: seg.append((t, c["t"], r["x"], round(sum(v), 1), s))
    for r in T.get("y", []):
        i = me.get(r["e"])
        if i is None or i < 3: continue
        for k in F:
            v = [z.get(k) for z in q[i - 3:i + 1]]
            if r.get(k) and all(x is not None for x in v):
                n2 += 1
                if abs(sum(v) - r[k]) > max(abs(r[k]) * .03, .1): yq.append((t, k, r["x"], round(sum(v), 2), r[k]))
    for k in S:
        for a, b, c in zip(q, q[1:], q[2:]):
            x, y, z = a.get(k), b.get(k), c.get(k)
            if x and y is not None and z and x > 1 and z > 1:
                n3 += 1
                if .5 < x / z < 2 and (y < x / 8 or y > x * 8): spk.append((t, k, b["x"], x, y, z))
print("부문 합", n1, "어긋남", len(seg), Counter((b[0], b[1]) for b in seg).most_common(25))
print("연간=분기합", n2, "어긋남", len(yq), Counter(b[1] for b in yq).most_common(), yq[:14])
print("튀는 값", n3, "어긋남", len(spk), Counter(b[1] for b in spk).most_common(), spk[:14])
