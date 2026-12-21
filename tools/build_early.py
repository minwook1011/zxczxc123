# -*- coding: utf-8 -*-
"""트레이딩 「초기 상승」 달력(2026-12-21 사용자).

  사용자: 「첫 봉을 잡자는 게 아니야. 거래대금이 슬금슬금 올라오고, 주가도 약간 우상향을 그리고,
          뉴스 수가 올라오면서 테마도 좋은 애를 찾자. 바닥에서의 주가 상승률도 어느 정도 봐야. 잡주는 뺄 거야」
  날마다 전 종목(보통주)에서 위 모양에 든 종목을 골라 날짜별로 쌓는다. 고르는 기준·순서 매기는 가중치는
  tools/private/rules.json 의 "early"(공개 저장소에 안 올림). 사이트에는 종목·숫자만, 기준은 안 올린다.

  입력  tools/trade_cache/px/<코드>.json  — build_kr_all 의 일봉 캐시(개발 때는 환경변수 TRADE_PX)
        docs/data/kr/all/index.json        — 종목 이름·시장·업종·시가총액
        docs/data/kr/trade/index.json      — 트레이딩 테마(종목에 테마 이름 붙이기)
  뉴스  네이버 종목 뉴스 — tools/trade_cache/news_cnt/<코드>.json 에 날짜별 건수를 쌓고 다음부터 새 것만 받음
  출력  docs/data/kr/trade/early/index.json  {updated, asof, days: {YYYYMMDD: [종목…]}}  (순서 = 순위)

  python -X utf8 tools/build_early.py      매일 — 최근 거래일들을 다시 계산(상태를 안 들고 있어 몇 번 돌려도 같음)
  예약: tools/kr_trade.bat 안, build_kr_all 뒤
"""
import concurrent.futures as cf
import datetime as dt
import glob
import json
import os
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rules import R as RULE  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PXD = os.environ.get("TRADE_PX") or os.path.join(ROOT, "tools", "trade_cache", "px")
NCD = os.path.join(ROOT, "tools", "trade_cache", "news_cnt")
OUT = os.path.join(ROOT, "docs", "data", "kr", "trade", "early")
KST = dt.timezone(dt.timedelta(hours=9))
H = {"User-Agent": "Mozilla/5.0", "Referer": "https://m.stock.naver.com/"}


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def save(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, separators=(",", ":"))


def r1(v, n=1):
    return None if v is None or not np.isfinite(v) else round(float(v), n)


# ---------------------------------------------------------------- 일봉
def panel(codes, n=420):
    fr = {}
    for c in codes:
        o = load(os.path.join(PXD, c + ".json"), None)
        rows = (o.get("rows") if isinstance(o, dict) else o) or []
        if len(rows) < 130:
            continue
        fr[c] = pd.DataFrame(rows[-n:], columns=["d", "o", "h", "l", "c", "v"]).set_index("d")
    P = {k: pd.DataFrame({c: f[k] for c, f in fr.items()}).sort_index() for k in "hlcv"}
    keep = P["c"].notna().sum(axis=1) >= len(fr) * 0.5   # 몇 종목만 있는 날(옛 캐시 끝자락) 빼기
    return {k: v.loc[keep] for k, v in P.items()}


