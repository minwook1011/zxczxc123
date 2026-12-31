# -*- coding: utf-8 -*-
"""미국 전체 종목 — 일본 스크리닝 탭과 같은 틀(2026-12-09 사용자: "미국 기업으로, 디자인만 저렇게", 클릭 패널도 똑같이)

  대상  docs/data/us/all.json 의 전 종목(build_us.py 가 만든 표 — 메가캡 · 미국 실적 · 3Q26 스크리닝 통과)
  재무  SEC companyfacts(us-gaap) 분기 단독 매출 · 영업이익(없으면 세전이익) · 순이익 · 매출총이익 · 자기자본
        4분기 = 연간 − 9개월 누계. 회사마다 tools/us_fund.json 에 저장, 7일 지났거나 최근 3일 안에 실적 발표한 회사만 다시 받음
  주가  야후 5년 일봉 → 신고가 · 근접 · 턴어라운드 판정은 build_px.judge 그대로(일본과 같은 규칙)
        장중(미 동부 16:15 전) 오늘 봉은 버림 — 하루 다섯 번 돌아도 파일은 하루 한 번만 바뀌게
  결과  docs/data/us/sc/
          q3.json      「3Q26 미국 스크리닝」 표(일본 px/q3.json 과 같은 칸, 금액 억달러)
          index.json   판 판정 + 카드 차트(일본 px/index.json 과 같은 칸)
          qy.json      분기 YoY(일본 qyoy.json 과 같은 칸)
          fs.json      분기 재무제표(일본 fs.json 과 같은 칸)
          scr.json     스크리닝 표 숫자(TTM 매출 · 매출성장 · OPM · ROE · PER · 1Y · YTD)
          ret.json     1년 주가(주간)
          co/<티커>.json  패널 1년 주가 [[일수, 종가]]
          px/<티커>.json  큰 차트 2년 일봉 [[날짜, 시, 고, 저, 종, 거래량]]

  분기 이름  회사마다 결산월이 이어지게 붙임(labels, 2026-12-22) — 52·53주 회계에서 분기 끝이 5/2·11/1 처럼 월초로 밀려
        같은 이름이 두 번 나오던 것(OLLI 4Q25 두 번)을 고침. 결산월을 바꾼 회사(FDX)의 겹치는 분기는 하나만 내보냄
  옛 분기    마지막 분기가 STALE 일보다 오래됐으면(SEC 에 새 매출 항목이 없는 회사) 분기 실적을 내보내지 않음.
        은행은 매출 항목이 달라 BANK_TAGS → 순이자이익 + 비이자이익 순으로 따로 찾음

  python tools/build_us_sc.py [티커 …]
  python tools/build_us_sc.py --calc [티커 …]   주가는 받지 않고 분기 칸·패널 날짜만 다시(티커를 주면 그 회사 재무만 새로 받음)
"""
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import us_6k  # noqa: E402
import us_gap  # noqa: E402  집계에 빠진 최근 보고서
from us_alias import NO_SEC, sym  # noqa: E402
from build_px import judge  # noqa: E402  (일본 판정 규칙 그대로)
from us_screen import quarters, REV_TAGS, COST_TAGS, PRE_TAGS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
US = os.path.join(ROOT, "docs", "data", "us")
OUT = os.path.join(US, "sc")
FUND = os.path.join(ROOT, "tools", "us_fund.json")
KST = timezone(timedelta(hours=9))
ET = timezone(timedelta(hours=-5))
TARGET = "3Q26"
STALE = 270   # 일 — 마지막 분기가 이보다 오래되면 최신 분기로 내보내지 않음
BANK_TAGS = ["RevenuesNetOfInterestExpense", "RegulatedAndUnregulatedOperatingRevenue"]   # 은행·증권 / 전력·가스
PRICE_KEYS = ("t1", "t3", "tw", "tm", "t3m", "ty", "sp", "c3", "c1", "px", "pd", "p0")
SEC_UA = {"User-Agent": "VantageResearch earnings-screen (research@vantage-archive.local)"}
Y_UA = {"User-Agent": "Mozilla/5.0"}


