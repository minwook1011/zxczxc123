# -*- coding: utf-8 -*-
"""구글트렌드 주별 원값 넣기(2026-12-02 사용자: 주 단위로 나오는 데이터는 주 단위로 보이게)

  입력 {코드: {검색어 또는 항목 id: [[YYYY-MM-DD(주 시작 일요일), 값]…]}} — google_trends(period=5y) rows 그대로
  - 그 회사 원장의 trends 항목(term 이 같은 것)에 wk(주별 원값)를 넣고,
    pts(월값)는 주별 값을 「주 시작일이 속한 달」로 묶은 평균으로 다시 계산한다(차트·R·신호는 계속 월값을 씀).
  - 화면(lead.js)은 wk 가 있으면 꺾은선에 주 점을 깔고, 마우스를 올리면 그 주 값을 보여 준다.

  python tools/lead_trends_wk.py wk_1.json …
"""
import json
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAD = os.path.join(ROOT, "docs", "data", "jp", "lead")
n = miss = 0
for f in sys.argv[1:]:
    for c, terms in json.load(open(f, encoding="utf-8")).items():
        p = os.path.join(LEAD, c + ".json")
        if not os.path.exists(p):
            print("원장 없음", c)
            continue
        co = json.load(open(p, encoding="utf-8"))
        hit = False
        for term, rows in (terms or {}).items():
            rows = [[str(r[0])[:10], r[1]] for r in rows or [] if r and r[1] is not None]
            if not rows:
                continue
            for it in co["lead"]["items"]:
                if it.get("id") != term and (it.get("kind") != "trends" or (it.get("term") or it.get("nm")) != term):
                    continue
                it["wk"] = rows
                tag = next((x[2] for x in reversed(it.get("pts") or []) if len(x) > 2 and x[2]), "gt")
                by = defaultdict(list)
                for d, v in rows:
                    by[d[:7]].append(v)
                it["pts"] = [[m, round(sum(v) / len(v), 1), tag] for m, v in sorted(by.items())]
                for s in it.get("src") or []:
                    s["freq"] = "주 단위(월값 = 주별 평균, 원값도 저장)"
                it.pop("_m", None)
                hit = True
                n += 1
        if hit:
            json.dump(co, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        else:
            miss += 1
            print("검색어 못 찾음", c, list((terms or {}).keys()))
print("주별 넣음", n, "· 못 찾음", miss)
