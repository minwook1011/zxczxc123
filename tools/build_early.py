# -*- coding: utf-8 -*-
"""트레이딩 「초기 상승」 달력 — 테마 단위(2026-12-22 사용자).

  사용자: 「초기 상승도 테마로 해야. 거래대금이 처음 빡 뜬 시기를 잡아야 진짜 초기 상승. 섹터 안 기업들을 보면서
          진짜 올라오나 보자(바텀업이 아니니까). 슬금슬금 오르다 터진 것과 바닥에서 터진 것 둘 다」
  네이버 테마 전체에서 「테마 거래대금이 오랜만에 처음 터지고 여러 종목이 같이 터진 날」을 잡고, 그 전에 얼마나
  올라 있었는지로 등급(강·승격·중·관찰)을 붙인다. 문턱은 tools/private/rules.json 의 "early"(공개 저장소에 안 올림).
  (2026-12-21 의 종목 단위 「슬금슬금」 달력은 이걸로 바뀜)

  입력  tools/trade_cache/px/<코드>.json  — build_kr_all 의 일봉 캐시(개발 때는 환경변수 TRADE_PX)
        docs/data/kr/all/index.json        — 종목 이름·시장·업종·시가총액
        네이버 테마 목록·구성 종목           — tools/trade_cache/nthemes.json 에 하루 한 번 받음
  뉴스  네이버 종목 뉴스 — tools/trade_cache/news_cnt/<코드>.json 에 날짜별 건수를 쌓고 다음부터 새 것만 받음
  출력  docs/data/kr/trade/early/index.json  {v:2, updated, asof, days: {YYYYMMDD: [테마…]}}  (순서 = 순위)
        지난날 기록은 얼려 둔다(최근 freeze 거래일만 다시 계산) — 네이버가 테마 구성을 나중에 바꿔도 옛 기록이 안 바뀌게.
        얼린 날은 「그날 뒤」 수익률만 새로.

  python -X utf8 tools/build_early.py [--all]     --all = 얼린 기록 무시하고 전부 다시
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


# ---------------------------------------------------------------- 네이버 테마(하루 한 번)
def themes():
    p = os.path.join(ROOT, "tools", "trade_cache", "nthemes.json")
    today = dt.datetime.now(KST).strftime("%Y%m%d")
    old = load(p, {})
    if old.get("d") == today and old.get("t"):
        return old["t"]
    base = "https://m.stock.naver.com/api/stocks/theme"

    def get(u):
        for k in range(3):
            try:
                return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20).read())
            except Exception:
                time.sleep(1 + k)
        return None

    def members(t):
        cs, pg = [], 1
        while True:
            x = get(f"{base}/{t['no']}?page={pg}&pageSize=100")
            if x is None:
                return None
            got = [z["itemCode"] for z in x.get("stocks") or []]
            cs += got
            if not got or len(cs) >= x.get("totalCount", 0):
                return cs
            pg += 1
    ls, pg = [], 1
    while True:
        x = get(f"{base}?page={pg}&pageSize=100")
        if x is None:
            break
        ls += x.get("groups") or []
        if not x.get("groups") or len(ls) >= x.get("totalCount", 0):
            break
        pg += 1
    out = {}
    with cf.ThreadPoolExecutor(4) as ex:
        for t, cs in zip(ls, ex.map(members, ls)):
            no = str(t["no"])
            if cs is None:                                   # 못 받은 테마는 어제 구성
                cs = (old.get("t", {}).get(no) or {}).get("c")
            if cs:
                out[no] = {"n": t["name"].strip(), "c": cs}
    if len(out) < 0.8 * len(old.get("t") or {}) or not out:   # 거의 못 받았으면 옛 것 그대로
        print(f"테마 목록 {len(out)}개뿐 — 지난 것 사용")
        return old.get("t") or out
    save(p, {"d": today, "t": out})
    return out


def first(s, gap):
    """앞 gap 거래일 안에 없던 첫 신호만"""
    prev = s.shift(1, fill_value=False).rolling(gap, min_periods=1).max().astype(bool)
    return s & ~prev


# ---------------------------------------------------------------- 고르기
RANK = {"s": 0, "u": 1, "m": 2, "w": 3}   # 강 · 승격 · 중 · 관찰


def main():
    t0 = time.time()
    Q = RULE("early")
    AL = load(os.path.join(ROOT, "docs", "data", "kr", "all", "index.json"), {}).get("items", {})
    if not AL:
        print("전 종목 index.json 없음"); return
    P = panel(sorted(AL))
    C, Hh, V = P["c"], P["h"], P["v"]
    idx = C.index
    cols = set(C.columns)
    A = C * V / 1e8
    mc_now = pd.Series({c: AL[c].get("mc") or np.nan for c in C.columns})
    MC = C / C.ffill().iloc[-1] * mc_now
    ret = C.pct_change(fill_method=None)
    a20, b60 = A.rolling(20).mean(), A.rolling(60).mean().shift(1)
    mult = A / b60
    r60 = C / C.shift(60) - 1
    pre = C.shift(1) / C.shift(61) - 1                       # 터지기 전날까지 60일
    near = C / Hh.rolling(250, min_periods=120).max() - 1
    U = (MC >= Q["mc_min"]) & (a20 >= Q["a20_min"]) & (C >= Q["px_min"]) & (V > 0)          # 대장 자격(잡주 빼기)
    UL = (MC >= Q["mc_loose"]) & (C >= Q["px_loose"]) & (V > 0)                            # 테마 합계에 넣는 종목
    B = (mult >= Q["st_mult"]) & (ret >= Q["st_ret"]) & UL                                 # 그날 터진 종목
    Af = A.where(UL).fillna(0)

    NT = {k: v for k, v in themes().items() if not any(x in v["n"] for x in Q["skip"])}
    mem = {k: [c for c in v["c"] if c in cols] for k, v in NT.items()}
    mem = {k: v for k, v in mem.items() if len(v) >= Q["mem_min"]}
    TV = pd.DataFrame({k: Af[cs].sum(axis=1) for k, cs in mem.items()})
    BR = pd.DataFrame({k: B[cs].sum(axis=1) for k, cs in mem.items()})
    TR = pd.DataFrame({k: ret[cs].where(UL[cs]).mean(axis=1) for k, cs in mem.items()})
    R0 = pd.DataFrame({k: pre[cs].where(UL[cs]).median(axis=1) for k, cs in mem.items()})
    tb = TV / TV.rolling(60).mean().shift(1)
    raw = ((tb >= Q["th_mult"]) & (BR >= Q["th_n"]) & (TR >= Q["th_ret"])).fillna(False).astype(bool)
    hot = raw & (R0 >= Q["g_strong"])
    fs = first(raw, Q["gap"])
    promo = first(hot, Q["gap"]) & ~fs
    G = pd.DataFrame("", index=raw.index, columns=raw.columns)
    G = G.mask(fs, "w").mask(fs & (R0 >= Q["g_mid"]), "m").mask(promo, "u").mask(fs & (R0 >= Q["g_strong"]), "s")

    days = list(idx[-Q["days"]:])
    pos = {d: i for i, d in enumerate(idx)}
    last = idx[-1]
    old = load(os.path.join(OUT, "index.json"), {})
    old = old.get("days", {}) if old.get("v") == 2 and "--all" not in sys.argv else {}
    redo = set(days[-Q["freeze"]:])

    def aft(cs, d):
        x = [C.at[last, c] / C.at[d, c] - 1 for c in cs if c in cols and np.isfinite(C.at[last, c]) and np.isfinite(C.at[d, c])]
        return r1(np.mean(x) * 100) if x and d != last else None

    def entry(k, d):
        cs = [c for c in mem[k] if UL.at[d, c]]
        ld = sorted((c for c in cs if U.at[d, c]), key=lambda c: -A.at[d, c])[:2]
        rows = []
        for c in cs:
            o = AL.get(c, {})
            rows.append({"c": c, "n": o.get("n", c), "m": o.get("m"), "s": o.get("s"), "px": r1(C.at[d, c], 0), "d1": r1(ret.at[d, c] * 100, 2),
                         "amt": r1(A.at[d, c]), "x": r1(mult.at[d, c]), "r60": r1(r60.at[d, c] * 100), "off": r1(near.at[d, c] * 100),
                         "mc": r1(MC.at[d, c], 0), "b": 1 if B.at[d, c] else 0, "ld": ld.index(c) + 1 if c in ld else 0})
        rows.sort(key=lambda r: (r["ld"] or 9, -r["b"], -(r["amt"] or 0)))
        i = pos[d]
        pv = [idx[j] for j in range(max(0, i - Q["prev_back"]), i) if G.iat[j, G.columns.get_loc(k)]]
        return {"id": k, "n": NT[k]["n"], "g": G.at[d, k], "tb": r1(tb.at[d, k]), "amt": r1(TV.at[d, k], 0), "d1": r1(TR.at[d, k] * 100, 2),
                "r0": r1(R0.at[d, k] * 100), "nb": int(BR.at[d, k]), "nm": len(cs), "ld": ld,
                "prev": {"d": pv[-1], "g": G.at[pv[-1], k]} if pv else None, "mem": rows[:Q["max_mem"]]}

    out, bset = {}, lambda e: {r["c"] for r in e["mem"] if r["b"]}
    for d in days:
        if d in old and d not in redo:
            out[d] = old[d]
        else:
            es = [entry(k, d) for k in G.columns[(G.loc[d] != "").values]]
            es.sort(key=lambda e: (RANK[e["g"]], -(e["tb"] or 0)))
            keep = []
            for e in es:                                     # 같은 종목이 터져서 이름만 다르게 잡힌 테마는 하나로
                s = bset(e)
                for m in keep:
                    t = bset(m)
                    if len(s & t) >= Q["same"] * min(len(s), len(t)):
                        m["with"].append(e["n"]); break
                else:
                    e["with"] = []; keep.append(e)
            out[d] = keep
        for e in out[d]:
            e["aft"], e["laft"] = aft([r["c"] for r in e["mem"]], d), aft(e["ld"], d)
            for r in e["mem"]:
                r["aft"] = aft([r["c"]], d)

    # 뉴스 — 다시 계산하는 날의 대장·터진 종목만(네이버가 한두 달 치만 줌)
    todo = sorted({r["c"] for d in redo for e in out[d] for r in e["mem"] if r["b"] or r["ld"]})
    since = (dt.datetime.strptime(last, "%Y%m%d") - dt.timedelta(days=Q["news_back"])).strftime("%Y%m%d")
    with cf.ThreadPoolExecutor(8) as ex:
        NC = dict(zip(todo, ex.map(lambda c: news_counts(c, since), todo)))

    def news(c, d):
        """(최근 20거래일 기사 수, 그 앞 news_prev 거래일 대비 배수) — 자료가 모자라면 None"""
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
        return n20, r1((n20 / 20) / (npv / Q["news_prev"] + 0.05), 2)
    for d in redo:
        for e in out[d]:
            for r in e["mem"]:
                if r["c"] in NC:
                    r["n20"], r["nr"] = news(r["c"], d)

    now = dt.datetime.now(KST)
    save(os.path.join(OUT, "index.json"), {"v": 2, "updated": now.strftime("%Y-%m-%d %H:%M"), "asof": last, "days": out})
    cnt = {g: sum(1 for d in days for e in out[d] if e["g"] == g) for g in RANK}
    print(f"초기 상승(테마 {len(mem)}개): {len(days)}거래일 중 {sum(1 for d in days if out[d])}일 · {cnt} · {last} {[(e['g'], e['n']) for e in out[last]][:6]} · 뉴스 {len(todo)}곳 · {time.time() - t0:.0f}초")


if __name__ == "__main__":
    main()