def load(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def dump(p, o, compact=True):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    s = json.dumps(o, ensure_ascii=False, separators=(",", ":") if compact else None)
    try:
        if open(p, encoding="utf-8").read() == s:
            return
    except OSError:
        pass
    open(p, "w", encoding="utf-8").write(s)


def fetch(url, hdr, timeout=60, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    return None


# ---------- 재무(SEC) ----------
_last = [0.0]


def sec_get(url):
    # SEC 는 초당 10건까지 — 일꾼 여럿이 나눠 쓰도록 0.13초 간격
    while True:
        now = time.time()
        if now - _last[0] >= 0.13:
            _last[0] = now
            break
        time.sleep(0.02)
    d = fetch(url, SEC_UA, timeout=90)
    m = re.search(r"companyfacts/CIK(\d+)\.json", url)
    return unshift(us_6k.apply(us_gap.apply(d, m.group(1)), m.group(1))) if m else d      # 10-Q 를 안 내는 외국 회사(SILC)는 보도자료 분기 값을 끼워 넣음


SHIFT = {"매출": REV_TAGS + ["RevenuesNetOfInterestExpense"], "순이익": ["NetIncomeLoss", "ProfitLoss"], "매출총이익": ["GrossProfit"], "영업이익": ["OperatingIncomeLoss"]}


def unshift(d):
    """보고서 한 건이 3개월 칸들의 날짜를 통째로 1년(또는 한 분기) 밀어 적은 것을 뺀다 — 트림블 2018년·머큐리 2019년 연간 보고서의 분기 표(2026-12-28).
    그 보고서의 값이 다른 보고서의 같은 분기와는 다르고 1년 뒤(앞) 분기와 똑같은 칸이 2개 이상이고, 제대로 맞는 칸보다 많을 때만. 빈 분기는 누계 차로 채워진다"""
    g = ((d or {}).get("facts") or {}).get("us-gaap") or {}
    O = lambda s: date.fromisoformat(s).toordinal()
    three = lambda f: f.get("start") and f.get("end") and f.get("filed") and 80 <= O(f["end"]) - O(f["start"]) <= 100
    ev = {}
    for tags in SHIFT.values():
        by = {}
        for t in tags:
            for f in (g.get(t) or {}).get("units", {}).get("USD", []):
                if three(f) and f.get("val"):
                    by.setdefault(O(f["end"]), set()).add((f["val"], f["filed"]))
        near = lambda e, fl: [v for k in range(e - 8, e + 9) for v, x in by.get(k, ()) if x != fl]
        for e, L in by.items():
            for v, fl in L:
                ref = near(e, fl)
                ok = any(abs(x - v) <= abs(v) * 0.003 for x in ref)
                for o in (364, -364, 91, -91):
                    c = ev.setdefault((fl, o), [0, 0])
                    if ok:
                        c[1] += 1
                    elif ref and any(abs(x - v) <= abs(v) * 0.0005 for x in near(e + o, fl)):
                        c[0] += 1
    bad = {fl for (fl, _), (a, b) in ev.items() if a >= 2 and a > b}
    for t in g.values() if bad else ():
        for u, l in t.get("units", {}).items():
            t["units"][u] = [f for f in l if not (f.get("filed") in bad and three(f))]
    if bad:
        d["shifted"] = sorted(bad)
    return d


def facts_of(d, tag):
    out, px, have = [], [], set()
    for f in (((d.get("facts") or {}).get("us-gaap") or {}).get(tag) or {}).get("units", {}).get("USD", []):
        if f.get("start") and f.get("end") and f.get("val") is not None:
            r = (f["start"], f["end"], float(f["val"]), f.get("filed", ""))
            if "14A" in (f.get("form") or ""):      # 주주총회 안내서 — 백만 단위로 잘못 태그한 곳이 많다(온투 4분기 순이익이 0 − 9개월). 보고서 값이 있으면 버린다
                px.append(r)
            else:
                out.append(r)
                have.add(r[1])
    return out + [r for r in px if not any(abs((_d(r[1]) - _d(e)).days) <= 10 for e in have)]


def merge(tags, d):
    """태그 여러 개 → {분기 끝: 값}. 가장 최근 분기를 가진 태그를 본으로, 빈 분기만 다른 태그로 채움"""
    qs = [quarters(facts_of(d, t)) for t in tags]
    qs = [q for q in qs if q]
    if not qs:
        return {}
    qs.sort(key=lambda q: (max(q), len(q)), reverse=True)
    out = dict(qs[0])
    for q in qs[1:]:
        for e, v in q.items():
            if not any(abs((_d(e) - _d(x)).days) <= 10 for x in out):
                out[e] = v
    return out


def _d(s):
    return datetime.strptime(s, "%Y-%m-%d")


def snap(q, ends):
    """다른 항목의 분기 끝 날짜를 매출 분기 끝 날짜에 맞춤(52·53주 회계는 하루 이틀 어긋남)"""
    out = {}
    for e, v in q.items():
        m = min(ends, key=lambda x: abs((_d(x) - _d(e)).days)) if ends else None
        if m and abs((_d(m) - _d(e)).days) <= 10:
            out[m] = v
    return out


def is_old(e):
    return (datetime.now(KST).date() - _d(e).date()).days > STALE


def bank_rev(d):
    """REV_TAGS 로 최근 매출이 안 나오는 회사 — {분기 끝: 매출}, 쓴 항목들"""
    for t in BANK_TAGS:
        q = quarters(facts_of(d, t))
        if q and not is_old(max(q)):
            return q, [t]
    a, b = quarters(facts_of(d, "InterestIncomeExpenseNet")), quarters(facts_of(d, "NoninterestIncome"))
    q = {e: a[e] + b[e] for e in a if e in b}
    return (q, ["InterestIncomeExpenseNet"]) if q and not is_old(max(q)) else ({}, [])


def fund(cik):
    d = sec_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json")
    if not d:
        return None
    rev, tags = merge(REV_TAGS, d), REV_TAGS
    if not rev or is_old(max(rev)):
        r2, t2 = bank_rev(d)
        if r2:
            rev, tags = r2, t2
    if not rev:
        return {"q": []}
    ends = sorted(rev)[-16:]
    op = snap(quarters(facts_of(d, "OperatingIncomeLoss")), ends)
    ob = {}
    if not op or max(ends) not in op:
        pre = snap(merge(PRE_TAGS, d), ends)
        for e in ends:
            if e not in op and e in pre:
                op[e], ob[e] = pre[e], 1
    ni = snap(merge(["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"], d), ends)
    gp = snap(quarters(facts_of(d, "GrossProfit")), ends)
    if len(gp) < len(ends) // 2:
        cost = snap(merge(COST_TAGS, d), ends)
        for e in ends:
            if e not in gp and e in cost:
                gp[e] = rev[e] - cost[e]
    filed = {}
    for t in tags:
        for s, e, v, fl in facts_of(d, t):
            for x in ends:
                if abs((_d(x) - _d(e)).days) <= 10 and fl and (x not in filed or fl < filed[x]):
                    filed[x] = fl
    eq = None
    for t in ("StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"):
        rows = [(f["end"], f["val"]) for f in (((d.get("facts") or {}).get("us-gaap") or {}).get(t) or {}).get("units", {}).get("USD", []) if f.get("end")]
        if rows:
            eq = max(rows)[1]
            break
    q = []
    for e in ends:
        q.append([e, rev.get(e), op.get(e), ni.get(e), gp.get(e), filed.get(e, ""), ob.get(e, 0)])
    return {"q": q, "eq": eq}


# ---------- 주가(야후) ----------
def bars(t):
    j = fetch(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym(t)}?range=5y&interval=1d", Y_UA, timeout=25)
    try:
        r = j["chart"]["result"][0]
        off = r["meta"].get("gmtoffset", -18000)
        q = r["indicators"]["quote"][0]
    except Exception:
        return None
    now = datetime.now(ET)
    today, live = now.strftime("%Y-%m-%d"), now.hour * 60 + now.minute < 16 * 60 + 15
    out = {"d": [], "o": [], "h": [], "l": [], "c": [], "v": []}
    for i, ts in enumerate(r.get("timestamp") or []):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None in (o, h, l, c):
            continue
        d = datetime.fromtimestamp(ts + off, timezone.utc).strftime("%Y-%m-%d")
        if d == today and live:
            continue   # 장중 봉 — 마감 뒤에 넣음
        out["d"].append(d)
        for k, v in (("o", o), ("h", h), ("l", l), ("c", c)):
            out[k].append(round(v, 2))
        out["v"].append(int(q["volume"][i] or 0))
    return out if len(out["c"]) >= 30 else None


# ---------- 계산 ----------
def qidx(e):
    """분기 끝 날짜 → 달력 분기 번호(연×4+분기−1). 월초(10일까지)에 끝나면 앞 달 끝으로 보고, 그 달의 앞 달이 속한 분기.
    9월·10월 끝 = 3Q, 1월 끝 = 전년 4Q"""
    t = _d(e)
    m = t.year * 12 + t.month - 1 - (1 if t.day <= 10 else 0) - 1
    return m // 12 * 4 + m % 12 // 3


def labels(ends):
    """한 회사의 분기 끝들 → {끝: 분기 번호}. 각 분기가 「내 이름 + 떨어진 분기 수」로 투표해 가장 많은 이름(같으면 이른 쪽)
    — 12·16주 분기를 쓰는 회사(크로거)처럼 날짜만으로는 겹치는 경우도 이어지게"""
    out = {}
    for e in ends:
        n = {}
        for x in ends:
            k = qidx(x) + round((_d(e) - _d(x)).days / 91.31)
            n[k] = n.get(k, 0) + 1
        out[e] = min(n, key=lambda k: (-n[k], k))
    return out


def cal_q(i):
    i = qidx(i) if isinstance(i, str) else i   # 날짜를 그대로 줘도 됨(build_q10.py)
    return f"{i % 4 + 1}Q{i // 4 % 100:02d}"


def fs_p(i):
    i = qidx(i) if isinstance(i, str) else i   # 날짜를 그대로 줘도 됨(build_q10.py)
    return f"{i // 4 % 100:02d}.{i % 4 + 1}Q"


def period(e):
    t = _d(e)
    i = t.year * 12 + t.month - 1 - 2
    return f"{(i // 12) % 100:02d}.{i % 12 + 1:02d}-{t.month:02d}"


def yoy(a, b):
    if a is None or b is None:
        return None, None
    if b <= 0:
        return None, ("흑전" if a > 0 else "적지")
    if a < 0:
        return None, "적전"
    return round((a / b - 1) * 100, 1), None


def pct(a, b):
    return None if a is None or b is None or b <= 0 else round((a / b - 1) * 100, 1)


def amt(v):
    return None if v is None else round(v / 1e8, 4 if abs(v) < 1e8 else 2 if abs(v) < 1e9 else 1)   # 1억 달러 미만은 넷째 자리까지 — 둘째 자리로 자르면 작은 회사(SILC) 이익률이 어긋남. 화면 표시는 그대로


def as_q10(t, f):
    """회사 창의 40분기 표(q10, build_q10.py)와 같은 값으로 — 총매출이 아닌 태그·보고서 기준이 섞인 이익을 거기서 고치거나 비웠는데
    스크리닝 표에는 옛 값이 남아(아메리칸익스프레스 26.3Q 112 ↔ 201억 달러) 창의 빈칸까지 옛 값으로 메워지던 것(2026-12-28).
    1.2% 안에서 같으면 원래 값을 그대로 둔다"""
    d = load(os.path.join(US, "q10", t + ".json"), {}) or {}
    M = {r["e"]: r for r in d.get("q", [])}
    if not f or not M:
        return f
    most = {k: sum(r.get(k) is not None for r in d["q"][-12:]) * 2 > len(d["q"][-12:]) for k in "on"}      # 거의 안 적는 회사는 손대지 않음
    out, F = [], f.get("q", [])
    stop = F and F[-1][2] is None and not any(r.get("o") is not None for r in d["q"][-12:])      # 세전이익 태그까지 끊긴 회사(레이먼드제임스) — 옛 분기만 채워 두지 않음
    at = lambda x: M.get(((_d(x[0]) - timedelta(days=8)) if _d(x[0]).day <= 7 else _d(x[0])).strftime("%Y-%m"))
    for x in F:
        x, r = list(x), at(x)
        if not r and any(y[0] != x[0] and abs((_d(y[0]) - _d(x[0])).days) <= 45 and at(y) for y in F):
            continue                   # 결산월을 바꾼 회사의 겹치는 분기 — 창에서 고른 쪽만
        if r and x[1] is not None:
            for i, k in ((1, "s"), (2, "o"), (3, "n"), (4, "g")):
                v = r.get(k)
                if v is None:
                    if k == "g" or (k == "o" and (stop or most["o"] and not d.get("ob"))):
                        x[i] = None
                elif x[i] is None or abs(v * 1e8 - x[i]) > max(abs(v), abs(x[i] / 1e8)) * 1.2e6 + 6e5:
                    x[i] = v * 1e8
                    if k == "o":
                        x[6] = 1 if d.get("ob") else 0
        out.append(x)
    return {**f, "q": out}


def series(f):
    """[{e, s, op, ni, g, fl, ob, prev, pq, i}] — prev = 1년 전 같은 분기, i = 달력 분기 번호. 옛 분기만 있는 회사는 []"""
    q = [dict(zip(("e", "s", "op", "ni", "g", "fl", "ob"), x)) for x in (f or {}).get("q", []) if x[1] is not None]
    for i, x in enumerate(q):
        t = _d(x["e"]) - timedelta(days=364)
        c = [y for y in q[:i] if abs((_d(y["e"]) - t).days) <= 25]
        x["prev"] = min(c, key=lambda y: abs((_d(y["e"]) - t).days)) if c else None
        t1 = _d(x["e"]) - timedelta(days=91)
        c1 = [y for y in q[:i] if abs((_d(y["e"]) - t1).days) <= 25]
        x["pq"] = c1[-1] if c1 else None
    if not q or is_old(q[-1]["e"]):
        return []
    lab = labels([x["e"] for x in q])
    out = {}
    for x in q:   # 같은 이름이 남으면(결산월 변경) 앞 분기와 3개월 간격으로 이어지는 쪽을 남김
        x["i"] = lab[x["e"]]
        if x["i"] not in out or (x["pq"] and not out[x["i"]]["pq"]):
            out[x["i"]] = x
    return [out[i] for i in sorted(out)]


def ttm4(q):
    """최근 4개 분기 — 빠진 분기가 있어 1년이 안 되거나 넘으면 []"""
    x = q[-4:]
    return x if len(x) == 4 and 255 <= (_d(x[-1]["e"]) - _d(x[0]["e"])).days <= 290 else []


def price_stats(b):
    c, d = b["c"], b["d"]
    ld = _d(d[-1]).date()
    lc = c[-1]

    def back(dd):
        v = None
        for x, y in zip(d, c):
            if x <= dd.isoformat():
                v = y
            else:
                break
        return v

    def mago(n):
        i = ld.year * 12 + ld.month - 1 - n
        y, m = i // 12, i % 12 + 1
        for dd in (ld.day, 30, 29, 28):
            try:
                return date(y, m, dd)
            except ValueError:
                continue

    rr = lambda base: round((lc / base - 1) * 100, 1) if base else None
    out = {"t1": rr(c[-2]) if len(c) > 1 else None, "t3": rr(c[-4]) if len(c) > 3 else None,
           "tw": rr(back(ld - timedelta(days=7))), "tm": rr(back(mago(1))), "t3m": rr(back(mago(3))),
           "ty": rr(back(date(ld.year - 1, 12, 31))), "py": rr(back(ld - timedelta(days=365)))}
    since = (ld - timedelta(days=365 * 3)).isoformat()
    rows = [(x, y) for x, y in zip(d, c) if x >= since]
    pick = rows[::10]
    if pick[-1] != rows[-1]:
        pick.append(rows[-1])
    v = [y for _, y in pick]
    lo, hi = min(v), max(v)
    k = (hi - lo) or 1
    out.update({"sp": [round((x - lo) / k * 100) for x in v], "c3": round((v[-1] / v[0] - 1) * 100, 1),
                "c1": out["py"], "px": round(lc, 2), "pd": d[-1], "p0": pick[0][0]})
    return out


def main():
    calc = "--calc" in sys.argv
    only = {a for a in sys.argv[1:] if not a.startswith("--")}
    A = load(os.path.join(US, "all.json"), {})
    stocks = A.get("stocks") or []
    if not stocks:
        sys.exit("all.json 없음 — build_us.py 먼저")
    scr = (load(os.path.join(US, "scr.json"), {}) or {}).get("items", {})
    cal = (load(os.path.join(US, "cal.json"), {}) or {}).get("days", {})
    today = datetime.now(KST).date()
    ann = {}   # 티커 → 지난 실적 발표일들(캘린더 64일 창)
    tet = datetime.now(ET).strftime("%Y-%m-%d")
    for dd, lst in cal.items():
        for o in lst:
            if dd < tet or (dd == tet and datetime.now(ET).hour >= 17):
                ann.setdefault(o["t"], []).append(dd)
    cik = {t: o.get("cik") for t, o in scr.items() if o.get("cik") and t not in NO_SEC}
    miss = [s["tk"] for s in stocks if s["tk"] not in cik and s["tk"] not in NO_SEC]
    if miss:
        tk = fetch("https://www.sec.gov/files/company_tickers.json", SEC_UA) or {}
        m = {v["ticker"].upper(): v["cik_str"] for v in tk.values()}
        for t in miss:
            c = m.get(t.upper()) or m.get(t.upper().replace(".", "-"))
            if c:
                cik[t] = c

    # 재무 — 오래됐거나 막 발표한 회사만
    F = load(FUND, {}) or {}
    need = []
    for s in stocks:
        t = s["tk"]
        if only and t not in only:
            continue
        if t not in cik:
            continue
        f = F.get(t) or {}
        age = (today - datetime.strptime(f["at"], "%Y-%m-%d").date()).days if f.get("at") else 99
        la = max(ann.get(t) or [""])
        fresh = la and la >= (today - timedelta(days=4)).isoformat() and f.get("at", "") <= la
        if (age >= 7 or fresh or only) and not (calc and not only):
            need.append(t)
    print(f"재무 새로 받기 {len(need)}곳 / {len(stocks)}", flush=True)

    def one(t):
        try:
            return t, fund(cik[t])
        except Exception as e:
            print("  재무 실패", t, e, flush=True)
            return t, None
    done = 0
    with ThreadPoolExecutor(4) as ex:
        for t, r in ex.map(one, need):
            done += 1
            if r is not None:
                r["at"] = today.isoformat()
                F[t] = r
            if done % 100 == 0:
                print(f"  재무 {done}/{len(need)}", flush=True)
                json.dump(F, open(FUND, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(F, open(FUND, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    # 주가
    tks = [] if calc else [s["tk"] for s in stocks if not only or s["tk"] in only]
    B = {}
    def pb(t):
        try:
            return t, bars(t)
        except Exception:
            return t, None
    with ThreadPoolExecutor(6) as ex:
        for i, (t, b) in enumerate(ex.map(pb, tks), 1):
            if b:
                B[t] = b
            if i % 200 == 0:
                print(f"  주가 {i}/{len(tks)}", flush=True)
    print(f"주가 {len(B)}/{len(tks)}", flush=True)

    old = lambda n: load(os.path.join(OUT, n), {}) or {}
    Q3, PX, QY, FS, SC, RET = (old("q3.json").get("items", {}), old("index.json").get("items", {}), old("qy.json"),
                               old("fs.json"), old("scr.json").get("items", {}), old("ret.json").get("items", {}))
    names = {s["tk"]: s for s in stocks}
    keep = set(names)
    for D in (Q3, PX, QY, FS, SC, RET):
        for t in list(D):
            if t not in keep:
                del D[t]
    for s in stocks:
        t = s["tk"]
        if only and t not in only and not calc:
            continue
        q = series(as_q10(t, F.get(t)))
        b = B.get(t)
        o = {"n": s.get("name") or t, "en": s.get("en"), "cat": s.get("sector"), "mc": s.get("mcap"), "pe": s.get("per")}
        sc = scr.get(t) or {}
        if sc.get("st") == "pass":
            o["sc"] = {"hit": sc.get("hit"), "gs": sc.get("gs"), "go": sc.get("go"), "gpm": sc.get("gpm"), "ob": sc.get("ob")}
        if q:
            x = q[-1]
            r, _ = yoy(x["s"], x["prev"]["s"] if x["prev"] else None)
            ov, ot = yoy(x["op"], x["prev"]["op"] if x["prev"] else None)
            o.update({"p": fs_p(x["i"]), "cq": cal_q(x["i"]), "per": period(x["e"]), "s": amt(x["s"]), "op": amt(x["op"]),
                      "r": r, "o": ov, "ot": ot,
                      "opm": round(x["op"] / x["s"] * 100, 1) if x["op"] is not None and x["s"] else None,
                      "opm0": round(x["prev"]["op"] / x["prev"]["s"] * 100, 1) if x["prev"] and x["prev"]["op"] is not None and x["prev"]["s"] else None})
            if x["ob"]:
                o["ob"] = 1
            hh = []
            for y in q[-12:-1]:
                rv, _ = yoy(y["s"], y["prev"]["s"] if y["prev"] else None)
                ovv, ott = yoy(y["op"], y["prev"]["op"] if y["prev"] else None)
                hh.append([cal_q(y["i"]), rv, ovv, ott])
            o["h"] = hh
            # 발표일 = 이 분기 끝 뒤 75일 안의 캘린더 발표일(그 분기 실적) — 없으면 10-Q·10-K 제출일
            lim = (_d(x["e"]) + timedelta(days=75)).strftime("%Y-%m-%d")
            o["d"] = min([a for a in ann.get(t, []) if x["e"] < a <= lim] or [x["fl"] or None])
            QY[t] = []
            FS[t] = []
            for y in q[-12:]:
                rv, _ = yoy(y["s"], y["prev"]["s"] if y["prev"] else None)
                ovv, ott = yoy(y["op"], y["prev"]["op"] if y["prev"] else None)
                QY[t].append({k: v for k, v in {"p": fs_p(y["i"]), "e": y["e"][:7], "r": rv, "o": ovv, "ot": ott, "s": amt(y["s"]), "op": amt(y["op"])}.items() if v is not None})
                pv, pq = y["prev"] or {}, y["pq"] or {}
                FS[t].append({"p": fs_p(y["i"]), "sub": y["e"], "v": [amt(y["s"]), amt(y["op"]), amt(y["ni"])], "g": amt(y["g"]),
                              "yoy": [pct(y["s"], pv.get("s")), pct(y["op"], pv.get("op")), pct(y["ni"], pv.get("ni"))],
                              "qoq": [pct(y["s"], pq.get("s")), pct(y["op"], pq.get("op")), pct(y["ni"], pq.get("ni"))]})
            if FS[t] and q[-1]["ob"]:
                FS[t][-1]["ob"] = 1
        else:
            QY.pop(t, None)
            FS.pop(t, None)
        # 스크리닝 표(TTM)
        x4 = ttm4(q)
        y4 = [y["prev"] for y in x4]
        ttm = sum(y["s"] for y in x4) if x4 else None
        ttm0 = sum(y["s"] for y in y4) if x4 and all(y4) else None
        op4 = sum(y["op"] for y in x4) if x4 and all(y["op"] is not None for y in x4) else None
        ni4 = sum(y["ni"] for y in x4) if x4 and all(y["ni"] is not None for y in x4) else None
        eq = (F.get(t) or {}).get("eq")
        so = {"mc": s.get("mcap"), "per": s.get("per"), "rev": amt(ttm), "revg": pct(ttm, ttm0),
              "opm": round(op4 / ttm * 100, 1) if op4 is not None and ttm else None,
              "roe": round(ni4 / eq * 100, 1) if ni4 is not None and eq and eq > 0 else None}
        if b:
            ps = price_stats(b)
            o.update({k: ps[k] for k in PRICE_KEYS})
            so.update({"px": ps["px"], "py": ps["py"], "ytd": ps["ty"]})
            j = judge(b)
            j["mc"] = s.get("mcap")
            PX[t] = j
            c, d = b["c"], b["d"]
            wk = list(range(len(c) - 1, max(0, len(c) - 250) - 1, -5))[::-1]
            RET[t] = {"d": d[-1], "px": round(c[-1], 2), "sp": [round(c[i], 2) for i in wk]}
            yr = [(_d(d[i]).toordinal() - 719163, round(c[i], 2)) for i in range(max(0, len(c) - 250), len(c))]
            dump(os.path.join(OUT, "co", t + ".json"), {"c": t, "px": yr})
            k0 = max(0, len(c) - 500)
            dump(os.path.join(OUT, "px", t + ".json"), [[d[i], b["o"][i], b["h"][i], b["l"][i], c[i], b["v"][i]] for i in range(k0, len(c))])
        else:   # 주가를 못 받았거나 --calc — 앞서 만든 주가 칸을 그대로 둠
            o.update({k: v for k, v in Q3.get(t, {}).items() if k in PRICE_KEYS})
            so.update({k: v for k, v in SC.get(t, {}).items() if k in ("px", "py", "ytd")})
            if calc:
                rows = (load(os.path.join(OUT, "px", t + ".json"), []) or [])[-250:]
                if rows:
                    dump(os.path.join(OUT, "co", t + ".json"), {"c": t, "px": [(_d(x[0]).toordinal() - 719163, x[4]) for x in rows]})
        Q3[t] = {k: v for k, v in o.items() if v is not None}
        SC[t] = {k: v for k, v in so.items() if v is not None}
    up = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    asof = max((v.get("pd", "") for v in Q3.values()), default="")
    dump(os.path.join(OUT, "q3.json"), {"updated": up, "as_of": asof, "cq": TARGET, "label": (load(os.path.join(US, "scr.json"), {}) or {}).get("label"), "items": Q3})
    dump(os.path.join(OUT, "index.json"), {"updated": up, "items": PX})
    dump(os.path.join(OUT, "qy.json"), QY)
    dump(os.path.join(OUT, "fs.json"), FS)
    dump(os.path.join(OUT, "scr.json"), {"updated": up, "items": SC})
    dump(os.path.join(OUT, "ret.json"), {"updated": up, "items": RET})
    n3 = sum(1 for v in Q3.values() if v.get("cq") == TARGET)
    print(f"미국 스크리닝 판 {len(Q3)}곳 · {TARGET} 분기 {n3} · 분기 자료 없음 {sum(1 for v in Q3.values() if 'r' not in v)} · 주가 없음 {sum(1 for v in Q3.values() if 'sp' not in v)}"
          f" · 신고가 {sum(1 for v in PX.values() if v.get('new'))} · 근접 {sum(1 for v in PX.values() if v.get('near'))} · 턴 {sum(1 for v in PX.values() if v.get('turn'))}")


if __name__ == "__main__":
    main()
