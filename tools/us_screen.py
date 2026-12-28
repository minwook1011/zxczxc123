# -*- coding: utf-8 -*-
"""미국 전 종목 실적 스크리닝 — 「전 종목 실적 스크리닝(#jpx)」 1단계 기준을 미국 NYSE·나스닥 상장사 전부에 돌린다(2026-12-08 사용자)
  기준  일본과 같다(docs/app.js 의 JPX). 엔 금액은 달러로: 1억 엔 ≈ 65만 달러, 5억 엔 ≈ 320만 달러(1달러 = 155엔)
        발송(하나라도) ① 매출 성장: 매출 YoY +20%↑ & 영업이익이 작년보다 안 줄어듦
                       ② 이익 성장: 영업이익 YoY +30%↑ & 매출 +5%↑
                       ③ 성장 가속: 영업이익 YoY +10~30% & 직전 분기 YoY 보다 20%p 이상 빨라짐
                       ④ 턴어라운드: 매출 +10%↑ & 흑자 전환(전년 같은 분기 적자, 또는 직전 2개 분기 연속 적자)
        제외(하나라도) ⓐ 매출·영업이익 YoY 둘 다 직전 분기보다 낮아짐  ⓑ 매출이 2개 분기 연속 직전 분기보다 줄어듦
                       ⓒ GPM 20% 미만  ⓓ 분기 영업이익 1억 엔(65만 달러) 미만 — 소프트웨어(SIC 7370~7379)는 분기 매출 5억 엔(320만 달러) 이상이면 봄
        제외 섹터  금융(SIC 6000~6499·6700~6797, 부동산·리츠는 남김) · 의약품(2830~2836·바이오 연구 8731) · 철강(3310~3317)
                   펄프·종이(2600~2679) · 목재(2400~2499) · 화학(2800~2899, 생활용품·화장품 2840~2844는 남김)
  자료  SEC XBRL frames(전 상장사 한 번에) — 달력 분기 CY2026Q3(당분기)·CY2026Q2·CY2026Q1·CY2025Q3·CY2025Q2 의 3개월치
        매출(회사마다 당분기에 쓴 태그 하나로 고정) · 영업이익(OperatingIncomeLoss) · 매출총이익(GrossProfit, 없으면 매출 − 매출원가)
        회계연도가 9월에 끝나 당분기 실적이 연간 보고서(10-K)에만 있는 회사는 3개월치가 없어 '자료 없음'
        업종(SIC)은 기준에 하나라도 걸린 회사만 SEC 회사 정보에서 읽는다
  결과  docs/data/us/scr.json  {updated, label, period, fx, n_universe, items:{티커:{n,cik,sic,s,st,hit,drop,gs,go,gs1,go1,gpm,r0,o0,why}}}
        통과(st=pass) 종목은 tools/build_us.py 가 「미국 전체 종목」에 넣는다
  python tools/us_screen.py [CY2026Q3]      # 분기를 바꿔 다음 시즌에도 그대로
"""
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from us_alias import NO_SEC  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "data", "us", "scr.json")
SIC_CACHE = os.path.join(ROOT, "tools", "us_sic.json")
KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "VantageResearch earnings-screen (research@vantage-archive.local)", "Accept-Encoding": "identity"}
FX = 155.0                       # 엔/달러 — 일본 기준 금액 환산용
OP_MIN = 1e8 / FX                # 1억 엔 → 달러
SW_REV = 5e8 / FX                # 5억 엔 → 달러
REV_TAGS = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
            "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet", "SalesRevenueServicesNet"]
COST_TAGS = ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices"]
# 영업이익(OperatingIncomeLoss)을 아예 안 쓰는 회사(나이키·엑슨·디어·KLA 등)는 세전이익으로 대신 본다(일본 経常利益에 가까움) — 표시 ob="pretax"
PRE_TAGS = ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
            "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"]

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def frame(tag, period):
    d = get(f"https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/USD/{period}.json")
    time.sleep(0.15)
    return {r["cik"]: r["val"] for r in (d or {}).get("data", [])}


def prev_periods(p):
    """CY2026Q3 → (CY2026Q2, CY2026Q1, CY2025Q3, CY2025Q2)"""
    y, q = int(p[2:6]), int(p[7])
    def back(y, q, n):
        for _ in range(n):
            q -= 1
            if q == 0:
                y, q = y - 1, 4
        return f"CY{y}Q{q}"
    return back(y, q, 1), back(y, q, 2), back(y, q, 4), back(y, q, 5)


def yoy(a, b):
    if a is None or b is None or b <= 0:
        return None
    return round((a / b - 1) * 100, 1)


