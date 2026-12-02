# -*- coding: utf-8 -*-
"""효력 전 주식분할을 Forward PER 원장에 적기(2026-12-02 — 야마미처럼 분할 발표 뒤 효력일 전까지 PER 가 비율만큼 튀던 것)

  python tools/lead_fpe_split.py <코드> <예상 EPS 가 바뀐 공시일 YYYY-MM-DD> <비율(1→N 의 N)> <효력발생일 YYYY-MM-DD>
  python tools/lead_fpe_split.py --check    # 같은 결산기 안에서 최신 예상 EPS 가 정확히 1/2·1/3·1/4·1/5·1/10 로 준 회사(splits 미기록) 목록

  화면(lead.js fpeAdj)은 효력일이 지나면 이 기록을 무시하고(주가가 소급 조정되므로) 자동으로 맞춘다.
"""
import glob
import json
import os
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPE = os.path.join(ROOT, "docs", "data", "jp", "lead", "fpe")

if sys.argv[1:2] == ["--check"]:
    for f in sorted(glob.glob(os.path.join(FPE, "*.json"))):
        j = json.load(open(f, encoding="utf-8"))
        e = j.get("eps") or []
        if len(e) < 2:
            continue
        a, b = e[-2], e[-1]
        if not (a[1] > 0 and b[1] > 0) or a[2] != b[2]:
            continue
        r = a[1] / b[1]
        q = [n for n in (2, 3, 4, 5, 10) if abs(r / n - 1) < 0.003]
        if q and not any(s.get("d") == b[0] for s in j.get("splits") or []) and (date.today() - date.fromisoformat(b[0])).days <= 120:
            print(j["c"], b[0], q[0])
    sys.exit()

c, d, r, eff = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
p = os.path.join(FPE, c + ".json")
j = json.load(open(p, encoding="utf-8"))
j["splits"] = [s for s in j.get("splits") or [] if s.get("d") != d] + [{"d": d, "r": r, "eff": eff}]
json.dump(j, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("기록", c, d, "1→%d" % r, "효력", eff)
