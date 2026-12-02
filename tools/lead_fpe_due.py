# -*- coding: utf-8 -*-
"""Forward PER 원장 갱신 대상 고르기(2026-12-02 사용자: 다음 실적발표일을 아니까 실적 나오면 자동 확인·갱신)

  선행지표 트래킹 기업(docs/data/jp/lead/{코드}.json)마다
   ① 다음 실적 발표 예정일(next.date)이 오늘 기준 4일 전 ~ 오늘  → 실적 나온 회사
   ② 최근 발표일(rel 중 가장 늦은 날)이 4일 안                     → 방금 발표(예정일이 이미 넘어간 경우)
   ③ 원장 마지막 예상 EPS 공시일이 120일 넘게 지났고 30일 안에 확인한 적 없는 회사(하루 최대 15곳) → 놓친 것 따라잡기
  를 골라 한 줄에 콤마로 출력한다. --list 는 트래킹 기업 전부(업적예상 수정 공시 대조용).

  python tools/lead_fpe_due.py          # 오늘 확인할 코드
  python tools/lead_fpe_due.py --list   # 트래킹 기업 전부
"""
import glob
import json
import os
import re
import sys
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAD = os.path.join(ROOT, "docs", "data", "jp", "lead")
today = date.today()
codes, due, stale = [], [], []
for f in sorted(glob.glob(os.path.join(LEAD, "*.json"))):
    c = os.path.basename(f)[:-5]
    if not re.fullmatch(r"[0-9A-Z]{4}", c):
        continue
    codes.append(c)
    try:
        co = json.load(open(f, encoding="utf-8"))
    except Exception:
        continue
    why = None
    nd = ((co.get("next") or {}).get("date") or "")[:10]
    if nd:
        try:
            dd = date.fromisoformat(nd)
            if today - timedelta(days=4) <= dd <= today:
                why = "예정일"
        except ValueError:
            pass
    rel = [v for v in (co.get("rel") or {}).values() if isinstance(v, str)]
    if not why and rel:
        try:
            if date.fromisoformat(max(rel)[:10]) >= today - timedelta(days=4):
                why = "방금 발표"
        except ValueError:
            pass
    if why:
        due.append(c)
        continue
    p = os.path.join(LEAD, "fpe", c + ".json")
    last = chk = None
    if os.path.exists(p):
        j = json.load(open(p, encoding="utf-8"))
        e = j.get("eps") or []
        last, chk = (e[-1][0] if e else None), j.get("checked") or j.get("updated")
    recent_chk = chk and date.fromisoformat(chk) >= today - timedelta(days=30)
    if (not last or date.fromisoformat(last) < today - timedelta(days=120)) and not recent_chk:
        stale.append((last or "0000", c))
if "--list" in sys.argv:
    print(",".join(codes))
else:
    print(",".join(due + [c for _, c in sorted(stale)[:15]]))
