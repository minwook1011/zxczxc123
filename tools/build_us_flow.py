# -*- coding: utf-8 -*-
"""미국 「흐름」 화면(#flow) 자료 — 미국판 트레이딩(2026-12-27 사용자: 한국 트레이딩과 거의 비슷하게, 이름은 테마 대신 흐름, 초기에 좋은 섹터를 잡게)

  입력  tools/us_flow_themes.json       흐름 → 밸류체인 → 종목(사람이 고침)
        docs/data/us/all.json           우리 전체 종목 표(이름·업종 — 여기 있는 종목은 회사 화면으로 연결)
        야후 일봉(시·고·저·종·거래량)      5년치를 tools/trade_cache/us_flow/panel.npz 에 모아 두고 날마다 최근 한 달만 더 받음(동시 4개)
        트레이딩뷰 스캐너                  시가총액(요청 한 번, 못 받으면 지난 값)
        tools/private/rules.json        점수 가중치·기준값(us_ 로 시작하는 칸, 공개 안 함)
  출력  docs/data/us/flow/
        index.json      흐름 요약·추천 3개·시장(지수·체력)·종목 요약
        t/<흐름>.json    종목별 반년 종가·흐름 지수·거래대금 비중·상대강도
        early.json      「초기 흐름」 달력 + 과거 성과 + 알려진 큰 흐름을 언제 잡았나
        days.json       날짜별 상위 6(달력)·추천·이유 글이 있는지
        notes/<날짜>.json  날짜별 이유 글(예약 작업이 씀 — tools/us_flow_notes.md)

  거래대금은 「시장 전체에서 차지하는 비중」으로 본다 — 단축 거래일(12/24)·만기일처럼 시장 전체 거래가 줄거나 느는 날에 헛신호가 안 나게.
  시장 전체 = 받아 둔 종목(약 1,300곳)의 거래대금 합. 미국에는 한국 같은 외국인·기관 하루 순매수 자료가 없어 쓰지 않는다.
  지난날 계산은 그날까지의 일봉만 쓴다. 최근 freeze 거래일보다 앞의 기록은 얼려 두고 「그 뒤」 수익률만 새로 적는다.

  python -X utf8 tools/build_us_flow.py             받기 + 계산(5분쯤)
  python -X utf8 tools/build_us_flow.py --calc      받지 않고 계산만(20초쯤)
  python -X utf8 tools/build_us_flow.py --all       얼린 기록도 다시
  python -X utf8 tools/build_us_flow.py notes       글 색인만 갱신
  python -X utf8 tools/build_us_flow.py plan        써야 할 이유 글 목록
  python -X utf8 tools/build_us_flow.py brief 20261224   그날 글 재료
  python -X utf8 tools/build_us_flow.py check 20261224   쓴 글 점검
"""
import concurrent.futures as cf
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.request
import warnings

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rules import R as RULE  # noqa: E402

warnings.filterwarnings("ignore", category=RuntimeWarning)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, "tools", "us_flow_themes.json")
ALL = os.path.join(ROOT, "docs", "data", "us", "all.json")
OUT = os.path.join(ROOT, "docs", "data", "us", "flow")
CACHE = os.path.join(ROOT, "tools", "trade_cache", "us_flow")
PANEL = os.path.join(CACHE, "panel.npz")
KST = dt.timezone(dt.timedelta(hours=9))
H = {"User-Agent": "Mozilla/5.0"}
IDX = [("^GSPC", "S&P 500"), ("^IXIC", "나스닥"), ("^RUT", "러셀 2000")]
EPOCH = dt.date(1970, 1, 1)
GAP = 20   # 상위 6에서 20거래일 넘게 빠졌다 다시 들면 「처음」으로 다시 셈(한국과 같음)
KEEP = 1300   # 일봉 보관(거래일)


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def save(p, o, pretty=False):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    t = p + ".tmp"
    with open(t, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, **({"indent": 1} if pretty else {"separators": (",", ":")}))
    os.replace(t, p)


def ymd(n):
    return (EPOCH + dt.timedelta(int(n))).strftime("%Y%m%d")


def r1(v, n=1):
    return None if v is None or not np.isfinite(v) else round(float(v), n)


