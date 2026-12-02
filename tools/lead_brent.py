# -*- coding: utf-8 -*-
"""브렌트유(달러/배럴) — 일별 시세로 월평균 만들기(2026-12-02 사용자: 「배럴당 단가는 한 달에 한 번만 뜨는 게 아니잖아」).

  전에는 IMF 1차산품 가격(FRED POILBREUSDM) 월평균이라 한 달에 한 번, 몇 주 늦게 들어왔다.
  이제 Yahoo 브렌트 선물(BZ=F) 일별 종가로 직접 월평균을 낸다.
    · 끝난 달 = 그 달 일별 종가 평균(확정) → pts
    · 이번 달 = 월초부터 지금까지 평균(확정 전) → mtd {m, v, n, asof} — 사이트 「이번 달 진행」 칸에만, 신호 판단엔 안 씀
  IMF 값과 맞춰 보니 2013-01~2026-10 166개월 모두 2% 안(중앙값 비율 0.999) — 같은 지표로 이어 써도 된다.

  쓰는 곳  docs/data/jp/lead/macro/px_brent.json(series usd) · 기업 원장의 bt_brent 지표(8002 마루베니·8088 이와타니 등)
  python tools/lead_brent.py         갱신(바뀌었을 때만 저장)
  lead_update.py(작업 스케줄러 매일 10·14·16:30)가 부른다.
"""
import collections
import datetime as dt
import glob
import json
import os
import statistics
import sys

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAD = os.path.join(ROOT, "docs", "data", "jp", "lead")
URL = "https://query1.finance.yahoo.com/v8/finance/chart/BZ=F?period1=1356998400&period2={p2}&interval=1d"
SRC = "Yahoo 브렌트 선물(BZ=F) 일별 종가 → 월평균(2013~)"
HOW = "매일 갱신 — 달이 끝나면 다음 날 아침 그 달 월평균 확정, 이번 달은 진행분만 따로(lead_brent.py)"


def months():
    r = requests.get(URL.format(p2=int(dt.datetime.now().timestamp()) + 86400), headers={"User-Agent": "Mozilla/5.0"}, timeout=40).json()["chart"]["result"][0]
    m, last = collections.defaultdict(list), None
    for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c is None:
            continue
        d = dt.datetime.fromtimestamp(t, dt.timezone.utc).date()
        m[d.strftime("%Y-%m")].append(c)
        last = d
    cur = dt.date.today().strftime("%Y-%m")
    done = [[k, round(statistics.mean(v), 2)] for k, v in sorted(m.items()) if k < cur and len(v) >= 5]
    mtd = {"m": cur, "v": round(statistics.mean(m[cur]), 2), "n": len(m[cur]), "asof": last.isoformat()} if m.get(cur) else None
    return done, mtd


def main():
    done, mtd = months()
    if len(done) < 100:
        print("브렌트 일별 시세가 모자람 — 그대로", len(done))
        return
    ch = []
    p = os.path.join(LEAD, "macro", "px_brent.json")
    mc = json.load(open(p, encoding="utf-8"))
    s = mc["series"][0]
    if s.get("pts") != done or s.get("mtd") != mtd:
        s["pts"], s["mtd"] = done, mtd
        s["ext_from"] = "2013-01 (" + SRC + ")"
        mc.update({"name": "브렌트유 가격(월평균)", "src": SRC, "url": "https://finance.yahoo.com/quote/BZ=F/", "freq": "일(월평균)",
                   "release": "매일(달 끝나면 다음 날 확정)", "next": "매일", "note": "달러/배럴. 일별 종가 월평균 — IMF 월평균과 2% 안에서 같음.",
                   "updated": dt.date.today().isoformat()})
        json.dump(mc, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        ch.append("macro")
    for f in glob.glob(os.path.join(LEAD, "*.json")):
        if not os.path.basename(f)[:4].isalnum() or not os.path.basename(f)[4:] == ".json":
            continue
        try:
            d = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        hit = False
        for it in (d.get("lead") or {}).get("items") or []:
            if it.get("id") != "bt_brent" and "POILBREUSDM" not in (it.get("entity") or ""):
                continue
            pts = [[k, v, "ext"] for k, v in done]
            if it.get("pts") == pts and it.get("mtd") == mtd and it.get("entity") == SRC:
                continue
            it["pts"], it["mtd"], it["entity"], it["unit"] = pts, mtd, SRC, "USD/bbl"
            it["src"] = [{"doc": SRC, "where": "브렌트유(달러/배럴, 월평균)", "freq": "일(월평균)", "auto": "자동", "how": HOW}]
            hit = True
        if hit:
            json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            ch.append(os.path.basename(f)[:4])
    print("브렌트", done[-1], "· 이번 달", mtd, "· 바뀐 파일", ch or "없음")


if __name__ == "__main__":
    main()
