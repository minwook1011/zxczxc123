"""new 진단 숫자 판정 — 사용자 기준(2026-12-13, OR 조건):
  매출 YoY ≥ +10% · 영업이익 YoY ≥ +20% · 영업이익률 YoY ≥ +1%p · 매출 성장률 가속 ≥ +2%p · 영업이익 성장률 가속 ≥ +10%p
회사 숫자 = docs/data/jp/qyoy.json(분기 단독, 최신 분기 vs 직전 분기·전년 같은 분기).
부문 숫자 = 결산단신 경영성적 글에서 부문 실적 문장(누적 기준 '前年同期比')을 최신 2개 분기만 뽑아 붙인다(판정은 에이전트가 읽고).
출력: tools/newdx_cache/num.json {코드: {"co": {...}, "seg": {분기: [문장...]}}}"""
import os, re, json, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import newdx_extract as X
ROOT = os.path.dirname(os.path.abspath(__file__))
Q = json.load(open(os.path.join(ROOT, "..", "docs", "data", "jp", "qyoy.json"), encoding="utf-8"))
RULE = [("r", 10, "매출 +10%↑"), ("o", 20, "영업이익 +20%↑"), ("dopm", 1, "이익률 +1%p↑"), ("racc", 2, "매출 가속 +2%p↑"), ("oacc", 10, "영업이익 가속 +10%p↑")]
def prevp(p, k):   # "27.2Q" 에서 k 분기 앞
    y, q = int(p[:2]), int(p[3]); n = y * 4 + (q - 1) - k; return "%02d.%dQ" % (n // 4, n % 4 + 1)
def co(c):
    L = [x for x in Q.get(c) or [] if x.get("p")]
    if not L: return None
    by = {x["p"]: x for x in L}; a = L[-1]; b = by.get(prevp(a["p"], 1)); y = by.get(prevp(a["p"], 4))
    opm = lambda x: (x["op"] / x["s"] * 100) if x and x.get("s") and x.get("op") is not None else None
    m = {"p": a["p"], "e": a["e"], "r": a.get("r"), "o": a.get("o"), "ot": a.get("ot"), "opm": opm(a), "opm_y": opm(y),
         "r_prev": b.get("r") if b else None, "o_prev": b.get("o") if b else None}
    m["dopm"] = round(m["opm"] - m["opm_y"], 1) if m["opm"] is not None and m["opm_y"] is not None else None
    m["racc"] = round(m["r"] - m["r_prev"], 1) if m["r"] is not None and m["r_prev"] is not None else None
    m["oacc"] = round(m["o"] - m["o_prev"], 1) if m["o"] is not None and m["o_prev"] is not None else None
    if m["opm"] is not None: m["opm"] = round(m["opm"], 1)
    m["pass"] = [lab for k, th, lab in RULE if m.get(k) is not None and m[k] >= th] + (["영업이익 흑자전환"] if a.get("ot") == "흑전" else [])
    return m
SEG = re.compile(r"(セグメント|事業|部門).{0,80}(売上|収益).{0,60}前年同期比|売上高は.{0,40}前年同期比.{0,30}(セグメント|事業)")
def segs(c):
    per = {}
    d = os.path.join(ROOT, "xbrl_cache", c)
    if not os.path.isdir(d): return {}
    for f in sorted(os.listdir(d), reverse=True):
        if not f.endswith(".zip"): continue
        end, body = X.text_of(os.path.join(d, f))
        if not end or not body: continue
        lab = X.qlab(end)
        if lab in per: continue
        per[lab] = (end, [s for s in X.sents(body) if SEG.search(s)][:14])
        if len(per) >= 2: break
    return {k: v[1] for k, v in sorted(per.items(), key=lambda kv: kv[1][0])}
if __name__ == "__main__":
    nd = json.load(open(os.path.join(ROOT, "..", "docs", "data", "jp", "newdx.json"), encoding="utf-8"))["items"]
    out = {}
    for c in sorted({x["c"] for x in nd}):
        out[c] = {"co": co(c), "seg": segs(c)}
    json.dump(out, open(os.path.join(ROOT, "newdx_cache", "num.json"), "w", encoding="utf-8"), ensure_ascii=False)
    n = sum(1 for v in out.values() if v["co"] and v["co"]["pass"])
    print("companies", len(out), "company-level pass", n, "with seg", sum(1 for v in out.values() if any(v["seg"].values())))
