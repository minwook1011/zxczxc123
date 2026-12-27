"""테마 스캔 1단계 — 스크리닝. python -X utf8 tools/theme_scan/screen.py <out/screens.json>
한국·일본(당일 장중 스팟)·미국(전 거래일)에서 그날 주가가 좋은 종목을 시장마다 20~35개 고른다. 조건은 아래 pick().
출력: screens.json  {market: {asof, universe, rule, rows:[...]}}
  rank_jump = 전 거래일 거래대금 순위 - 오늘 순위 (같은 후보군 안에서 계산, 30 이상이면 표시)
  w1·m1 = 5·21거래일 전 종가 대비 등락 %, hi52 = 52주 신고가(없으면 칸이 없다)
  pick = "top"(거래대금 200위 안 +5%) · "wide"(500위 안 +5%) · "fill"(조용한 날 채운 강세 종목)
"""
import json, os, re, sys, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta

import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import px  # noqa: E402  일봉·주간/월간 등락·신고가


class fe:  # 야후 크럼(100억 사이트 수집기와 같은 방식)
    UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) etf-flow-tracker/1.0"

    @staticmethod
    def get_crumb():
        try:
            req = urllib.request.Request("https://fc.yahoo.com", headers={"User-Agent": fe.UA})
            cookie = ""
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    cookie = r.headers.get("Set-Cookie", "")
            except urllib.error.HTTPError as e:
                cookie = e.headers.get("Set-Cookie", "")
            cookie = cookie.split(";")[0] if cookie else ""
            if not cookie:
                return None, None
            req2 = urllib.request.Request("https://query1.finance.yahoo.com/v1/test/getcrumb", headers={"User-Agent": fe.UA, "Cookie": cookie})
            with urllib.request.urlopen(req2, timeout=15) as r:
                crumb = r.read().decode("utf-8").strip()
            return (cookie, crumb) if crumb and "<" not in crumb else (None, None)
        except Exception as e:
            print("  [crumb-fail]", e)
            return None, None

OUT = sys.argv[1]
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
KST = timezone(timedelta(hours=9))
UA = "Mozilla/5.0 (compatible; VantageMarketScan/1.0)"
px.CACHE.mkdir(parents=True, exist_ok=True)


def get(url, headers=None, raw=False):
    h = {"User-Agent": UA}
    h.update(headers or {})
    for a in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30).read()
            return b if raw else json.loads(b)
        except Exception:
            if a == 2:
                raise
            time.sleep(1 + a)


# ---------------- 종목 고르기 ----------------
TOP, WIDE, LO, HI = 200, 500, 25, 35
FLOOR = {"US": (2e9, "20억 달러"), "KR": (2e11, "2,000억원"), "JP": (3e10, "300억엔")}  # 시가총액 하한
EXCL = {"US": "ETF·스팩", "KR": "ETF·스팩·리츠·우선주", "JP": "ETF·리츠"}
SPAC = re.compile(r"스팩|기업인수목적|Acquisition Corp|Acquisition Co\b|Acquisition Holdings|SPAC\b", re.I)


def rule_text(mk):
    return (f"거래대금 상위 {TOP}위 안 +5% 이상 전부, 그다음 {WIDE}위 안·시가총액 {FLOOR[mk][1]} 이상에서 +5% 이상을 {HI}종목까지. "
            f"{LO}종목이 안 되면 52주 신고가나 주간 +10% 이상이면서 당일 +2% 이상인 종목, 그래도 모자라면 당일 +3% 이상으로 채움({EXCL[mk]} 제외)")


