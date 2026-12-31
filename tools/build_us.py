# -*- coding: utf-8 -*-
"""미국 전체 종목 표 + 미국 실적 캘린더 — 2026-11-06 사용자
  종목  100억 사이트(vantage-0910) 「글로벌 메가캡 · 미국」 전 종목(data/ta/us.json)
        + 「미국 실적」 기업 전부(data/us/earnings_dates.json — S&P500·AI 관련·데이터 허브 명단)
        C:\\dev\\vantage-0910 이 없으면 깃허브 원본을 읽는다. 100억 쪽에 종목이 늘면 다음 회차에 저절로 들어온다.
  주가  야후 일봉 1년(전 종목 같은 날 기준으로 다시 계산). 1일·5일·1개월(21거래일)·3·6·12개월·52주 고점 대비·
        거래량 배수(오늘 ÷ 50일 평균)·RS(3·6·9·12개월 가중 수익률 백분위, 1~99)·6개월 추이
  시총  억달러. 100억 표에 있는 종목 = 100억 시총 × (지금 가격 ÷ 100억 가격). 없는 종목 = 나스닥 요약 시총(주식 수를 tools/us_shares.json 에 7일 보관)
  일정  다음 발표일 = 100억 earnings_calendar.json 의 확정 날짜 → 트레이딩뷰 스캐너(전 종목 요청 한 번) → 100억 추정 날짜 순. 지난 발표일 = 트레이딩뷰
        (2026-12-22 — 전에 쓰던 100억 earnings_dates.json 은 나스닥이 이 PC 에 403 을 주면서 11-10 에 멈춤. 다시 갱신되면(7일 안) 그쪽을 먼저 씀)
        est(예상) = 회사가 날짜를 확정하지 않은 것. 트레이딩뷰는 장 전·후 시각까지 나온 날짜만 확정으로 본다
        직전 cal.json 의 지난 날짜는 이어받되, 멈춘 원본의 예정일이라 실제 발표일과 다른 것은 뺀다
        지난 발표는 '발표 후 주가'(장 전 = 그날, 장 후·미정 = 다음 거래일 종가 등락)와 EPS 서프라이즈(100억 earnings_calendar.json)
  결과  docs/data/us/all.json   {updated, as_of, idx:{n,v,c}, count, stocks:[...]}
        docs/data/us/cal.json   {updated, n_universe, days:{"YYYY-MM-DD":[{t,n,en,sec,mc,tm,fq,eps,est,rx,rxd,sp}]}}  하루 안은 시총 큰 순
  python tools/build_us.py
  python tools/build_us.py --cal    캘린더와 all.json 의 다음 발표일만(주가는 받지 않고 docs/data/us/sc/px 일봉으로 발표 후 주가 계산)
"""
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import us_gap  # noqa: E402
from us_alias import ADR, BOND, NO_SEC, sym as ysym  # noqa: E402  (ASM = ASM인터내셔널, 아비노 아님)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "data", "us")
SHARES = os.path.join(ROOT, "tools", "us_shares.json")
NAMES = os.path.join(ROOT, "tools", "us_names_ko.json")
KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
VANTAGE = [os.environ.get("VANTAGE_DIR", ""), r"C:\dev\vantage-0910", os.path.join(os.path.expanduser("~"), "repos", "vantage-0910")]
RAWGH = "https://raw.githubusercontent.com/minwook1011/vantage-0910/main/"
ADD = {"SILC": "정보기술", "TWST": "헬스케어"}   # 위 명단·스크리닝에 없어도 넣는 회사: 업종 — 2026-12-24 사용자(「미국 기업에 SILC도 추가」)
SEC_KO = {"Information Technology": "정보기술", "Financials": "금융", "Industrials": "산업재", "Health Care": "헬스케어",
          "Consumer Discretionary": "경기소비재", "Consumer Staples": "필수소비재", "Utilities": "유틸리티", "Energy": "에너지",
          "Materials": "소재", "Communication Services": "커뮤니케이션", "Real Estate": "부동산",
          "Technology": "정보기술", "Finance": "금융", "Consumer Discretionary ": "경기소비재", "Basic Materials": "소재",
          "Telecommunications": "커뮤니케이션"}


