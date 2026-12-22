# -*- coding: utf-8 -*-
"""한국 전 종목 + 시장 추세(2026-12-12 사용자).

  사용자: 「한국 전 종목 탭이 있으면 보기 편하겠지 … 일본기업처럼」
          「트레이딩 탭에 현재 시장 지수 추세를 보고 싶어. 200 EMA 까지 포함해서 추세를 확인할 수 있는 지표」

  대상  코스피·코스닥 보통주 전부(ETF·ETN·스팩·우선주 제외, 약 2,600곳) — 네이버 증권 시가총액 목록
  업종  네이버 증권 업종 79개(업종별 종목 목록)
  주가  네이버 일봉(fchart) — tools/trade_cache/px/<코드>.json 에 쌓고, 다음부터는 최근 15일만 받아 붙임
        (겹치는 날 종가가 1% 넘게 다르면 = 액면분할 등으로 수정주가가 바뀐 것 → 처음부터 다시 받음)
  재무  네이버 재무 요약(분기·연간) — 7일 캐시 / 기업 개요 = 와이즈리포트(30일 캐시, 한 번에 --about-cap 곳까지)

  출력  docs/data/kr/all/index.json   종목 표(전 종목 탭)
        docs/data/kr/all/trend.json   시장 추세(트레이딩 탭): 코스피·코스닥 EMA20·50·200, 상태, 시장 폭, 추세 점수
        docs/data/kr/all/co/<코드>.json 기업 창(트레이딩과 같은 모양). 새로 쓰는 건 판에 걸렸거나 7일 지난 것만(저장소가 덜 불어나게)

  거래대금(amt, 억원) = 마지막으로 거래가 있었던 거래일(amtd)의 종가 × 거래량(근사 — 실제 체결 금액 합계와 몇 % 다를 수 있음, 2026-12-22).
        네이버 목록의 「오늘 누적 거래대금」은 장 시작 전에 받으면 전부 0 이라 쓰지 않는다. 바탕 = 일봉(px)이라 a20(20일 평균)과 셈법이 같음.

  python -X utf8 tools/build_kr_all.py [--about-cap 500] [--workers 16]
  python -X utf8 tools/build_kr_all.py --amt [--workers 4]   지금 index.json 의 거래대금만 다시(asof 날짜 기준)
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import glob
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trade as BT   # noqa: E402
from rules import R as RULE  # noqa: E402  추세 점수 배점(tools/private/rules.json, 공개 안 함)  (get·daily·fin·about·rel·dnum·num·load·save)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = BT.ROOT
OUT = os.path.join(ROOT, "docs", "data", "kr", "all")
CACHE = os.path.join(ROOT, "tools", "trade_cache")
KST = dt.timezone(dt.timedelta(hours=9))
get, num, load, save, dnum = BT.get, BT.num, BT.load, BT.save, BT.dnum


# ---------------------------------------------------------------- 목록
def universe():
    out = {}
    for mk in ("KOSPI", "KOSDAQ"):
        p = 1
        while True:
            d = get(f"https://m.stock.naver.com/api/stocks/marketValue/{mk}?page={p}&pageSize=100")
            for s in d.get("stocks") or []:
                c, n = s.get("itemCode") or "", s.get("stockName") or ""
                if s.get("stockEndType") != "stock" or "스팩" in n or not c.endswith("0") or re.search(r"우[A-Z]?$|우\(", n):
                    continue
                out[c] = {"n": n, "m": "KQ" if mk == "KOSDAQ" else "KS", "mc": num(s.get("marketValue"))}
            if p * 100 >= (d.get("totalCount") or 0):
                break
            p += 1
    return out


def sectors():
    sec = {}
    gs = get("https://m.stock.naver.com/api/stocks/industry?page=1&pageSize=100").get("groups") or []
    for g in gs:
        p = 1
        while True:
            try:
                d = get(f"https://m.stock.naver.com/api/stocks/industry/{g['no']}?page={p}&pageSize=100")
            except Exception:
                break
            st = d.get("stocks") or []
            for s in st:
                sec[s.get("itemCode")] = g["name"]
            if len(st) < 100:
                break
            p += 1
    return sec


# ---------------------------------------------------------------- 거래대금
def amt_day(rows_by_code):
    """거래대금 기준일 — 거래량이 있는 가장 최근 거래일. 장 시작 전엔 오늘 봉이 없거나 거래량이 0 이라 전 거래일이 된다."""
    n = {}
    for rows in rows_by_code.values():
        for r in (rows or [])[-3:]:
            if r[5]:
                n[r[0]] = n.get(r[0], 0) + 1
    top = max(n.values(), default=0)
    return max((d for d, k in n.items() if k >= top * 0.5), default="")   # 몇 곳만 먼저 뜬 날은 아직 아님


def amt_of(rows, day):
    """기준일 거래대금(억원) ≈ 종가 × 거래량. 그날 봉이 없으면(거래정지) 0, 일봉을 못 받았으면 None"""
    if not rows:
        return None
    r = next((x for x in reversed(rows) if x[0] == day), None)
    return round(r[4] * r[5] / 1e8, 1) if r else 0.0


def refill_amt(workers=4):
    """--amt: 종목 표의 거래대금만 다시 채움(일봉 5개씩만 받음). 기준일 = 그 표의 asof."""
    p = os.path.join(OUT, "index.json")
    d = load(p, None)
    day, it = d["asof"], d["items"]

    def one(c):
        try:
            return c, BT.daily(c, 5)[1]
        except Exception:
            return c, None
    done = bad = 0
    with cf.ThreadPoolExecutor(workers) as ex:
        for c, rows in ex.map(one, list(it)):
            v = amt_of(rows, day)
            it[c]["amt"] = v
            bad += v is None
            done += 1
            if done % 300 == 0:
                print(f"  거래대금 {done}/{len(it)}", flush=True)
    d["amtd"] = day
    save(p, d)
    print(f"거래대금 {len(it) - bad}곳({day}) · 못 받음 {bad}")


# ---------------------------------------------------------------- 주가 캐시
def px(code):
    p = os.path.join(CACHE, "px", code + ".json")
    old = load(p, {}).get("rows") or []
    try:
        if len(old) >= 200:
            _, new = BT.daily(code, 15)
            ov = {r[0]: r[4] for r in old[-30:]}
            bad = any(r[0] in ov and ov[r[0]] and abs(r[4] / ov[r[0]] - 1) > 0.01 for r in new)
            if new and not bad and new[0][0] <= old[-1][0]:
                m = {r[0]: r for r in old}
                m.update({r[0]: r for r in new})
                rows = [m[k] for k in sorted(m)][-800:]
                save(p, {"rows": rows})
                return rows
        _, rows = BT.daily(code, 800)
        if rows:
            save(p, {"rows": rows})
        return rows
    except Exception:
        return old


def ema(a, n):
    out, e = [None] * len(a), None
    if len(a) < n:
        return out
    e = sum(a[:n]) / n
    out[n - 1] = e
    k = 2 / (n + 1)
    for i in range(n, len(a)):
        e = a[i] * k + e * (1 - k)
        out[i] = e
    return out


def sma(a, n):
    out, s = [None] * len(a), 0.0
    for i, v in enumerate(a):
        s += v
        if i >= n:
            s -= a[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def ret(cl, k):
    return round((cl[-1] / cl[-1 - k] - 1) * 100, 2) if len(cl) > k and cl[-1 - k] else None


# ---------------------------------------------------------------- 종목 하나
NB = 260   # 시장 폭을 그릴 거래일 수(약 1년)


def stock(code, rows, B):
    """종목 지표 + 시장 폭 집계(B[날짜] 에 더함)"""
    if len(rows) < 2:
        return None
    ds = [r[0] for r in rows]
    cl = [r[4] for r in rows]
    hi = [r[2] for r in rows]
    lo = [r[3] for r in rows]
    vo = [r[5] for r in rows]
    e20, e50, e200 = ema(cl, 20), ema(cl, 50), ema(cl, 200)
    s5, s10, s20, s60, s120 = sma(cl, 5), sma(cl, 10), sma(cl, 20), sma(cl, 60), sma(cl, 120)
    n = len(cl)
    # 시장 폭 — 최근 NB 거래일
    for i in range(max(1, n - NB), n):
        b = B.setdefault(ds[i], [0] * 12)
        b[0] += 1
        if cl[i] > cl[i - 1]:
            b[1] += 1
        elif cl[i] < cl[i - 1]:
            b[2] += 1
        if e200[i] is not None:
            b[3] += 1
            b[4] += cl[i] > e200[i]
        if e50[i] is not None:
            b[5] += 1
            b[6] += cl[i] > e50[i]
        if s120[i] is not None:
            b[7] += 1
            b[8] += s5[i] > s10[i] > s20[i] > s60[i] > s120[i]
        if s20[i] is not None:
            b[9] += s5[i] > s10[i] > s20[i]
        if i >= 120:   # 52주(데이터가 짧으면 있는 만큼, 최소 120일) 신고·신저
            w0 = max(0, i - 251)
            if hi[i] >= max(hi[w0:i]):
                b[10] += 1
            if lo[i] <= min(lo[w0:i]):
                b[11] += 1
    c = cl[-1]
    w = rows[-252:]
    h52 = max(r[2] for r in w)
    nhd = None
    for k in range(1, min(len(rows), 21)):
        i = n - k
        if i >= 1 and hi[i] >= max(hi[max(0, i - 251):i] or [0]):
            nhd = k - 1
            break
    y0 = [r for r in rows if r[0] < ds[-1][:4] + "0101"]
    st = {"c": c, "d1": ret(cl, 1), "w1": ret(cl, 5), "m1": ret(cl, 21), "m3": ret(cl, 63), "y1": ret(cl, 250),
          "ytd": round((c / y0[-1][4] - 1) * 100, 2) if y0 and y0[-1][4] else None,
          "hi": h52, "off": round((c / h52 - 1) * 100, 1) if h52 else None,
          "nh": nhd is not None and nhd < 5, "nhd": nhd,
          # 최근 5거래일 안에 52주 최저가(저가 기준)를 새로 썼나 — 트레이딩 「신고가·신저가」 상세(2026-12-13)
          "nl": n >= 60 and min(r[3] for r in rows[-5:]) <= min(r[3] for r in rows[-250:]),
          "e200": round((c / e200[-1] - 1) * 100, 1) if e200[-1] else None,
          "e50": round((c / e50[-1] - 1) * 100, 1) if e50[-1] else None,
          "al5": bool(s120[-1] and s5[-1] > s10[-1] > s20[-1] > s60[-1] > s120[-1]),
          "al3": bool(s20[-1] and s5[-1] > s10[-1] > s20[-1]),
          "vr": round(sum(vo[-5:]) / 5 / (sum(vo[-65:-5]) / 60), 2) if n >= 65 and sum(vo[-65:-5]) else None,
          # 최근 20거래일 평균 거래대금(억, 종가×거래량) — 10년 재무 대상 고를 때(tools/kr_fin10.py)
          "a20": round(sum(r[4] * r[5] for r in rows[-20:]) / min(20, n) / 1e8, 1)}
    # 200일선(EMA) 돌파 — 최근 20일 안에 아래에 있다가 지금 위
    x200 = None
    if e200[-1] and c > e200[-1]:
        for k in range(1, 21):
            i = n - 1 - k
            if i < 0 or e200[i] is None:
                break
            if cl[i] < e200[i]:
                x200 = ds[i + 1]
                break
    st["x200"] = x200
    # 턴어라운드 — 최근 52주 안에 20·60·120일선 역배열이었다가 지금 정배열
    turn = None
    if s120[-1] and s20[-1] > s60[-1] > s120[-1]:
        was = False
        for i in range(max(0, n - 252), n):
            if s120[i] is None:
                continue
            if s20[i] < s60[i] < s120[i]:
                was, turn = True, None
            elif was and turn is None and s20[i] > s60[i] > s120[i]:
                turn = ds[i]
        if not was:
            turn = None
    st["turn"] = turn
    return st


# ---------------------------------------------------------------- 재무(7일 캐시)
def fin_cached(code):
    p = os.path.join(CACHE, "fin", code + ".json")
    o = load(p, None)
    if o and time.time() - o.get("at", 0) < 7 * 86400:
        return o
    q, a = BT.fin(code, "quarter"), BT.fin(code, "annual")
    if q is None and o:
        return o
    o = {"fq": q, "fa": a, "at": time.time()}
    save(p, o)
    return o


def fin_sum(f):
    """최근 실적 분기: 매출·영업이익·YoY·OPM, PER·PBR·ROE(가장 최근 값)"""
    q = (f or {}).get("fq") or {}
    cols, R = q.get("cols") or [], q.get("rows") or {}
    act = [i for i, k in enumerate(cols) if not k.get("e")]
    if not act:
        return {}
    i = act[-1]
    g = lambda k, j: (R.get(k) or [None] * len(cols))[j] if j is not None and 0 <= j < len(cols) else None
    rv, op = g("매출액", i), g("영업이익", i)
    j = i - 4 if i - 4 >= 0 else None
    prv, pop = g("매출액", j), g("영업이익", j)
    o = {"q": cols[i]["t"], "rev": rv, "op": op,
         "rg": round((rv / prv - 1) * 100, 1) if rv is not None and prv and prv > 0 else None,
         "og": round((op / pop - 1) * 100, 1) if op is not None and pop and pop > 0 else None,
         "opm": g("영업이익률", i)}
    if op is not None and pop is not None:
        o["os"] = "흑전" if pop <= 0 < op else "적전" if pop > 0 >= op else "적지" if pop <= 0 and op <= 0 else None
    for k, nm in (("per", "PER"), ("pbr", "PBR"), ("roe", "ROE")):
        v = None
        for jj in reversed(act):
            v = g(nm, jj)
            if v is not None:
                break
        o[k] = v
    # 다음 분기 컨센서스 영업이익
    ex = [ii for ii, k in enumerate(cols) if k.get("e")]
    if ex:
        o["cop"] = g("영업이익", ex[0])
    return o


# ---------------------------------------------------------------- 시장 추세
STATE = ["하락", "200일선 아래 반등", "200일선 위 조정", "상승", "강한 상승"]


def index_trend(sym):
    _, rows = BT.daily(sym, 800)
    ds = [r[0] for r in rows]
    cl = [r[4] for r in rows]
    e20, e50, e200 = ema(cl, 20), ema(cl, 50), ema(cl, 200)
    ser, last = [], None
    for i in range(len(cl)):
        if e200[i] is None or i < 20 or e200[i - 20] is None:
            continue
        slope = (e200[i] / e200[i - 20] - 1) * 100
        c = cl[i]
        if c >= e200[i]:
            s = 4 if c > e20[i] > e50[i] > e200[i] and slope > 0 else 3 if c >= e50[i] else 2
        else:
            s = 1 if c > e50[i] else 0
        ser.append([dnum(ds[i]), round(c, 2), round(e20[i], 2), round(e50[i], 2), round(e200[i], 2), s, round(slope, 2)])
    ser = ser[-NB:]
    cur = ser[-1]
    since = cur[0]
    for x in reversed(ser):
        if x[5] != cur[5]:
            break
        since = x[0]
    # 마지막 200일선 교차
    xd, xdir = None, None
    for a, b in zip(reversed(ser[:-1]), reversed(ser)):
        if (a[1] >= a[4]) != (b[1] >= b[4]):
            xd, xdir = b[0], "up" if b[1] >= b[4] else "down"
            break
    return {"ser": ser, "c": cur[1], "d1": ret(cl, 1), "w1": ret(cl, 5), "m1": ret(cl, 21),
            "e200d": round((cur[1] / cur[4] - 1) * 100, 2), "e50d": round((cur[1] / cur[3] - 1) * 100, 2),
            "slope": cur[6], "st": cur[5], "stn": STATE[cur[5]], "since": since, "xd": xd, "xdir": xdir}


def score(ix, br):
    """추세 점수 0~100 — 항목마다 점수(화면에 체크리스트로)"""
    k, q = ix["KOSPI"], ix["KOSDAQ"]
    b = br[-1]
    a200 = b[2] or 0
    al5 = b[4] or 0
    nh, nl = b[8], b[9]
    W = RULE("trend")
    items = [
        ["코스피 200일선(EMA) 위", W["k200"], W["k200"] if k["e200d"] >= 0 else 0],
        ["코스닥 200일선(EMA) 위", W["q200"], W["q200"] if q["e200d"] >= 0 else 0],
        ["코스피 200일선 오르는 중(20일 전보다 높음)", W["kslope"], W["kslope"] if k["slope"] > 0 else 0],
        ["코스닥 200일선 오르는 중", W["qslope"], W["qslope"] if q["slope"] > 0 else 0],
        [f"200일선 위 종목 {a200:.0f}%", W["a200"], round(min(a200, 100) / 100 * W["a200"], 1)],
        [f"5·10·20·60·120일선 정배열 {al5:.1f}%", W["al5"], round(min(al5 / W["al5_full"], 1) * W["al5"], 1)],
        [f"52주 신고가 {nh} vs 신저가 {nl}", W["nhl"], round(nh / (nh + nl) * W["nhl"], 1) if nh + nl else W["nhl"] / 2],
    ]
    sc = round(sum(x[2] for x in items))
    lab = next(t for c, t in W["cut"] if sc >= c)
    items = [[x[0], round(x[2] / x[1] * 100) if x[1] else 0] for x in items]   # 공개는 항목별 채운 정도(%)만 — 배점은 안 올림
    return sc, lab, items


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--about-cap", type=int, default=500)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--amt", action="store_true")
    a = ap.parse_args()
    if a.amt:
        return refill_amt(min(a.workers, 4))
    t0 = time.time()
    now = dt.datetime.now(KST)
    U = universe()
    print("종목", len(U))
    SEC = sectors()
    print("업종", len(set(SEC.values())), "· 업종 붙은 종목", sum(1 for c in U if c in SEC))

    PXR, FIN = {}, {}

    def work(c):
        rows = px(c)
        try:
            f = fin_cached(c)
        except Exception:
            f = None
        return c, rows, f
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for i, (c, rows, f) in enumerate(ex.map(work, list(U))):
            PXR[c], FIN[c] = rows, f
            if (i + 1) % 500 == 0:
                print(f"  {i + 1}/{len(U)} · {time.time() - t0:.0f}초")
    # 기업 개요 — 캐시 없는 것부터 cap 곳까지
    need = [c for c in U if not os.path.exists(os.path.join(CACHE, "wr", c + ".json"))]
    old = sorted((c for c in U if c not in need), key=lambda c: load(os.path.join(CACHE, "wr", c + ".json"), {}).get("at", 0))
    todo = (need + old)[:a.about_cap]
    ABOUT = {}
    with cf.ThreadPoolExecutor(8) as ex:
        for c, o in zip(todo, ex.map(BT.about, todo)):
            ABOUT[c] = o
    for c in U:
        if c not in ABOUT:
            ABOUT[c] = load(os.path.join(CACHE, "wr", c + ".json"), {}) or {}
    print("개요", sum(1 for c in U if ABOUT[c].get("about")), f"· {time.time() - t0:.0f}초")

    # 지표 + 시장 폭
    B, ST = {}, {}
    lastd = max((r[-1][0] for r in PXR.values() if r), default="")
    for c in U:
        rows = PXR.get(c) or []
        if not rows or rows[-1][0] < lastd:   # 오늘 거래 없는 종목(거래정지 등)은 표에는 두되 폭 집계에서 빼려고 마지막 날짜만 비교
            pass
        st = stock(c, rows, B)
        if st:
            ST[c] = st
    days = sorted(B)[-NB:]
    br = []
    for d in days:
        b = B[d]
        p = lambda x, y: round(x / y * 100, 2) if y else None
        # [day, n, a200%, a50%, al5%, al3%, adv, dec, nh, nl, n200, n120]
        br.append([dnum(d), b[0], p(b[4], b[3]), p(b[6], b[5]), p(b[8], b[7]), p(b[9], b[0]), b[1], b[2], b[10], b[11], b[3], b[7]])
    ix = {"KOSPI": index_trend("KOSPI"), "KOSDAQ": index_trend("KOSDAQ")}
    sc, lab, items = score(ix, br)
    # 점수 이력(지수 상태는 날짜별로 다시 계산, 폭은 그날 값)
    ixd = {s: {x[0]: x for x in ix[s]["ser"]} for s in ix}
    hist = []
    for b in br:
        k, q = ixd["KOSPI"].get(b[0]), ixd["KOSDAQ"].get(b[0])
        if not k or not q:
            continue
        W = RULE("trend")
        v = (W["k200"] if k[1] >= k[4] else 0) + (W["q200"] if q[1] >= q[4] else 0) + (W["kslope"] if k[6] > 0 else 0) + (W["qslope"] if q[6] > 0 else 0) + \
            min(b[2] or 0, 100) / 100 * W["a200"] + min((b[4] or 0) / W["al5_full"], 1) * W["al5"] + ((b[8] / (b[8] + b[9]) * W["nhl"]) if b[8] + b[9] else W["nhl"] / 2)
        hist.append([b[0], round(v)])
    trend = {"updated": now.strftime("%Y-%m-%d %H:%M"), "asof": lastd, "idx": ix, "breadth": br, "score": sc, "label": lab,
             "items": items, "hist": hist}
    save(os.path.join(OUT, "trend.json"), trend)

    # 종목 표
    items_ = {}
    aday = amt_day(PXR)
    for c, u in U.items():
        st = ST.get(c)
        if not st:
            continue
        f = fin_sum(FIN.get(c))
        items_[c] = {"n": u["n"], "m": u["m"], "s": SEC.get(c) or ABOUT[c].get("wics") or "", "mc": u["mc"], "amt": amt_of(PXR.get(c), aday),
                     **{k: st[k] for k in ("c", "d1", "w1", "m1", "m3", "y1", "ytd", "off", "nh", "nhd", "e200", "e50", "al5", "al3", "vr", "x200", "turn", "a20", "nl")},
                     **{"f" + k: v for k, v in f.items()}}
    secs = sorted({x["s"] for x in items_.values() if x["s"]}, key=lambda s: -sum(1 for x in items_.values() if x["s"] == s))
    save(os.path.join(OUT, "index.json"), {"updated": now.strftime("%Y-%m-%d %H:%M"), "asof": lastd, "amtd": aday, "n": len(items_), "sectors": secs, "items": items_})

    # 기업 창 — 판에 걸렸거나(신고가·근접·턴·200일선 돌파·+8%) 7일 넘은 것만 다시 씀
    kmap = {s: {x[0]: x[1] for x in BT.daily(s, 300)[1]} for s in ("KOSPI", "KOSDAQ")}
    kret = {s: {b: kmap[s][b] / kmap[s][a] - 1 for a, b in zip(sorted(kmap[s]), sorted(kmap[s])[1:]) if kmap[s][a]} for s in kmap}
    wrote = 0
    for c, it in items_.items():
        p = os.path.join(OUT, "co", c + ".json")
        hot = it["nh"] or (it["off"] is not None and it["off"] >= -10) or it["turn"] or it["x200"] or (it["d1"] or 0) >= 8
        if os.path.exists(p) and not hot and time.time() - os.path.getmtime(p) < 7 * 86400:
            continue
        rows = PXR.get(c) or []
        f = FIN.get(c) or {}
        ab = ABOUT.get(c) or {}
        mk = "KOSDAQ" if it["m"] == "KQ" else "KOSPI"
        sp = {r[0]: r[4] for r in rows}
        stc = {k: it.get(k) for k in ("c", "d1", "w1", "m1", "m3", "ytd", "nh", "vr")}
        stc["nh20"] = it["nhd"] is not None and it["nhd"] < 20
        stc["nhd"] = it["nhd"]
        o = {"c": c, "n": it["n"], "mkt": mk, "upd": now.strftime("%Y-%m-%d %H:%M"), "all": 1, "st": stc,
             "px": [[dnum(r[0]), r[4]] for r in rows[-250:]], "fq": f.get("fq"), "fa": f.get("fa"),
             "about": ab.get("about") or [], "wics": ab.get("wics") or it["s"], "themes": [], "rsd": {},
             "rsm": BT.rel(sp, kret[mk]),
             "info": {"mc": it["mc"], "per": it.get("fper"), "pbr": it.get("fpbr"), "hi52": max((r[2] for r in rows[-252:]), default=None),
                      "lo52": min((r[3] for r in rows[-252:]), default=None)}}
        save(p, o)
        wrote += 1
    live = set(items_)
    for p in glob.glob(os.path.join(OUT, "co", "*.json")):
        if os.path.basename(p)[:-5] not in live:
            os.remove(p)
    print(f"끝: 종목 {len(items_)} · 기업 창 새로 {wrote} · 추세 {sc}점 {lab} · {time.time() - t0:.0f}초")


if __name__ == "__main__":
    main()