# ---------------------------------------------------------------- 뉴스 건수(종목별 캐시)
def news_counts(code, since):
    """날짜(YYYYMMDD) → 기사 수. 캐시에 있는 마지막 날 이후만 새로 받음. first = 받은 범위의 첫날"""
    Q = RULE("early")
    p = os.path.join(NCD, code + ".json")
    cch = load(p, {"cnt": {}, "first": None, "ids": []})
    have_last = max(cch["cnt"]) if cch["cnt"] else None
    stop = have_last or since
    seen = set(cch.get("ids", []))
    new, oldest = {}, None
    for pg in range(1, Q["news_pages"] + 1):
        try:
            d = json.loads(urllib.request.urlopen(urllib.request.Request(
                f"https://m.stock.naver.com/api/news/stock/{code}?pageSize=50&page={pg}", headers=H), timeout=20).read())
        except Exception:
            break
        its = [it for g in d for it in g.get("items", [])]
        if not its:
            break
        for it in its:
            k = f"{it.get('officeId')}-{it.get('articleId')}"
            ds = (it.get("datetime") or "")[:8]
            if not ds:
                continue
            oldest = ds if oldest is None or ds < oldest else oldest
            if k in seen or ds < stop:
                continue
            seen.add(k)
            new[ds] = new.get(ds, 0) + 1
        if oldest and oldest < stop:
            break
    for ds, n in new.items():
        cch["cnt"][ds] = cch["cnt"].get(ds, 0) + n
    if not have_last:
        cch["first"] = max(oldest or since, since)
    cut = (dt.datetime.now(KST) - dt.timedelta(days=400)).strftime("%Y%m%d")
    cch["cnt"] = {k: v for k, v in cch["cnt"].items() if k >= cut}
    cch["ids"] = sorted(seen)[-3000:]   # 겹치는 날 중복 세지 않게 최근 기사 id 만 남김
    save(p, cch)
    return cch


