# -*- coding: utf-8 -*-
"""트레이딩 탭(#trd) 데이터 — 한국 테마·밸류체인별 주가·수급·뉴스·상대강도·추천 테마.

2026-12-11 사용자: 200억 사이트에 트레이딩 탭. 로봇·지주사·AI(소프트웨어) + 최근 거래량 튄 테마.
  - 테마 → 밸류체인 → 기업. 오늘 어디가 좋았는지 한눈에, 들어가면 기업·뉴스(시기별 아카이브).
  - 기업: 수익률·차트·신고가 돌파·상대강도로 테마 안 대장 2개 고르기.
    상대강도 = (1) 테마가 빠진 날 가장 덜 빠진 기업 (2) 테마가 오른 날 가장 많이 오른 기업 (3) 신고가 돌파.
  - 수급(외국인·기관 순매수)·거래량·뉴스·주가로 매일 괜찮은 테마를 카드로 추천.

입력: tools/trade_themes.json(테마·밸류체인, 사람이 고침) + docs/theme-scan/data/*.json(최근 5일 테마 스캔 한국 테마 → 자동 후보)
출력: docs/data/kr/trade/
  index.json           테마 요약·추천 카드·시장(코스피·코스닥·투자자별 순매수)·종목 요약
  t/<테마>.json         테마 상세 — 종목별 1년 일봉 종가·60일 수급·상대강도, 테마 지수·수급 시계열
  news/<테마>/<YYYY-MM>.json  뉴스 아카이브(쌓임, 기사 id로 중복 제거)
  mkt.json             시장 투자자별 순매수 일별 기록(쌓임)
  picks.json           날짜별 추천 테마 기록(쌓임)
자료: 네이버 증권 모바일 API(일봉 fchart, 종목 수급 trend, 종목 뉴스, 지수 수급). 토큰 안 씀.
실행: python -X utf8 tools/build_trade.py [--backfill]   (--backfill: 뉴스 5쪽씩 받아 과거를 채움)
예약: tools/kr_trade.bat — 평일 10·13·15·16시 회사 PC 작업 스케줄러(2026-12-22 사용자). 장중 화면은 docs/live.js 가 20분 지연 시세로 덮어씀.
"""
import concurrent.futures as cf
import datetime as dt
import glob
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rules import R as RULE  # noqa: E402  점수 가중치·기준값(tools/private/rules.json, 공개 안 함)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, "tools", "trade_themes.json")
OUT = os.path.join(ROOT, "docs", "data", "kr", "trade")
TSD = os.path.join(ROOT, "docs", "theme-scan", "data")
KST = dt.timezone(dt.timedelta(hours=9))
H = {"User-Agent": "Mozilla/5.0", "Referer": "https://m.stock.naver.com/"}
EPOCH = dt.date(1970, 1, 1)
BACKFILL = "--backfill" in sys.argv

# 테마 스캔 테마 이름 앞머리 → 이미 있는 테마(자동 후보로 따로 만들지 않음)
ALIAS = {"로봇": "robot", "지주사": "holdco", "AI 소프트웨어": "aisw", "AI 에이전트": "aisw", "사이버보안": "sec",
         "반도체": "semi", "메모리": "semi", "반도체 기판·PCB": "semi", "냉각·공조": "cool", "은행지주": "holdco"}
AUTO_COLORS = ["#64748b", "#a16207", "#be185d", "#4d7c0f", "#0e7490", "#7e22ce", "#b45309", "#15803d"]


def get(url, raw=False, tries=3):
    for i in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=20).read()
            return r if raw else json.loads(r)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def save(p, o, pretty=False):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        if pretty:
            json.dump(o, f, ensure_ascii=False, indent=1)
        else:
            json.dump(o, f, ensure_ascii=False, separators=(",", ":"))


def num(s):
    if s is None:
        return None
    s = str(s).replace(",", "").replace("+", "").replace("%", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def dnum(ymd):   # "20261211" → 1970-01-01부터 날 수(사이트 차트 공통 형식)
    return (dt.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8])) - EPOCH).days


# ---------------------------------------------------------------- 받기
def daily(code, n=300):
    t = get(f"https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=day&count={n}&requestType=0", raw=True).decode("euc-kr", "replace")
    name = re.search(r'name="([^"]*)"', t)
    rows = []
    for m in re.finditer(r'data="(\d{8})\|([\d.]+)\|([\d.]+)\|([\d.]+)\|([\d.]+)\|(\d+)"', t):
        rows.append([m.group(1), float(m.group(2)), float(m.group(3)), float(m.group(4)), float(m.group(5)), int(m.group(6))])
    return (name.group(1) if name else code), rows


def flows(code):
    """최근 ~120거래일 외국인·기관·개인 순매수(주) + 종가 → [[ymd, 외국인 억, 기관 억, 개인 억]] (오래된 것 먼저)"""
    out, seen, bd = [], set(), None
    for _ in range(2):
        u = f"https://m.stock.naver.com/api/stock/{code}/trend?pageSize=60" + (f"&bizdate={bd}" if bd else "")
        try:
            rows = get(u)
        except Exception:
            break
        if not rows:
            break
        for r in rows:
            d = r.get("bizdate")
            if not d or d in seen:
                continue
            seen.add(d)
            c = num(r.get("closePrice")) or 0
            f, i, p = (num(r.get(k)) or 0 for k in ("foreignerPureBuyQuant", "organPureBuyQuant", "individualPureBuyQuant"))
            out.append([d, round(f * c / 1e8, 2), round(i * c / 1e8, 2), round(p * c / 1e8, 2)])
        last = rows[-1].get("bizdate")
        if not last:
            break
        bd = (dt.datetime.strptime(last, "%Y%m%d") - dt.timedelta(days=1)).strftime("%Y%m%d")
    return sorted(out)


