# -*- coding: utf-8 -*-
"""기업 창 맨 위 「스크리닝 · 스몰캡 · 선행지표 · 월차 · 리포트」 줄이 읽는 색인(2026-12-22 사용자) — docs/cobar.js. 토큰 안 씀, 받는 것 없음.

  결과  docs/data/jp/xlink.json  {"at": 날짜, "c": {코드: ["slmo" 가운데 있는 것, 리포트 분기("3Q26", 옛 파일이면 "")]}}
        s = 일본 스크리닝(3Q26·4Q26) · m = 스몰캡 · l = 선행지표 · o = 월차. 리포트가 없으면 둘째 칸이 없음.
  python -X utf8 tools/build_xlink.py      바뀐 게 없으면 파일을 안 건드림
"""
import json
import os
import re
from datetime import date

JP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "data", "jp")
DOCS = os.path.dirname(os.path.dirname(JP))


def rd(*p):
    try:
        with open(os.path.join(JP, *p), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def codes(d):
    d = d.get("items", d)
    return set(d) if isinstance(d, dict) else {x["c"] for x in d}


def main():
    s = {x["c"] for x in rd("stage1.json").get("rows", [])} | set(rd("pipeline.json").get("companies", {})) | codes(rd("px", "q3.json")) | codes(rd("px", "q4.json"))
    sets = {"s": s, "m": codes(rd("small", "index.json")), "l": set(rd("lead", "index.json").get("cos", {})), "o": codes(rd("monthly", "hub.json"))}
    out = {}
    for k in "smlo":
        for c in sets[k]:
            out.setdefault(c, [""])[0] += k
    for c, r in rd("research", "index.json").get("items", {}).items():
        best = None
        for q, x in [("", r.get("2") or {})] + list((r.get("2q") or {}).items()):
            m = re.fullmatch(r"research/(?:us/)?" + re.escape(c) + r"/stage2(?:_([1-4]Q\d\d))?\.html", x.get("html") or "")
            if x.get("status") == "완료" and m and os.path.exists(os.path.join(DOCS, x["html"])):
                key = (x.get("written") or "", q)
                if best is None or key > best[0]:
                    best = (key, m.group(1) or "")
        if best:
            out.setdefault(c, [""]).append(best[1])
    us = os.path.join(DOCS, "data", "us", "research.json")   # 미국 리포트 목록은 따로 있다
    if os.path.exists(us):
        with open(us, encoding="utf-8") as f:
            for x in json.load(f).get("items", []):
                m = re.fullmatch(r"research/us/([A-Z.\-]+)/stage2(?:_([1-4]Q\d\d))?\.html", x.get("html") or "")
                if m and os.path.exists(os.path.join(DOCS, x["html"])):
                    out[m.group(1)] = ["", m.group(2) or ""]
    old = rd("xlink.json")
    out = dict(sorted(out.items()))
    print({k: len(v) for k, v in sets.items()}, "리포트", sum(len(v) > 1 for v in out.values()), "회사", len(out))
    if old.get("c") == out:
        print("바뀐 것 없음")
        return
    with open(os.path.join(JP, "xlink.json"), "w", encoding="utf-8", newline="") as f:
        json.dump({"at": date.today().isoformat(), "c": out}, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