def finish(mk, rows, prev_value, day):
    """rows: dict(code, name, pct, value, mcap_n) 오늘 후보군. prev_value: code->전일 거래대금. day: 기준일."""
    rows.sort(key=lambda r: -r["value"])
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    n = sum(1 for r in rows if prev_value.get(r["code"]))
    if n < len(rows) * 0.7:
        print(f"경고: {mk} 전일 거래대금을 {n}/{len(rows)}종목만 받음 — 순위 변화·「신규」 표시는 믿지 말 것", flush=True)
    prev = sorted([r for r in rows if prev_value.get(r["code"])], key=lambda r: -prev_value[r["code"]])
    prank = {r["code"]: i for i, r in enumerate(prev, 1)}
    for r in rows[:WIDE]:
        p = prank.get(r["code"])
        r["prev_rank"] = p
        r["rank_jump"] = (p - r["rank"]) if p else None

    def ok(r):  # 넓힌 구간에만 쓰는 거름망
        pref = mk == "KR" and not r["code"].endswith("0")  # 우선주
        return (r.get("mcap_n") or 0) >= FLOOR[mk][0] and not SPAC.search(r["name"]) and not pref

    top = [r for r in rows[:TOP] if r["pct"] >= 5]
    seen = {r["code"] for r in top}
    cand = [r for r in rows[:WIDE] if r["code"] not in seen and r["pct"] >= 2 and ok(r)]

    def st(r):
        r.update(px.stats(px.cached(mk, r["code"], r.get("market")), day, px.num(r["price"]), r["pct"]))

    with ThreadPoolExecutor(6) as ex:
        list(ex.map(st, top + cand))

    def score(r):  # 당일 등락 + 신고가 + 주간 등락. 한 가지가 너무 커도 20에서 자름
        return min(r["pct"], 20) + (4 if r.get("hi52") else 0) + max(0, min(r.get("w1") or 0, 20)) / 4

    names = {re.sub(r"\W", "", r["name"].lower())[:12] for r in top} if mk == "US" else set()

    def take(pool, n, tag):  # 점수 순으로 n개. 미국은 같은 회사 다른 종류 주식을 한 번만
        got = []
        for r in sorted(pool, key=lambda r: -score(r)):
            if len(got) >= n:
                break
            k = re.sub(r"\W", "", r["name"].lower())[:12]
            if r["code"] in seen or (mk == "US" and k in names):
                continue
            seen.add(r["code"]); names.add(k); r["pick"] = tag; got.append(r)
        return got

    for r in top:
        r["pick"] = "top"
    out = top + take([r for r in cand if r["pct"] >= 5], HI - len(top), "wide")
    out += take([r for r in cand if r.get("hi52") or (r.get("w1") or 0) >= 10], LO - len(out), "fill")
    out += take([r for r in cand if r["pct"] >= 3], LO - len(out), "fill")
    out.sort(key=lambda r: r["rank"])
    # 리서치 분량: 12개만 길게(200위 안 +5% 종목이 먼저, 점수 + 거래대금 순위), 나머지는 한두 문장
    for r in sorted(out, key=lambda r: (r["pick"] != "top", -score(r) - max(0, 200 - r["rank"]) / 20))[:12]:
        r["core"] = True
    for r in out:
        r.pop("mcap_n", None)
    return out


# ---------------- 한국: 네이버 거래대금 상위(장중) ----------------
def kr():
    H = {"Referer": "https://m.stock.naver.com/"}
    rows = {}
    for mk in ("KOSPI", "KOSDAQ"):
        for page in range(1, 6):
            d = get(f"https://m.stock.naver.com/api/stocks/priceTop/{mk}?page={page}&pageSize=100", H)
            for s in d.get("stocks", []):
                if s.get("stockEndType") != "stock" or s["stockName"].endswith("리츠"):
                    continue  # ETF·ETN·리츠 제외
                rows[s["itemCode"]] = {"code": s["itemCode"], "name": s["stockName"], "market": mk,
                                       "pct": float(s["fluctuationsRatio"]), "price": s["closePrice"],
                                       "value": float(s["accumulatedTradingValueRaw"]) , "mcap": s.get("marketValueHangeul"), "mcap_n": px.num(s.get("marketValueRaw")),
                                       "asof": s.get("localTradedAt")}
    rows = list(rows.values())
    asof = max(r["asof"] or "" for r in rows)
    day = asof[:10]
    closed = asof[11:16] >= "15:30"
    rows = sorted([r for r in rows if (r["asof"] or "")[:10] == day], key=lambda r: -r["value"])[:600]

    def regular(r):  # 장 마감 뒤에 돌리면 네이버 값에 시간외(NXT) 가격이 섞임 → 정규장 종가로
        try:
            b = list(px.yahoo(f"{r['code']}.{'KQ' if r['market'] == 'KOSDAQ' else 'KS'}", 1, 9).values())
            if b[-1][0] == day:
                base = b[-2][2] if len(b) > 1 else px.num(r["price"]) / (1 + r["pct"] / 100)  # 상장 첫날은 공모가
                r["price"], r["pct"] = f"{b[-1][2]:,.0f}", round((b[-1][2] / base - 1) * 100, 2)
        except Exception:
            pass

    if closed:
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(regular, rows))

    def prevv(r):
        try:
            x = get(f"https://fchart.stock.naver.com/sise.nhn?symbol={r['code']}&timeframe=day&count=3&requestType=0", H, raw=True).decode("euc-kr", "replace")
            items = re.findall(r'data="([^"]+)"', x)
            items = [i.split("|") for i in items if i[:8] < day.replace("-", "")]
            d, o, hi, lo, c, v = items[-1][:6]
            return r["code"], float(c) * float(v)
        except Exception:
            return r["code"], None

    with ThreadPoolExecutor(12) as ex:
        pv = dict(ex.map(prevv, rows))
    res = finish("KR", rows, pv, day)
    return {"asof": f"{day} 15:30 종가" if closed else asof, "universe": len(rows), "unit": "원", "rows": res}


