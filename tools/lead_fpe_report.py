# -*- coding: utf-8 -*-
"""2단계 리포트의 「예상 EPS 계단」 글에서 예전 회사 예상 EPS 를 뽑아 Forward PER 원장 앞쪽에 붙인다
(2026-12-02 사용자: 리포트에 더 긴 기간이 있으니 밴드에 다 넣어 달라)

  - 결산단신 XBRL(jp_guidance)에 예상 EPS 가 없는 예전 공시(대개 25년 이전)를 리포트 글로 메운다.
  - 원장(docs/data/jp/lead/fpe/{코드}.json)의 가장 이른 공시일보다 앞선 값만 넣는다(XBRL 값이 늘 이긴다).
  - 읽는 모양: 「166.40엔(23.4.14~)」 「24.5.15 34.42」 「52.37(23.5.11)」 「25.5.14(3.58엔)」 — 음수·날짜 없는 값은 버린다.
  - 넣은 값에는 세 번째 칸(결산기) 자리에 "리포트" 를 적어 출처를 구분한다.

  python tools/lead_fpe_report.py          # 전부
  python tools/lead_fpe_report.py --dry    # 쓰지 않고 뽑은 값만 출력
"""
import glob
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "docs", "research")
OUT = os.path.join(ROOT, "docs", "data", "jp", "lead", "fpe")
DRY = "--dry" in sys.argv
NUM = r"(\d{1,5}(?:,\d{3})*(?:\.\d+)?)"
DT = r"(\d{2})\.(\d{1,2})\.(\d{1,2})"
PATS = [re.compile(NUM + r"\s*엔?\s*\(\s*" + DT),            # 166.40엔(23.4.14~) · 52.37(23.5.11)
        re.compile(DT + r"\s*\(\s*" + NUM + r"\s*엔\s*\)"),    # 25.5.14(3.58엔)
        re.compile(DT + r"\s+" + NUM + r"(?!\s*배)")]           # 24.5.15 34.42


def d(y, m, dd):
    return "20%s-%02d-%02d" % (y, int(m), int(dd))


n_co = n_add = 0
for f in sorted(glob.glob(os.path.join(RES, "*", "stage2.html"))):
    c = os.path.basename(os.path.dirname(f))
    txt = html.unescape(re.sub(r"<[^>]+>", " ", open(f, encoding="utf-8", errors="replace").read()))
    got = {}
    for m in re.finditer(r"예상 EPS 계단[^。]{0,600}", txt):
        seg = re.split(r"PER |배수|밴드 계산|평균 \d", m.group(0))[0]
        if re.search(r"그릴 수 없|대신함|대신 ", seg):   # 「계단은 그릴 수 없음 → TTM 으로 대신」 같은 글은 건너뜀
            continue
        for k, P in enumerate(PATS):
            for x in P.finditer(seg):
                g = x.groups()
                if k == 0:
                    v, (y, mo, dd) = g[0], g[1:]
                else:
                    (y, mo, dd), v = g[:3], g[3]
                pre = seg[max(0, x.start() - 1):x.start()]
                if pre in ("−", "-"):
                    continue
                try:
                    v = float(v.replace(",", ""))
                    key = d(y, mo, dd)
                except ValueError:
                    continue
                if 0 < v < 100000 and 1 <= int(mo) <= 12 and 1 <= int(dd) <= 31:
                    got.setdefault(key, v)
    if not got:
        continue
    p = os.path.join(OUT, c + ".json")
    cur = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {"c": c, "eps": [], "src": ""}
    first = cur["eps"][0][0] if cur["eps"] else "9999"
    add = [[k, round(v, 2), "리포트"] for k, v in sorted(got.items()) if k < first]
    if not add:
        continue
    n_co += 1
    n_add += len(add)
    if DRY:
        print(c, add, "| 원장 시작", first)
        continue
    have = {e[0] for e in cur["eps"]}
    cur["eps"] = sorted(cur["eps"] + [a for a in add if a[0] not in have])
    cur["src"] = (cur.get("src") or "") + ("" if "리포트" in (cur.get("src") or "") else " + 그 이전은 2단계 리포트 「예상 EPS 계단」")
    json.dump(cur, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("리포트로 앞쪽 메운 회사", n_co, "· 넣은 값", n_add)
