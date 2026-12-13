# -*- coding: utf-8 -*-
"""지수 탭(#idx) · 트레이딩 첫 화면 대표 지수 — 일봉 모으기 (2026-12-13 사용자).

  한국·미국·일본 대표 지수 + 섹터·ETF + 금리 + 원자재 + 코인 + 변동성 일봉(시·고·저·종·거래량) 약 2년 반.
  방향·저점/고점 구조·매물대·추세선 계산은 화면(docs/ta.js)이 한다 — 여기는 숫자만 모음.
  자료: 야후 파이낸스 차트(일봉). 코스피·코스닥·SK하이닉스는 네이버 증권 일봉(트레이딩과 같은 출처).
  출력: docs/data/kr/trade/idx.json   {updated, groups:[[이름,[키…]]], main:[키…], items:{키:{n,sub,g,u,d,rows:[[일,시,고,저,종,거래량]]}}}
  실행: python -X utf8 tools/build_idx.py     (tools/kr_trade.bat 이 평일 08:00·13:00·16:00 에 같이 돌림)
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "data", "kr", "trade", "idx.json")
KEEP = 620   # 200일선 준비 구간 + 화면 400일
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

# 키, 이름, 설명, 묶음, 출처(y=야후 n=네이버), 심볼, 단위, 소수 자리, 주식 지수 여부(여러 지수 합의 계산에 씀)
SYMS = [
    ("KOSPI", "코스피", "한국 대형주", "한국", "n", "KOSPI", "", 2, 1),
    ("KOSDAQ", "코스닥", "한국 중소형·성장주", "한국", "n", "KOSDAQ", "", 2, 1),
    ("SKH", "SK하이닉스", "000660 · 메모리 대표", "한국", "n", "000660", "원", 0, 0),
    ("SPX", "S&P 500", "미국 대형주 500", "미국", "y", "^GSPC", "", 2, 1),
    ("NDX", "나스닥 100", "미국 대형 기술주", "미국", "y", "^NDX", "", 2, 1),
    ("DJI", "다우 30", "미국 우량주 30", "미국", "y", "^DJI", "", 2, 1),
    ("RUT", "러셀 2000", "미국 소형주", "미국", "y", "^RUT", "", 2, 1),
    ("N225", "닛케이 225", "일본 대표 225종목", "일본", "y", "^N225", "", 2, 1),
    ("TPX", "TOPIX", "ETF 1306 으로 대신 봄(엔)", "일본", "y", "1306.T", "엔", 1, 1),
    ("SOX", "필라델피아 반도체", "미국 반도체 30종목 지수", "섹터 · ETF", "y", "^SOX", "", 2, 0),
    ("SOXX", "SOXX", "iShares 반도체 ETF", "섹터 · ETF", "y", "SOXX", "$", 2, 0),
    ("SOXL", "SOXL", "반도체 3배 ETF", "섹터 · ETF", "y", "SOXL", "$", 2, 0),
    ("QQQ", "QQQ", "나스닥 100 ETF", "섹터 · ETF", "y", "QQQ", "$", 2, 0),
    ("SPY", "SPY", "S&P 500 ETF", "섹터 · ETF", "y", "SPY", "$", 2, 0),
    ("SPHB", "SPHB", "S&P 500 고베타 ETF(위험 선호)", "섹터 · ETF", "y", "SPHB", "$", 2, 0),
    ("SPLB", "SPLB", "미국 장기 회사채 ETF", "섹터 · ETF", "y", "SPLB", "$", 2, 0),
    ("US02Y", "미국 2년 금리", "2년 국채 금리 선물", "금리", "y", "2YY=F", "%", 3, 0),
    ("US10Y", "미국 10년 금리", "10년 국채 금리", "금리", "y", "^TNX", "%", 3, 0),
    ("US30Y", "미국 30년 금리", "30년 국채 금리", "금리", "y", "^TYX", "%", 3, 0),
    ("WTI", "WTI 원유", "서부텍사스유 선물($/배럴)", "원자재", "y", "CL=F", "$", 2, 0),
    ("GOLD", "금", "금 선물($/온스)", "원자재", "y", "GC=F", "$", 1, 0),
    ("BTC", "비트코인", "BTC / USD", "코인", "y", "BTC-USD", "$", 0, 0),
    ("ETH", "이더리움", "ETH / USD", "코인", "y", "ETH-USD", "$", 1, 0),
    ("VIX", "VIX", "S&P 500 변동성 지수(공포 지수)", "변동성", "y", "^VIX", "", 2, 0),
    ("SVIX", "SVIX", "VIX 선물 −1배 ETF", "변동성", "y", "SVIX", "$", 2, 0),
]
MAIN = ["KOSPI", "KOSDAQ", "SPX", "NDX", "N225", "TPX"]


def get(u, t=25):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()


def yahoo(sym, dec):
    q = urllib.request.quote(sym, safe="")
    d = None
    for host in ("query1", "query2"):
        try:
            d = json.loads(get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{q}?range=3y&interval=1d"))["chart"]["result"][0]
            break
        except Exception:
            continue
    if not d:
        return []
    off = d["meta"].get("gmtoffset") or 0
    qt = d["indicators"]["quote"][0]
    by = {}
    for i, ts in enumerate(d.get("timestamp") or []):
        c = qt["close"][i]
        if c is None:
            continue
        o, h, lo = qt["open"][i], qt["high"][i], qt["low"][i]
        o, h, lo = (c if o is None else o), (c if h is None else h), (c if lo is None else lo)
        day = (ts + off) // 86400
        by[day] = [day, round(o, dec), round(max(h, o, c), dec), round(min(lo, o, c), dec), round(c, dec), int(qt["volume"][i] or 0)]
    return [by[k] for k in sorted(by)]


def naver(sym, dec):
    import re
    t = get(f"https://fchart.stock.naver.com/sise.nhn?symbol={sym}&timeframe=day&count={KEEP + 30}&requestType=0").decode("euc-kr", "replace")
    out = []
    for m in re.finditer(r'data="(\d{8})\|([\d.]+)\|([\d.]+)\|([\d.]+)\|([\d.]+)\|(\d+)"', t):
        y = m.group(1)
        day = (dt.date(int(y[:4]), int(y[4:6]), int(y[6:])) - dt.date(1970, 1, 1)).days
        o, h, lo, c = (round(float(m.group(i)), dec) for i in (2, 3, 4, 5))
        out.append([day, o or c, max(h, c), min(lo or c, c), c, int(m.group(6))])
    return out


def one(s):
    key, name, sub, grp, src, sym, unit, dec, eq = s
    try:
        rows = (naver if src == "n" else yahoo)(sym, dec)
    except Exception as e:
        print("  못 받음", key, str(e)[:80])
        rows = []
    return key, {"n": name, "sub": sub, "g": grp, "u": unit, "d": dec, "eq": eq, "rows": rows[-KEEP:]}


def main():
    old = {}
    try:
        old = json.load(open(OUT, encoding="utf-8")).get("items") or {}
    except Exception:
        pass
    with ThreadPoolExecutor(8) as ex:
        res = dict(ex.map(one, SYMS))
    items, bad = {}, []
    for s in SYMS:
        k = s[0]
        v = res[k]
        if len(v["rows"]) < 220:   # 못 받았으면 어제 것 유지
            bad.append(k)
            if k in old and len(old[k].get("rows") or []) >= 220:
                v["rows"] = old[k]["rows"]
            else:
                continue
        items[k] = v
    groups = []
    for s in SYMS:
        if s[0] not in items:
            continue
        g = next((x for x in groups if x[0] == s[3]), None)
        if not g:
            g = [s[3], []]
            groups.append(g)
        g[1].append(s[0])
    now = dt.datetime.utcnow() + dt.timedelta(hours=9)
    o = {"updated": now.strftime("%Y-%m-%d %H:%M"), "groups": groups, "main": [k for k in MAIN if k in items], "items": items,
         "src": "야후 파이낸스 일봉 · 코스피·코스닥·SK하이닉스는 네이버 증권 일봉"}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(o, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"지수 {len(items)}개 · 못 받음 {bad or '없음'} · {os.path.getsize(OUT) // 1024}KB")


if __name__ == "__main__":
    main()
