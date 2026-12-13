"""new 진단(#jp/n) 합치기 — AI가 정리한 시도 장부 조각(out*.json)을 docs/data/jp/newdx.json 으로. 2026-12-13 사용자
사용: python tools/newdx_merge.py <조각 폴더> [묶음 이름 바꾸기 json]
회사 이름·섹터는 사이트 자료(sectors.json → stage1.json → 리서치 제목)에서 붙인다. 일본어 글자가 남은 칸은 경고만 한다."""
import os, sys, json, re, glob, datetime
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "data", "jp")
def J(p): return json.load(open(os.path.join(ROOT, p), encoding="utf-8"))
sec = J("sectors.json")["items"]; s1 = {r["c"]: r for r in J("stage1.json")["rows"]}; rs = J("research/index.json")["items"]
NAMEFIX = {"6845": "아즈빌"}   # 사이트 자료에 일본어 이름만 있는 곳
def name(c):
    return re.sub(r"\s*(실적 브리프|실적 리포트|기업분석 보고서)$", "", name0(c))   # 리포트 제목이 이름 자리에 들어간 곳
def name0(c):
    if c in NAMEFIX: return NAMEFIX[c]
    if c in sec and sec[c].get("n"): return sec[c]["n"]
    if c in s1: return s1[c]["n"]
    t = ((rs.get(c) or {}).get("2") or {}).get("title", "")
    return re.sub(r"\s*(기업분석|실적 브리프|월차).*$", "", t) or c
KINDS = {"새 사업", "제품군", "판로", "고객층", "지역", "방식"}
JA = re.compile(r"[぀-ヿ]")
def qkey(p): m = re.match(r"(\d)Q(\d\d)", p or ""); return (int(m.group(2)), int(m.group(1))) if m else (0, 0)
items, seen, warn = [], set(), 0
ren = json.load(open(sys.argv[2], encoding="utf-8")) if len(sys.argv) > 2 else {}
for f in sorted(glob.glob(os.path.join(sys.argv[1], "out*.json"))):
    for x in json.load(open(f, encoding="utf-8")):
        if not x.get("c") or not x.get("h"): continue
        x["c"] = str(x["c"]); x["id"] = x.get("id") or x["c"] + "-" + str(len(items))
        while x["id"] in seen: x["id"] += "x"
        seen.add(x["id"])
        if x.get("kind") not in KINDS: x["kind"] = "제품군"
        x["grp"] = ren.get(x.get("grp") or x.get("t"), x.get("grp") or x.get("t"))
        x["h"] = sorted([h for h in x["h"] if h.get("p")], key=lambda h: qkey(h["p"]))
        for h in x["h"]: h["st"] = int(h.get("st") or 1)
        x["n"] = name(x["c"]); x["sec"] = (sec.get(x["c"]) or {}).get("s") or (s1.get(x["c"]) or {}).get("cat") or ""
        if JA.search(json.dumps(x, ensure_ascii=False)): warn += 1
        items.append(x)
per = max((h["p"] for x in items for h in x["h"]), key=qkey) if items else ""
out = {"updated": datetime.date.today().isoformat(), "period": per,
       "src": "결산단신 경영성적 개황 글(최근 5개 분기) — 일본 실적 2단계 리포트가 있는 회사",
       "items": items}
try:   # 장부만 다시 합칠 때 판정(verdict)은 그대로 둔다 — 판정은 tools/newdx_verdict.py
    old = json.load(open(os.path.join(ROOT, "newdx.json"), encoding="utf-8"))
    if old.get("verdict"): out["verdict"] = old["verdict"]
except Exception:
    pass
json.dump(out, open(os.path.join(ROOT, "newdx.json"), "w", encoding="utf-8", newline="\n"), ensure_ascii=False, separators=(",", ":"))
print("items", len(items), "companies", len({x["c"] for x in items}), "period", per, "japanese-left", warn)
