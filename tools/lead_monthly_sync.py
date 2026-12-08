# -*- coding: utf-8 -*-
"""선행지표 원장의 월차(kind=monthly)를 100억 사이트 월차 원장에서 이어 받기(2026-12-08 사용자: 「월차 데이터 업데이트가 안 되는 거 같은데」).

  100억 사이트(vantage-0910) docs/data/jp/monthly/<코드>.json 은 「100억 일본 소비재 월차」 예약 작업이 하루 1~2번 채운다.
  여기 원장의 월차 지표(src.where = 그 표의 열 이름)와 같은 열이 있으면, 겹치는 달이 맞는지 확인하고 빠진 달만 뒤에 붙인다.
    · 전년比 열(100 = 작년과 같음)은 원장처럼 YoY %(값 − 100)로.
    · 겹치는 최근 3개월 중 하나라도 0.15 넘게 다르면(정의가 다른 열) 건너뛴다 — 값을 지어내지 않는다.
    · 최근 2개월은 고쳐 쓴다(회사 정정 반영), 그 전 이력은 손대지 않는다.
  100억 원장에 없는 회사는 그대로 — 선행지표 갱신 예약 작업(Claude, jp_monthly)이 채운다.

  python tools/lead_monthly_sync.py          바뀐 원장 수를 출력, 없으면 종료 코드 3
"""
import glob
import json
import os
import sys

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAD = os.path.join(ROOT, "docs", "data", "jp", "lead")
RAW = "https://raw.githubusercontent.com/minwook1011/vantage-0910/main/docs/data/jp/monthly/"


def main():
    s = requests.Session()
    try:
        have = {x["c"] for x in s.get(RAW + "index.json", timeout=30).json()["items"]}
    except Exception as e:
        print("100억 월차 목록 실패", e)
        sys.exit(3)
    changed, skipped = [], []
    for f in sorted(glob.glob(os.path.join(LEAD, "*.json"))):
        c = os.path.basename(f)[:-5]
        if len(c) != 4 or c not in have:
            continue
        co = json.load(open(f, encoding="utf-8"))
        its = [x for x in (co.get("lead") or {}).get("items") or [] if x.get("kind") == "monthly"]
        if not its:
            continue
        try:
            vm = s.get(RAW + c + ".json", timeout=30).json()
        except Exception:
            continue
        data = vm.get("data") or {}
        ch = False
        for it in its:
            col = ((it.get("src") or [{}])[0].get("where") or "").strip()
            isr = it.get("unit") == "%"
            ser = {m: v[col] for m, v in data.items() if isinstance(v, dict) and v.get(col) is not None}
            if not ser:
                continue
            conv = {m: round(v - 100, 1) if isr else v for m, v in ser.items()}
            old = {p[0]: p[1] for p in it.get("pts") or []}
            if not old:
                continue
            last = max(old)
            common = sorted(m for m in old if m in conv)[-3:]
            if not common or any(abs(old[m] - conv[m]) > 0.15 * (1 if isr else max(1, abs(old[m]) / 100)) for m in common):
                skipped.append(f"{c} {col}")
                continue
            keep = sorted(old)[:-2] if len(old) > 2 else []
            cut = keep[-1] if keep else "0000-00"
            pts = [p for p in it["pts"] if p[0] <= cut] + [[m, conv[m], "mo"] for m in sorted(conv) if m > cut]
            # 100억 원장에 없는 최근 달(원장에만 있는 값)은 남긴다
            got = {p[0] for p in pts}
            pts += [p for p in it["pts"] if p[0] > cut and p[0] not in got]
            pts.sort(key=lambda p: p[0])
            if pts != it["pts"]:
                it["pts"] = pts
                it.pop("_m", None)
                ch = True
                if max(p[0] for p in pts) > last:
                    changed.append(f"{c} {it['short']} {last}→{pts[-1][0]}")
        if ch:
            json.dump(co, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("월차 이어 받음", len(changed))
    for x in changed:
        print("  ", x)
    if skipped:
        print("열 정의가 달라 건너뜀", len(skipped), skipped[:10])
    if not changed:
        sys.exit(3)


if __name__ == "__main__":
    main()
