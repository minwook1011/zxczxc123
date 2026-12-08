# -*- coding: utf-8 -*-
"""아티스트 공연 일정 → 원장 co.live 반영(2026-12-07 사용자: 「올해·내년 공연 일정 × 공연장 최대 관객 수를 월별로, 가장 먼 미래 공연까지 · 업데이트 항목에 추가」).

  입력 JSON(조사 결과) {"artists":[{"nm", "shows":[{"d":"YYYY-MM-DD","venue","city","country","cap","cap_src","fes","tour","src"}], ...}]}
  · 공연 하루 = 한 줄. src(공식 일정·발표 주소)가 없는 줄은 버린다. cap 이 없으면(페스 야외 등) 목록엔 남기고 합계엔 안 넣는다.
  · 같은 팀의 기존 줄은 새 조사로 통째로 바꾼다(취소·추가 반영). 입력에 없는 팀은 그대로 둔다.
  · 지난 공연은 지워지지 않게: 새 조사에서 빠진 지난 날짜 줄은 남긴다(공식 목록이 지난 공연을 내리는 경우가 있음).

  python tools/lead_live_apply.py 3661 조사.json [--asof 2026-12-07]
"""
import datetime as dt
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAD = os.path.join(ROOT, "docs", "data", "jp", "lead")
KEEP = ("d", "venue", "city", "country", "cap", "cap_src", "fes", "tour", "src")


def main():
    a = sys.argv[1:]
    code, src = a[0], a[1]
    asof = a[a.index("--asof") + 1] if "--asof" in a else dt.date.today().isoformat()
    p = os.path.join(LEAD, code + ".json")
    co = json.load(open(p, encoding="utf-8"))
    new = json.load(open(src, encoding="utf-8"))
    lv = co.get("live") or {"from": "2026-01", "artists": []}
    old = {x["nm"]: x for x in lv["artists"]}
    order = [x["nm"] for x in lv["artists"]]
    for na in new["artists"]:
        rows = []
        for s in na.get("shows") or []:
            if not s.get("d") or not s.get("src") or not s.get("venue"):
                continue
            r = {k: s.get(k) for k in KEEP if s.get(k) is not None}
            if r.get("cap") is not None:
                r["cap"] = int(r["cap"])
            rows.append(r)
        seen = {(r["d"], r["venue"]) for r in rows}
        for r in (old.get(na["nm"]) or {}).get("shows") or []:   # 지난 공연은 새 목록에서 빠져도 남김
            if r["d"] < asof and (r["d"], r["venue"]) not in seen:
                rows.append(r)
        rows.sort(key=lambda r: (r["d"], r["venue"]))
        ent = {"nm": na["nm"], "shows": rows}
        for k in ("notes", "x", "youtube"):
            if na.get(k):
                ent[k] = na[k]
        old[na["nm"]] = ent
        if na["nm"] not in order:
            order.append(na["nm"])
    lv["artists"] = [old[n] for n in order]
    lv["asof"] = asof
    co["live"] = lv
    json.dump(co, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for x in lv["artists"]:
        c = [s for s in x["shows"] if s.get("cap")]
        print(f"  {x['nm']}: {len(x['shows'])}회 · 최대 관객 합 {sum(s['cap'] for s in c):,} · 마지막 {x['shows'][-1]['d'] if x['shows'] else '-'}")


if __name__ == "__main__":
    main()
