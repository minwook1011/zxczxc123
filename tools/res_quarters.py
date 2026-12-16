# -*- coding: utf-8 -*-
"""2단계 리포트를 분기별로 따로 보관 — 2026-12-16 사용자: 「2단계 리서치」를 2026 3Q·4Q·내년… 분기로 나눠
  리포트가 있는 분기만 누를 수 있게.

  research/index.json 의 items[코드]["2"](가장 최근 2단계 리포트)를 보고 items[코드]["2q"][분기] 에 쌓는다.
    분기 = 리포트가 다룬 회사 분기를 달력 분기로(그 분기가 끝난 달 기준, 3Q26 판과 같은 규칙).
           qhist(분기 단독) 분기 가운데 끝난 달이 발표일(ann, 없으면 작성일) 앞인 가장 최근 분기.
    파일 = docs/research/<코드>/stage2_<분기>.html 로 복사해 두고 거기를 가리킨다 — stage2.html 은 다음 분기 리포트가
           덮어쓰므로. 같은 분기를 다시 쓰면(written 이 바뀌면) 그 분기 칸만 새로.

  python tools/res_quarters.py            새로 올라온 리포트만
  python tools/res_quarters.py 212A=3Q26:<옛 html 경로>   옛 분기 리포트를 직접 넣기(written·verdict 는 --meta 로)
"""
import json
import os
import re
import shutil
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_q3 as b3  # noqa: E402

ROOT = b3.ROOT
IDX = os.path.join(ROOT, "docs", "data", "jp", "research", "index.json")
DOCS = os.path.join(ROOT, "docs")
KEEP = ("status", "written", "kind", "html", "title", "verdict", "ann", "rid")


def cq_for(rows, when, rid=None):
    """발표일 when(YYYY-MM-DD) 기준 리포트가 다룬 분기(달력 분기).
    분기 끝 달은 회사 결산월로 정해지므로(3개월 간격) qhist 에서 그 위상만 읽고, 발표일 앞의 가장 가까운 분기 끝 달을 고른다
    — qhist 가 한 분기 늦어도 맞게. qhist 가 없으면 요청 번호(rid '2531-202703-2Q')로."""
    m = re.match(r"[0-9A-Z]{4}-(\d{4})(\d{2})-(\d)Q", rid or "")
    if m:
        return b3.cal_q((int(m.group(1)), int(m.group(2)), int(m.group(3))))
    try:
        d = date.fromisoformat(when[:10])
    except Exception:
        return None
    ks = [b3.qkey(r[0]) for r in rows or [] if b3.qkey(r[0])]
    if not ks:
        return None
    ph = b3.end_month(ks[0])[1] % 3
    i = d.year * 12 + d.month - 1 - 1        # 발표 달 바로 앞 달부터 거꾸로
    while (i % 12 + 1) % 3 != ph:
        i -= 1
    y, mo = i // 12, i % 12 + 1
    return f"{(mo - 1) // 3 + 1}Q{y % 100:02d}"


def main():
    s = open(IDX, encoding="utf-8").read()
    idx = json.loads(s)
    qh = b3.load(b3.QH, {}) or {}
    ch = 0
    for c, v in idx.get("items", {}).items():
        r = (v or {}).get("2") or {}
        if r.get("status") != "완료" or not r.get("html", "").endswith("stage2.html"):
            continue
        q2 = v.setdefault("2q", {})
        if any(x.get("written") == r.get("written") for x in q2.values()):
            continue
        rows = qh.get(c) if isinstance(qh.get(c), list) else []
        cq = cq_for(rows, r.get("ann") or r.get("written") or "", r.get("rid"))
        if not cq:
            continue
        src = os.path.join(DOCS, r["html"].replace("/", os.sep))
        rel = f"research/{c}/stage2_{cq}.html"
        if not os.path.exists(src):
            continue
        shutil.copyfile(src, os.path.join(DOCS, rel.replace("/", os.sep)))
        q2[cq] = {**{k: r[k] for k in KEEP if k in r}, "html": rel}
        ch += 1
    if ch:
        idx["items"] = idx["items"]
        open(IDX, "w", encoding="utf-8", newline="\n").write(json.dumps(idx, ensure_ascii=False, indent=1) + ("\n" if s.endswith("\n") else ""))
    print(f"분기별 2단계 리포트 {ch}곳 새로 담음")


if __name__ == "__main__":
    main()
