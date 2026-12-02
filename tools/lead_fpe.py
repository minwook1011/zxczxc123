# -*- coding: utf-8 -*-
"""Forward PER 원장(2026-12-02 사용자: 주가 x 선행지표 칸에 주가와 Forward PER 를 같이)

  입력: {코드: {"columns": ["published","fc_eps","fc_fy"], "rows": [[공시일, 예상 EPS, 결산기], …]}} (여러 파일 가능)
        — jp_guidance(history='quarterly') 응답 그대로여도 된다. 業績予想の修正(revisions_after)도 같은 rows 에 넣는다.
  출력: docs/data/jp/lead/fpe/{코드}.json
        {"c", "eps": [[공시일, 회사 예상 EPS(통기), 결산기], …], "src", "updated"}
  - 화면(lead.js)은 날마다 그날까지 공시된 마지막 회사 예상 EPS 로 「주가 ÷ 예상 EPS」를 그린다.
  - 예상 EPS 가 0 이하(적자 예상)인 공시는 넣되 화면에서 PER 를 그리지 않는다.
  - 기존 파일이 있으면 공시일 기준으로 합친다(새 응답이 이긴다). splits(효력 전 주식분할 [{d: 공시일, r: 비율, eff: 효력일}])는 그대로 둔다.
  - 주식분할은 화면(lead.js fpeAdj)이 예상 EPS 의 정수배 변화로 알아서 맞춘다. 효력일이 아직 안 온 분할만 splits 에 적어 둔다.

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
        r = r or {}
        cols = r.get("columns") or ["published", "fc_eps", "fc_fy"]
        ix = {k: cols.index(k) for k in ("published", "fc_eps", "fc_fy") if k in cols}
        if len(ix) < 3:
            print("칸 없음", c)
            continue
        if not r.get("rows"):
            print("행 없음", c)
        got = {}
        for row in r.get("rows") or []:
            d, e, fy = row[ix["published"]], row[ix["fc_eps"]], row[ix["fc_fy"]]
            if d and isinstance(e, (int, float)):
                got[str(d)[:10]] = [str(d)[:10], round(float(e), 2), fy]
        p = os.path.join(OUT, c + ".json")
        old = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
        for e in old.get("eps") or []:
            got.setdefault(e[0], e)
        eps = [got[k] for k in sorted(got)]
        # checked = 마지막으로 원천을 확인한 날(예상 EPS 를 안 내는 회사도 기록 — 매일 다시 묻지 않게)
        json.dump({"c": c, "eps": eps, "src": old.get("src") or "결산단신 サマリー 회사 통기 예상 EPS(jp_guidance history=quarterly) · 業績予想の修正 포함",
                   "updated": date.today().isoformat() if got != {e[0]: e for e in old.get("eps") or []} else old.get("updated", date.today().isoformat()),
                   "checked": date.today().isoformat(), **({"splits": old["splits"]} if old.get("splits") else {})},
                  open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        n += 1
print("Forward PER 원장", n, "곳")