# ---------------------------------------------------------------- 일봉
def bars(t, rng):
    """[(일수, 시, 고, 저, 종, 거래량)] — 미 동부 날짜. 못 받으면 None"""
    for k, h in enumerate(("query1", "query2", "query1")):
        try:
            u = f"https://{h}.finance.yahoo.com/v8/finance/chart/{t.replace('.', '-')}?range={rng}&interval=1d"
            j = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20).read())
            r = j["chart"]["result"][0]
            q, off = r["indicators"]["quote"][0], r["meta"].get("gmtoffset", -18000)
            d = [int((x + off) // 86400) for x in r["timestamp"]]
            a = np.array([[np.nan if v is None else v for v in q[k2]] for k2 in ("open", "high", "low", "close", "volume")], dtype="f4")
            return d, a
        except Exception:
            time.sleep(0.6 * (k + 1))
    return None


def closed_today():
    """장이 아직 안 끝난 오늘 봉은 버림 — 미 동부 16:15 전이면 오늘 날짜(일수)를 돌려줌"""
    et = dt.datetime.now(dt.timezone(dt.timedelta(hours=-5)))   # 여름에는 한 시간 늦게 닫히는 셈 → 안전한 쪽
    return None if (et.hour, et.minute) >= (16, 15) else (et.date() - EPOCH).days


def update(codes):
    """panel.npz 를 최신으로. 겹치는 날 종가가 달라졌으면(주식 분할) 그 종목은 5년치를 다시 받음"""
    old = {}
    if os.path.exists(PANEL):
        z = np.load(PANEL)
        d0, p0 = [int(x) for x in z["d"]], z["p"]
        for j, t in enumerate(z["t"]):
            ok = np.isfinite(p0[3, :, j])
            old[str(t)] = ([d0[i] for i in np.flatnonzero(ok)], p0[:, ok, j])
        z.close()   # 윈도우: 열어 둔 채로는 새 파일로 바꿔치기가 안 됨
    skip = closed_today()

    def one(t):
        o = old.get(t)
        full = o is None or len(o[0]) < 2
        g = bars(t, "5y" if full else "1mo")
        if g is None:
            return t, o
        d, a = g
        if not full:
            m = {x: i for i, x in enumerate(o[0])}
            both = [(m[x], i) for i, x in enumerate(d[:-1]) if x in m and x != o[0][-1]]
            bad = [1 for i, j in both if np.isfinite(a[3, j]) and abs(a[3, j] / o[1][3, i] - 1) > 0.02]
            if not both or bad:
                g = bars(t, "5y")
                if g is None:
                    return t, o
                d, a = g
            else:
                keep = [i for i, x in enumerate(o[0]) if x < d[0]]
                d, a = [o[0][i] for i in keep] + d, np.concatenate([o[1][:, keep], a], axis=1)
        ok = np.isfinite(a[3]) & (np.array(d) != (skip if skip is not None else -1))
        return t, ([d[i] for i in np.flatnonzero(ok)], a[:, ok])
    res = {}
    with cf.ThreadPoolExecutor(4) as ex:
        for t, v in ex.map(one, codes):
            if v and len(v[0]) >= 2:
                res[t] = v
    if len(res) < 0.8 * len(codes):
        sys.exit(f"일봉을 {len(res)}/{len(codes)}개만 받음 — 아무것도 안 바꿈")
    days = sorted({x for d, _ in res.values() for x in d})
    cnt = {}
    for d, _ in res.values():
        for x in d[-5:]:
            cnt[x] = cnt.get(x, 0) + 1
    days = [x for x in days if x < days[-5] or cnt.get(x, 0) >= 0.5 * len(res)][-KEEP:]   # 몇 종목만 있는 끝자락 날 빼기
    pos = {x: i for i, x in enumerate(days)}
    tk = list(res)
    P = np.full((5, len(days), len(tk)), np.nan, "f4")
    for j, t in enumerate(tk):
        d, a = res[t]
        w = [(pos[x], i) for i, x in enumerate(d) if x in pos]
        P[:, [x[0] for x in w], j] = a[:, [x[1] for x in w]]
    os.makedirs(CACHE, exist_ok=True)
    np.savez(PANEL + ".tmp.npz", d=np.array(days, "i4"), t=np.array(tk), p=P)
    os.replace(PANEL + ".tmp.npz", PANEL)
    print(f"일봉 {len(tk)}/{len(codes)}종목 · {ymd(days[0])}~{ymd(days[-1])}", flush=True)


def mcaps():
    """시가총액(억달러) — 트레이딩뷰 스캐너 한 번. 못 받으면 지난 값"""
    p = os.path.join(CACHE, "mcap.json")
    old = load(p, {})
    try:
        body = {"columns": ["market_cap_basic"], "range": [0, 9000], "markets": ["america"], "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}}
        q = urllib.request.Request("https://scanner.tradingview.com/america/scan", data=json.dumps(body).encode(), headers={**H, "Content-Type": "application/json"})
        for x in json.loads(urllib.request.urlopen(q, timeout=60).read())["data"]:
            if x["d"][0]:
                old[x["s"].split(":")[1].replace(".", "-")] = round(x["d"][0] / 1e8, 2)
        save(p, old)
    except Exception as e:
        print("  시가총액은 지난 값", e)
    return old


# ---------------------------------------------------------------- 계산 재료
def roll(a, n, mn=None):
    return pd.DataFrame(a).rolling(n, min_periods=mn or n)


class Panel:
    def __init__(s):
        z = np.load(PANEL)
        s.D, s.tk, p = [int(x) for x in z["d"]], [str(x) for x in z["t"]], z["p"].astype("f4")
        s.O, s.H, s.L, s.C, s.V = p
        s.C = pd.DataFrame(s.C).ffill(limit=3).values   # 거래 정지 며칠은 앞 종가
        s.ix = {t: i for i, t in enumerate(s.tk)}
        s.days = [ymd(x) for x in s.D]
        s.nD = len(s.D)
        s.st = np.array([t[0] != "^" for t in s.tk])
        s.A = np.nan_to_num(s.C * s.V) / 1e6                       # 거래대금(백만 달러)
        s.A[:, ~s.st] = 0
        s.M = s.A.sum(1)                                            # 시장 전체
        s.Sh = s.A / s.M[:, None]
        s.Sh60 = roll(s.Sh, 60).mean().shift(1).values
        s.mult = np.where(s.Sh60 > 0, s.Sh / np.where(s.Sh60 > 0, s.Sh60, 1), np.nan)
        s.a20 = roll(s.A, 20, 5).mean().values
        s.ret = np.full_like(s.C, np.nan)
        s.ret[1:] = s.C[1:] / s.C[:-1] - 1
        s.hi250 = roll(np.where(np.isfinite(s.H), s.H, s.C), 250, 60).max().values
        s.lo250 = roll(np.where(np.isfinite(s.L), s.L, s.C), 250, 60).min().values
        s.nh = np.zeros(s.C.shape, bool)
        s.nh[1:] = s.H[1:] >= s.hi250[:-1]                          # 그날 고가가 앞 250일 최고가 이상
        s.nl = np.zeros(s.C.shape, bool)
        s.nl[1:] = s.L[1:] <= s.lo250[:-1]
        s.nh20 = roll(s.nh.astype("f4"), 20, 1).max().values > 0
        s.v20 = roll(s.V, 20, 10).mean().shift(1).values

        s.memo = {}

    def r(s, i, n):
        if (i, n) not in s.memo:   # 같은 날 흐름 60개가 같이 씀
            if len(s.memo) > 40:
                s.memo.clear()
            s.memo[i, n] = s.C[i] / s.C[i - n] - 1 if i >= n else np.full(s.C.shape[1], np.nan)
        return s.memo[i, n]


def mean(x):
    x = x[np.isfinite(x)]
    return float(x.mean()) if len(x) else np.nan


# ---------------------------------------------------------------- 흐름 하나(그날 기준)
def cl(x, lo, hi):
    return max(lo, min(hi, x))


def tstat(P, m, i):
    """흐름 m(종목 번호들)의 i번째 거래일 요약 — 그날까지의 자료만"""
    Q = RULE("us_share")
    m = m[np.isfinite(P.C[i, m]) & np.isfinite(P.C[max(0, i - 5), m])]
    if len(m) < 3:
        return None, m
    g = lambda n: r1(mean(P.r(i, n)[m]) * 100, 2)
    w = P.r(i, 5)[m]
    d = P.ret[i, m]
    win, back = Q["win"], Q["back"]
    now = P.A[i - win + 1:i + 1, m].sum() / P.M[i - win + 1:i + 1].sum()
    then = P.A[i - win - back + 1:i - back + 1, m].sum() / P.M[i - win - back + 1:i - back + 1].sum() if i >= win + back else np.nan
    vx = P.mult[i, m]
    vr = P.V[i, m] / np.where(P.v20[i, m] > 0, P.v20[i, m], np.nan)
    b20 = P.Sh[i - 19:i + 1, m].sum(1).mean() if i >= 40 else np.nan
    return {"n": len(m), "d1": g(1), "w1": g(5), "m1": g(21), "m3": g(63), "m6": g(126),
            "up": int((d > 0).sum()), "upw": int((w > 0).sum()), "nh": int(P.nh[i, m].sum()), "nh20": int(P.nh20[i, m].sum()),
            "hi20": int((P.C[i, m] >= np.nanmax(P.C[max(0, i - 19):i + 1, m], 0) * 0.9999).sum()),   # 종가가 20일 가운데 가장 높은 종목
            "vr": r1(np.nanmedian(vr), 2), "vx": r1(np.nanmedian(vx), 2), "sh": r1(now * 100, 3), "shx": r1(now / then, 2) if then else None,
            "sh1": r1(P.Sh[i, m].sum() / b20, 2) if b20 else None, "amt": r1(P.A[i, m].sum(), 0)}, m


def rs(P, m, i):
    """흐름 안 상대강도 — 최근 60거래일, 흐름 평균과 비교(빠진 날 덜 빠지나 · 오른 날 더 오르나 · 신고가)"""
    Q = RULE("us_rs")
    X = P.ret[i - 59:i + 1, m]
    f = np.nanmean(X, 1)
    dn, up = f < 0, f > 0
    ex = X - f[:, None]
    dv = np.array([np.nanmean(ex[dn, k]) if np.isfinite(ex[dn, k]).sum() >= Q["min_days"] else np.nan for k in range(len(m))]) * 100
    uv = np.array([np.nanmean(ex[up, k]) if np.isfinite(ex[up, k]).sum() >= Q["min_days"] else np.nan for k in range(len(m))]) * 100

    def pct(v):
        x = np.sort(v[np.isfinite(v)])
        return np.array([50 if len(x) < 2 or not np.isfinite(a) else round(100 * (x < a).sum() / (len(x) - 1)) for a in v])
    pd_, pu = pct(dv), pct(uv)
    off = (P.C[i, m] / P.hi250[i, m] - 1) * 100
    hs = np.clip(np.maximum(0, 100 + off * Q["hi_mult"]) + np.where(P.nh20[i, m], Q["hi_nh_bonus"], 0), 0, 100)
    sc = Q["w_down"] * pd_ + Q["w_up"] * pu + Q["w_hi"] * hs
    out = {}
    for k, c in enumerate(m):
        if np.isfinite(dv[k]) and np.isfinite(uv[k]):
            out[int(c)] = {"down": r1(dv[k], 2), "up": r1(uv[k], 2), "pd": int(pd_[k]), "pu": int(pu[k]), "hs": int(round(float(np.nan_to_num(hs[k])))), "sc": int(round(float(np.nan_to_num(sc[k]))))}
    rank = sorted(out, key=lambda c: -out[c]["sc"])
    lm = RULE("us_lead")["min_a20"]
    liq = [c for c in rank if P.a20[i, c] >= lm]
    return out, rank, (liq[:2] + [c for c in rank if c not in liq])[:2], bool(liq)


def score(st, spx_w1):
    """추천 점수 — 가중치·상한은 규칙 파일에만. 항목마다 상한을 둬 하나가 다 먹지 않게"""
    Q = RULE("us_pick")
    v = cl(((st["w1"] or 0) - spx_w1) / Q["w1_cap"], -1, 1) * Q["w1"]
    v += cl((st["d1"] or 0) / Q["d1_cap"], -1, 1) * Q["d1"]
    v += cl(((st["shx"] or 1) - 1) / Q["sh_full"], -0.5, 1) * Q["sh"]
    v += cl(((st["sh1"] or 1) - 1) / Q["vr_full"], -0.5, 1) * Q["vr"]
    v += (st["upw"] / st["n"] - 0.5) * 2 * Q["br"]
    v += cl(st["nh20"] / st["n"] * Q["nh_mult"], 0, 1) * Q["nh"]
    return round(v, 2)


def reason(st, sw1):
    out = [f"1주 {st['w1']:+.1f}% (S&P 500보다 {st['w1'] - sw1:+.1f}%p)"] if st["w1"] is not None else []
    if st["shx"]:
        out.append(f"시장 거래대금 비중 {st['sh']:.2f}% (석 달 전의 {st['shx']:.1f}배)")
    if st["sh1"]:
        out.append(f"오늘 거래대금 비중은 20일 평균의 {st['sh1']:.1f}배")
    out.append(f"1주 상승 {st['upw']}/{st['n']}곳")
    if st["nh20"]:
        out.append(f"최근 20일 안 52주 신고가 {st['nh20']}곳")
    return out


def rankday(P, TH, MEM, i):
    """i번째 거래일의 흐름 순위 — [(흐름 번호, 요약, 종목, 상대강도, 순위, 대장, ok, 점수)]"""
    sw1 = float(P.r(i, 5)[P.ix["^GSPC"]] * 100)
    rows = []
    for k in range(len(TH)):
        st, m = tstat(P, MEM[k], i)
        if not st:
            continue
        R, rank, lead, ok = rs(P, m, i)
        rows.append((k, st, m, R, rank, lead, ok, score(st, sw1)))
    rows.sort(key=lambda x: (not x[6], -x[7]))
    return rows, sw1


# ---------------------------------------------------------------- 시장 체력
def health(P):
    """우리 종목 표(약 1,300곳) 가운데 200일선 위·정배열·신고가 비율 — 한국 화면의 「시장 체력」과 같은 틀"""
    C = np.where(P.st[None, :], P.C, np.nan)
    e = lambda n: pd.DataFrame(C).ewm(span=n, adjust=False, min_periods=n).mean().values
    s = lambda n: roll(C, n).mean().values
    e200, e50 = e(200), e(50)
    a5, a10, a20, a60, a120 = (s(n) for n in (5, 10, 20, 60, 120))
    lng = (a5 > a10) & (a10 > a20) & (a20 > a60) & (a60 > a120)
    sht = (a5 > a10) & (a10 > a20)
    rows = []
    for i in range(max(260, P.nD - 260), P.nD):
        n2, n5, nl = np.isfinite(e200[i]) & np.isfinite(C[i]), np.isfinite(e50[i]) & np.isfinite(C[i]), np.isfinite(a120[i])
        d = P.ret[i][P.st]
        rows.append([P.D[i], int(n2.sum()), r1((C[i] > e200[i])[n2].mean() * 100), r1((C[i] > e50[i])[n5].mean() * 100), r1(lng[i][nl].mean() * 100), r1(sht[i][nl].mean() * 100),
                     int((d > 0).sum()), int((d < 0).sum()), int((P.nh[i] & P.st).sum()), int((P.nl[i] & P.st).sum())])
    Q = RULE("us_trend")

    def sc(j):
        b, it = rows[j], []
        i = P.nD - len(rows) + j
        for t, n, a, b_ in (("^GSPC", "S&P 500", Q["k200"], Q["kslope"]), ("^IXIC", "나스닥", Q["q200"], Q["qslope"])):
            x = pd.Series(P.C[:i + 1, P.ix[t]]).ewm(span=200, adjust=False).mean().values
            it.append([f"{n} 200일선 위", a, a if P.C[i, P.ix[t]] > x[-1] else 0])
            it.append([f"{n} 200일선 오르는 중", b_, b_ if x[-1] > x[-21] else 0])
        it.append([f"200일선 위 종목 {b[2]:.0f}%", Q["a200"], Q["a200"] * cl(b[2] / 100, 0, 1)])
        it.append([f"장기 정배열 종목 {b[4]:.0f}%", Q["al5"], Q["al5"] * cl(b[4] / Q["al5_full"], 0, 1)])
        it.append([f"52주 신고가 {b[8]} · 신저가 {b[9]}", Q["nhl"], Q["nhl"] * (b[8] / (b[8] + b[9]) if b[8] + b[9] else 0.5)])
        return round(sum(x[2] for x in it)), it
    tot, items = sc(len(rows) - 1)
    hist = [[rows[j][0], sc(j)[0]] for j in range(len(rows) - 1, -1, -5)][::-1]
    return {"score": tot, "label": next(t for c, t in Q["cut"] if tot >= c), "items": [[x[0], round(x[2] / x[1] * 100)] for x in items], "hist": hist, "breadth": rows}


# ---------------------------------------------------------------- 초기 흐름
def first(s, gap):
    """앞 gap 거래일 안에 신호가 없던 첫날만"""
    pv = pd.DataFrame(s).shift(1, fill_value=False).rolling(gap, min_periods=1).max().values.astype(bool)
    return s & ~pv


def early(P, TH, MEM, redo_all):
    """거래대금이 오랜만에 처음 터지고 여러 종목이 같이 오른 날.
    등급 s 강(크게 터짐) · w 관찰(작게 터짐), 모양 slow 조금씩 오르다 · low 바닥에서 · late 이미 많이 오른 뒤"""
    Q = RULE("us_early")
    nT = len(TH)
    liq = np.isfinite(P.C) & np.isfinite(P.Sh60) & (P.Sh60 > 0) & (P.a20 >= Q["a20_min"]) & (P.C >= Q["px_min"])
    B1 = (P.mult >= Q["st_mult"]) & (P.ret >= Q["st_ret"]) & liq
    B2 = (P.mult >= Q["st_mult_w"]) & (P.ret >= Q["st_ret_w"]) & liq
    pre = np.full_like(P.C, np.nan)
    pre[61:] = P.C[60:-1] / P.C[:-61] - 1                 # 터지기 전날까지 60일
    r60 = np.full_like(P.C, np.nan)
    r60[60:] = P.C[60:] / P.C[:-60] - 1
    spx = P.ix["^GSPC"]
    col = lambda f: np.stack([f(m) for m in MEM], 1)
    n = col(lambda m: liq[:, m].sum(1))
    n1, n2 = col(lambda m: B1[:, m].sum(1)), col(lambda m: B2[:, m].sum(1))
    tv = col(lambda m: np.where(liq[:, m], P.Sh[:, m], 0).sum(1))
    tb = tv / col(lambda m: np.where(liq[:, m], P.Sh60[:, m], 0).sum(1))
    tr = col(lambda m: np.nanmean(np.where(liq[:, m], P.ret[:, m], np.nan), 1))
    tx = tr - np.nan_to_num(P.ret[:, spx])[:, None]
    r0 = col(lambda m: np.nanmedian(np.where(liq[:, m], pre[:, m], np.nan), 1))
    need = np.maximum(Q["n_min"], np.ceil(Q["n_frac"] * n))
    strong = (tb >= Q["th_mult"]) & (n1 >= need) & (tx >= Q["th_ex"]) & (n >= Q["mem_min"])
    weak = strong | ((tb >= Q["th_mult_w"]) & (n2 >= need) & (tx >= Q["th_ex_w"]) & (n >= Q["mem_min"]))
    strong[:125], weak[:125] = False, False
    S = first(strong, Q["gap"])
    W = first(weak, Q["gap"]) & ~S
    sig = S | W
    ty = np.where(r0 >= Q["late"], "late", np.where(r0 < 0, "low", "slow"))
    F = np.cumprod(1 + np.nan_to_num(tr), 0)              # 흐름 지수(동일가중)
    last = P.nD - 1

    def aft(cs, i):
        if i == last or not len(cs):
            return None, None
        x = mean(P.C[last, cs] / P.C[i, cs] - 1) * 100
        return r1(x), r1(x - (P.C[last, spx] / P.C[i, spx] - 1) * 100)

    def entry(k, i):
        m = MEM[k][liq[i, MEM[k]]]
        b = (B1 if S[i, k] else B2)[i]
        ld = sorted([c for c in m if b[c]] or list(m), key=lambda c: -P.A[i, c])[:2]
        rows = [{"c": P.tk[c], "d1": r1(P.ret[i, c] * 100, 2), "amt": r1(P.A[i, c], 1), "x": r1(P.mult[i, c]), "r60": r1(r60[i, c] * 100),
                 "off": r1((P.C[i, c] / P.hi250[i, c] - 1) * 100), "b": int(b[c]), "ld": ld.index(c) + 1 if c in ld else 0} for c in m]
        rows.sort(key=lambda r: (r["ld"] or 9, -r["b"], -(r["amt"] or 0)))
        pv = [j for j in range(max(0, i - Q["prev_back"]), i) if sig[j, k]]
        return {"id": TH[k]["id"], "n": TH[k]["name"], "g": "s" if S[i, k] else "w", "ty": str(ty[i, k]), "tb": r1(tb[i, k]), "amt": r1(P.A[i, m].sum(), 0),
                "d1": r1(tr[i, k] * 100, 2), "x1": r1(tx[i, k] * 100, 2), "r0": r1(r0[i, k] * 100), "nb": int((n1 if S[i, k] else n2)[i, k]), "nm": int(n[i, k]),
                "prev": {"d": P.days[pv[-1]], "g": "s" if S[pv[-1], k] else "w"} if pv else None, "mem": rows}
    old = {} if redo_all else load(os.path.join(OUT, "early.json"), {}).get("days", {})
    ids = {t["id"] for t in TH}
    out = {}
    for i in range(P.nD - Q["days"], P.nD):
        d = P.days[i]
        if d in old and i < P.nD - Q["freeze"]:
            out[d] = [e for e in old[d] if e["id"] in ids]
        else:
            out[d] = sorted((entry(k, i) for k in range(nT) if sig[i, k]), key=lambda e: (e["g"] != "s", -(e["tb"] or 0)))
        for e in out[d]:
            cs = [P.ix[r["c"]] for r in e["mem"] if r["c"] in P.ix]
            e["aft"], e["xaft"] = aft(cs, i)
            e["laft"] = aft([P.ix[r["c"]] for r in e["mem"] if r["ld"] and r["c"] in P.ix], i)[0]
            for r in e["mem"]:
                r["aft"] = aft([P.ix[r["c"]]], i)[0] if r["c"] in P.ix else None
    # 과거 성과 — 신호 다음 날 시가에 흐름 전체를 똑같이 담았다고 치고, S&P 500 대비. 평소 = 같은 흐름을 아무 날이나 담았을 때
    half = np.array([d < "20250101" for d in P.days])
    O1 = np.vstack([P.O[1:], np.full((1, P.O.shape[1]), np.nan)])
    perf = {"from": P.days[125], "cut": "20250101", "rows": []}
    for h, hn in ((5, "1주"), (21, "1개월"), (63, "3개월")):
        r = np.full_like(P.C, np.nan)
        r[:-h] = P.C[h:] / O1[:-h] - 1
        X = col(lambda m: np.nanmean(np.where(liq[:, m], r[:, m], np.nan), 1))
        E = X - r[:, spx][:, None]
        for per, mk in (("in", half), ("out", ~half)):
            base = np.nanmean(np.where(mk[:, None] & (np.arange(P.nD) >= 125)[:, None], E, np.nan), 0)
            for g, sel in (("all", sig), ("s", S), ("w", W), ("slow", sig & (ty == "slow")), ("low", sig & (ty == "low")), ("late", sig & (ty == "late"))):
                ii, kk = np.nonzero(sel & mk[:, None] & np.isfinite(E))
                if len(ii):
                    x = E[ii, kk] * 100
                    perf["rows"].append({"h": hn, "p": per, "g": g, "n": len(ii), "avg": r1(x.mean()), "med": r1(np.median(x)), "win": r1((x > 0).mean() * 100, 0),
                                         "base": r1(base[kk].mean() * 100), "abs": r1(X[ii, kk].mean() * 100)})
    # 지난 5년 가장 크게 오른 구간을 언제 잡았나 — 바닥에서 고점까지(중간에 crash 넘게 빠지면 끊음)
    big = []
    for k in range(nT):
        f, best, lo = F[125:, k], (0, 0, 0), 0
        hi = 0
        for j in range(1, len(f)):
            if f[j] > f[hi]:
                hi = j
            if f[j] < f[hi] * (1 - Q["crash"]):
                lo = hi = j
            if f[j] < f[lo]:
                lo = hi = j
            if f[hi] / f[lo] - 1 > best[0]:
                best = (f[hi] / f[lo] - 1, lo, hi)
        g, a, b = best[0], best[1] + 125, best[2] + 125
        hit = [i for i in range(a, b) if sig[i, k]]
        if g > 0:
            i = hit[0] if hit else None
            big.append({"id": TH[k]["id"], "n": TH[k]["name"], "a": P.days[a], "b": P.days[b], "g": r1(g * 100, 0), "sig": P.days[i] if hit else None,
                        "gr": ("s" if S[i, k] else "w") if hit else None, "ty": str(ty[i, k]) if hit else None,
                        "bef": r1((F[i, k] / F[a, k] - 1) * 100, 0) if hit else None, "left": r1((F[b, k] / F[i, k] - 1) * 100, 0) if hit else None,
                        "part": r1((np.log(F[i, k] / F[a, k]) / np.log(F[b, k] / F[a, k])) * 100, 0) if hit else None})
    big.sort(key=lambda x: -x["g"])
    return {"v": 1, "days": out, "perf": perf, "big": big}


# ---------------------------------------------------------------- 날짜별 상위 6 · 이유 글 색인
def runs(dd):
    """흐름마다 상위 6 등장 횟수 — nth = 이번 흐름에서 몇 번째, st = 처음 든 날"""
    ks = sorted(dd)
    pos, R = {k: i for i, k in enumerate(ks)}, {}
    for k in ks:
        for t in dd[k]["top"]:
            L = R.get(t["id"])
            a = (k, L[1] + 1, L[2]) if L and pos[k] - pos[L[0]] <= GAP else (k, 1, k)
            R[t["id"]] = a
            t["nth"], t["st"] = a[1], a[2]
    return ks


def index_notes(dj):
    for d, e in dj["days"].items():
        n = load(os.path.join(OUT, "notes", d + ".json"), None)
        e.pop("head", None)
        e["arts"] = {}
        if n:
            e["head"] = n.get("headline", "")
            e["arts"] = {t["id"]: [t.get("kind", "first"), (t.get("story") or {}).get("title", "")] for t in n.get("themes", []) if t.get("story")}
    save(os.path.join(OUT, "days.json"), dj)


# ---------------------------------------------------------------- 메인
def main():
    t0 = time.time()
    cfg = load(CFG, {})
    TH, NM = cfg["themes"], cfg.get("names", {})
    AL = {x["tk"]: x for x in load(ALL, {}).get("stocks", [])}
    codes = sorted({c for t in TH for g in t["chain"] for c in g["codes"]})
    univ = [x[0] for x in IDX] + sorted(set(codes) | (set(AL) - set(cfg.get("skip", []))))
    if "--calc" not in sys.argv:
        update(univ)
    P = Panel()
    last = P.nD - 1
    mc = mcaps() if "--calc" not in sys.argv else load(os.path.join(CACHE, "mcap.json"), {})
    MEM = [np.array([P.ix[c] for g in t["chain"] for c in g["codes"] if c in P.ix], int) for t in TH]
    print(f"계산 준비 {time.time() - t0:.0f}초", flush=True)

    rows, sw1 = rankday(P, TH, MEM, last)
    themes, seen = [], set()
    F_ = lambda m, a: np.cumprod(1 + np.nan_to_num(np.nanmean(P.ret[a:][:, m], 1)))
    N = 130
    ax = P.D[-N:]
    spx, ndq = P.C[-N:, P.ix["^GSPC"]], P.C[-N:, P.ix["^IXIC"]]
    for rk, (k, st, m, R, rank, lead, ok, sc) in enumerate(rows):
        t = TH[k]
        f = F_(m, P.nD - N)
        f = f / f[0] * 100
        have = {P.tk[c] for c in m}
        ch = []
        for g in t["chain"]:
            cs = [c for c in g["codes"] if c in have]
            if cs:
                j = [P.ix[c] for c in cs]
                ch.append({"name": g["name"], "codes": cs, **{q: r1(mean(P.r(last, z)[j]) * 100, 2) for q, z in (("d1", 1), ("w1", 5), ("m1", 21))}})
        themes.append({"id": t["id"], "name": t["name"], "desc": t["desc"], "color": t["color"], "rk": rk + 1, "ok": ok, "st": st, "chain": ch,
                       "lead": [P.tk[c] for c in lead], "rank": [P.tk[c] for c in rank], "reason": reason(st, sw1), "idx": [r1(x, 1) for x in f[-61:] / f[-61] * 100]})
        # 거래대금 비중 — 5일 평균(%)
        s5 = roll(P.Sh[:, m].sum(1)[:, None], 5).mean().values[-N:, 0] * 100
        save(os.path.join(OUT, "t", t["id"] + ".json"),
             {"id": t["id"], "asof": P.days[last], "d": ax, "idx": [r1(x, 1) for x in f], "spx": [r1(x / spx[0] * 100, 1) for x in spx], "ndq": [r1(x / ndq[0] * 100, 1) for x in ndq],
              "sh": [r1(x, 3) for x in s5], "px": {P.tk[c]: [r1(x, 2 if x >= 1 else 4) for x in P.C[-N:, c]] for c in m}, "rs": {P.tk[c]: R[c] for c in R}})
        seen |= set(int(c) for c in m)
    for p in os.listdir(os.path.join(OUT, "t")):
        if p[:-5] not in {t["id"] for t in themes}:
            os.remove(os.path.join(OUT, "t", p))

    y0 = max(i for i in range(P.nD) if P.days[i] < P.days[last][:4] + "0101")
    S = {}
    for c in sorted(seen):
        t = P.tk[c]
        a = AL.get(t) or {}
        nh = np.flatnonzero(P.nh[max(0, last - 19):last + 1, c])
        S[t] = {"n": NM.get(t) or a.get("name") or t, "c": r1(P.C[last, c], 2 if P.C[last, c] >= 1 else 4), **{q: r1((P.C[last, c] / P.C[last - z, c] - 1) * 100, 2) for q, z in (("d1", 1), ("w1", 5), ("m1", 21), ("m3", 63))},
                "ytd": r1((P.C[last, c] / P.C[y0, c] - 1) * 100), "off": r1((P.C[last, c] / P.hi250[last, c] - 1) * 100), "nh": bool(P.nh[last, c]),
                "nhd": int(min(last, 19) - nh[-1]) if len(nh) else None, "vr": r1(P.V[last, c] / P.v20[last, c], 2) if P.v20[last, c] else None, "vx": r1(P.mult[last, c], 2),
                "amt": r1(P.A[last, c], 1), "a20": r1(P.a20[last, c], 1), "mc": mc.get(t) or a.get("mcap"), "co": 1 if t in AL else 0}
    picks = [x["id"] for x in themes if x["ok"]][:3]

    # 날짜별 상위 6 — 지난날은 얼려 두고 최근 며칠만 다시
    redo_all = "--all" in sys.argv
    Q = RULE("us_early")
    dj = {"days": {}} if redo_all else load(os.path.join(OUT, "days.json"), {"days": {}})
    ids = {t["id"]: t for t in TH}
    for i in range(P.nD - Q["days"], P.nD):
        d = P.days[i]
        if d in dj["days"] and i < P.nD - Q["freeze"]:
            continue
        rr = rows if i == last else rankday(P, TH, MEM, i)[0]
        dj["days"][d] = {"top": [{"id": TH[x[0]]["id"], "d1": x[1]["d1"], "w1": x[1]["w1"], "lead": [P.tk[c] for c in x[5]]} for x in rr[:6]],
                         "spx": r1(P.ret[i, P.ix["^GSPC"]] * 100, 2), "ndq": r1(P.ret[i, P.ix["^IXIC"]] * 100, 2)}
    dj["days"] = dict(sorted(dj["days"].items())[-250:])
    for e in dj["days"].values():
        e["top"] = [t for t in e["top"] if t["id"] in ids]
    runs(dj["days"])
    index_notes(dj)

    E = early(P, TH, MEM, redo_all)
    now = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    save(os.path.join(OUT, "early.json"), {"updated": now, "asof": P.days[last], "names": {r["c"]: S[r["c"]]["n"] for v in E["days"].values() for e in v for r in e["mem"] if r["c"] in S}, **E})

    # 지금 막 시작된 흐름 — 최근 new_days 거래일 신호
    new = []
    for d in P.days[-Q["new_days"]:][::-1]:
        for e in E["days"].get(d, []):
            if not any(x["id"] == e["id"] for x in new):
                new.append({k: e[k] for k in ("id", "g", "ty", "tb", "d1", "x1", "r0", "nb", "nm", "aft", "xaft")} | {"d": d, "ld": [r["c"] for r in e["mem"] if r["ld"]]})
    mk = {}
    for t, n in IDX:
        x = P.C[:, P.ix[t]]
        mk[t[1:]] = {"n": n, "c": r1(x[-1], 2), "d1": r1((x[-1] / x[-2] - 1) * 100, 2), "w1": r1((x[-1] / x[-6] - 1) * 100, 2), "m1": r1((x[-1] / x[-22] - 1) * 100, 2),
                     "m3": r1((x[-1] / x[-64] - 1) * 100, 2), "idx": [r1(v, 2) for v in x[-61:]]}
    save(os.path.join(OUT, "index.json"),
         {"updated": now, "asof": P.days[last], "thin": r1(P.M[last] / P.M[-21:-1].mean() * 100, 0), "univ": int(P.st.sum()), "d": P.D[-61:], "market": mk, "health": health(P), "picks": picks, "new": new, "themes": themes, "stocks": S})
    g = [(x["d"], x["g"], x["ty"], x["id"]) for x in new]
    print(f"끝: 기준 {P.days[last]} · 흐름 {len(themes)} · 종목 {len(S)} · 추천 {picks} · 최근 초기 {g} · {time.time() - t0:.0f}초")


# ---------------------------------------------------------------- 이유 글
def plan(back=5):
    """써야 할 글 — 최근 back 거래일 상위 6 가운데 글이 없는 것. first = 이번 흐름 첫날(긴 글), stay = 그 뒤(짧은 글)"""
    dj = load(os.path.join(OUT, "days.json"), {"days": {}})
    index_notes(dj)
    nm = {t["id"]: t["name"] for t in load(CFG, {})["themes"]}
    ks = sorted(dj["days"])[-back:]
    out = []
    for k in ks:
        for j, t in enumerate(dj["days"][k]["top"]):
            if t["id"] not in dj["days"][k]["arts"]:
                # 창 안에서 처음 쓰는 글이면 긴 글(처음 든 날 글이 없으면 짧은 글이 기댈 데가 없음)
                had = any(t["id"] in dj["days"][x]["arts"] or any(o["date"] == x and o["id"] == t["id"] for o in out) for x in dj["days"] if t["st"] <= x < k)
                out.append({"date": k, "id": t["id"], "name": nm[t["id"]], "rank": j + 1, "kind": "stay" if had else "first", "nth": t["nth"], "since": t["st"]})
    print(json.dumps(out, ensure_ascii=False, indent=1))


def brief(day):
    """그날 글 재료 — 상위 6 흐름의 종목별 그날 등락·거래량(그날까지의 자료만)"""
    dj = load(os.path.join(OUT, "days.json"), {"days": {}})
    cfg = load(CFG, {})
    T = {t["id"]: t for t in cfg["themes"]}
    AL = {x["tk"]: x["name"] for x in load(ALL, {}).get("stocks", [])}
    P = Panel()
    i = P.days.index(day)
    out = {"date": day, "sp500": dj["days"][day]["spx"], "nasdaq": dj["days"][day]["ndq"], "top": []}
    for j, t in enumerate(dj["days"][day]["top"]):
        x = T[t["id"]]
        cs = []
        for g in x["chain"]:
            for c in g["codes"]:
                if c in P.ix and np.isfinite(P.ret[i, P.ix[c]]):
                    k = P.ix[c]
                    cs.append({"c": c, "n": cfg["names"].get(c) or AL.get(c) or c, "g": g["name"], "d1": r1(P.ret[i, k] * 100, 2), "w1": r1((P.C[i, k] / P.C[i - 5, k] - 1) * 100), "vr": r1(P.V[i, k] / P.v20[i, k]), "amt": r1(P.A[i, k], 0), "nh": int(P.nh[i, k])})
        cs.sort(key=lambda r: -r["d1"])
        out["top"].append({"rank": j + 1, **{k: t[k] for k in ("id", "d1", "w1", "nth", "st", "lead")}, "name": x["name"], "kw": x["kw"], "stocks": cs})
    print(json.dumps(out, ensure_ascii=False, indent=None if "-1" in sys.argv else 1))


def check(day):
    """쓴 글 점검 — 티커·흐름 id·링크 모양·금지어·굵게 짝. 문제를 적고 숫자(순위·등락)는 달력 값으로 맞춤"""
    p = os.path.join(OUT, "notes", day + ".json")
    n = load(p, None)
    if not n:
        sys.exit("글 없음 " + p)
    dj = load(os.path.join(OUT, "days.json"), {"days": {}})
    top = {t["id"]: (j + 1, t) for j, t in enumerate(dj["days"][day]["top"])}
    known = {c for t in load(CFG, {})["themes"] for g in t["chain"] for c in g["codes"]} | {x["tk"] for x in load(ALL, {}).get("stocks", [])}
    bad = []
    for t in n["themes"]:
        if t["id"] not in top:
            bad.append(f"{t['id']}: 그날 상위 6이 아님")
            continue
        t["rank"], t["d1"], t["w1"], t["nth"] = top[t["id"]][0], top[t["id"]][1]["d1"], top[t["id"]][1]["w1"], top[t["id"]][1]["nth"]
        bad += [f"{t['id']}: 모르는 티커 {s['code']}" for s in t.get("stocks", []) if s["code"] not in known]
        for a in t.get("src", []):
            if not re.match(r"https?://[^\s\"'<>]+$", a.get("u") or ""):
                bad.append(f"{t['id']}: 링크 모양 {a.get('u')}")
        s = t.get("story") or {}
        txt = [s.get("lead", "")] + [x for q in s.get("sections", []) for x in q["p"]]
        for x in txt:
            if x.count("**") % 2:
                bad.append(f"{t['id']}: 굵게 표시 짝 안 맞음 「{x[:20]}」")
            for w in ("테마", "목표주가", "손절", "매수", "매도"):
                if w in x:
                    bad.append(f"{t['id']}: 쓰지 않는 말 {w} 「{x[max(0, x.index(w) - 12):x.index(w) + 12]}」")
        if not s.get("title"):
            bad.append(f"{t['id']}: 제목 없음")
    n["themes"].sort(key=lambda t: t.get("rank", 99))
    miss = [k for k in top if k not in {t["id"] for t in n["themes"]}]
    save(p, n, pretty=True)
    index_notes(dj)
    print(day, "글", len(n["themes"]), "빠진 흐름", miss or "없음", "문제", bad or "없음")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x[0] != "-"]
    if not a:
        main()
    elif a[0] == "plan":
        plan(int(a[1]) if len(a) > 1 else 5)
    elif a[0] == "brief":
        brief(a[1])
    elif a[0] == "check":
        for x in a[1:]:
            check(x)
    elif a[0] == "notes":
        index_notes(load(os.path.join(OUT, "days.json"), {"days": {}}))
