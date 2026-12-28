# -*- coding: utf-8 -*-
"""미국 전 종목 표준 재무제표 엑셀 — us_xlsx.py 를 「미국 전체 종목」(docs/data/us/all.json) 전부에 돌린다(2026-12-09 사용자:
  "미국 기업들도 전부 그 일본 스크리닝같이 데이터 전부 넣어주고").
  CIK  docs/data/us/scr.json 의 cik → 없으면 SEC company_tickers.json
  결산월  10-K 연간 기간의 끝 달 중 가장 최근 것(없으면 12)
  결과  docs/data/us/xlsx/<티커>.xlsx + docs/data/us/xlsx/index.json {티커: 만든 시각} (사이트 패널 'xlsx 다운로드' 버튼이 읽음)
        us_xlsx.COS 에 이미 있는 회사(보도자료 extra 분기 포함)는 그 설정을 그대로 쓴다.
  SEC 요청은 초당 8회 이하로. 실패한 종목은 건너뛰고 끝에 목록을 찍는다.
  python tools/us_xlsx_all.py            전 종목(시총 큰 순)
  python tools/us_xlsx_all.py AAPL NVDA  일부만
"""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import us_xlsx as ux  # noqa: E402
from us_alias import NO_SEC  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUS = os.path.join(ROOT, "docs", "data", "us")
IDX = os.path.join(DUS, "xlsx", "index.json")
KST = timezone(timedelta(hours=9))
KEEP_CACHE = {"DHI", "LEN", "Z", "GDYN", "EPAM", "KD", "FCN"}   # 원래 캐시해 두던 리포트 회사


MANUAL = {"GOOGL": "0001652044", "GOOG": "0001652044", "BRK-B": "0001067983", "CMCSA": "0001166691", "FOXA": "0001754301",
          "CBOE": "0001374310", "NWSA": "0001564708", "BF-B": "0000014693"}   # scr.json 에 cik 가 없는 종목(2026-12-09 확인)


def sec_tickers():
    try:
        return _sec_tickers()
    except Exception as e:   # www.sec.gov 가 자동 요청을 막으면 빈 목록 — 손으로 넣은 MANUAL 만 쓴다
        print(f"SEC 티커 목록 실패: {str(e)[:80]}")
        return dict(MANUAL)


def _sec_tickers():
    p = os.path.join(ux.CACHE, "company_tickers.json")
    os.makedirs(ux.CACHE, exist_ok=True)
    if not os.path.exists(p) or time.time() - os.path.getmtime(p) > 7 * 86400:
        req = urllib.request.Request("https://www.sec.gov/files/company_tickers.json", headers={"User-Agent": ux.UA})
        open(p, "wb").write(urllib.request.urlopen(req, timeout=60).read())
    d = json.load(open(p, encoding="utf-8"))
    return {**MANUAL, **{v["ticker"].upper().replace(".", "-"): str(v["cik_str"]).zfill(10) for v in d.values()}}


def fye_of(G):
    best = None
    for t in ("NetIncomeLoss", "ProfitLoss", "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"):
        for r in G.get(t, {}).get("units", {}).get("USD", []):
            if r.get("form") == "10-K" and r.get("start") and 350 <= (ux.d(r["end"]) - ux.d(r["start"])).days <= 380:
                if best is None or r["end"] > best:
                    best = r["end"]
        if best:
            break
    return ux.d(best).month if best else 12


def main():
    stocks = json.load(open(os.path.join(DUS, "all.json"), encoding="utf-8"))["stocks"]
    stocks.sort(key=lambda s: -(s.get("mcap") or 0))
    stocks = [s for s in stocks if s["tk"] not in NO_SEC]      # SEC 의 같은 티커가 다른 회사(us_alias.py)
    want = [a.upper() for a in sys.argv[1:]]
    if want:
        stocks = [s for s in stocks if s["tk"] in want]
    scr = json.load(open(os.path.join(DUS, "scr.json"), encoding="utf-8")).get("items", {})
    tick = None
    idx = json.load(open(IDX, encoding="utf-8")) if os.path.exists(IDX) else {}
    for f in os.listdir(os.path.join(DUS, "xlsx")):
        if f.endswith(".xlsx") and f[:-5] not in idx:
            idx[f[:-5]] = datetime.fromtimestamp(os.path.getmtime(os.path.join(DUS, "xlsx", f)), KST).strftime("%Y-%m-%d %H:%M")
    fails, done = [], 0
    for s in stocks:
        tk = s["tk"]
        today = datetime.now(KST).strftime("%Y-%m-%d")
        if not want and str(idx.get(tk, "")).startswith(today) and os.path.exists(os.path.join(DUS, "xlsx", tk + ".xlsx")):
            continue   # 오늘 이미 만든 회사는 건너뜀(끊겼다 다시 돌릴 때)
        try:
            if tk not in ux.COS:
                cik = (scr.get(tk) or {}).get("cik") or MANUAL.get(tk)
                if not cik:
                    tick = tick or sec_tickers()
                    cik = tick.get(tk)
                if not cik:
                    raise RuntimeError("CIK 없음(외국 기업 20-F 등)")
                cik = str(cik).zfill(10)
                G = ux.facts(cik)
                if not G:
                    raise RuntimeError("us-gaap 자료 없음(IFRS 20-F 회사 등)")
                ux.COS[tk] = {"cik": cik, "name": s.get("name") or tk, "fye": fye_of(G), "extra": {}}
            t0 = time.time()
            ux.build(tk)
            if tk not in KEEP_CACHE:   # companyfacts 는 회사당 수 MB — 디스크가 차서(2026-12-09) 만들고 바로 지운다
                c = os.path.join(ux.CACHE, f"CIK{ux.COS[tk]['cik']}.json")
                if os.path.exists(c):
                    os.remove(c)
            idx[tk] = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
            done += 1
            if done % 25 == 0:
                json.dump(idx, open(IDX, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            time.sleep(max(0, 0.15 - (time.time() - t0)))
        except Exception as e:
            fails.append((tk, str(e)[:120]))
            print(f"{tk}: 건너뜀 — {str(e)[:120]}")
    json.dump(idx, open(IDX, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"완료 {done}곳 · 건너뜀 {len(fails)}곳")
    for tk, why in fails:
        print(" ", tk, why)


if __name__ == "__main__":
    main()