def get(url, timeout=25, tries=3):
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read().decode("utf-8", "replace")
        except Exception:
            time.sleep(1.5 * (i + 1))
    return ""


def vjson(rel):
    for v in VANTAGE:
        p = os.path.join(v, rel)
        if v and os.path.exists(p):
            return json.load(open(p, encoding="utf-8"))
    t = get(RAWGH + rel.replace("\\", "/"), timeout=60)
    return json.loads(t) if t else {}


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def chart(t, rng="1y"):
    """[(날짜, 종가, 거래량)] — 미 동부 날짜"""
    j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ysym(t)}?range={rng}&interval=1d", timeout=20)
    try:
        r = json.loads(j)["chart"]["result"][0]
        off = r["meta"].get("gmtoffset", -18000)
        q = r["indicators"]["quote"][0]
        out, n = [], len(r["timestamp"])
        for k, (ts, c, v) in enumerate(zip(r["timestamp"], q["close"], q["volume"])):
            if c is None and k == n - 1:   # 마지막 날 종가가 비어 오는 일이 있음 → 메타의 정규장 가격
                c, v = r["meta"].get("regularMarketPrice"), r["meta"].get("regularMarketVolume")
            if c is None:
                continue
            out.append((datetime.fromtimestamp(ts + off, timezone.utc).strftime("%Y-%m-%d"), c, v or 0))
        return out
    except Exception:
        return []


def nasdaq_mcap(t):
    j = get(f"https://api.nasdaq.com/api/quote/{t}/summary?assetclass=stocks", timeout=20, tries=2)
    try:
        s = json.loads(j)["data"]["summaryData"]
        mc = float(re.sub(r"[^\d.]", "", s["MarketCap"]["value"]))
        sec = (s.get("Sector") or {}).get("value")
        return mc, sec
    except Exception:
        return None, None


def mcaps(need):
    """시총 여러 곳. 처음 4곳이 모두 안 되면 나스닥이 막은 것이라 이번 회차는 더 묻지 않는다 — 전에 받은 주식 수를 그대로 쓴다.
    (2026-12-28: 473곳을 회차마다 다시 물어 9분씩 헛돌았음)"""
    with ThreadPoolExecutor(4) as ex:
        out = list(zip(need[:4], ex.map(nasdaq_mcap, need[:4])))
        if len(need) > 4 and not any(r[0] for _, r in out):
            print(f"나스닥 시총 막힘 — {len(need)}곳은 전에 받은 주식 수 그대로", flush=True)
            return out
        return out + list(zip(need[4:], ex.map(nasdaq_mcap, need[4:])))


SEC_UA = {"User-Agent": "VantageResearch earnings-screen (research@vantage-archive.local)"}


def sec_shares(cik, days=None):
    """SEC 표지의 발행주식 수(dei:EntityCommonStockSharesOutstanding) 최신값 — 나스닥 요약이 비는 소형주 시총용"""
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{int(cik):010d}/dei/EntityCommonStockSharesOutstanding.json", headers=SEC_UA), timeout=25) as r:
            d = json.loads(r.read().decode("utf-8"))
        f = sorted((d.get("units") or {}).get("shares", []), key=lambda x: (x.get("end", ""), x.get("filed", "")))
        if not f:
            return None
        # 가장 최근 날짜 · 그 날짜를 실은 가장 최근 공시만. 보통주가 여러 종류면(같은 공시에 값 여러 개) 합친다
        last = f[-1]["end"]
        if days and (datetime.now() - datetime.strptime(last, "%Y-%m-%d")).days > days:
            return None
        cur = [x for x in f if x["end"] == last]
        fl = max(x.get("filed", "") for x in cur)
        return sum(x["val"] for x in cur if x.get("filed", "") == fl and x.get("accn") == next(y["accn"] for y in cur if y.get("filed", "") == fl))
    except Exception:
        return None


