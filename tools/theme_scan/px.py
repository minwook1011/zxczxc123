"""테마 스캔 — 종목별 3년 주간 종가(작은 주가 그래프용).

python -X utf8 tools/theme_scan/px.py <YYYY-MM-DD> [<YYYY-MM-DD> …]   docs/theme-scan/data/<날짜>.json 의 종목으로 docs/theme-scan/px/<날짜>.json
python -X utf8 tools/theme_scan/px.py --all [--missing]               모든 날짜(--missing: px 파일이 없는 날만)

출력: {"US":{"d":[주간 날짜…],"c":{"MSTR":[종가|null…]}},"KR":{…},"JP":{…}}
  - 날짜 = 매주 금요일 + 마지막은 그 시장의 스캔 기준일. 마지막 값은 그날 스캔 가격(한국·일본은 장중 가격).
  - 값은 그 금요일까지의 마지막 종가. 상장 전은 null.
  - 분할은 조정한 값. 스캔한 뒤에 분할이 있었으면 스캔 때 가격 단위로 맞춘다.
자료: 한국 네이버 증권+야후 일봉, 미국·일본 야후 파이낸스 일봉. screen.py 도 daily()·stats() 를 같이 쓴다.
"""
import json, re, statistics, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "docs" / "theme-scan"
CACHE = HERE / "work" / "pxcache"  # git 에 안 올림
UA = "Mozilla/5.0 (compatible; VantageMarketScan/1.0)"
WEEKS = 157  # 3년
TZ = {"US": -5, "KR": 9, "JP": 9}


_lim = {"n": 0, "until": 0.0}  # 야후 429(속도 제한)가 이어지면 잠깐 아예 부르지 않는다 — 계속 부르면 차단이 길어짐(2026-12-27)


def fetch(url):
    yh = "finance.yahoo.com" in url
    for a in range(3):
        if yh and time.time() < _lim["until"]:
            raise RuntimeError("야후 속도 제한 중")
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20).read()
            if yh:
                _lim["n"] = 0
            return b
        except Exception as e:
            if yh and getattr(e, "code", None) == 429:
                _lim["n"] += 1
                if _lim["n"] >= 12:
                    _lim.update(n=0, until=time.time() + 180)
                    print("경고: 야후가 속도를 제한함(429) — 3분 동안 야후 일봉을 건너뜀", flush=True)
            if a == 2:
                raise
            time.sleep(1 + 2 * a)


