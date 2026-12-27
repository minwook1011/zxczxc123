# -*- coding: utf-8 -*-
"""「3Q26 일본 스크리닝」 판 자료 — 2026-11-17 사용자. 2단계 리포트를 쓴 회사 전부를 한 표에.

  결과  docs/data/jp/px/q3.json
        {"updated", "cq": "3Q26", "items": {코드: {n, d, p, cq, per, s, op, r, o, ot, m, opm, opm0, h:[[분기(직전 11개), 매출YoY, 영업이익YoY, 글자]…], mc, pe, sp:[0~100 …], c3, c1}}}
  분기  qhist(단독 분기, 백만엔)의 가장 최근 분기. cq = 그 분기가 끝난 달의 달력 분기(7~9월 끝 = 3Q26).
        qhist 에 없으면 stage1(카부탄 결산 요약)의 매출·영업이익 YoY 만.
  주가  px/<코드>.json(5년 일봉)에서 최근 3년 · 10거래일 간격 종가 → 0~100 으로 눌러 작게(카드가 아닌 표 안 작은 차트용).
  시총·PER  mc = scr.json 의 주식 수(sh) × 이 표의 마지막 종가, pe = 마지막 종가 ÷ scr.json 의 주당이익(eps) — 2026-12-22, 옛 고정값을 쓰지 않는다.
  1년(c1)  정확히 1년 전(쉬는 날이면 직전 거래일) 종가 대비 — 스크리닝 표(scr.json 의 py)와 같은 셈. 상장 1년이 안 되면 없음.
  build_px.py 가 끝날 때 부른다(매일 10:00·15:30, px 폴더째 푸시). 따로: python tools/build_q3.py
"""
import html
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jp_val import mcap  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = os.path.join(ROOT, "docs", "data", "jp")
QH = os.path.join(ROOT, "tools", "qhist", "jp.json")
EVT = os.path.join(ROOT, "tools", "qhist", "events.json")
OUT = os.path.join(J, "px", "q3.json")
KST = timezone(timedelta(hours=9))
TARGET = "3Q26"