def refresh_shares(sh, need, cik, now):
    """나스닥이 막힌 동안 오래된 주식 수를 SEC 보고서 표지 값으로(2026-12-31 — 473곳이 11/6·12/8 값에 멈춰 있었음). 7일에 한 번.
    표지 값이 200일 안의 것이고 전에 받은 수의 0.7~1.4배일 때만 바꾼다. 그 밖은 주식 종류가 여럿이거나(표지에 한 종류만 잡힘)
    예탁증권(1주 ≠ 보통주 1주)·분할이라 자동으로 안 바꾸고 out 에 SEC 값을 적어 둔다"""
    today = now.strftime("%Y-%m-%d")
    old = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    todo = [t for t in need if sh[t].get("at", "") < old and sh[t].get("chk", "") < old and cik.get(t)]
    if not todo:
        return
    with ThreadPoolExecutor(4) as ex:
        def one(t):
            time.sleep(0.45)           # 넷이 나눠 초당 9건 아래(SEC 는 10건까지)
            v = sec_shares(cik[t], 200)
            if not v:                  # 주식 종류가 여럿 — 보고서 표지에서 종류별로 더함
                try:
                    v = us_gap.cover(cik[t])[0]
                except Exception:
                    v = None
            return t, v
        got = dict(ex.map(one, todo))
    n = k = 0
    for t, v in got.items():
        x = sh[t]
        x["chk"] = today
        x.pop("out", None)
        if v and 0.7 <= v / x["n"] <= 1.4:
            x.update(n=v, at=today, src="sec")
            n += 1
        elif v:
            x["out"] = v
            k += 1
    print(f"주식 수 SEC 로 새로 {n}곳 · 차이가 커서 그대로 {k}곳 · 표지 값 없음 {len(todo) - n - k}곳", flush=True)


def sic_sector(sic):
    """SEC 업종 코드(SIC) → 이 표의 한국어 업종"""
    if not sic:
        return None
    s = int(sic)
    R = [((7370, 7379), "정보기술"), ((3570, 3579), "정보기술"), ((3660, 3679), "정보기술"), ((3810, 3829), "정보기술"), ((3600, 3629), "정보기술"),
         ((4800, 4899), "커뮤니케이션"), ((2700, 2799), "커뮤니케이션"), ((7810, 7829), "커뮤니케이션"),
         ((4900, 4999), "유틸리티"), ((1300, 1399), "에너지"), ((2900, 2999), "에너지"), ((1200, 1299), "에너지"), ((4610, 4619), "에너지"),
         ((6500, 6599), "부동산"), ((6798, 6798), "부동산"), ((6000, 6799), "금융"),
         ((2830, 2836), "헬스케어"), ((3840, 3851), "헬스케어"), ((8000, 8099), "헬스케어"), ((8731, 8731), "헬스케어"),
         ((2000, 2199), "필수소비재"), ((5400, 5499), "필수소비재"), ((2840, 2844), "필수소비재"),
         ((1000, 1499), "소재"), ((2600, 2699), "소재"), ((2800, 2899), "소재"), ((3200, 3399), "소재"),
         ((2300, 2399), "경기소비재"), ((3140, 3149), "경기소비재"), ((3711, 3716), "경기소비재"), ((3630, 3639), "경기소비재"), ((3940, 3949), "경기소비재"),
         ((5000, 5999), "경기소비재"), ((7000, 7099), "경기소비재"), ((7900, 7999), "경기소비재"), ((2500, 2599), "경기소비재"),
         ((1500, 1799), "산업재"), ((3400, 3599), "산업재"), ((3700, 3799), "산업재"), ((4000, 4799), "산업재"), ((7300, 7399), "산업재"), ((8700, 8799), "산업재")]
    return next((k for (a, b), k in R if a <= s <= b), None)


def ret(b, n):
    if len(b) <= n:
        return None
    a = b[-1 - n][1]
    return round((b[-1][1] / a - 1) * 100, 2) if a else None