# ---------------------------------------------------------------- 고르기
def main():
    t0 = time.time()
    Q = RULE("early")
    AL = load(os.path.join(ROOT, "docs", "data", "kr", "all", "index.json"), {}).get("items", {})
    if not AL:
        print("전 종목 index.json 없음"); return
    P = panel(sorted(AL))
    C, Hh, L, V = P["c"], P["h"], P["l"], P["v"]
    idx = C.index
    A = C * V / 1e8
    mc_now = pd.Series({c: AL[c].get("mc") or np.nan for c in C.columns})
    MC = C / C.ffill().iloc[-1] * mc_now
    ret = C.pct_change(fill_method=None)
    a20, a60, a120 = (A.rolling(n, min_periods=int(n * 0.8)).mean() for n in (20, 60, 120))
    e20, e60 = C.ewm(span=20, adjust=False).mean(), C.ewm(span=60, adjust=False).mean()
    r60 = C / C.shift(60) - 1
    hi250 = Hh.rolling(250, min_periods=120).max()
    near = C / hi250 - 1
    fb120 = C / L.rolling(120, min_periods=100).min() - 1
    U = (MC >= Q["mc_min"]) & (a20 >= Q["a20_min"]) & (C >= Q["px_min"])
    MA = A.where(U).sum(axis=1)
    sh = a20.div(MA.rolling(20).mean(), axis=0)
    shx = sh / sh.shift(60)
    lo, hi = Q["r60"]
    ST = U & (a20 > a60) & (a60 > a120) & (r60 >= lo) & (r60 <= hi) & (C > e60) & (e20 > e60) \
        & (ret.rolling(20).max() < Q["maxup20"]) & (ret.rolling(60).max() < Q["maxup60"]) & (near >= Q["near_hi"])
    ST = ST.fillna(False).astype(bool)
    days = list(idx[-Q["days"]:])
    # 연속 며칠째
    a = ST.values.astype(int)
    rr = np.zeros_like(a)
    for i in range(len(a)):
        rr[i] = (rr[i - 1] + 1) * a[i] if i else a[i]
    run = pd.DataFrame(rr, index=ST.index, columns=ST.columns)

    # 뉴스 — 기간 안 한 번이라도 든 종목만
    codes = sorted({c for d in days for c in ST.columns[ST.loc[d].values]})
    since = (dt.datetime.strptime(idx[-1], "%Y%m%d") - dt.timedelta(days=Q["news_back"])).strftime("%Y%m%d")   # 오늘 기준 뉴스 범위(지난날은 캐시가 쌓인 만큼)
    NC = {}
    with cf.ThreadPoolExecutor(8) as ex:
        for c, o in zip(codes, ex.map(lambda c: news_counts(c, since), codes)):
            NC[c] = o
    pos = {d: i for i, d in enumerate(idx)}

    def news(c, d):
        """(최근 20거래일 기사 수, 그 앞 news_prev 거래일 대비 배수). 네이버 종목 뉴스는 종목마다 한두 달 치만 주므로
        캐시가 쌓이기 전 날짜는 None — 20일치가 있으면 건수만, 앞 구간까지 있으면 배수까지"""
        o = NC.get(c)
        if not o or not o.get("first"):
            return None, None
        i, nb = pos[d], 20 + Q["news_prev"]
        if i < 20 or o["first"] > idx[i - 19]:
            return None, None
        byd = {}
        for ds, n in o["cnt"].items():   # 휴일 기사 → 다음 거래일
            j = idx.searchsorted(ds)
            if j < len(idx) and idx[j] <= d:
                byd[idx[j]] = byd.get(idx[j], 0) + n
        n20 = sum(byd.get(x, 0) for x in idx[i - 19:i + 1])
        if i < nb or o["first"] > idx[i - nb + 1]:
            return n20, None
        npv = sum(byd.get(x, 0) for x in idx[i - nb + 1:i - 19])
        return n20, (n20 / 20) / (npv / Q["news_prev"] + 0.05)

    def clip(x, a, b):
        return max(a, min(b, x))
    TH = {}
    for t in load(os.path.join(ROOT, "docs", "data", "kr", "trade", "index.json"), {}).get("themes", []):
        for g in t.get("chain", []):
            for c in g.get("codes", []):
                TH.setdefault(c, [])
                if t["name"] not in TH[c]:
                    TH[c].append(t["name"])
    last = idx[-1]
    W = Q["w"]
    out = {}
    for d in days:
        rows = []
        for c in ST.columns[ST.loc[d].values]:
            n20, nr = news(c, d)
            ax = a20.at[d, c] / a120.at[d, c] if a120.at[d, c] else None
            sx = shx.at[d, c]
            v = 0.0
            if nr is not None and n20 >= Q["news_min20"]:
                v += clip((nr - 1) / Q["news_full"], 0, 1) * W["news"]
            if sx is not None and np.isfinite(sx):
                v += clip((sx - 1) / Q["share_full"], 0, 1) * W["share"]
            v += clip(1 + near.at[d, c] / abs(Q["near_hi"]), 0, 1) * W["hi"]
            if ax:
                v += clip((ax - 1) / Q["vol_full"], 0, 1) * W["vol"]
            k = int(run.at[d, c])
            j = pos[d]
            o = AL.get(c, {})
            rows.append((v, {
                "c": c, "n": o.get("n", c), "m": o.get("m"), "s": o.get("s"), "th": TH.get(c, [])[:3],
                "age": k, "since": idx[j - k + 1], "px": r1(C.at[d, c], 0), "d1": r1(ret.at[d, c] * 100, 2),
                "r60": r1(r60.at[d, c] * 100), "fb": r1(fb120.at[d, c] * 100), "off": r1(near.at[d, c] * 100),
                "a20": r1(a20.at[d, c]), "ax": r1(ax, 2) if ax else None, "shx": r1(sx, 2), "mc": r1(MC.at[d, c], 0),
                "n20": n20, "nr": r1(nr, 2) if nr is not None else None,
                "aft": r1((C.at[last, c] / C.at[d, c] - 1) * 100) if d != last and np.isfinite(C.at[last, c]) else None}))
        rows.sort(key=lambda x: -x[0])
        out[d] = [r for _, r in rows]
    now = dt.datetime.now(KST)
    save(os.path.join(OUT, "index.json"), {"updated": now.strftime("%Y-%m-%d %H:%M"), "asof": last, "days": out})
    nd = sum(1 for d in days if out[d])
    print(f"초기 상승: {len(days)}거래일 중 {nd}일 · 오늘 {len(out[last])}곳 {[r['n'] for r in out[last]][:8]} · 뉴스 {len(codes)}곳 · {time.time() - t0:.0f}초")


if __name__ == "__main__":
    main()