def yahoo(sym, years, gmt):
    r = json.loads(fetch(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range={years}y&interval=1d"))["chart"]["result"][0]
    q, tz = r["indicators"]["quote"][0], timezone(timedelta(seconds=r["meta"].get("gmtoffset", gmt * 3600)))
    out = {}
    for t, h, c, v in zip(r.get("timestamp") or [], q["high"], q["close"], q["volume"]):
        if c and v:  # 거래 없는 날(정지·빈 봉)은 뺌
            d = datetime.fromtimestamp(t, tz).strftime("%Y-%m-%d")
            out[d] = [d, h or c, c, v]
    return out


def naver(code, years):
    t = fetch(f"https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=day&count={years * 250 + 20}&requestType=0").decode("euc-kr", "replace")
    out = {}
    for i in re.findall(r'data="([^"]+)"', t):
        x = i.split("|")
        if float(x[5]) > 0:  # 거래정지일은 거래량 0(분할 전 가격이 섞여 있기도 함)
            d = f"{x[0][:4]}-{x[0][4:6]}-{x[0][6:8]}"
            out[d] = [d, float(x[2]), float(x[4]), float(x[5])]
    return out


def daily(mk, code, years=3, market=None):
    """[[YYYY-MM-DD, 고가, 종가, 거래량], …] 오래된 것부터. 분할 조정. 못 받으면 [].
    한국은 네이버(분할·유무상증자 조정이 가장 온전함)를 뼈대로 쓰되, 네이버 일봉에는 시간외(NXT) 가격이 섞여 정규장 종가와
    다른 날이 있어(2026-12-27 확인) 두 출처의 조정 기준이 같은 구간은 야후의 정규장 고가·종가로 바꾼다."""
    try:
        if mk != "KR":
            return list(yahoo(f"{code}.T" if mk == "JP" else code.replace(".", "-"), years, TZ[mk]).values())
        n = naver(code, years)
        try:
            y = yahoo(f"{code}.{'KQ' if market == 'KOSDAQ' else 'KS'}", years, 9)
        except Exception:
            return list(n.values())
        both = [d for d in n if d in y]
        for i in range(0, len(both), 20):
            part = both[i:i + 20]
            if abs(statistics.median(n[d][2] / y[d][2] for d in part) - 1) < 0.015:
                for d in part:
                    n[d] = [d, y[d][1], y[d][2], n[d][3]]
        n = list(n.values())
        cut = max([i for i in range(1, len(n)) if not 0.3 < n[i][2] / n[i - 1][2] < 2.5], default=0)
        return n[cut:]  # 정지 뒤 병합·감자가 조정되지 않은 앞부분은 버린다(하루 제한폭 30%라 이런 점프는 있을 수 없음)
    except Exception:
        return []


def num(v):
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


def scan_day(asof):
    return re.sub(r"[/.]", "-", str(asof))[:10]


def base(bars, day, price, pct):
    """스캔일 전날까지의 일봉과, 그것을 스캔 때 가격 단위로 바꾸는 배수."""
    past = [b for b in bars if b[0] < day]
    k = 1.0
    if past and price and pct is not None and pct > -99:
        r = price / (1 + pct / 100) / past[-1][2]
        if abs(r - 1) > 0.03:  # 스캔 뒤에 분할·병합 → 단위 맞춤
            k = r
    return past, k


def stats(bars, day, price, pct):
    """w1·m1(5·21거래일 전 종가 대비 %), hi52(52주 신고가). 자료가 모자라면 뺀다."""
    past, k = base(bars, day, price, pct)
    o = {}
    if len(past) >= 5:
        o["w1"] = round((price / (past[-5][2] * k) - 1) * 100, 1)
    if len(past) >= 21:
        o["m1"] = round((price / (past[-21][2] * k) - 1) * 100, 1)
    y = str(date.fromisoformat(day) - timedelta(days=365))
    yr = [b for b in past if b[0] >= y]
    if len(yr) >= 120 and price >= max(b[1] for b in yr) * k:  # 상장 반년이 안 된 종목은 신고가로 치지 않는다
        o["hi52"] = True
    return o


def axis(day):
    d = date.fromisoformat(day)
    f = d - timedelta(days=(d.weekday() - 4) % 7 or 7)  # 스캔일보다 앞선 마지막 금요일
    return [str(f - timedelta(days=7 * i)) for i in range(WEEKS - 2, -1, -1)] + [day]


def weekly(bars, day, price, pct, mk):
    past, k = base(bars, day, price, pct)
    out, i, last = [], 0, None
    nd = 0 if mk == "KR" else (1 if mk == "JP" else 2)
    for a in axis(day)[:-1]:
        while i < len(past) and past[i][0] <= a:
            last, i = past[i][2], i + 1
        out.append(None if last is None else round(last * k, nd if last * k >= 1 else 4))
    out = [int(v) if v is not None and v == int(v) else v for v in out]
    return out + [int(price) if price == int(price) else price], k


def cached(mk, code, market=None):
    p = CACHE / f"{mk}_{code}.json"
    now = time.time()
    if p.exists() and now - p.stat().st_mtime < 6 * 3600:
        return json.loads(p.read_text(encoding="utf-8"))
    b = daily(mk, code, market=market)
    if b:
        p.write_text(json.dumps(b), encoding="utf-8")
    return b


def build(day):
    """docs/theme-scan/data/<day>.json → docs/theme-scan/px/<day>.json. 경고 문구 목록을 돌려준다."""
    CACHE.mkdir(parents=True, exist_ok=True)
    (OUT / "px").mkdir(parents=True, exist_ok=True)
    screens = json.loads((OUT / "data" / f"{day}.json").read_text(encoding="utf-8"))["screens"]
    res, warns = {}, []
    for mk in ("US", "KR", "JP"):
        rows = (screens.get(mk) or {}).get("rows") or []
        if not rows:
            continue
        sd = scan_day(screens[mk]["asof"])
        with ThreadPoolExecutor(6) as ex:
            bars = dict(zip([r["code"] for r in rows], ex.map(lambda r: cached(mk, r["code"], r.get("market")), rows)))
        c = {}
        for r in rows:
            b, p = bars[r["code"]], num(r["price"])
            if not b or not p:
                warns.append(f"{mk} {r['code']} 주가 못 받음")
                continue
            c[r["code"]], k = weekly(b, sd, p, r.get("pct"), mk)
            if k != 1:
                warns.append(f"{mk} {r['code']} 가격 단위 맞춤 ×{k:.4g}")
        res[mk] = {"d": axis(sd), "c": c}
    (OUT / "px" / f"{day}.json").write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    return warns


def main():
    a = sys.argv[1:]
    days = [x for x in a if not x.startswith("--")]
    if "--all" in a:
        days = sorted(p.stem for p in (OUT / "data").glob("*.json"))
        if "--missing" in a:
            days = [d for d in days if not (OUT / "px" / f"{d}.json").exists()]
    for d in days:
        w = build(d)
        print("px", d, "· 경고", len(w))
        for x in w:
            print("  경고:", x)


if __name__ == "__main__":
    main()