def metrics(b):
    if len(b) < 2:
        return None
    c = [x[1] for x in b]
    v = [x[2] for x in b]
    av = sum(v[-51:-1]) / max(1, len(v[-51:-1]))
    hi = max(c[-252:])
    return {"date": b[-1][0], "price": round(c[-1], 2), "chg1d": ret(b, 1), "chg5d": ret(b, 5), "chg1m": ret(b, 21),
            "r3": ret(b, 63), "r6": ret(b, 126), "r9": ret(b, 189), "r12": ret(b, min(252, len(b) - 1)) if len(b) > 200 else None,
            "from_hi": round((c[-1] / hi - 1) * 100, 1) if hi else None, "vr": round(v[-1] / av, 2) if av else None,
            "c": [round(x, 2) for x in c[-126:]]}


def reaction(b, d, tm):
    """발표 후 주가 — 장 전 = 그날 종가/전날, 장 후·미정 = 다음 거래일 종가/그날(그날이 휴장이면 그 뒤 첫 날)"""
    ds = [x[0] for x in b]
    i = next((k for k, x in enumerate(ds) if x >= d), None)
    if i is None:
        return None, None
    if tm != "pre" and ds[i] == d:
        i += 1
    if i <= 0 or i >= len(b):
        return None, None
    return round((b[i][1] / b[i - 1][1] - 1) * 100, 2), ds[i]


def surprise(hist, d):
    best = None
    for h in hist or []:
        q = h.get("quarter_end") or ""
        if q and q < d and (datetime.strptime(d, "%Y-%m-%d") - datetime.strptime(q, "%Y-%m-%d")).days <= 100 and h.get("eps_surprise_pct") is not None:
            best = h
    return None if not best else {"sp": best["eps_surprise_pct"], "ea": best.get("eps_actual"), "ee": round(best["eps_estimate"], 2) if best.get("eps_estimate") is not None else None}


