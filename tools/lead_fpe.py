# -*- coding: utf-8 -*-
"""Forward PER 원장(2026-12-02 사용자: 주가 x 선행지표 칸에 주가와 Forward PER 를 같이)

  입력: jp_guidance(code=…, history='quarterly') 응답을 {코드: 응답} 으로 모은 JSON (여러 파일 가능)
  출력: docs/data/jp/lead/fpe/{코드}.json
        {"c", "eps": [[공시일, 회사 예상 EPS(통기), 결산기], …], "src", "updated"}
  - 화면(lead.js)은 날마다 그날까지 공시된 마지막 회사 예상 EPS 로 「주가 ÷ 예상 EPS」를 그린다.
  - 예상 EPS 가 0 이하(적자 예상)인 공시는 넣되 화면에서 PER 를 그리지 않는다.
  - 기존 파일이 있으면 공시일 기준으로 합친다(새 응답이 이긴다).

  python tools/lead_fpe.py g_1.json …
"""
import json
import os
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "data", "jp", "lead", "fpe")
os.makedirs(OUT, exist_ok=True)
n = 0
for f in sys.argv[1:]:
    for c, r in json.load(open(f, encoding="utf-8")).items():
        if not r or not r.get("rows"):
            print("행 없음", c)
            continue
        cols = r.get("columns") or []
        ix = {k: cols.index(k) for k in ("published", "fc_eps", "fc_fy") if k in cols}
        if len(ix) < 3:
            print("칸 없음", c)
            continue
        got = {}
        for row in r["rows"]:
            d, e, fy = row[ix["published"]], row[ix["fc_eps"]], row[ix["fc_fy"]]
            if d and isinstance(e, (int, float)):
                got[str(d)[:10]] = [str(d)[:10], round(float(e), 2), fy]
        p = os.path.join(OUT, c + ".json")
        old = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
        for e in old.get("eps") or []:
            got.setdefault(e[0], e)
        eps = [got[k] for k in sorted(got)]
        json.dump({"c": c, "eps": eps, "src": "결산단신 サマリー 회사 통기 예상 EPS(jp_guidance history=quarterly)", "updated": date.today().isoformat()},
                  open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        n += 1
print("Forward PER 원장", n, "곳")
