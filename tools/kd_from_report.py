# -*- coding: utf-8 -*-
"""2단계 리포트 자료(<코드>_deep.json)의 시계열 그래프 → 기업 창 「데이터」 칸(docs/data/jp/kd/<코드>.json). 2026-12-22 사용자
  (리포트를 쓰는 순간 기존 회사처럼 데이터가 다 차야 한다). 토큰 안 씀, 숫자는 리포트에 있는 것 그대로 — 새로 만들지 않는다.

  넣는 것   가로축이 분기·연도·달인 그래프(점 4개 이상). 회사끼리 비교·주가·한 시점 막대는 뺀다.
            매출·영업이익만 그린 것은 뺀다(분기 재무제표 아래 10년 그래프가 이미 있음).
  안 건드림  손으로 만든 kd 파일(“auto” 표시가 없는 것). 자동으로 만든 것은 다시 돌리면 새로 만든다.

  python -X utf8 tools/kd_from_report.py <코드> [deep.json 경로]     경로를 안 주면 리서치 폴더에서 찾음
"""
import glob
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KD = os.path.join(ROOT, "docs", "data", "jp", "kd")
KST = timezone(timedelta(hours=9))
PLAN = re.compile(r"가이던스|예상|계획|컨센|추정|전망|예정|E$")
FIN = re.compile(r"^(연결 |분기 |연간 |전사 )*(매출|매출액|매출수익|영업이익|영업이익률|순이익|매출총이익률|매출총이익|판관비|판관비율)(\(.*\))?$")


def find(code):
    h = os.path.expanduser("~")
    out = []
    for r in (os.path.join(h, "OneDrive", "Desktop", "민욱 동기화 폴더", "리서치"),
              os.path.join(h, "Desktop", "OneDrive", "Desktop", "노트북 동기화", "일본 실적 스크리너 전용", "리서치"),
              os.path.join(os.path.dirname(ROOT), "리서치")):
        for g in ("*2단계*/{}_deep.json", "2단계/{}*/{}_deep.json"):
            out += glob.glob(os.path.join(r, g.replace("{}", code)))
    return max(out, key=os.path.getmtime) if out else None


def xlab(t):
    """축 글자 → (화면 글자, 종류, 계획인지). 시계열이 아니면 None"""
    t = str(t).strip()
    plan = bool(PLAN.search(t))
    s = re.sub(r"\(.*?\)|가이던스|회사|예상|계획|컨센서스|컨센|추정|전망|예정|기말|말|기", "", t).strip()
    for p, f in ((r"^(?:FY)?'?(?:20)?(\d\d)(?:/\d{1,2})?[ .]*([1-4])Q$", lambda m: (f"{m[1]}.{m[2]}Q", "q")),
                 (r"^([1-4])Q[ ']*(?:FY)?(?:20)?(\d\d)(?:/\d{1,2})?$", lambda m: (f"{m[2]}.{m[1]}Q", "q")),
                 (r"^(?:20)?(\d\d\.\d{1,2}[~∼-](?:\d\d\.)?\d{1,2})$", lambda m: (m[1].replace("∼", "~").replace("-", "~"), "q")),   # 석 달을 그대로 적은 축
                 (r"^FY1?\d/(\d\d)$", lambda m: ("20" + m[1], "a")),
                 (r"^(?:20)?(\d\d)[./-](0[1-9]|1[0-2])$", lambda m: (f"{m[1]}.{m[2]}", "m")),
                 (r"^(?:FY)?'?(20\d\d|\d\d)(?:/\d{1,2})?(?:년)?E?$", lambda m: ("20" + m[1][-2:], "a"))):
        m = re.match(p, s)
        if m:
            a, k = f(m)
            return a, k, plan
    return None


def walk(o):
    if isinstance(o, dict):
        if isinstance(o.get("labels"), list) and isinstance(o.get("series"), list) and o.get("kind") in ("combo", "bar", "line", "stacked"):
            yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def clean(s):
    return re.sub(r"\s*\[[^\]]*\]", "", str(s or "")).strip()


def unit(u):
    return re.sub(r"억\s*엔", "억엔", (u or "").strip())