def tv_dates():
    """트레이딩뷰 스캐너 → {티커: {"last": {date, time}, "next": {date, time, eps_fc}}} (미 동부 날짜). 못 받으면 {}"""
    et = timezone(timedelta(hours=-5))
    tm = {-1: "pre", 1: "after"}
    body = {"columns": ["earnings_release_date", "earnings_release_time", "earnings_release_next_date", "earnings_release_next_time",
                        "earnings_per_share_forecast_next_fq", "market_cap_basic", "price_earnings_ttm"], "range": [0, 9000], "markets": ["america"],
            "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}}
    try:
        r = urllib.request.Request("https://scanner.tradingview.com/america/scan", data=json.dumps(body).encode(),
                                   headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"})
        d = json.loads(urllib.request.urlopen(r, timeout=60).read())["data"]
    except Exception as e:
        print("  [일정] 트레이딩뷰 못 받음", e)
        return {}
    day = lambda x: datetime.fromtimestamp(x, et).strftime("%Y-%m-%d")
    out = {}
    for x in d:
        t = x["s"].split(":")[1]
        if t in out:
            continue
        a, at, b, bt, eps, mc, pe = x["d"]
        o = {"mc": mc, "pe": pe} if t in ADR.values() else {}
        if a:
            o["last"] = {"date": day(a), "time": tm.get(at, "na")}
        if b:
            o["next"] = {"date": day(b), "time": tm.get(bt, "na"), "src": "tradingview",
                         "eps_fc": None if eps is None else f"${eps:.2f}" if eps >= 0 else f"(${-eps:.2f})"}
        out[t] = o
    for t, y in ADR.items():      # 같은 티커의 다른 회사 것을 버리고 예탁증권 줄로
        out[t] = out.get(y) or {}
        for k in ("last", "next"):
            if k in out[t]:
                out[t][k]["time"] = "na"      # 본국(네덜란드) 시각이라 장 전·후로 볼 수 없다. 다음 발표일은 예상일로 표시된다
    return out


def fresh_dates(D, src, ec, univ, now):
    """발표일을 최신 자료로 바꾼 D 와 원본 시각, 트레이딩뷰 표를 돌려줌(머리말 「일정」)"""
    at = (src or "")[:10]
    live = at >= (now - timedelta(days=7)).strftime("%Y-%m-%d")
    tv = tv_dates()
    today = (now - timedelta(hours=14)).strftime("%Y-%m-%d")   # 미 동부 날짜
    out = {}
    for t in univ:
        e, v, c = dict(D.get(t) or {}), tv.get(t) or tv.get(t.replace("-", ".")) or {}, ec.get(t) or {}
        if t in ADR:                   # 100억 발표일도 티커로 받은 다른 회사 것
            e, c = {k: x for k, x in e.items() if k not in ("last", "next", "yahoo")}, {}
        cd = c.get("next_earnings_date") or ""
        nx = v.get("next") or {}
        nx = nx if nx.get("date", "") >= today else {}
        if not (live and (e.get("next") or {}).get("date", "") >= today):
            if cd >= today and not c.get("is_estimate"):
                same = nx if nx.get("date") == cd else {}
                e["next"] = {"date": cd, "time": same.get("time", "na"), "eps_fc": nx.get("eps_fc"), "est": False}
            elif nx:
                e["next"] = {**nx, "est": nx["time"] == "na"}
            elif cd >= today:
                e["next"] = {"date": cd, "time": "na", "est": True}
            elif (e.get("next") or {}).get("date", "") < today:   # 지난 예정일은 다음 발표일이 아님
                e["next"] = {}
            else:
                e["next"] = {**e["next"], "est": True}   # 멈춘 원본의 앞날 예정일 — 예상으로만
        if v.get("last") and v["last"]["date"] > ((e.get("last") or {}).get("date") or ""):
            e["last"] = v["last"]
        out[t] = e
    for t in D:
        out.setdefault(t, D[t])
    return out, (src if live else now.strftime("%Y-%m-%d %H:%M") + " KST"), tv, at


def main():
    cal_only = "--cal" in sys.argv
    ta = vjson(r"docs\data\ta\us.json")
    ed = vjson(r"docs\data\us\earnings_dates.json")
    ec = vjson(r"docs\earnings_calendar.json").get("calendar", {})
    T = {s["tk"]: s for s in ta.get("stocks", [])}
    D = ed.get("dates", {})
    if not T or not D:
        sys.exit("100억 자료를 못 읽음 — 아무것도 안 바꿈")
    ko = load(NAMES, {})
    univ = list(T) + [t for t in D if t not in T]
    # 「전 종목 실적 스크리닝」 기준을 미국 전 상장사에 돌려 통과한 회사(tools/us_screen.py → data/us/scr.json)도 넣는다 — 2026-12-08 사용자
    SCR = load(os.path.join(OUT, "scr.json"), {})
    scr = {t: o for t, o in (SCR.get("items") or {}).items() if o.get("st") == "pass"}
    univ += [t for t in scr if t not in univ]
    add = {t: (SCR.get("items") or {}).get(t) or {} for t in ADD if t not in univ}   # 사용자가 따로 넣어 달라고 한 회사
    univ += list(add)
    univ = [t for t in univ if t not in BOND]
    now = datetime.now(KST)
    D, src, tv, src_at = fresh_dates(D, ed.get("updated"), ec, univ, now)
    if cal_only:
        A = load(os.path.join(OUT, "all.json"), {})
        for r in A["stocks"]:
            nx = (D.get(r["tk"]) or {}).get("next") or {}
            r["nx"], r["nxt"] = nx.get("date"), nx.get("time")
        json.dump(A, open(os.path.join(OUT, "all.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        px = lambda t: [(x[0], x[4], x[5]) for x in load(os.path.join(OUT, "sc", "px", t + ".json"), [])]
        return calendar(A["stocks"], {t: px(t) for t in univ}, D, ec, ko, univ, now, src, tv, src_at)

    with ThreadPoolExecutor(8) as ex:
        bars = dict(zip(univ, ex.map(chart, univ)))
    idx = chart("^GSPC", "5d")

    sh = load(SHARES, {})
    need = [t for t in univ if t not in T and bars.get(t) and (t not in sh or sh[t].get("at", "") < (now - timedelta(days=7)).strftime("%Y-%m-%d"))]
    if need:
        for t, (mc, sec) in mcaps(need):
            if mc:
                sh[t] = {"n": mc / bars[t][-1][1], "sec": sec, "at": now.strftime("%Y-%m-%d")}
    # 나스닥 요약이 비는 스크리닝 통과 소형주 → SEC 발행주식 수로 시총, SEC 업종 코드로 업종
    for t in [t for t in univ if (t in scr or t in add) and t not in T and bars.get(t) and t not in sh]:
        n = sec_shares((scr.get(t) or add[t]).get("cik") or 0)
        time.sleep(0.12)
        if n and n * bars[t][-1][1] >= 1e6:   # 시총 100만 달러 미만이 나오면 단위·종류 오류로 보고 버림
            sh[t] = {"n": n, "sec": None, "at": now.strftime("%Y-%m-%d"), "src": "sec"}
    refresh_shares(sh, [t for t in need if t in sh and t not in NO_SEC], {**{t: o.get("cik") for t, o in (SCR.get("items") or {}).items()}, **{t: o.get("cik") for t, o in add.items()}}, now)
    for t in BOND:
        sh.pop(t, None)
    json.dump(sh, open(SHARES, "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    rows = []
    for t in univ:
        m = metrics(bars.get(t) or [])
        s, e = T.get(t), D.get(t, {})
        if not m:
            continue
        if s:
            mc = s["mcap"] * 10 * m["price"] / s["price"] if s.get("price") else (s.get("mcap") or 0) * 10   # 100억 ta 는 10억달러 → 억달러
            nm, en, sec, about, per = s.get("name"), s.get("en"), s.get("sector"), s.get("about"), s.get("per")
            if t in ADR:                       # 100억 주가·PER 은 다른 회사 것이라 비율을 쓰지 않는다
                v = tv.get(t) or {}
                mc, per = v["mc"] / 1e8 if v.get("mc") else (s.get("mcap") or 0) * 10, round(v["pe"], 1) if v.get("pe") else None
            if not re.search("[가-힣]", nm or "") and ko.get(t):   # 100억 이름이 영문이면 한국어 사전
                nm = ko[t]
        else:
            mc = sh[t]["n"] * m["price"] / 1e8 if t in sh else e.get("mcap")
            sname = (scr.get(t) or add.get(t) or {}).get("n")
            nm, en = ko.get(t) or e.get("name") or sname or t, e.get("name") or sname or t
            if re.search("[가-힣]", en):
                en = None
            sec = SEC_KO.get(e.get("sector") or "") or SEC_KO.get((sh.get(t) or {}).get("sec") or "") or sic_sector((scr.get(t) or {}).get("sic")) or ADD.get(t) or "기타"
            about, per = None, None
        nx = e.get("next") or {}
        row = dict(tk=t, name=nm, en=en, sector=sec, mcap=round(mc, 1) if mc else None, about=about, per=per,
                   ai=e.get("ai"), nx=nx.get("date"), nxt=nx.get("time"), **m)
        if t in scr:   # 실적 스크리닝 통과 표시: 분기 라벨·걸린 기준·매출/영업이익 YoY
            o = scr[t]
            row["scr"] = {"l": SCR.get("label"), "hit": o.get("hit"), "gs": o.get("gs"), "go": o.get("go")}
        rows.append(row)
    # RS — 3·6·9·12개월 가중(40·20·20·20) 백분위
    sc = []
    for r in rows:
        p = [r.get(k) for k in ("r3", "r6", "r9", "r12")]
        if p[0] is not None:
            w = [0.4, 0.2, 0.2, 0.2]
            sc.append((sum((x if x is not None else p[0]) * k for x, k in zip(p, w)), r))
    sc.sort(key=lambda x: x[0])
    for i, (_, r) in enumerate(sc):
        r["rs"] = max(1, min(99, round((i + 1) / len(sc) * 99)))
    for r in rows:
        r.pop("r9", None)
    rows.sort(key=lambda r: -(r["mcap"] or 0))
    asof = max((r["date"] for r in rows), default="")
    iv = {}
    if len(idx) >= 2:
        iv = {"n": "S&P 500", "v": round(idx[-1][1], 2), "c": round((idx[-1][1] / idx[-2][1] - 1) * 100, 2)}
    os.makedirs(OUT, exist_ok=True)
    json.dump({"updated": now.strftime("%Y-%m-%d %H:%M"), "as_of": asof, "idx": iv, "count": len(rows), "src_ta": ta.get("generated_at"),
               "stocks": rows}, open(os.path.join(OUT, "all.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    calendar(rows, bars, D, ec, ko, univ, now, src, tv, src_at)
    print(f"미국 전체 {len(rows)}종목(기준 {asof})")


def calendar(rows, bars, D, ec, ko, univ, now, src, tv, src_at):
    """실적 캘린더 → cal.json"""
    R = {r["tk"]: r for r in rows}
    old = load(os.path.join(OUT, "cal.json"), {}).get("days", {})
    days = {}

    def put(d, t, ev, src_est=False):
        if not d:
            return
        r = R.get(t) or {}
        o = {"t": t, "n": r.get("name") or ko.get(t) or (D.get(t) or {}).get("name") or t, "en": r.get("en"),
             "sec": r.get("sector") or SEC_KO.get((D.get(t) or {}).get("sector") or ""),
             "mc": r.get("mcap") or (D.get(t) or {}).get("mcap"), "tm": ev.get("time") or "na", "fq": ev.get("fq"), "eps": ev.get("eps_fc"),
             "est": bool(src_est)}
        lst = days.setdefault(d, [])
        for x in lst:   # 새 원본에 없는 칸(회계분기·컨센서스)은 앞서 적어 둔 것을 지킴
            if x["t"] == t:
                o["fq"], o["eps"] = o["fq"] or x.get("fq"), o["eps"] or x.get("eps")
        lst[:] = [x for x in lst if x["t"] != t] + [o]

    for d, lst in old.items():           # 지난 날짜는 이어받음
        for o in lst:
            if o["t"] in ADR and d not in [(D.get(o["t"], {}).get(k) or {}).get("date") for k in ("last", "next")]:
                continue                 # 전에 다른 회사 발표일로 적어 둔 것
            days.setdefault(d, []).append(dict(o))
    today = now.strftime("%Y-%m-%d")
    for d in list(days):   # 멈춘 원본이 남긴 예정일(원본 시각 뒤 ~ 어제) 가운데 실제 발표일과 다른 것
        if src_at < d < today:
            days[d] = [o for o in days[d] if (tv.get(o["t"]) or {}).get("last", {}).get("date", d) == d]
    for t, e in D.items():
        ls, nx = e.get("last") or {}, e.get("next") or {}
        if ls.get("date"):
            put(ls["date"], t, ls)
        if nx.get("date"):
            # 다음 발표일이 바뀌면 옛 예정일(아직 안 지난 날)에서 뺌
            for d in list(days):
                if d >= today and d != nx["date"]:
                    days[d] = [x for x in days[d] if x["t"] != t]
            put(nx["date"], t, nx, nx["est"] if "est" in nx else nx.get("src") == "yahoo" and not (e.get("yahoo") or {}).get("confirmed"))
    lo = (now - timedelta(days=70)).strftime("%Y-%m-%d")
    hi = (now + timedelta(days=130)).strftime("%Y-%m-%d")
    days = {d: v for d, v in days.items() if lo <= d <= hi and v}
    for d, lst in days.items():
        for o in lst:
            if d <= today and bars.get(o["t"]):
                rx, rxd = reaction(bars[o["t"]], d, o["tm"])
                if rx is not None:
                    o["rx"], o["rxd"] = rx, rxd
                s = surprise(None if o["t"] in ADR else (ec.get(o["t"]) or {}).get("eps_history"), d)
                if s:
                    o.update(s)
            r = R.get(o["t"])
            if r:
                o["n"], o["en"], o["sec"] = r["name"], r.get("en"), r.get("sector") or o.get("sec")
            elif ko.get(o["t"]):
                o["n"] = ko[o["t"]]
            if r and r.get("mcap"):
                o["mc"] = r["mcap"]
        lst.sort(key=lambda o: -(o.get("mc") or 0))
    json.dump({"updated": now.strftime("%Y-%m-%d %H:%M"), "src": src, "n_universe": len(univ), "days": dict(sorted(days.items()))},
              open(os.path.join(OUT, "cal.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"캘린더(원본 {src}) {len(days)}일 {sum(len(v) for v in days.values())}건")


if __name__ == "__main__":
    main()
