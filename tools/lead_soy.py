# -*- coding: utf-8 -*-
"""국제 대두 가격 + 달러/엔 — 일별 시세로 월평균(2026-12-07 사용자: 「야마미는 국제 대두값도 넣어야 될 듯 … 대두값이랑 환율이랑 같이 넣어서 보여주자」).

  Yahoo 시카고 대두 선물(ZS=F, 센트/부셸) · 달러/엔(JPY=X) 일별 종가.
    · soy_cbot  국제 대두 가격(달러/톤) = 센트/부셸 × 36.744 ÷ 100 (1톤 = 36.744부셸), 차트에 달러/엔 선을 같이(pair)
    · soy_jpy   국제 대두 가격(엔 환산, 엔/톤) = 같은 날 달러/톤 × 달러/엔 → 월평균 — 실제 매입 원가 방향
    · 끝난 달 = 월평균(확정) → pts · 이번 달 = 진행분 → mtd(사이트 「이번 달 진행」 칸, 신호 판단엔 안 씀)
  쓰는 곳  야마미(2820) 원장. lead_update.py(작업 스케줄러 매일 10·14·16:30)가 부른다.
  python tools/lead_soy.py
"""
import collections
import datetime as dt
import json
import os
import statistics
import sys

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAD = os.path.join(ROOT, "docs", "data", "jp", "lead")
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1356998400&period2={p2}&interval=1d"
BU = 36.7437   # 대두 1톤 = 36.7437부셸(60파운드/부셸)
COS = ["2820"]
HOW = "매일 갱신 — 달이 끝나면 다음 날 그 달 월평균 확정, 이번 달은 진행분만 따로(lead_soy.py)"


def daily(sym):
    r = requests.get(URL.format(s=sym, p2=int(dt.datetime.now().timestamp()) + 86400), headers={"User-Agent": "Mozilla/5.0"}, timeout=40).json()["chart"]["result"][0]
    out = {}
    for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c is not None and c > 0:
            out[dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat()] = c
    return out


def monthly(d, nd):
    m = collections.defaultdict(list)
    for k, v in d.items():
        m[k[:7]].append(v)
    cur = dt.date.today().strftime("%Y-%m")
    done = [[k, round(statistics.mean(v), nd)] for k, v in sorted(m.items()) if k < cur and len(v) >= 5]
    mtd = {"m": cur, "v": round(statistics.mean(m[cur]), nd), "n": len(m[cur]), "asof": max(x for x in d if x[:7] == cur)} if m.get(cur) else None
    return done, mtd


def main():
    soy = {k: v * BU / 100 for k, v in daily("ZS=F").items()}     # 달러/톤
    fx = daily("JPY=X")
    sp, smtd = monthly(soy, 1)
    fp, fmtd = monthly(fx, 2)
    yen = {k: v * fx[k] for k, v in soy.items() if k in fx}
    jp, jmtd = monthly(yen, 0)
    if min(len(sp), len(fp), len(jp)) < 100:
        print("일별 시세가 모자람 — 그대로", len(sp), len(fp), len(jp))
        return
    pair = {"nm": "달러/엔", "unit": "엔", "pts": fp, "mtd": fmtd, "src": "Yahoo 달러/엔(JPY=X) 일별 종가 → 월평균"}
    new = {
        "soy_cbot": {"t": "국제 대두 가격(시카고 선물, 달러/톤)", "short": "국제 대두값 × 달러/엔", "nm": "국제 대두값", "unit": "달러/톤",
                     "pts": sp, "mtd": smtd, "pair": pair,
                     "entity": "Yahoo 시카고 대두 선물(ZS=F) 일별 종가 → 월평균 · 센트/부셸 × 36.744 ÷ 100 = 달러/톤"},
        "soy_jpy": {"t": "국제 대두 가격(엔 환산, 엔/톤)", "short": "국제 대두값(엔 환산)", "nm": "대두값(엔)", "unit": "엔/톤",
                    "pts": jp, "mtd": jmtd,
                    "entity": "Yahoo 시카고 대두 선물(ZS=F) × 달러/엔(JPY=X) 같은 날 종가 곱 → 월평균(엔/톤)"},
    }
    for c in COS:
        p = os.path.join(LEAD, c + ".json")
        d = json.load(open(p, encoding="utf-8"))
        ch = False
        for it in d["lead"]["items"]:
            n = new.get(it["id"])
            if not n:
                continue
            pts = [[k, v, "ext"] for k, v in n["pts"]]
            if it.get("pts") == pts and it.get("mtd") == n["mtd"] and it.get("pair") == n.get("pair"):
                continue
            it["pts"], it["mtd"] = pts, n["mtd"]
            if n.get("pair"):
                it["pair"] = n["pair"]
            it["src"] = [{"doc": n["entity"], "where": n["t"], "freq": "일(월평균)", "auto": "자동", "how": HOW}]
            ch = True
        if ch:
            d["updated"] = dt.date.today().isoformat()
            json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("대두", sp[-1], smtd, "· 달러/엔", fp[-1], fmtd, "· 엔 환산", jp[-1], jmtd)


if __name__ == "__main__":
    main()
