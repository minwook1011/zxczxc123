"""new 진단 판정 붙이기 — 에이전트 토론(분석가 제안 → 반박 → 심사) 결과 verdict.json 을 docs/data/jp/newdx.json 의 "verdict" 로. 2026-12-13 사용자
사용: python tools/newdx_verdict.py <verdict.json> <제안 건수>
판정 기준(사용자, OR): 매출 YoY +10%↑ · 영업이익 YoY +20%↑ · 이익률 +1%p↑ · 매출 가속 +2%p↑ · 영업이익 가속 +10%p↑ — 시도 → 부문 → 회사 순으로 가장 좁은 숫자."""
import json, os, sys, re, datetime
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "data", "jp", "newdx.json")
D = json.load(open(P, encoding="utf-8")); V = json.load(open(sys.argv[1], encoding="utf-8"))
name = {x["c"]: (x["n"], x.get("sec", "")) for x in D["items"]}
JA = re.compile(r"[぀-ヿ]")
for x in V.get("picks", []) + V.get("drop", []):
    x["c"] = str(x["c"])
    if x["c"] in name: x["n"], x["sec"] = name[x["c"]]
V["updated"] = datetime.date.today().isoformat(); V["nProp"] = int(sys.argv[2]) if len(sys.argv) > 2 else None
bad = len(JA.findall(json.dumps(V, ensure_ascii=False)))
D["verdict"] = V
json.dump(D, open(P, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, separators=(",", ":"))
go = sum(1 for x in V["picks"] if x.get("v") == "확장 시작")
print("picks", len(V["picks"]), "확장 시작", go, "지켜봄", len(V["picks"]) - go, "inds", len(V.get("inds", [])), "drop", len(V.get("drop", [])), "japanese", bad)
