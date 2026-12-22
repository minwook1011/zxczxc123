# -*- coding: utf-8 -*-
"""일본 시총·PER·수익률을 「같은 일봉의 최신 종가」 하나로 맞추는 공용 셈(2026-12-22).

  전에는 화면마다 시총 기준일이 달랐다(스크리닝 11-30 · 스몰캡 12-04 · 소비재 10-30). 이제 전부 아래 한 가지로 계산한다.

  시총(억엔) = 주식 수 × 마지막 종가.  주식 수 = 트레이딩뷰 스캐너의 발행주식 − 자기주식(전 종목을 요청 한 번에 받음, 결산단신과 같은 값).
       그래서 카부탄 시총(자기주식 포함)보다 조금 작다. 상장한 지 얼마 안 돼 값이 이상한 종목만 카부탄 발행주식수로 확인한다.
  PER  = 예전 PER 을 받은 날의 종가로 주당이익(EPS)을 거꾸로 구해 두고, 마지막 종가 ÷ EPS.
       일봉이 분할 반영된 값이라 분할이 있어도 맞는다. 회사 예상이 그 뒤에 바뀐 것은 반영되지 않는다.
  1년  = 마지막 날짜에서 365일 전(그날이 쉬는 날이면 그 직전 거래일) 종가 대비. 상장 1년이 안 되면 없음.
"""
import json
import os
import re
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JP = os.path.join(ROOT, "docs", "data", "jp")
KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0"}
EPOCH = date(1970, 1, 1)


def load(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


# ---------- 주식 수 ----------
def tv_shares():
    """{코드: 발행주식 − 자기주식}. 못 받으면 {}(부르는 쪽이 예전 주식 수를 그대로 쓴다)"""
    body = {"columns": ["total_shares_outstanding_fundamental"], "range": [0, 6000], "markets": ["japan"],
            "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}}
    for i in range(3):
        try:
            r = urllib.request.Request("https://scanner.tradingview.com/japan/scan", data=json.dumps(body).encode(),
                                       headers={**UA, "Content-Type": "application/json"})
            d = json.loads(urllib.request.urlopen(r, timeout=40).read())["data"]
            return {x["s"][4:]: int(x["d"][0]) for x in d if x["s"].startswith("TSE:") and x["d"][0]}
        except Exception as e:  # noqa: BLE001
            print("  [주식 수] 트레이딩뷰", e)
            time.sleep(3 * (i + 1))
    return {}


def kabutan_issued(code):
    """카부탄 발행주식수(자기주식 포함). 못 구하면 None"""
    try:
        h = urllib.request.urlopen(urllib.request.Request(f"https://kabutan.jp/stock/?code={code}", headers=UA), timeout=20).read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return None
    time.sleep(0.5)
    m = re.search(r"発行済株式数\s*([\d,]+)", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)))
    return int(m.group(1).replace(",", "")) if m else None


def pick_shares(code, tv, ref=None, prev=None):
    """쓸 주식 수. ref = 예전 시총 ÷ 그날 종가(자기주식 포함 근처). 둘이 크게 다를 때만 카부탄 발행주식수로 판정.
    prev = 지난번에 쓴 값 — 트레이딩뷰를 못 받은 날 그대로 쓴다."""
    t = tv.get(code)
    if not t:
        return prev or (round(ref) if ref else None)
    if not ref or 0.7 <= t / ref <= 1.03:
        return t
    k = kabutan_issued(code)
    if not k:
        return t if 0.5 <= t / ref <= 1.2 else round(ref)
    return t if 0.5 <= t / k <= 1.0 else k


# ---------- 일봉 ----------
def closed(rows, now=None):
    """장이 안 끝난 오늘 봉은 뺀다(도쿄 15:30 마감 + 지연 20분)"""
    now = now or datetime.now(KST)
    if rows and rows[-1][0] == now.date().isoformat() and now.hour * 60 + now.minute < 15 * 60 + 50:
        return rows[:-1]
    return rows


def rows_of(code, *dirs):
    """docs/data/jp/px/<코드>.json(없으면 dirs 차례로) 일봉 [[날짜, 시, 고, 저, 종, 거래량]…] — 날짜가 가장 최근인 것"""
    best = []
    for d in (os.path.join(JP, "px"),) + dirs:
        r = load(os.path.join(d, f"{code}.json"), []) or []
        r = [x for x in r if x[4]]
        if r and (not best or r[-1][0] > best[-1][0]):
            best = r
    return best


def close_at(rows, day):
    """day(YYYY-MM-DD) 또는 그 직전 거래일 종가. 일봉이 그날보다 늦게 시작하면 None"""
    v = None
    for r in rows:
        if r[0] > day:
            break
        v = r[4]
    return v


def rets(rows):
    """{px, pd, py(1년 %), ytd(%)}"""
    if len(rows) < 2:
        return {}
    ld, lc = rows[-1][0], rows[-1][4]
    d = date.fromisoformat(ld)
    pc = lambda b: round((lc / b - 1) * 100, 1) if b else None
    return {"px": lc, "pd": ld, "py": pc(close_at(rows, (d - timedelta(days=365)).isoformat())),
            "ytd": pc(close_at(rows, f"{d.year - 1}-12-31"))}


def mcap(sh, px):
    """억엔. 1,000억엔 미만은 소수 한 자리"""
    if not sh or not px:
        return None
    v = sh * px / 1e8
    return round(v) if v >= 1000 else round(v, 1)


def co_px(rows, n=260):
    """기업 창 1년 주가 형식 [[1970-01-01부터 날수, 종가]…]"""
    return [[(date.fromisoformat(r[0]) - EPOCH).days, r[4]] for r in rows[-n:]]