def news(code, pages=1):
    out = []
    for pg in range(1, pages + 1):
        try:
            d = get(f"https://m.stock.naver.com/api/news/stock/{code}?pageSize=20&page={pg}")
        except Exception:
            break
        if not d:
            break
        for grp in d:
            for it in grp.get("items", []):
                out.append({"id": it.get("id"), "d": it.get("datetime"), "t": html.unescape(re.sub(r"<[^>]+>", "", it.get("titleFull") or it.get("title") or "")),
                            "o": it.get("officeName"), "u": it.get("mobileNewsUrl") or f"https://n.news.naver.com/mnews/article/{it.get('officeId')}/{it.get('articleId')}",
                            "b": html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", it.get("body") or "")))[:160], "c": [code]})
    return out


def market():
    o = {}
    for s in ("KOSPI", "KOSDAQ"):
        try:
            _, rows = daily(s, 300)
        except Exception:
            rows = []
        try:
            fl = get(f"https://m.stock.naver.com/api/index/{s}/trend?pageSize=1")
        except Exception:
            fl = {}
        o[s] = {"rows": rows, "flow": {"d": fl.get("bizdate"), "p": num(fl.get("personalValue")), "f": num(fl.get("foreignValue")), "i": num(fl.get("institutionalValue"))}}
    return o


# ---------------------------------------------------------------- 기업 창(2026-12-11 사용자: 트레이딩 기업을 누르면 일본 스크리닝 창처럼)
CACHE = os.path.join(ROOT, "tools", "trade_cache")


def fin(code, period):
    """네이버 재무 요약 → {"cols": [{"k", "t", "e"(컨센서스)}], "rows": {항목: [값…]}} (억원·%·원)"""
    try:
        d = get(f"https://m.stock.naver.com/api/stock/{code}/finance/{period}")["financeInfo"]
    except Exception:
        return None
    cols = [{"k": t["key"], "t": t["title"].rstrip("."), "e": t.get("isConsensus") == "Y"} for t in d.get("trTitleList", [])]
    rows = {}
    for r in d.get("rowList", []):
        rows[r["title"]] = [num((r["columns"].get(c["k"]) or {}).get("value")) for c in cols]
    return {"cols": cols, "rows": rows}


def about(code):
    """와이즈리포트 기업 개요(「동사는 …」 3줄)·WICS 업종 — 30일 캐시"""
    p = os.path.join(CACHE, "wr", code + ".json")
    o = load(p, None)
    if o and time.time() - o.get("at", 0) < 30 * 86400:
        return o
    try:
        t = urllib.request.urlopen(urllib.request.Request(f"https://navercomp.wisereport.co.kr/v2/company/c1010001.aspx?cmp_cd={code}",
                                                          headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read().decode("utf-8", "replace")
    except Exception:
        return o or {"about": [], "wics": ""}
    m = re.search(r'<ul class="dot_cmp">(.*?)</ul>', t, re.S)
    lines = [html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))).strip() for x in re.findall(r"<li[^>]*>(.*?)</li>", m.group(1), re.S)] if m else []
    w = re.search(r"WICS\s*:\s*([^<&]+)", t)
    o = {"about": [x for x in lines if x], "wics": w.group(1).strip() if w else "", "at": time.time()}
    save(p, o)
    return o


def company(code):
    try:
        it = get(f"https://m.stock.naver.com/api/stock/{code}/integration")
    except Exception:
        it = {}
    info = {x.get("code"): x.get("value") for x in it.get("totalInfos") or []}
    try:
        mkt = (get(f"https://m.stock.naver.com/api/stock/{code}/basic").get("stockExchangeType") or {}).get("code")
    except Exception:
        mkt = None
    cons = it.get("consensusInfo") or {}

    def mc(v):   # "2조 6,338억" → 억
        if not v:
            return None
        m = re.match(r"(?:([\d,]+)조)?\s*(?:([\d,]+)억)?", v.replace(" ", ""))
        return (num(m.group(1)) or 0) * 10000 + (num(m.group(2)) or 0) if m else None
    return {"info": {"mc": mc(info.get("marketValue")), "per": num(info.get("per")), "eps": num((info.get("eps") or "").replace("원", "")),
                     "cper": num((info.get("cnsPer") or "").replace("배", "")), "ceps": num((info.get("cnsEps") or "").replace("원", "")),
                     "pbr": num((info.get("pbr") or "").replace("배", "")), "bps": num((info.get("bps") or "").replace("원", "")),
                     "dy": num(info.get("dividendYieldRatio")), "dps": num((info.get("dividend") or "").replace("원", "")),
                     "fr": num(info.get("foreignRate")), "hi52": num(info.get("highPriceOf52Weeks")), "lo52": num(info.get("lowPriceOf52Weeks"))},   # 네이버 목표주가·투자의견은 안 씀(2026-12-17 사용자)
            "mkt": "KOSDAQ" if mkt == "KQ" else "KOSPI" if mkt == "KS" else None,
            "res": [{"id": r.get("id"), "b": r.get("bnm"), "t": r.get("tit"), "d": r.get("wdt")} for r in (it.get("researches") or [])][:8],
            "fq": fin(code, "quarter"), "fa": fin(code, "annual"), **about(code)}


# ---------------------------------------------------------------- 계산
def ret(cl, n):
    if len(cl) <= n or not cl[-1 - n]:
        return None
    return round((cl[-1] / cl[-1 - n] - 1) * 100, 2)


def stock_stats(code, name, rows, fl):
    cl = [r[4] for r in rows]
    vol = [r[5] for r in rows]
    if len(cl) < 2:
        return None
    last = rows[-1][0]
    y0 = [r for r in rows if r[0] < last[:4] + "0101"]
    hi250 = max(r[2] for r in rows[-250:])
    prevhi = max(r[2] for r in rows[-251:-1]) if len(rows) > 2 else hi250
    # 신고가: 오늘 고가·종가가 직전 250일 최고가를 넘음 / 최근 20일 안에 넘은 적
    hit = [i for i in range(max(1, len(rows) - 20), len(rows)) if rows[i][2] >= max(r[2] for r in rows[max(0, i - 250):i])]
    v20 = sum(vol[-21:-1]) / max(1, len(vol[-21:-1]))
    amt5 = sum(r[4] * r[5] for r in rows[-5:]) / 1e8   # 최근 5일 거래대금 합(억)
    a20 = sum(r[4] * r[5] for r in rows[-20:]) / 1e8 / max(1, len(rows[-20:]))   # 20일 평균 거래대금(억)
    f = {k: round(sum(x[j] for x in fl[-n:]), 1) if fl else None for k, n, j in (("f1", 1, 1), ("i1", 1, 2), ("f5", 5, 1), ("i5", 5, 2), ("f20", 20, 1), ("i20", 20, 2))}
    return {"n": name, "c": cl[-1], "d1": ret(cl, 1), "w1": ret(cl, 5), "m1": ret(cl, 21), "m3": ret(cl, 63),
            "ytd": round((cl[-1] / y0[-1][4] - 1) * 100, 2) if y0 else None,
            "hi": hi250, "off": round((cl[-1] / hi250 - 1) * 100, 1), "nh": rows[-1][2] >= prevhi, "nh20": len(hit) > 0,
            "nhd": (len(rows) - 1 - hit[-1]) if hit else None,
            "vr": round(vol[-1] / v20, 2) if v20 else None, "amt": round(cl[-1] * vol[-1] / 1e8, 1), "amt5": round(amt5, 1), "a20": round(a20, 1), **f, "fd": fl[-1][0] if fl else None}


def rs_scores(members, px):
    """테마 안 상대강도 — 최근 60거래일. 테마 일간 수익률(동일가중)과 비교.
    down = 테마가 빠진 날 (종목 - 테마) 평균 %p(클수록 덜 빠짐), up = 테마가 오른 날 (종목 - 테마) 평균 %p,
    hi = 52주 최고가 대비 위치(0=최고가) + 최근 20일 신고가 가산. score = 세 항목 테마 내 백분위 가중합(0~100)."""
    dates = sorted({d for c in members for d in px.get(c, {})})[-61:]
    dr = {}
    for c in members:
        p = px.get(c, {})
        dr[c] = {}
        for a, b in zip(dates, dates[1:]):
            if p.get(a) and p.get(b):
                dr[c][b] = p[b] / p[a] - 1
    tr = {}
    for d in dates[1:]:
        xs = [dr[c][d] for c in members if d in dr[c]]
        if len(xs) >= 2:
            tr[d] = sum(xs) / len(xs)
    raw = {}
    for c in members:
        dn = [dr[c][d] - tr[d] for d in tr if tr[d] < 0 and d in dr[c]]
        up = [dr[c][d] - tr[d] for d in tr if tr[d] > 0 and d in dr[c]]
        if len(dn) < RULE("rs")["min_days"] or len(up) < RULE("rs")["min_days"]:
            continue
        raw[c] = {"down": round(sum(dn) / len(dn) * 100, 2), "up": round(sum(up) / len(up) * 100, 2), "nd": len(dn), "nu": len(up)}
    def pct(key, val):
        vs = sorted(v[key] for v in raw.values())
        if len(vs) < 2:
            return 50
        return round(100 * sum(1 for x in vs if x < val) / (len(vs) - 1))
    return raw, pct, tr


MAMT = None   # 날짜 → 시장 전체(보통주) 거래대금 억


def mkt_amt():
    """시장 전체 거래대금 — build_kr_all 의 일봉 캐시(tools/trade_cache/px, 보통주 전부)에서 날마다 종가×거래량 합.
    개발할 때는 환경변수 TRADE_PX 로 다른 폴더를 줄 수 있음."""
    global MAMT
    if MAMT is not None:
        return MAMT
    d = os.environ.get("TRADE_PX") or os.path.join(ROOT, "tools", "trade_cache", "px")
    tot = {}
    for p in glob.glob(os.path.join(d, "*.json")):
        try:
            o = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        for r in (o.get("rows") if isinstance(o, dict) else o) or []:
            tot[r[0]] = tot.get(r[0], 0.0) + r[4] * r[5] / 1e8
    MAMT = tot
    return MAMT


def share(members, S):
    """테마 거래대금이 시장 전체에서 차지하는 비중(최근 win 거래일)과 back 거래일 전 같은 길이 대비 배수"""
    Q = RULE("share")
    M = mkt_amt()
    last = max((S[c]["_rows"][-1][0] for c in members if S[c].get("_rows")), default=None)
    ds = sorted(d for d in M if last and d <= last)
    if len(ds) < Q["win"] + Q["back"]:
        return {"sh": None, "shx": None}
    amt = {}
    for c in members:
        for r in S[c].get("_rows") or []:
            amt[r[0]] = amt.get(r[0], 0.0) + r[4] * r[5] / 1e8

    def sh(win):
        m = sum(M[d] for d in win)
        return sum(amt.get(d, 0.0) for d in win) / m if m else None
    now = sh(ds[-Q["win"]:])
    then = sh(ds[-Q["win"] - Q["back"]:-Q["back"]])
    return {"sh": round(now * 100, 3) if now is not None else None,
            "shx": round(now / then, 2) if now and then else None}


TR = {}   # 테마 id → {날짜: 테마 동일가중 일간 수익률}
BUCKETS = [(-99, -3), (-3, -1), (-1, 0), (0, 1), (1, 3), (3, 99)]


def rel(sp, base, n=60):
    """종목 vs 기준(테마·지수) 일간 수익률 비교 — 최근 n거래일.
    up/dn = 기준이 오른·빠진 날 평균(기준·종목, %), cap = 종목 ÷ 기준(%), win = 기준보다 나은 날 비율,
    buckets = 기준 등락 구간별 평균, beta = 기울기, pts = 날마다 [기준, 종목](%)"""
    ds = sorted(d for d in base if d in sp)
    prev = {}
    days = sorted(sp)
    for a, b in zip(days, days[1:]):
        prev[b] = a
    pairs = []
    for d in ds[-n:]:
        pd_ = prev.get(d)
        if pd_ and sp.get(pd_):
            pairs.append((base[d] * 100, (sp[d] / sp[pd_] - 1) * 100, d))
    if len(pairs) < 10:
        return None

    def side(xs):
        if not xs:
            return None
        b = sum(x[0] for x in xs) / len(xs)
        s_ = sum(x[1] for x in xs) / len(xs)
        return {"n": len(xs), "b": round(b, 2), "s": round(s_, 2), "cap": round(s_ / b * 100) if b else None,
                "win": round(100 * sum(1 for x in xs if x[1] > x[0]) / len(xs))}
    up = side([x for x in pairs if x[0] > 0])
    dn = side([x for x in pairs if x[0] < 0])
    mx = sum(x[0] for x in pairs) / len(pairs)
    my = sum(x[1] for x in pairs) / len(pairs)
    vx = sum((x[0] - mx) ** 2 for x in pairs)
    vy = sum((x[1] - my) ** 2 for x in pairs)
    cv = sum((x[0] - mx) * (x[1] - my) for x in pairs)
    bk = []
    for lo, hi in BUCKETS:
        xs = [x for x in pairs if lo <= x[0] < hi]
        bk.append({"lo": lo, "hi": hi, "n": len(xs), "b": round(sum(x[0] for x in xs) / len(xs), 2) if xs else None,
                   "s": round(sum(x[1] for x in xs) / len(xs), 2) if xs else None})
    cb = cs = 1.0
    for x in pairs:
        cb *= 1 + x[0] / 100
        cs *= 1 + x[1] / 100
    return {"n": len(pairs), "up": up, "dn": dn, "beta": round(cv / vx, 2) if vx else None,
            "corr": round(cv / (vx * vy) ** 0.5, 2) if vx and vy else None, "buckets": bk,
            "cum": {"b": round((cb - 1) * 100, 1), "s": round((cs - 1) * 100, 1)},
            "pts": [[round(x[0], 2), round(x[1], 2), dnum(x[2])] for x in pairs]}


def theme_build(t, S, PX, FL, NEWS):
    members = [c for g in t["chain"] for c in g["codes"] if c in S]
    raw, pct, tr = rs_scores(members, PX)
    for c in members:
        s = S[c]
        r = raw.get(c)
        Q = RULE("rs")
        hs = max(0.0, 100 + s["off"] * Q["hi_mult"]) + (Q["hi_nh_bonus"] if s["nh20"] else 0)
        if r:
            sc = Q["w_down"] * pct("down", r["down"]) + Q["w_up"] * pct("up", r["up"]) + Q["w_hi"] * min(100, hs)
            s.setdefault("rs", {})[t["id"]] = {"down": r["down"], "up": r["up"], "pd": pct("down", r["down"]), "pu": pct("up", r["up"]), "hs": round(min(100, hs)), "sc": round(sc)}
    ranked = sorted([c for c in members if t["id"] in S[c].get("rs", {})], key=lambda c: -S[c]["rs"][t["id"]]["sc"])
    lm = RULE("lead")["min_a20"]
    liquid = [c for c in ranked if (S[c].get("a20") or 0) >= lm]
    lead = (liquid[:2] + [c for c in ranked if c not in liquid])[:2]
    # 테마 지수(동일가중, 120거래일, 시작=100)와 일별 수급 합(외국인·기관 억)
    dates = sorted({d for c in members for d in PX.get(c, {})})[-121:]
    idx, lv = [], 100.0
    for a, b in zip(dates, dates[1:]):
        xs = [PX[c][b] / PX[c][a] - 1 for c in members if PX.get(c, {}).get(a) and PX[c].get(b)]
        if xs:
            lv *= 1 + sum(xs) / len(xs)
        idx.append([dnum(b), round(lv, 2)])
    if dates:
        idx.insert(0, [dnum(dates[0]), 100.0])
    fd = {}
    for c in members:
        for d, f, i, p in FL.get(c, []):
            x = fd.setdefault(d, [0.0, 0.0, 0.0])
            x[0] += f; x[1] += i; x[2] += p
    fser = [[dnum(d), round(v[0], 1), round(v[1], 1), round(v[2], 1)] for d, v in sorted(fd.items())][-120:]
    TR[t["id"]] = tr

    def avg(k, cs=None):
        xs = [S[c][k] for c in (cs or members) if S[c].get(k) is not None]
        return round(sum(xs) / len(xs), 2) if xs else None
    chain = []
    for g in t["chain"]:
        cs = [c for c in g["codes"] if c in S]
        chain.append({"name": g["name"], "codes": cs, "d1": avg("d1", cs), "w1": avg("w1", cs), "m1": avg("m1", cs)})
    f5 = round(sum((S[c].get("f5") or 0) + (S[c].get("i5") or 0) for c in members), 1)
    f1 = round(sum((S[c].get("f1") or 0) + (S[c].get("i1") or 0) for c in members), 1)
    vrs = sorted(S[c]["vr"] for c in members if S[c].get("vr"))
    st = {"n": len(members), "d1": avg("d1"), "w1": avg("w1"), "m1": avg("m1"), "m3": avg("m3"),
          "up": sum(1 for c in members if (S[c].get("d1") or 0) > 0), "upw": sum(1 for c in members if (S[c].get("w1") or 0) > 0),
          "nh": sum(1 for c in members if S[c]["nh"]), "nh20": sum(1 for c in members if S[c]["nh20"]),
          "vr": vrs[len(vrs) // 2] if vrs else None, "f1": f1, "f5": f5,
          "f20": round(sum((S[c].get("f20") or 0) + (S[c].get("i20") or 0) for c in members), 1),
          "amt": round(sum(S[c].get("amt") or 0 for c in members), 0),
          "ok": bool(liquid), "la20": S[lead[0]].get("a20") if lead else None}
    st.update(share(members, S))
    a5 = sum(S[c].get("amt5") or 0 for c in members)
    st["fi"] = round(f5 / a5 * 100, 2) if a5 else None   # 수급 강도: 5일 외국인+기관 순매수 ÷ 5일 거래대금(%)
    # 뉴스 — 최근 3일 건수, 특징주 건수
    cut = (dt.datetime.now(KST) - dt.timedelta(days=3)).strftime("%Y%m%d%H%M")
    nw = [x for x in NEWS.get(t["id"], []) if (x.get("d") or "") >= cut]
    st["news3"] = len(nw)
    st["feat3"] = sum(1 for x in nw if "특징주" in x["t"])
    spark = [v for _, v in idx[-60:]]
    return {"id": t["id"], "name": t["name"], "core": bool(t.get("core")), "auto": bool(t.get("auto")), "color": t.get("color"),
            "desc": t.get("desc", ""), "spike": t.get("spike"), "why": t.get("why"), "since": t.get("since"), "kw": t.get("kw", []),
            "chain": chain, "stats": st, "lead": lead, "rank": ranked, "spark": spark, "fix": t.get("fix")}, {"idx": idx, "flow": fser}


def pick_score(st):
    """추천 점수 — 가중치·상한은 규칙 파일(tools/private/rules.json). 숫자마다 상한을 둬서 한 항목이 다 먹지 않게."""
    Q = RULE("pick")

    def cl(x, lo, hi):
        return max(lo, min(hi, x))
    v = cl(st.get("w1") or 0, -Q["w1_cap"], Q["w1_cap"]) / Q["w1_cap"] * Q["w1"]
    v += cl(st.get("d1") or 0, -Q["d1_cap"], Q["d1_cap"]) / Q["d1_cap"] * Q["d1"]
    v += cl((st.get("fi") or 0) / Q["fi_full"], -1, 1) * Q["fi"]
    v += cl(((st.get("vr") or 1) - 1) / Q["vr_full"], -0.5, 1) * Q["vr"]
    v += cl(((st.get("shx") or 1) - 1) / Q["sh_full"], -0.5, 1) * Q["sh"]
    v += (st.get("upw", 0) / max(1, st["n"]) - 0.5) * 2 * Q["br"]
    v += cl(st.get("nh20", 0) / max(1, st["n"]) * Q["nh_mult"], 0, 1) * Q["nh"]
    v += cl(st.get("feat3", 0) / Q["nw_full"], 0, 1) * Q["nw"]
    return round(v, 1)


def rank_key(t):
    """순위 — 대장 거래대금 기준을 넘은 테마가 먼저, 그 안에서 점수 순"""
    return (0 if t["stats"].get("ok", True) else 1, -(t.get("score") if t.get("score") is not None else -999))


def pick_reason(st):
    out = []
    if st.get("w1") is not None:
        out.append(f"1주 {st['w1']:+.1f}%")
    if st.get("f5"):
        out.append(f"외국인·기관 5일 {st['f5']:+,.0f}억" + (f"(거래대금의 {st['fi']:+.1f}%)" if st.get("fi") is not None else ""))
    if st.get("shx"):
        out.append(f"시장 거래대금 비중 {st['sh']:.2f}% (석 달 전의 {st['shx']:.1f}배)")
    if st.get("vr"):
        out.append(f"거래량 {st['vr']:.1f}배")
    out.append(f"1주 상승 {st.get('upw', 0)}/{st['n']}")
    if st.get("nh20"):
        out.append(f"20일 신고가 {st['nh20']}곳")
    if st.get("feat3"):
        out.append(f"특징주 기사 {st['feat3']}건")
    return out


# ---------------------------------------------------------------- 자동 후보(테마 스캔)
KW_SKIP = {"AI", "관련주", "테마", "기대", "반등", "강세", "급등", "수혜", "확대", "본격", "정상화", "낙폭과대", "지주", "소재", "부품", "장비"}


def auto_kw(name, subs):
    """자동 테마 키워드(2026-12-13 사용자: 추천 테마 뉴스가 너무 안 잡힘). 'XR·AI 안경 — 메타 출시' → XR, AI 안경, 안경, 메타 출시 …"""
    out = []

    def add(w):
        w = w.strip(" ()[]'\",.")
        if len(w) >= 2 and w not in KW_SKIP and w not in out:
            out.append(w)
    for txt in [name] + list(subs):
        head, _, tail = txt.partition(" — ")
        for part in re.split(r"[·/,]", head):
            add(part)
            for w in part.split():
                add(w)
        for part in re.split(r"[·/,()]", tail):
            if len(part.strip()) <= 14:
                add(part)
    return out[:12]


def gnews(q, days=3):
    """구글 뉴스 검색(키 없이 되는 RSS) — 테마 말로 직접 찾은 기사. 종목 뉴스에 안 걸리는 테마 기사(법안·기술·해외 소식)를 채움"""
    u = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": f"{q} when:{days}d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
    try:
        t = get(u, raw=True).decode("utf-8", "replace")
    except Exception:
        return []
    out = []
    for it in re.findall(r"<item>(.*?)</item>", t, re.S)[:15]:
        m = lambda k: (re.search(rf"<{k}[^>]*>(.*?)</{k}>", it, re.S) or [None, ""])[1]
        title = html.unescape(m("title")); src = html.unescape(m("source"))
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        try:
            d = dt.datetime.strptime(m("pubDate")[:25], "%a, %d %b %Y %H:%M:%S").replace(tzinfo=dt.timezone.utc).astimezone(KST).strftime("%Y%m%d%H%M")
        except Exception:
            continue
        link = m("link")
        out.append({"id": "g" + hashlib.md5((title + src).encode("utf-8")).hexdigest()[:12], "d": d, "t": title, "o": src, "u": link, "b": "", "c": [], "k": q})
    return out


def auto_themes(known_codes):
    files = sorted(glob.glob(os.path.join(TSD, "*.json")))[-5:]
    acc = {}
    for f in files:
        day = os.path.basename(f)[:10]
        d = load(f, {})
        # 2026-12-27 테마 스캔이 넓어짐(500위·조용한 날은 +5% 미만도) → 여기서는 예전 기준(거래대금 200위 안 +5%)만 쓴다
        rows = {r["code"] for r in ((d.get("screens") or {}).get("KR") or {}).get("rows") or [] if r.get("pct", 0) >= 5 and r.get("rank", 999) <= 200}
        for t in (d.get("res_KR") or {}).get("themes", []):
            head = t["name"].split(" — ")[0].strip()
            if any(head.startswith(a) for a in ALIAS):
                continue
            stocks = [c for c in t.get("stocks", []) if c in rows]
            if not stocks:
                continue
            key = head.split(" ")[0]   # "2차전지"·"2차전지 소재" 하나로
            a = acc.setdefault(key, {"name": head, "codes": [], "why": "", "since": day, "days": [], "subs": []})
            for c in stocks:
                if c not in a["codes"]:
                    a["codes"].append(c)
            a["why"] = t.get("why") or a["why"]
            if len(head) < len(a["name"]):
                a["name"] = head
            a["days"].append(day[5:].replace("-", "/"))
            if t["name"] not in a["subs"]:
                a["subs"].append(t["name"])
    out = []
    for i, (k, a) in enumerate(sorted(acc.items(), key=lambda kv: (-len(kv[1]["codes"]), kv[0]))):
        if len(a["codes"]) < 2:
            continue
        out.append({"id": "a" + hashlib.md5(k.encode("utf-8")).hexdigest()[:8],
                    "name": a["name"], "auto": True, "color": AUTO_COLORS[i % len(AUTO_COLORS)],
                    "desc": " / ".join(a["subs"]), "why": a["why"], "since": a["since"],
                    "spike": "테마 스캔 " + "·".join(dict.fromkeys(a["days"])) + " 등장",
                    "kw": auto_kw(a["name"], a["subs"]), "chain": [{"name": "테마 스캔에 잡힌 종목", "codes": a["codes"]}]})
    return out


# ---------------------------------------------------------------- 메인
# ---------------------------------------------------------------- 10일선 눌림 감시(2026-12-17 사용자: 추천 대장주가 10일선 근처·닿음을 계속 알려줘, 사이트에만)
# 10일선 매매 기록(기준값은 비공개 규칙 문서)
# (시가부터 아래면 시가). 추천 날 종가가 이미 10일선 아래면 뺌. 산 뒤: 손절 -7%, 20일선 닿으면 매도.
MA_WAIT, MA_NEAR, MA_SL = 10, 3.0, 0.07


def ma10_watch(S, out_t, ph, tdays):
    lastd = tdays[-1]
    ti = {d: i for i, d in enumerate(tdays)}
    nt = load(os.path.join(OUT, "notes", "index.json"), {"days": {}})["days"]
    cur_lead = {x["id"]: (x.get("lead") or []) for x in out_t}
    tname = {x["id"]: x["name"] for x in out_t}
    sig = []   # (추천일, 테마 id, 테마 이름, 종목, 그날 기록인가)
    for d in tdays[-(MA_WAIT + 1):]:
        e = ph["days"].get(d)
        if e:
            for x in e:
                ld = x.get("lead")
                for c in (ld if ld is not None else cur_lead.get(x["id"], [])):
                    sig.append((d, x["id"], x["name"], c, ld is not None))
        elif d in nt:   # picks.json 이 생기기 전 날 → 달력(notes) 상위 3(점수>0), 대장은 지금 기준
            for x in [y for y in nt[d]["top"] if y.get("score", 1) > 0][:3]:
                for c in cur_lead.get(x["id"], []):
                    sig.append((d, x["id"], x.get("name") or tname.get(x["id"], ""), c, False))
    seen, rows = set(), []
    for d, tid, tnm, c, exact in sorted(sig):
        if c in seen or c not in S:
            continue
        R = S[c]["_rows"]
        ix = {r[0]: i for i, r in enumerate(R)}
        if d not in ix:
            continue
        seen.add(c)
        s = ix[d]
        O = [r[1] for r in R]; Hh = [r[2] for r in R]; L = [r[3] for r in R]; Cc = [r[4] for r in R]
        def ma(u, k=10):   # u 날 아침에 아는 k일선(전날까지 종가)
            return sum(Cc[u - k:u]) / k if u - k >= 0 else None
        last = len(R) - 1
        if R[last][0] != lastd:   # 오늘 거래 없음(정지 등)
            continue
        m_s = ma(s + 1) if s + 1 <= last else sum(Cc[s - 9:s + 1]) / 10
        if m_s is None or Cc[s] <= m_s:
            continue   # 추천 날 이미 10일선 아래 = 눌림 아님
        o = {"c": c, "n": S[c]["n"], "tid": tid, "t": tnm, "d": d, "exact": exact}
        end = min(s + MA_WAIT, last)
        buy = bu = None
        for u in range(s + 1, end + 1):
            m = ma(u)
            if m is None:
                continue
            if O[u] <= m:
                buy, bu = O[u], u; break
            if L[u] <= m:
                buy, bu = m, u; break
        mnext = sum(Cc[last - 9:last + 1]) / 10
        o["cl"] = Cc[last]; o["ma"] = round(mnext, 2); o["dist"] = round((Cc[last] / mnext - 1) * 100, 2)
        if buy is None:
            left = s + MA_WAIT - last
            if left <= 0 or ti.get(d, 0) < len(tdays) - 1 - MA_WAIT:
                continue   # 10거래일 안에 안 닿음 → 끝
            o["st"] = "near" if o["dist"] <= MA_NEAR else "wait"
            o["left"] = left
            o["low"] = round((L[last] / (ma(last) or L[last]) - 1) * 100, 2)   # 오늘 장중 저가가 10일선까지 얼마 남았었나
        else:
            o["bd"], o["buy"] = R[bu][0], round(buy, 2)
            sp = buy * (1 - MA_SL)
            ex = None
            for u in range(bu, last + 1):
                lvl, why = sp, "손절 -7%"
                if u > bu:
                    m20 = ma(u, 20)
                    if m20 is not None and m20 >= sp:
                        lvl, why = m20, "20일선 닿음"
                if u > bu and O[u] <= lvl:
                    ex = (u, O[u], why); break
                if L[u] <= lvl:
                    ex = (u, lvl, why); break
            if ex:
                o["st"] = "sold"; o["xd"] = R[ex[0]][0]; o["xr"] = round((ex[1] / buy - 1) * 100, 2); o["why"] = ex[2]
            else:
                o["st"] = "today" if R[bu][0] == lastd else "hold"
                o["ret"] = round((Cc[last] / buy - 1) * 100, 2)
                m20n = sum(Cc[last - 19:last + 1]) / 20
                o["ma20"] = round(m20n, 2); o["d20"] = round((Cc[last] / m20n - 1) * 100, 2)
        rows.append(o)
    order = {"today": 0, "near": 1, "hold": 2, "wait": 3, "sold": 4}
    rows.sort(key=lambda o: (order[o["st"]], o.get("dist", 0)))
    return {"asof": lastd, "rows": rows}


def main():
    t0 = time.time()
    cfg = load(CFG, {"themes": []})
    themes = cfg["themes"]
    known = {c for t in themes for g in t["chain"] for c in g["codes"]}
    autos = auto_themes(known)
    allt = themes + autos
    # 트레이더 기준으로 테마 구성 손보기(2026-12-17 사용자: 네이버 테마 ≠ 트레이더 테마. 잡힌 테마를 리서치해 넣고 뺀 뒤 대장을 다시)
    # tools/trade_theme_fix.json — 평일 17:30 「테마 현재 상황」 예약 작업이 리서치해서 씀(tools/theme_fix_spec.md)
    FIX = load(os.path.join(ROOT, "tools", "trade_theme_fix.json"), {"themes": {}}).get("themes", {})
    for t in allt:
        f = FIX.get(t["id"])
        if not f:
            continue
        dels = {x["c"] for x in f.get("del", [])}
        for g in t["chain"]:
            g["codes"] = [c for c in g["codes"] if c not in dels]
        have = {c for g in t["chain"] for c in g["codes"]}
        adds = [x["c"] for x in f.get("add", []) if x.get("c") and x["c"] not in have]
        if adds:
            t["chain"].append({"name": "트레이더가 같이 묶는 종목(리서치로 추가)", "codes": adds})
        t["fix"] = {"d": f.get("d"), "note": f.get("note", ""), "lead_view": f.get("lead_view", []),
                    "add": [{"c": x["c"], "n": x.get("n", ""), "why": x.get("why", "")} for x in f.get("add", []) if x.get("c") in adds],
                    "del": [{"c": x["c"], "n": x.get("n", ""), "why": x.get("why", "")} for x in f.get("del", [])]}
    codes = sorted({c for t in allt for g in t["chain"] for c in g["codes"]})
    print(f"테마 {len(themes)} + 자동 후보 {len(autos)} · 종목 {len(codes)}")

    S, PX, FL, RAWN, CO = {}, {}, {}, {}, {}

    def one(c):
        try:
            name, rows = daily(c)
        except Exception as e:
            return c, None, None, None, None, str(e)
        fl = flows(c)
        nw = news(c, 5 if BACKFILL else 1)
        try:
            CO[c] = company(c)
        except Exception as e:
            print("  기업 정보 못 받음", c, e)
        return c, name, rows, fl, nw, None

    with cf.ThreadPoolExecutor(8) as ex:
        for c, name, rows, fl, nw, err in ex.map(one, codes):
            if err or not rows:
                print("  못 받음", c, err)
                continue
            st = stock_stats(c, name, rows, fl)
            if not st:
                continue
            S[c] = st
            PX[c] = {r[0]: r[4] for r in rows}
            S[c]["_rows"] = rows
            FL[c] = fl
            RAWN[c] = nw
    mk = market()
    CMP = {}
    MIDX = {}
    for mname in ("KOSPI", "KOSDAQ"):
        rr = mk[mname]["rows"]
        MIDX[mname] = {b[0]: b[4] / a[4] - 1 for a, b in zip(rr, rr[1:]) if a[4]}

    # 뉴스 아카이브 — 테마별·월별로 쌓기. 같은 기사가 여러 종목에 걸리면 종목 코드를 합친다
    NEWS = {}
    for t in allt:
        cs = [c for g in t["chain"] for c in g["codes"]]
        kws = [k for k in (t.get("kw") or []) + [t["name"]] if k]
        byid = {}
        for c in cs:
            big = (S.get(c, {}).get("amt5") or 0) / 5 > 500   # 하루 거래대금 500억 넘는 대형주는 테마 말이 들어간 기사만(ETF·실적 등 잡음 빼기)
            nm = S.get(c, {}).get("n") or ""
            big = big or len(nm) <= 3   # LG·SK·GS·CJ 처럼 짧은 이름은 제목에 늘 나옴 → 테마 말이 있어야
            for x in RAWN.get(c, []):
                if not x.get("id") or not x.get("d"):
                    continue
                txt = x["t"] + " " + (x.get("b") or "")
                if not any(k in txt for k in kws) and (big or (nm and nm not in x["t"])):
                    continue
                y = byid.get(x["id"])
                if y:
                    if c not in y["c"]:
                        y["c"].append(c)
                else:
                    byid[x["id"]] = dict(x, c=[c])
        qs = list(dict.fromkeys([t["name"].replace("·", " ")] + [k for k in kws if k not in KW_SKIP and (" " in k or len(k) >= 3)]))[:3]   # 한 단어 짧은 말(안경·해운)은 잡음이 많아 이름 전체·띄어쓴 말 위주
        for q in qs:
            for x in gnews(q):
                if x["id"] not in byid and not any(y["t"] == x["t"] for y in byid.values()):
                    byid[x["id"]] = x
        months = {}
        for x in byid.values():
            months.setdefault(x["d"][:4] + "-" + x["d"][4:6], []).append(x)
        allx = []
        for mo, xs in months.items():
            p = os.path.join(OUT, "news", t["id"], mo + ".json")
            old = {o["id"]: o for o in load(p, {"items": []})["items"]}
            for x in xs:
                if x["id"] in old:
                    old[x["id"]]["c"] = sorted(set(old[x["id"]]["c"]) | set(x["c"]))
                else:
                    old[x["id"]] = x
            items = sorted(old.values(), key=lambda o: o["d"], reverse=True)
            save(p, {"theme": t["id"], "month": mo, "items": items})
            allx += items
        NEWS[t["id"]] = allx

    out_t, recs = [], []
    for t in allt:
        if not any(c in S for g in t["chain"] for c in g["codes"]):
            continue
        summ, ser = theme_build(t, S, PX, FL, NEWS)
        if summ["stats"]["n"] < 2:
            continue
        summ["score"] = pick_score(summ["stats"])
        summ["reason"] = pick_reason(summ["stats"])
        mdir = os.path.join(OUT, "news", t["id"])
        summ["months"] = sorted((os.path.basename(p)[:7] for p in glob.glob(os.path.join(mdir, "*.json"))), reverse=True)
        out_t.append(summ)
        # 상세 파일
        mem = [c for g in t["chain"] for c in g["codes"] if c in S]
        detail = {"id": t["id"], "idx": ser["idx"], "flow": ser["flow"], "px": {}, "fl": {}, "rs": {}}
        CMP[t["id"]] = ser["idx"][-61:]
        nc = {}
        for x in NEWS.get(t["id"], []):
            k = x["d"][:8]
            v = nc.setdefault(k, [0, 0])
            v[0] += 1
            v[1] += 1 if "특징주" in x["t"] else 0
        detail["nc"] = [[dnum(k), v[0], v[1]] for k, v in sorted(nc.items())]
        for c in mem:
            rows = S[c]["_rows"][-250:]
            detail["px"][c] = [[dnum(r[0]), r[4]] for r in rows]
            detail["fl"][c] = [[dnum(d), f, i] for d, f, i, p in FL.get(c, [])[-60:]]
            if t["id"] in S[c].get("rs", {}):
                detail["rs"][c] = S[c]["rs"][t["id"]]
        for mname in ("KOSPI", "KOSDAQ"):
            rr = mk[mname]["rows"][-121:]
            if rr:
                b = rr[0][4]
                detail[mname.lower()] = [[dnum(r[0]), round(r[4] / b * 100, 2)] for r in rr]
        save(os.path.join(OUT, "t", t["id"] + ".json"), detail)

    # 추천 카드 — 점수 상위 3(자동 후보 포함). 점수가 0 아래면 빼고, 최소 1장
    ranked = sorted(out_t, key=rank_key)
    for i, x in enumerate(ranked):
        x["rk"] = i + 1   # 공개 순위(점수 숫자는 사이트에 안 올림)
    picks = [x["id"] for x in ranked if x["score"] > 0 and x["stats"].get("ok", True)][:3] or [ranked[0]["id"]]
    now = dt.datetime.now(KST)
    lastd = max((S[c]["_rows"][-1][0] for c in S), default=now.strftime("%Y%m%d"))
    ph = load(os.path.join(OUT, "picks.json"), {"days": {}})
    ph["days"][lastd] = [{"id": i, "name": next(x["name"] for x in out_t if x["id"] == i), 
                          "lead": next(x.get("lead") or [] for x in out_t if x["id"] == i)} for i in picks]   # 대장도 그날 것으로 남김(10일선 감시)
    ph["days"] = dict(sorted(ph["days"].items())[-120:])
    for xs in ph["days"].values():   # 예전 날짜에 남은 점수 숫자도 지움(2026-12-21 사용자: 규칙은 사이트에 안 올림)
        for x in xs:
            x.pop("score", None)
    save(os.path.join(OUT, "picks.json"), ph, pretty=True)

    # 시장 — 지수·투자자별 순매수(오늘 값만 API 가 줌 → 날마다 mkt.json 에 쌓음)
    mh = load(os.path.join(OUT, "mkt.json"), {"days": {}})
    for mname in ("KOSPI", "KOSDAQ"):
        f = mk[mname]["flow"]
        if f.get("d"):
            mh["days"].setdefault(f["d"], {})[mname] = {"p": f["p"], "f": f["f"], "i": f["i"]}
    mh["days"] = dict(sorted(mh["days"].items())[-250:])
    save(os.path.join(OUT, "mkt.json"), mh, pretty=True)
    mkt = {}
    for mname in ("KOSPI", "KOSDAQ"):
        rr = mk[mname]["rows"]
        cl = [r[4] for r in rr]
        mkt[mname] = {"c": cl[-1] if cl else None, "d1": ret(cl, 1), "w1": ret(cl, 5), "m1": ret(cl, 21),
                      "spark": cl[-60:], "flow": mk[mname]["flow"]}
        CMP[mname] = [[dnum(r[0]), r[4]] for r in rr[-61:]]

    # 기업 창 파일 — data/kr/trade/co/<코드>.json
    mem = {}
    for t in out_t:
        for g in t["chain"]:
            for c in g["codes"]:
                mem.setdefault(c, []).append({"id": t["id"], "t": t["name"], "g": g["name"], "lead": c in (t.get("lead") or [])})
    seen_co = set()
    for c, s in S.items():
        co = CO.get(c)
        if not co:
            continue
        mine = sorted(RAWN.get(c, []), key=lambda x: x.get("d") or "", reverse=True)[:15]
        o = {"c": c, "n": s["n"], "upd": now.strftime("%Y-%m-%d %H:%M"), "st": {k: v for k, v in s.items() if not k.startswith("_") and k != "rs"},
             "rs": s.get("rs", {}), "themes": mem.get(c, []), "px": [[dnum(r[0]), r[4]] for r in s["_rows"][-250:]],
             "fl": [[dnum(d), f, i] for d, f, i, p in FL.get(c, [])[-60:]],
             "news": [{"d": x["d"], "t": x["t"], "o": x.get("o"), "u": x["u"]} for x in mine], **co}
        sp = PX.get(c, {})
        o["rsd"] = {}
        for m_ in mem.get(c, []):
            r_ = rel(sp, TR.get(m_["id"], {}))
            if r_:
                o["rsd"][m_["id"]] = r_
        ix = MIDX.get(o.get("mkt") or "KOSPI") or {}
        o["rsm"] = rel(sp, ix)
        save(os.path.join(OUT, "co", c + ".json"), o)
        seen_co.add(c)
    for p in glob.glob(os.path.join(OUT, "co", "*.json")):
        if os.path.basename(p)[:-5] not in seen_co:
            os.remove(p)

    stocks = {}
    for c, s in S.items():
        x = {k: v for k, v in s.items() if not k.startswith("_")}
        stocks[c] = x
    try:
        tdays = [r[0] for r in mk["KOSPI"]["rows"]]
        if tdays and tdays[-1] != lastd:
            tdays.append(lastd)
        ma10 = ma10_watch(S, out_t, ph, tdays)
    except Exception as e:
        print("  10일선 감시 실패", e)
        ma10 = None
    idx = {"updated": now.strftime("%Y-%m-%d %H:%M"), "asof": lastd, "market": mkt, "picks": picks, "ma10": ma10,
           "themes": [{k: v for k, v in x.items() if k != "score"} for x in sorted(out_t, key=lambda x: x["rk"])], "stocks": stocks, "cmp": CMP}
    save(os.path.join(OUT, "index.json"), idx)
    print(f"끝: 테마 {len(out_t)} · 종목 {len(S)} · 추천 {picks} · {time.time() - t0:.0f}초")


if __name__ == "__main__":
    main()