def excluded(sic):
    if sic is None:
        return None
    s = int(sic)
    if 6000 <= s <= 6499 or 6700 <= s <= 6797:
        return "금융"
    if 2830 <= s <= 2836 or s == 8731:
        return "의약품·바이오"
    if 3310 <= s <= 3317:
        return "철강"
    if 2600 <= s <= 2679:
        return "펄프·종이"
    if 2400 <= s <= 2499:
        return "목재"
    if 2800 <= s <= 2899 and not 2840 <= s <= 2844:
        return "화학"
    return None


def _d(s):
    return datetime.strptime(s, "%Y-%m-%d")


def concept(cik, tag):
    """회사 한 곳의 태그 하나 전 기간(companyconcept, 작음) → [(start, end, val, filed)]"""
    d = get(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/us-gaap/{tag}.json")
    time.sleep(0.12)
    if not d:
        return None
    out = []
    for f in (d.get("units") or {}).get("USD", []):
        if f.get("start") and f.get("end") and f.get("val") is not None:
            out.append((f["start"], f["end"], float(f["val"]), f.get("filed", "")))
    return out or None


def quarters(facts):
    """3개월치 + (연간 − 9개월 누계)로 만든 4분기 → {분기 끝 날짜: 값}. 같은 분기는 나중 공시 우선"""
    q, fy, ytd9 = {}, {}, {}
    for s, e, v, fl in sorted(facts or [], key=lambda x: x[3]):
        n = (_d(e) - _d(s)).days
        if 80 <= n <= 100:
            q[e] = v
        elif 350 <= n <= 380:
            fy[e] = (s, v)
        elif 260 <= n <= 285:
            ytd9[e] = (s, v)
    for e, (s, v) in fy.items():
        if e in q:
            continue
        nine = next((vv for ee, (ss, vv) in ytd9.items() if ss == s and 80 <= (_d(e) - _d(ee)).days <= 100), None)
        if nine is not None:
            q[e] = v - nine
            continue
        three = [vv for ee, vv in q.items() if s < ee < e]   # 연간 − 앞 3개 분기
        if len(three) == 3:
            q[e] = v - sum(three)
    return q


def pick_q(q, lo, hi):
    """끝 날짜가 [lo, hi] 안인 가장 최근 분기"""
    c = [e for e in q if lo <= e <= hi]
    return max(c) if c else None


def near(q, e, days):
    """e 에서 days 일 전후(±25일)에 끝난 분기"""
    t = _d(e) - timedelta(days=days)
    c = [x for x in q if abs((_d(x) - t).days) <= 25]
    return min(c, key=lambda x: abs((_d(x) - t).days)) if c else None


def fiscal_retry(cik, P0):
    """frames 에 안 잡히는 회사(회계연도가 달력과 다르거나 당분기가 연간 보고서에만 있는 곳)를 회사별 자료로 다시 계산"""
    y, qn = int(P0[2:6]), int(P0[7])
    # 분기 끝이 그 달력 분기 둘째 달 1일 ~ 다음 달 15일(3Q면 8/1~11/15)이어야 '그 분기'로 본다 — 7월 말 끝 분기(대부분 2분기)는 빼고, 10월 말 결산은 넣음
    lo = datetime(y, 3 * qn - 1, 1).strftime("%Y-%m-%d")
    hi = (datetime(y, 3 * qn, 1) + timedelta(days=45)).replace(day=15).strftime("%Y-%m-%d")
    rq = None
    for t in REV_TAGS:
        f = concept(cik, t)
        if f:
            qq = quarters(f)
            if pick_q(qq, lo, hi):
                rq = qq
                break
    if not rq:
        return None
    e0 = pick_q(rq, lo, hi)
    e1, e2, ey0 = near(rq, e0, 91), near(rq, e0, 182), near(rq, e0, 364)
    ey1 = near(rq, e1, 364) if e1 else None
    if not ey0:
        return None
    ob = "op"
    oq = quarters(concept(cik, "OperatingIncomeLoss"))
    if e0 not in oq or ey0 not in oq:
        oq, ob = None, "pretax"
        for t in PRE_TAGS:
            qq = quarters(concept(cik, t))
            if e0 in qq and ey0 in qq:
                oq = qq
                break
    if not oq:
        return None
    gq = quarters(concept(cik, "GrossProfit"))
    g = gq.get(e0)
    if g is None:
        for t in COST_TAGS:
            cq = quarters(concept(cik, t))
            if e0 in cq:
                g = rq[e0] - cq[e0]
                break
    R = {"q0": rq[e0], "q1": rq.get(e1), "q2": rq.get(e2), "y0": rq[ey0], "y1": rq.get(ey1)}
    O = {"q0": oq[e0], "q1": oq.get(e1), "q2": oq.get(e2), "y0": oq.get(ey0), "y1": oq.get(ey1)}
    return R, O, g, e0, ob


def judge(o, R, O, g):
    gs, gs1 = yoy(R["q0"], R["y0"]), yoy(R["q1"], R["y1"])
    go, go1 = yoy(O["q0"], O["y0"]), yoy(O["q1"], O["y1"])
    gpm = round(g / R["q0"] * 100, 1) if g is not None and R["q0"] else None
    hit = []
    if gs is not None and gs >= 20 and O["q0"] >= O["y0"]:
        hit.append(1)
    if go is not None and go >= 30 and gs is not None and gs >= 5:
        hit.append(2)
    if go is not None and 10 <= go <= 30 and go1 is not None and go - go1 >= 20:
        hit.append(3)
    if gs is not None and gs >= 10 and O["q0"] > 0 and (O["y0"] < 0 or (O["q1"] is not None and O["q2"] is not None and O["q1"] < 0 and O["q2"] < 0)):
        hit.append(4)
    drop = []
    if gs is not None and go is not None and gs1 is not None and go1 is not None and gs < gs1 and go < go1:
        drop.append("a")
    if R["q1"] is not None and R["q2"] is not None and R["q0"] < R["q1"] < R["q2"]:
        drop.append("b")
    if gpm is not None and gpm < 20:
        drop.append("c")
    if O["q0"] < OP_MIN:
        drop.append("d")
    o.update(gs=gs, go=go, gs1=gs1, go1=go1, gpm=gpm, r0=round(R["q0"] / 1e6, 1), o0=round(O["q0"] / 1e6, 1),
             r1=round(R["q1"] / 1e6, 1) if R["q1"] is not None else None, ry=round(R["y0"] / 1e6, 1), oy=round(O["y0"] / 1e6, 1),
             hit=hit, drop=drop)
    o.pop("st", None)
    o.pop("why", None)
    if O["q0"] > R["q0"] or (gpm is not None and gpm > 100):
        # 영업이익(흑자)이 매출보다 크거나 GPM 100% 초과 — 매출 태그가 일부 항목만 잡혔거나 일회성 이익(리츠·지주사 등)
        o.update(st="nodata", why="자료 오류 — 영업이익이 매출보다 큼(매출 항목 불일치 또는 일회성 이익)")
    return o


def main():
    P0 = sys.argv[1] if len(sys.argv) > 1 else "CY2026Q3"
    P1, P2, P4, P5 = prev_periods(P0)
    label = f"{P0[7]}Q{P0[4:6]}"
    per = {"q0": P0, "q1": P1, "q2": P2, "y0": P4, "y1": P5}

    tick = get("https://www.sec.gov/files/company_tickers_exchange.json")
    if not tick:
        sys.exit("SEC 종목 목록을 못 받음 — 아무것도 안 바꿈")
    uni = {}
    for cik, name, tk, ex in tick["data"]:
        if tk in NO_SEC:      # 사이트의 같은 티커는 다른 회사(us_alias.py)
            continue
        if ex not in ("Nasdaq", "NYSE") or not tk or re.search(r"[-.^/]", tk):
            continue
        if cik not in uni or len(tk) < len(uni[cik][0]):   # 같은 회사 여러 종목이면 짧은(보통) 티커
            uni[cik] = (tk, name)
    print(f"유니버스: NYSE·나스닥 {len(uni)}개 회사")

    print("SEC frames 받는 중…")
    rev = {t: {k: frame(t, p) for k, p in per.items()} for t in REV_TAGS}
    op = {k: frame("OperatingIncomeLoss", p) for k, p in per.items()}
    pre = {t: {k: frame(t, p) for k, p in per.items()} for t in PRE_TAGS}
    gp = {k: frame("GrossProfit", p) for k, p in per.items() if k in ("q0",)}
    cost = {t: frame(t, P0) for t in COST_TAGS}

    sic = {}
    if os.path.exists(SIC_CACHE):
        try:
            sic = json.load(open(SIC_CACHE, encoding="utf-8"))
        except Exception:
            sic = {}

    items, cand = {}, []
    for cik, (tk, name) in uni.items():
        tag = next((t for t in REV_TAGS if cik in rev[t]["q0"]), None)
        R = {k: (rev[tag][k].get(cik) if tag else None) for k in per}
        if tag:   # 회사가 태그를 바꾼 분기는 다른 태그로 메움
            for k in per:
                if R[k] is None:
                    R[k] = next((rev[t][k][cik] for t in REV_TAGS if cik in rev[t][k]), None)
        O = {k: op[k].get(cik) for k in per}
        o = {"n": name, "cik": cik}
        if O["q0"] is None or O["y0"] is None:   # 영업이익을 안 쓰는 회사 → 세전이익
            t = next((t for t in PRE_TAGS if cik in pre[t]["q0"] and cik in pre[t]["y0"]), None)
            if t:
                O = {k: pre[t][k].get(cik) for k in per}
                o["ob"] = "pretax"
        if R["q0"] is None or O["q0"] is None or R["y0"] is None or O["y0"] is None or R["q0"] <= 0:
            o.update(st="nodata", why="당분기 또는 전년 같은 분기 3개월 실적 없음")
            items[tk] = o
            continue
        g = gp["q0"].get(cik)
        if g is None:
            c = next((cost[t][cik] for t in COST_TAGS if cik in cost[t]), None)
            g = R["q0"] - c if c is not None else None
        items[tk] = judge(o, R, O, g)
        items[tk]["src"] = "frames"
        if items[tk]["hit"]:
            cand.append(tk)

    # 2차: frames 에 당분기가 없지만 분기 보고를 하는 회사 → 회사별 자료로 회계 분기를 맞춰 다시
    quarterly = set()
    for k in ("q1", "q2", "y0", "y1"):
        quarterly |= set(op[k])
        for t in PRE_TAGS:
            quarterly |= set(pre[t][k])
        for t in REV_TAGS:
            quarterly |= set(rev[t][k])
    retry = [tk for tk, o in items.items() if o.get("st") == "nodata" and o["cik"] in quarterly]
    print(f"2차: 분기 보고 회사인데 frames 에 당분기가 없는 {len(retry)}개 → 회사별 자료로 다시")
    got = 0
    for i, tk in enumerate(retry, 1):
        try:
            r = fiscal_retry(items[tk]["cik"], P0)
        except Exception as e:
            r = None
        if r:
            R, O, g, e0, ob = r
            items[tk] = judge(items[tk], R, O, g)
            if ob == "pretax":
                items[tk]["ob"] = "pretax"
            items[tk]["src"] = "company"
            items[tk]["qe"] = e0          # 회계 분기 끝 날짜
            got += 1
            if items[tk]["hit"]:
                cand.append(tk)
        else:
            items[tk]["why"] = "당분기(8/1~11/15 끝 분기) 3개월 실적을 못 구함 — 아직 미공시이거나 이익 항목 없음"
        if i % 200 == 0:
            print(f"  {i}/{len(retry)} · 복구 {got}")
    print(f"  2차 복구 {got}개")

    need = [tk for tk in cand if str(items[tk]["cik"]) not in sic]
    print(f"기준에 걸린 {len(cand)}개 중 업종(SIC) 새로 읽을 회사 {len(need)}개")
    for i, tk in enumerate(need, 1):
        d = get(f"https://data.sec.gov/submissions/CIK{items[tk]['cik']:010d}.json")
        sic[str(items[tk]["cik"])] = {"sic": (d or {}).get("sic") or None, "s": (d or {}).get("sicDescription") or None}
        time.sleep(0.13)
        if i % 100 == 0:
            print(f"  {i}/{len(need)}")
            json.dump(sic, open(SIC_CACHE, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(sic, open(SIC_CACHE, "w", encoding="utf-8"), ensure_ascii=False)

    for tk, o in items.items():
        if o.get("st") == "nodata":
            continue
        info = sic.get(str(o["cik"])) or {}
        o["sic"], o["s"] = info.get("sic"), info.get("s")
        sw = o["sic"] and 7370 <= int(o["sic"]) <= 7379
        if sw and "d" in o["drop"] and o["r0"] * 1e6 >= SW_REV:
            o["drop"].remove("d")
            o["sw"] = True
        ex = excluded(o["sic"])
        if not o["hit"]:
            o["st"] = "none"
        elif ex:
            o["st"], o["why"] = "exsec", ex
        elif o["drop"]:
            o["st"] = "drop"
        else:
            o["st"] = "pass"
        for k in ("gpm_na",):
            if o.get(k) is None:
                o.pop(k, None)

    cnt = {}
    for o in items.values():
        cnt[o["st"]] = cnt.get(o["st"], 0) + 1
    out = {"updated": datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "label": label, "period": P0, "fx": FX,
           "n_universe": len(uni), "counts": cnt, "items": dict(sorted(items.items()))}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("판정:", cnt)
    print("통과:", ", ".join(sorted([t for t, o in items.items() if o["st"] == "pass"])[:400]))


if __name__ == "__main__":
    main()
