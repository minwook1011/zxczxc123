# -*- coding: utf-8 -*-
"""일본 스크리닝 「10% 이상 상승」 기록 → docs/data/jp/px/up10.json

2026-12-11 사용자: 신고가·근접·턴어라운드 옆에 하루 10% 이상 오른 회사를 표시. 날짜가 다 다르니 달별로 쌓고,
들어가면 날짜별로 보이게.

  대상  일본 스크리닝 회사 = docs/data/jp/px/q3.json + q4.json items
  원천  docs/data/jp/px/<코드>.json (일봉 [날짜, 시가, 고가, 저가, 종가, 거래량])
  기준  종가가 전날 종가보다 10% 이상 높은 날(종가 기준). 최근 12개월.
  결과  {updated, items:[{d, c, n, r(%), cl(종가), v(거래량), vx(거래량 ÷ 직전 20일 평균)}]} — 최신 날짜 먼저
  실행  build_px.py 가 build_q3 다음에 부른다(따로: python tools/build_up10.py)
"""
import json
import os
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PX = os.path.join(ROOT, "docs", "data", "jp", "px")
OUT = os.path.join(PX, "up10.json")
KST = timezone(timedelta(hours=9))
TH = 10.0


def main():
    q3 = json.load(open(os.path.join(PX, "q3.json"), encoding="utf-8"))
    try:
        q4 = json.load(open(os.path.join(PX, "q4.json"), encoding="utf-8")).get("items") or {}
    except (OSError, ValueError):
        q4 = {}
    since = (date.today() - timedelta(days=366)).isoformat()
    rows = []
    for c, it in {**q4, **(q3.get("items") or {})}.items():
        try:
            b = json.load(open(os.path.join(PX, c + ".json"), encoding="utf-8"))
        except Exception:
            continue
        for i in range(1, len(b)):
            d, cl, pc = b[i][0], b[i][4], b[i - 1][4]
            if d < since or not cl or not pc:
                continue
            r = (cl / pc - 1) * 100
            if r < TH:
                continue
            vol = b[i][5] or 0
            prev = [x[5] for x in b[max(0, i - 20):i] if x[5]]
            rows.append({"d": d, "c": c, "n": it.get("n") or c, "r": round(r, 1), "cl": cl, "v": vol,
                         "vx": round(vol / (sum(prev) / len(prev)), 1) if prev and vol else None})
    rows.sort(key=lambda x: (x["d"], x["r"]), reverse=True)
    json.dump({"updated": datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "th": TH, "items": rows},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"10% 이상 상승: {len(rows)}건 · {len({x['c'] for x in rows})}곳")


if __name__ == "__main__":
    main()