def jp_mcap():
    """일본 전 종목 시가총액(엔) — 트레이딩뷰 스캐너 한 번."""
    try:
        body = json.dumps({"columns": ["name", "market_cap_basic"], "range": [0, 5000], "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}}).encode()
        d = json.loads(urllib.request.urlopen(urllib.request.Request("https://scanner.tradingview.com/japan/scan", data=body, headers={"User-Agent": UA, "Content-Type": "application/json"}), timeout=30).read())
        return {x["d"][0]: x["d"][1] for x in d["data"]}
    except Exception as e:
        print("jp mcap", e)
        return {}


# ---------------- 일본: 야후 재팬 売買代金 순위(장중) ----------------
def jp():
    rows = []
    upd = None
    for page in range(1, 15):
        t = get(f"https://finance.yahoo.co.jp/stocks/ranking/tradingValueHigh?market=all&term=daily&page={page}", raw=True).decode("utf-8", "replace")
        m = re.search(r"window.__PRELOADED_STATE__\s*=\s*(\{.*?\})\s*</script>", t, re.S)
        st = json.loads(m.group(1))
        res = []

        def walk(o):
            if isinstance(o, dict):
                if isinstance(o.get("results"), list) and o["results"] and "stockCode" in o["results"][0]:
                    res.extend(o["results"])
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(st)
        for r in res:
            tv = (r.get("rankingResult") or {}).get("tradingValue") or {}
            if not tv.get("tradingValue"):
                continue
            upd = tv.get("updateDateTime")
            rows.append({"code": r["stockCode"], "name": r["stockName"], "market": r.get("marketName"),
                         "pct": float(tv["changePriceRate"].replace("+", "")) if tv.get("changePriceRate") not in (None, "---") else 0.0,
                         "price": r.get("savePrice"), "value": float(tv["tradingValue"].replace(",", ""))})
    seen = {}
    for r in rows:
        seen.setdefault(r["code"], r)
    rows = list(seen.values())
    day = px.scan_day(upd)
    mc = jp_mcap()
    for r in rows:
        r["mcap"] = r["mcap_n"] = mc.get(r["code"])
    # ETF·ETN·REIT 제외: 코드가 1으로 시작하는 4자리 ETF(13xx~2xxx 일부)는 시장명으로 거른다
    rows = sorted(rows, key=lambda r: -r["value"])
    rows = [r for r in rows if "ETF" not in (r["market"] or "") and "REIT" not in (r["market"] or "")][:550]

    def prevv(r):
        try:
            if r["pct"] >= 2:  # 후보가 될 종목은 3년 일봉을 한 번만 받아 같이 쓴다
                b = [x for x in px.cached("JP", r["code"]) if x[0] < day]
                return r["code"], b[-1][2] * b[-1][3]
            d = json.loads(px.fetch(f"https://query1.finance.yahoo.com/v8/finance/chart/{r['code']}.T?range=5d&interval=1d"))
            q = d["chart"]["result"][0]
            ts, c, v = q["timestamp"], q["indicators"]["quote"][0]["close"], q["indicators"]["quote"][0]["volume"]
            pts = [(datetime.fromtimestamp(t, KST).strftime("%Y-%m-%d"), cc, vv) for t, cc, vv in zip(ts, c, v) if cc and vv]
            pts = [p for p in pts if p[0] < day]
            return r["code"], pts[-1][1] * pts[-1][2]
        except Exception:
            return r["code"], None

    with ThreadPoolExecutor(6) as ex:
        pv = dict(ex.map(prevv, rows))
    res = finish("JP", rows, pv, day)
    return {"asof": upd, "universe": len(rows), "unit": "엔", "rows": res}


# ---------------- 미국: 전 거래일, 야후 ----------------
def us():
    ck, cr = fe.get_crumb()
    H = {"Cookie": ck}
    q = {}
    for sid in ("most_actives", "day_gainers"):
        d = get(f"https://query2.finance.yahoo.com/v1/finance/screener/predefined/saved?scrIds={sid}&count=250&crumb={urllib.parse.quote(cr)}", H)
        for x in d["finance"]["result"][0]["quotes"]:
            q[x["symbol"]] = x
    # 시가총액 20억 달러 이상 전 종목
    ops = [{"operator": "eq", "operands": ["region", "us"]}, {"operator": "gt", "operands": ["intradaymarketcap", FLOOR["US"][0]]},
           {"operator": "or", "operands": [{"operator": "eq", "operands": ["exchange", x]} for x in ("NMS", "NYQ", "NGM", "NCM", "ASE")]}]
    for off in range(0, 3000, 250):
        body = json.dumps({"size": 250, "offset": off, "sortField": "intradaymarketcap", "sortType": "DESC", "quoteType": "EQUITY",
                           "query": {"operator": "and", "operands": ops}}).encode()
        req = urllib.request.Request(f"https://query2.finance.yahoo.com/v1/finance/screener?crumb={urllib.parse.quote(cr)}", data=body,
                                     headers={"User-Agent": fe.UA, "Cookie": ck, "Content-Type": "application/json"})
        try:
            d = json.loads(urllib.request.urlopen(req, timeout=30).read())
            got = d["finance"]["result"][0]["quotes"]
            for x in got:
                q.setdefault(x["symbol"], x)
            if len(got) < 250:
                break
        except Exception as e:
            print("us mcap screener", e)
    rows = []
    for s, x in q.items():
        p, v = x.get("regularMarketPrice"), x.get("regularMarketVolume")
        if not p or not v or x.get("quoteType") != "EQUITY":
            continue
        rows.append({"code": s, "name": x.get("shortName") or x.get("longName") or s, "market": x.get("fullExchangeName"),
                     "pct": round(x.get("regularMarketChangePercent") or 0, 2), "price": p, "value": p * v,
                     "mcap": x.get("marketCap"), "mcap_n": x.get("marketCap"), "time": x.get("regularMarketTime")})

    t = max((r.get("time") or 0) for r in rows)
    day = datetime.fromtimestamp(t, timezone(timedelta(hours=-5))).strftime("%Y-%m-%d")
    rows = sorted(rows, key=lambda r: -r["value"])[:550]
    syms = [r["code"] for r in rows]

    # 전일 거래대금: chart API(종목별)
    big = {r["code"] for r in rows if r["pct"] >= 2}

    def prevv(s):
        try:
            if s in big:
                b = [x for x in px.cached("US", s) if x[0] < day]
                return s, b[-1][2] * b[-1][3]
            d = json.loads(px.fetch(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(s)}?range=5d&interval=1d"))
            r = d["chart"]["result"][0]
            c, v = r["indicators"]["quote"][0]["close"], r["indicators"]["quote"][0]["volume"]
            pts = [(cc, vv) for cc, vv in zip(c, v) if cc and vv]
            return s, pts[-2][0] * pts[-2][1] if len(pts) >= 2 else None
        except Exception:
            return s, None

    with ThreadPoolExecutor(6) as ex:
        pv = dict(ex.map(prevv, syms))
    res = finish("US", rows, pv, day)
    return {"asof": datetime.fromtimestamp(t, timezone(timedelta(hours=-5))).strftime("%Y-%m-%d %H:%M ET"), "universe": len(rows), "unit": "달러", "rows": res}


def run(k, f):
    t0 = time.time()
    try:
        o = f()
        o["rule"] = rule_text(k)
        print(k, o["asof"], "universe", o["universe"], "hits", len(o["rows"]), {t: sum(r["pick"] == t for r in o["rows"]) for t in ("top", "wide", "fill")}, f"{time.time()-t0:.0f}s", flush=True)
        return k, o
    except Exception as e:
        print(k, "FAILED", repr(e), flush=True)
        return k, None


# 한 시장씩(시장마다 30초쯤). 세 시장을 동시에 받으면 야후가 속도를 제한해 오히려 3분 넘게 걸린다(2026-12-27).
out = {k: o for k, o in (run(*x) for x in (("KR", kr), ("JP", jp), ("US", us))) if o}
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
# 리서치 에이전트용 종목 목록
d = os.path.dirname(os.path.abspath(OUT))
for k, v in out.items():
    lines = ["\t".join([r["code"], r["name"], f"{r['pct']:+.2f}%", f"거래대금순위 {r['rank']}", f"전일대비 순위상승 {r['rank_jump']}",
                        f"주간 {r['w1']:+.1f}%" if "w1" in r else "주간 -", f"월간 {r['m1']:+.1f}%" if "m1" in r else "월간 -", "52주 신고가" if r.get("hi52") else "-",
                        "길게" if r.get("core") else "짧게"]) for r in v["rows"]]
    open(os.path.join(d, f"hits_{k}.txt"), "w", encoding="utf-8").write(f"기준: {v['asof']}\n" + "\n".join(lines))
