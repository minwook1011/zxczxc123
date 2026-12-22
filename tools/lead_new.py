# -*- coding: utf-8 -*-
"""2단계 리포트 회사를 선행지표 탭에 새로 넣기 — 2026-12-22 사용자(리포트를 쓴 회사는 선행지표에도 전부).

  입력 json  {코드: {"ko": 이름, "en": 영문, "sub": 세부 섹터 id, "about": 회사 소개(없으면 tools/about.json·리포트), "thesis": 한 줄,
              "tags": [...], "lead": [{"kind": "macro_ref", "id": 파일id, "key": 시리즈, "rank": 1, "why": 이 회사 매출과 이어지는 이유}]}}
  매출·발표일·문서 번호는 결산단신 목록과 10년 분기(q10)에서 스스로 채운다. 이미 있는 회사는 건드리지 않는다.
  쓸 수 있는 세부 섹터와 외부 지표:  python tools/lead_new.py --list [단어]

  python -X utf8 tools/lead_new.py 새회사.json
"""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from datetime import date

T = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, T)
J = os.path.join(os.path.dirname(T), "docs", "data", "jp")
LEAD = os.path.join(J, "lead")


def jl(*p):
    try:
        return json.load(open(os.path.join(*p), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def rows_of(c, q, last=12):
    """[기간, 공표일, basis, 매출(엔), 문서번호] — 결산단신 제목의 기·분기로 q10 값과 맞춘다"""
    import build_q10
    val, out = {r["p"]: r["s"] for r in q}, {}
    for f in build_q10.jp_filings(c):
        t = unicodedata.normalize("NFKC", f["title"])
        m = re.search(r"(20\d\d|平成\d+|令和\d+)年\s*(\d+)月期", t)
        if not m or "訂正" in t:
            continue
        y = m[1]
        y = int(y) if y.isdigit() else int(re.sub(r"\D", "", y)) + (1988 if y[0] == "平" else 2018)
        k = re.search(r"第\s*([123])\s*四半期", t)
        n = int(k[1]) if k else 2 if "中間" in t else 4
        p = f"{y % 100:02d}.{n}Q"
        if val.get(p) is not None and p not in out:
            out[p] = [f"{y}/{int(m[2])}期 {n}Q", f["date"][:10], "derived", round(val[p] * 1e8), f["doc"]]
    return [out[p] for p in sorted(out)][-last:]


def main(a):
    if a[:1] == ["--list"]:
        w = a[1] if len(a) > 1 else ""
        for g in jl(LEAD, "index.json")["tree"]:
            print(g["n"], " ".join(f'{k["id"]}({k["n"]})' for k in g["kids"]))
        for f in sorted(glob.glob(os.path.join(LEAD, "macro", "*.json"))):
            d = jl(f)
            for s in d.get("series") or []:
                nm = f'{d.get("name", "")} — {s.get("name") or s.get("n") or ""}'
                if s.get("pts") and w in nm:
                    print(d.get("id"), s.get("key"), nm, s["pts"][-1][0])
        return
    import fill_report
    cos, out = jl(LEAD, "index.json")["cos"], {}
    for c, x in json.load(open(a[0], encoding="utf-8")).items():
        if c in cos:
            print(c, "이미 있음")
            continue
        q = jl(J, "q10", c + ".json").get("q") or []
        out[c] = dict(x, about=x.get("about") or fill_report.about(c), rows=rows_of(c, q), fy_end=x.get("fy_end") or (int(re.sub(r"\D", "", q[-1]["e"])[-2:]) - 1 + 3 * (4 - int(q[-1]["p"][3]))) % 12 + 1)
        R = out[c]["rows"]
        if R and not x.get("next"):   # 다음 발표 = 지난해 같은 분기 발표일 + 1년(추정)
            y, n = int(R[-1][0][:4]), int(R[-1][0][-2])
            y, n = (y, n + 1) if n < 4 else (y + 1, 1)
            m0 = (out[c]["fy_end"] + 3 * (n - 1)) % 12 + 1
            y0 = y if m0 <= out[c]["fy_end"] else y - 1
            pre = [r[1] for r in R if int(r[0][:4]) == y - 1 and r[0].endswith(f"{n}Q")]
            if pre:
                out[c]["next"] = {"q": f"{y % 100:02d}.{n}Q", "period": f"{y0 % 100:02d}.{m0:02d}~{(m0 + 1) % 12 + 1:02d}", "date": f"{int(pre[0][:4]) + 1}{pre[0][4:]}"}
        print(c, x["ko"], "분기", len(out[c]["rows"]), "결산월", out[c]["fy_end"])
    if not out:
        return
    tmp = tempfile.mkdtemp()
    ed, o = os.path.join(tmp, "ed.json"), os.path.join(tmp, "out.json")
    json.dump({c: {"n": x.get("jp", ""), "corp": x.get("corp", "")} for c, x in out.items()}, open(ed, "w", encoding="utf-8"))
    json.dump({c: dict(x, lead=[]) for c, x in out.items()}, open(o, "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run([sys.executable, "-X", "utf8", os.path.join(T, "lead_build.py"), "--edinet", ed, o], check=True)
    json.dump(out, open(o, "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run([sys.executable, "-X", "utf8", os.path.join(T, "lead_apply.py"), "--report", os.path.join(tmp, "r.md"), o], check=True)
    print(open(os.path.join(tmp, "r.md"), encoding="utf-8").read())
    for c in out:   # 옛 스크립트가 박아 둔 날짜를 오늘로
        p = os.path.join(LEAD, c + ".json")
        d = jl(p)
        d["updated"], d["log"] = str(date.today()), [{"d": str(date.today()), "by": "사용자 요청", "t": "2단계 리포트 회사로 선행지표 탭에 추가"}]
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    subprocess.run([sys.executable, "-X", "utf8", os.path.join(T, "lead_overview.py")], check=False)
    subprocess.run([sys.executable, "-X", "utf8", os.path.join(T, "lead_update.py"), *out], check=False)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main(sys.argv[1:])
