"""new 진단 신선함 붙이기 — 에이전트가 장부 전 건에 매긴 신선함(f 0~3)과, 신선한 시도 가운데 새로 판정한 것을 newdx.json 에. 2026-12-13 사용자("신선한 것들도 다 잡히면 좋겠다")
사용: python tools/newdx_fresh.py <o1.json> <o2.json> ...
f: 3 신선(업계에도 드문 새 형태·조합) · 2 회사엔 새로움 · 1 흔한 확장 · 0 잡음"""
import json, os, sys, re
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "data", "jp", "newdx.json")
D = json.load(open(P, encoding="utf-8")); V = D["verdict"]
R, NEW = {}, []
for f in sys.argv[1:]:
    o = json.load(open(f, encoding="utf-8"))
    for r in o.get("rate", []): R[r["id"]] = r
    NEW += o.get("picks", [])
name = {x["c"]: (x["n"], x.get("sec", "")) for x in D["items"]}
for x in D["items"]:
    r = R.get(x["id"])
    if r is None: continue
    x["f"] = int(r.get("f", 1))
    if r.get("fresh") and x["f"] >= 2: x["fresh"] = r["fresh"]
    else: x.pop("fresh", None)
def best(aids):
    rs = [R[a] for a in aids if a in R]
    return max(rs, key=lambda r: r.get("f", 0)) if rs else None
taken = set()
for p in V["picks"]:
    b = best(p.get("aid", []))
    if b:
        p["f"] = int(b.get("f", 1))
        if p["f"] >= 2 and not p.get("fresh"): p["fresh"] = b.get("fresh", "")
    taken.update(p.get("aid", []))
add = drop = 0
for p in NEW:
    p["c"] = str(p["c"]); aids = p.get("aid", [])
    if not aids or any(a in taken for a in aids): continue
    taken.update(aids)
    if p["c"] in name: p["n"], p["sec"] = name[p["c"]]
    if p.get("v") == "탈락":
        V.setdefault("drop", []).append({"c": p["c"], "n": p.get("n", ""), "sec": p.get("sec", ""), "title": p.get("title", ""), "reason": p.get("judge") or p.get("con", ""), "f": p.get("f")}); drop += 1
    else:
        V["picks"].append(p); add += 1
order = {"확장 시작": 0, "지켜봄": 1}
V["picks"].sort(key=lambda p: order.get(p.get("v"), 2))   # 안정 정렬: 같은 판정 안에서는 기존(강한 순) 순서 유지, 새로 붙은 건 뒤에
V["fresh_rule"] = "3 신선: 업계에서도 드문 새 형태·조합·고객·용도 · 2 회사엔 새로움 · 1 흔한 확장 · 0 잡음"
bad = len(re.findall(r"[぀-ヿ]", json.dumps(D, ensure_ascii=False)))
json.dump(D, open(P, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, separators=(",", ":"))
from collections import Counter
print("rated", sum(1 for x in D["items"] if "f" in x), "/", len(D["items"]), Counter(x.get("f") for x in D["items"]))
print("picks", len(V["picks"]), Counter((p.get("v"), p.get("f")) for p in V["picks"]), "added", add, "drop+", drop, "japanese", bad)