def chart(o, i):
    L = [xlab(x) for x in o["labels"]]
    if len(L) < 4 or any(x is None for x in L) or len({x[1] for x in L}) > 1 or len({x[0] for x in L}) < len(L):
        return None
    ser = [s for s in o["series"] if isinstance(s.get("data"), list) and sum(isinstance(v, (int, float)) for v in s["data"]) >= 3]
    if not ser or len(ser) > 7 or all(FIN.match(clean(s.get("name"))) for s in ser):
        return None
    key, bars, lines = f"r{i}", [], []
    rows = [{"x": x[0] + (" 계획" if x[2] else ""), **({"plan": True} if x[2] else {})} for x in L]
    for j, s in enumerate(ser):
        y2 = s.get("axis") == "y2"
        ln = o["kind"] == "line" or s.get("type") == "line"
        u, nm, k = unit(o.get("y2_unit") if y2 else o.get("unit")), clean(s["name"]), f"s{j}"
        it = {"k": k, "l": nm, "u": u, "c": len(lines) if ln else len(bars)}
        if ln:
            if y2:
                it["r"] = 1
            if u == "%" and re.search(r"YoY|전년|성장률|증가율", nm):
                it["yoy"] = 1
            lines.append(it)
        else:
            bars.append(it)
        for r, v in zip(rows, s["data"]):
            r[k] = v if isinstance(v, (int, float)) else None
    if bars and any(not b.get("u") for b in bars) and not o.get("unit"):
        return None
    if lines and bars and not any(x.get("r") for x in lines) and any(x["u"] != bars[0]["u"] for x in lines):
        for x in lines:
            x["r"] = 1
    names = [x["l"] for x in bars + lines]
    ch = {"sec": {"q": "분기 지표", "a": "연간 지표", "m": "월별 지표"}[L[0][1]], "t": " · ".join(names[:3]) + (f" 외 {len(names) - 3}개" if len(names) > 3 else ""),
          "d": key, "src": clean(o.get("source")) or clean(ser[0].get("src")) or "2단계 리포트", "def": clean(o.get("title"))}
    if bars:
        ch["bars"] = bars
    if lines:
        ch["lines"] = lines
    if o["kind"] == "stacked":
        ch["stack"] = 1
    if bars and any(r.get("plan") for r in rows):
        ch["muted"] = "plan"
    return ch, key, rows


def build(code, path=None, name=None, ann=None):
    """만들었으면 그래프 수, 손으로 만든 파일이 있으면 -1, 리포트 자료가 없거나 쓸 그래프가 없으면 0"""
    out = os.path.join(KD, code + ".json")
    if os.path.exists(out) and not json.load(open(out, encoding="utf-8")).get("auto"):
        return -1
    path = path or find(code)
    if not path or not os.path.exists(path):
        return 0
    d = json.load(open(path, encoding="utf-8"))
    T, C, seen = {}, [], set()
    for i, o in enumerate(walk(d)):
        r = chart(o, i)
        if not r or r[0]["t"] in seen:
            continue
        seen.add(r[0]["t"])
        C.append(r[0])
        T[r[1]] = r[2]
    if not C:
        return 0
    C.sort(key=lambda c: ("분기 지표", "월별 지표", "연간 지표").index(c["sec"]))
    if os.path.exists(out):   # 손으로 더한 그래프("keep")는 다시 만들어도 남긴다(닛토쿠 다음 분기 수주잔고 추정, 2026-12-22)
        old = json.load(open(out, encoding="utf-8"))
        kp = [c for c in old.get("charts") or [] if c.get("keep")]
        C = kp + C
        T.update({c["d"]: old["tables"][c["d"]] for c in kp})
    m = d.get("meta") or {}
    nm = name or m.get("name") or m.get("company") or code
    doc = {"c": code, "n": nm, "asof": ann or "", "latest": "2단계 리포트", "unit": "금액 억엔", "auto": "kd_from_report",
           "tables": T, "charts": C}
    s = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    if not os.path.exists(out) or open(out, encoding="utf-8").read() != s:
        open(out, "w", encoding="utf-8", newline="\n").write(s)
        ip = os.path.join(KD, "index.json")
        ix = json.load(open(ip, encoding="utf-8"))
        ix[code] = datetime.now(KST).strftime("%Y-%m-%d%H%M")
        open(ip, "w", encoding="utf-8", newline="\n").write(json.dumps(ix, ensure_ascii=False, separators=(",", ":")))
    return len(C)


if __name__ == "__main__":
    print(sys.argv[1], build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