def load(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def qkey(p):
    m = re.match(r"(\d{4})/(\d{1,2}) (\d)Q", p)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def end_month(k):
    """회계연도 끝 (Y, M), 분기 q → 그 분기가 끝난 (연, 월)."""
    y, m, q = k
    i = y * 12 + (m - 1) - (4 - q) * 3
    return i // 12, i % 12 + 1


def cal_q(k):
    y, m = end_month(k)
    return f"{(m - 1) // 3 + 1}Q{y % 100:02d}"


def qord(cq):
    """'3Q26' → 비교용 숫자 263"""
    return int(cq[2:]) * 10 + int(cq[0])


def board_q(cq, ann):
    """어느 판에 넣나 — 실적 분기(cq)와 발표 철 가운데 늦은 쪽(2026-12-24 사용자: 이번에 쌓인 건 전부 4Q26 으로).
    발표 철 = 9~11월 3Q · 12~2월 4Q · 3~5월 1Q · 6~8월 2Q. 늦게 낸 결산·새 상장도 그 철의 판에 모인다. app.js boardQ 와 같은 규칙."""
    s = None
    m = re.match(r"(\d{4})-(\d{2})", ann or "")
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        s = f"{mo // 3 or 4}Q{(y if mo > 2 else y - 1) % 100:02d}"
    if not cq or not s:
        return cq or s
    return max(cq, s, key=qord)


def reports(v):
    """research 한 회사 → [(판 분기, 리포트)] — 분기별 보관("2q") + 아직 거기 안 담긴 최신 리포트."""
    v = v or {}
    q2, r2 = v.get("2q") or {}, v.get("2") or {}
    L = [(board_q(k, r.get("ann")), r) for k, r in q2.items()]
    if r2.get("status") == "완료" and r2.get("html") and not any(r.get("written") == r2.get("written") for r in q2.values()):
        L.append((board_q(None, r2.get("ann") or r2.get("written")), r2))
    return L


def upto(rows, target):
    """target 분기까지의 줄만 — 다음 분기 실적이 나와도 지난 판의 숫자가 바뀌지 않게."""
    return [r for r in rows or [] if not qkey(r[0]) or qord(cal_q(qkey(r[0]))) <= qord(target)]


def period(k):
    y, m = end_month(k)
    i = y * 12 + (m - 1) - 2
    return f"{(i // 12) % 100:02d}.{i % 12 + 1:02d}-{m:02d}"


def yoy(a, b):
    if a is None or b is None:
        return None, None
    if b <= 0:
        return None, ("흑전" if a > 0 else "적지")
    if a < 0:
        return None, "적전"
    return round((a / b - 1) * 100, 1), None


def quarters(rows, evt):
    """qhist 한 회사 → 분기별 {k, s, op, r, o, ot, m} (오래된 것부터)."""
    by = {}
    for r in rows:
        k = qkey(r[0])
        if k:
            by[k] = r
    out = []
    for k in sorted(by):
        r = by[k]
        prev = by.get((k[0] - 1, k[1], k[2]))
        rv, _ = yoy(r[1], prev[1] if prev else None)
        ov, ot = yoy(r[2], prev[2] if prev else None)
        out.append({"k": k, "s": r[1], "op": r[2], "r": rv, "o": ov, "ot": ot,
                    "opm0": round(prev[2] / prev[1] * 100, 1) if prev and prev[1] else None,
                    "m": evt.get(f"{k[0] % 100:02d}.{k[2]}Q")})
    return out


def spark(code):
    px = load(os.path.join(J, "px", f"{code}.json"))
    if not px:
        return None
    last = datetime.strptime(px[-1][0], "%Y-%m-%d").date()
    since = (last - timedelta(days=365 * 3)).isoformat()
    rows = [r for r in px if r[0] >= since and r[4]]
    if len(rows) < 20:
        return None
    pick = rows[::10]
    if pick[-1] is not rows[-1]:
        pick.append(rows[-1])
    v = [r[4] for r in pick]
    lo, hi = min(v), max(v)
    k = (hi - lo) or 1
    # 주가 수익률(2026-11-18 사용자): 1D·3D = 거래일, 1W·1M·3M = 달력, YTD = 작년 마지막 종가 대비
    cl = [r for r in px if r[4]]
    lc, ld = cl[-1][4], datetime.strptime(cl[-1][0], "%Y-%m-%d").date()

    def back(d):
        b = None
        for r in cl:
            if r[0] <= d.isoformat():
                b = r[4]
            else:
                break
        return b

    def mago(n):
        i = ld.year * 12 + ld.month - 1 - n
        y, m = i // 12, i % 12 + 1
        for dd in (ld.day, 30, 29, 28):
            try:
                return date(y, m, dd)
            except ValueError:
                continue

    def rr(b):
        return round((lc / b - 1) * 100, 1) if b else None
    rt = {"t1": rr(cl[-2][4]) if len(cl) > 1 else None, "t3": rr(cl[-4][4]) if len(cl) > 3 else None,
          "tw": rr(back(ld - timedelta(days=7))), "tm": rr(back(mago(1))), "t3m": rr(back(mago(3))),
          "ty": rr(back(date(ld.year - 1, 12, 31)))}
    return {**rt, "sp": [round((x - lo) / k * 100) for x in v], "c3": round((v[-1] / v[0] - 1) * 100, 1),
            "c1": rr(back(ld - timedelta(days=365))), "px": v[-1], "pd": rows[-1][0], "p0": pick[0][0]}


def next_day(code, ann):
    """발표 다음 거래일 등락(%) = 발표일 종가(쉬는 날이면 그 앞) → 다음 거래일 종가. 아직 다음 거래일이 없으면 None(2026-12-28 사용자: 새 실적으로 바로)."""
    cl = [r for r in load(os.path.join(J, "px", f"{code}.json"), None) or [] if r[4]]
    i = max((i for i, r in enumerate(cl) if r[0] <= (ann or "")), default=None)
    if i is None or i + 1 >= len(cl):
        return None
    return round((cl[i + 1][4] / cl[i][4] - 1) * 100, 1)


def value(o, x, sp):
    """시총(mc)·PER(pe)을 마지막 종가 기준으로 — x = scr.json 한 곳, sp = spark()"""
    if not sp or not sp.get("px"):
        return
    if x.get("sh"):
        o["mc"] = mcap(x["sh"], sp["px"])
    if x.get("eps"):
        o["pe"] = round(sp["px"] / x["eps"], 1)


def shares(code):
    """결산단신(xbrl_cache 최신 zip) 서머리의 기말 발행주식수 − 자기주식 수. 시총이 없는 회사용(2026-11-18)."""
    import glob
    import zipfile
    zs = sorted(glob.glob(os.path.join(ROOT, "tools", "xbrl_cache", code, "*.zip")))
    for zp in reversed(zs):
        try:
            z = zipfile.ZipFile(zp)
        except (OSError, zipfile.BadZipFile):
            continue
        for n in z.namelist():
            if "Summary" in n and n.endswith("-ixbrl.htm"):
                t = z.read(n).decode("utf-8", "ignore")

                def pick(el):
                    for m in re.finditer(r'<ix:nonFraction[^>]*name="[^"]*:' + el + r'"[^>]*>([\d,]+)<', t):
                        tag = m.group(0)
                        if "Current" in tag:
                            return int(m.group(1).replace(",", ""))
                    return None
                iss = pick("NumberOfIssuedAndOutstandingSharesAtTheEndOfFiscalYearIncludingTreasuryStock")
                if iss:
                    return iss - (pick("NumberOfTreasuryStockAtTheEndOfFiscalYear") or 0)
    return None


def main(only=None):
    """only = 코드 집합이면 그 회사만 다시 계산해 기존 판에 끼운다(fill_report.py)."""
    res = (load(os.path.join(J, "research", "index.json"), {}) or {}).get("items", {})
    qh = load(QH, {}) or {}
    ev = load(EVT, {}) or {}
    st = {x["c"]: x for x in (load(os.path.join(J, "stage1.json"), {}) or {}).get("rows", [])}
    scr = (load(os.path.join(J, "scr.json"), {}) or {}).get("items", {})
    pipe = (load(os.path.join(J, "pipeline.json"), {}) or {}).get("companies", {})
    jx = (load(os.path.join(J, "jx.json"), {}) or {}).get("items", {})
    items = dict((load(OUT, {}) or {}).get("items", {})) if only else {}
    for c, r in res.items():
        if only and c not in only:
            continue
        r2 = (r or {}).get("2") or {}
        if r2.get("status") != "완료" or not r2.get("html"):
            continue
        mine = [x for q, x in reports(r) if q and qord(q) <= qord(TARGET)]
        if not mine:   # 이 철(3Q26)에 쓴 리포트가 없는 회사 = 다음 판(4Q26) 몫
            items.pop(c, None)
            continue
        r2 = max(mine, key=lambda x: (x.get("ann") or "", x.get("written") or ""))
        rows = qh.get(c) if isinstance(qh.get(c), list) else []
        jq = (jx.get(c) or {}).get("cq")
        if jq and qord(jq) > qord(TARGET):
            rows = upto(rows, TARGET)
        s1 = st.get(c, {})
        nm = s1.get("n") or (pipe.get(c) or {}).get("n") or re.sub(r"\s*(2단계\s*)?(기업분석|실적 분석|리포트).*$", "", r2.get("title", "")) or c
        o = {"n": html.unescape(nm), "d": r2.get("ann") or s1.get("d") or (r2.get("written") or "")[:10], "w": (r2.get("written") or "")[:10]}
        qs = quarters(rows, {e.get("at"): e.get("note") for e in (ev.get(c) or []) if isinstance(e, dict)}) if rows else []
        if qs:
            q = qs[-1]
            o.update({"p": f"{q['k'][0] % 100:02d}.{q['k'][2]}Q", "cq": cal_q(q["k"]), "per": period(q["k"]),
                      "s": round(q["s"] / 100, 1), "op": round(q["op"] / 100, 1), "r": q["r"], "o": q["o"], "ot": q["ot"],
                      "opm": round(q["op"] / q["s"] * 100, 1) if q["s"] else None, "opm0": q["opm0"]})
            if q.get("m"):
                o["m"] = q["m"]
            o["h"] = [[cal_q(x["k"]), x["r"], x["o"], x["ot"]] for x in qs[-12:-1]]
        elif s1.get("rev") is not None or s1.get("op") is not None:
            o.update({"p": (s1.get("fy", "")[2:4] + "." + s1.get("p", "")) if s1.get("fy") else s1.get("p"), "r": s1.get("rev"), "o": s1.get("op"), "src": "kabutan"})
        x = scr.get(c, {})
        o["mc"] = x.get("mc") if x.get("mc") is not None else s1.get("mc")
        o["pe"] = x.get("per") if x.get("per") is not None else s1.get("per")
        o["cat"] = x.get("cat") or s1.get("cat")
        sp = spark(c)
        if sp:
            o.update(sp)
        value(o, x, sp)
        o["n1"] = next_day(c, o["d"])
        if o.get("mc") is None and sp and sp.get("px"):
            sh = shares(c)
            if sh:
                o["mc"] = round(sp["px"] * sh / 1e8)   # 억엔 = 주가 × (발행 − 자기주식) 주식수
        items[c] = {k: v for k, v in o.items() if v is not None}
    out = {"updated": datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "cq": TARGET, "items": items}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    n3 = sum(1 for v in items.values() if v.get("cq") == TARGET)
    print(f"3Q26 판 {len(items)}곳 (그중 {TARGET} 분기 {n3} · 분기 자료 없음 {sum(1 for v in items.values() if 'r' not in v and 'o' not in v)} · 3년 주가 없음 {sum(1 for v in items.values() if 'sp' not in v)})")


if __name__ == "__main__":
    main()
