# -*- coding: utf-8 -*-
"""확대 창 「10년」 주봉의 앞쪽(5년 일봉보다 옛날) — 2026-12-22 사용자(확대하면 10년치, 없는 것만 있는 만큼). 토큰 안 씀.

  결과  docs/data/jp/px10/<코드>.json  [[그 주 월요일, 시, 고, 저, 종, 거래량], …]  10년 전 ~ 약 4년 반 전(오래된 것 → 최근)
        docs/data/jp/px10/index.json   {"items": {코드: 첫 주}}
        최근 5년은 매일 갱신되는 일봉(px·pxall)을 화면(pxchart.js)이 주봉으로 묶어 이어 붙인다. 겹치는 주의 종가로 배율을 맞춰
        나중에 분할이 있어도 어긋나지 않는다 → 이 파일은 한 번 받으면 다시 받을 일이 없다(400일 지나면 새로 받음).
  python -X utf8 tools/build_px10.py [코드 …]     코드를 안 주면 px·pxall 에 있는 회사 가운데 아직 없는 곳만(이어받기)
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JP = os.path.join(ROOT, "docs", "data", "jp")
OUT = os.path.join(JP, "px10")
KST = timezone(timedelta(hours=9))
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{c}.T?range=10y&interval=1wk"


def weeks(code):
    req = urllib.request.Request(URL.format(c=code), headers={"User-Agent": "Mozilla/5.0"})
    r = json.loads(urllib.request.urlopen(req, timeout=20).read())["chart"]["result"][0]
    q, lim, out = r["indicators"]["quote"][0], datetime.now(KST) - timedelta(days=1640), []
    for i, t in enumerate(r.get("timestamp") or []):
        d = datetime.fromtimestamp(t, KST)
        v = [q[k][i] for k in ("open", "high", "low", "close")]
        if d > lim or any(x is None or x <= 0 for x in v):
            continue
        d -= timedelta(days=d.weekday())
        out.append([d.strftime("%Y-%m-%d")] + [round(x, 1) for x in v] + [q["volume"][i] or 0])
    return out


def one(c):
    for k in range(3):
        try:
            return c, weeks(c)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return c, []
            time.sleep(4 * (k + 1))
        except Exception:
            time.sleep(2)
    return c, None


def main(codes=None):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, "index.json")
    ix = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {"items": {}}
    if not codes:
        al = {f[:-5] for d in ("px", "pxall") for f in os.listdir(os.path.join(JP, d)) if len(f) == 9 and f.endswith(".json")}
        codes = sorted(c for c in al if c not in ix["items"])
    n = bad = 0
    with ThreadPoolExecutor(3) as ex:
        for i, (c, w) in enumerate(ex.map(one, codes), 1):
            if w is None:
                bad += 1
                continue
            ix["items"][c] = w[0][0] if w else ""          # 상장 5년 안 된 회사는 "" — 다시 묻지 않는다
            if w:
                open(os.path.join(OUT, c + ".json"), "w", encoding="utf-8", newline="\n").write(json.dumps(w, separators=(",", ":")))
                n += 1
            if i % 200 == 0:
                print(i, "/", len(codes), flush=True)
                json.dump(ix, open(p, "w", encoding="utf-8"), separators=(",", ":"))
    json.dump(ix, open(p, "w", encoding="utf-8"), separators=(",", ":"))
    print(f"10년 주봉 {n}곳 · 5년 안 된 곳 {len(codes) - n - bad} · 실패 {bad}")


if __name__ == "__main__":
    main(sys.argv[1:])
