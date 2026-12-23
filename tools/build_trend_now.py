# -*- coding: utf-8 -*-
"""지금 뜨는 검색어(구글 트렌드 Trending now) → docs/data/trends/now.json — 시장 › 검색 트렌드 › 구글 선정 순위.

2026-12-23 사용자: 「시장 검색트랜드도 api 연결할 수 있으면 해주셈」
- 구글은 브라우저에서 바로 읽는 것을 막아서(CORS) PC 가 매시간 대신 받아 올린다(lead_trends_daily.bat 맨 앞, Claude 토큰 안 씀).
- RSS 는 나라마다 한 번에 10개뿐이라 받을 때마다 쌓아 최근 7일치를 둔다. 처음 한 번은 100억 사이트 rank.json 의 7일치를 이어받는다.
- 100억 쪽 자동 작업(3시간마다, 실제로는 하루 서너 번)은 그대로 두고, 화면은 둘 중 새 것을 쓴다.
- 일본어·영어 검색어는 구글 번역으로 한국어를 붙인다. 이미 번역한 것은 다시 묻지 않는다.
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "data", "trends", "now.json")
SEED = "https://minwook1011.github.io/vantage-0910/data/trends/rank.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
HT = "{https://trends.google.com/trending/rss}"
UTC = dt.timezone.utc


def get(url, t=15):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=t).read()


def need(s):
    return bool(s) and not re.search(r"[가-힣]", s) and bool(re.search(r"[A-Za-z\u3040-\u30ff\u4e00-\u9fff]", s))


def ko_all(rows):
    """[(담을 곳, 원문)] — 여러 줄을 한 번에 번역해 ko 칸을 채운다. 번역해도 그대로인 말(고유명사 등)은 빈 글자로 남겨 다시 묻지 않는다."""
    todo = [(d, s) for d, s in rows if not d.get("ko") and d.get("ko") != "" and need(s)]
    ok = 0
    while todo:
        part, n = [], 0
        while todo and len(part) < 25 and n + len(todo[0][1]) < 1500:
            part.append(todo.pop(0))
            n += len(part[-1][1]) + 1
        if not part:
            todo.pop(0)
            continue
        try:
            txt = "\n".join(re.sub(r"\s+", " ", s) for _, s in part)
            j = json.loads(get("https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ko&dt=t&q=" + urllib.parse.quote(txt), 15))
            out = "".join(x[0] for x in j[0] if x and x[0]).split("\n")
            if len(out) != len(part):
                raise ValueError(f"줄 수 다름 {len(part)}→{len(out)}")
            for (d, s), k in zip(part, out):
                k = k.strip()
                d["ko"] = k if k and k != s else ""
                ok += bool(d["ko"])
        except Exception as e:
            print("  번역 실패:", str(e)[:80])       # 이번 묶음은 다음 시간에 다시
        time.sleep(0.4)
    return ok


def traffic(s):
    m = re.match(r"([\d,]+)\s*([KkMm만천]?)", s or "")
    if not m:
        return 0
    return int(m.group(1).replace(",", "")) * {"k": 1000, "천": 1000, "m": 1000000, "만": 10000}.get(m.group(2).lower(), 1)


def merge(geo, old, now):
    pool = {x["q"]: x for x in old if now - dt.datetime.fromisoformat(x["t"]) < dt.timedelta(days=7)}
    n = 0
    for it in ET.fromstring(get("https://trends.google.com/trending/rss?geo=" + geo)).iter("item"):
        q = (it.findtext("title") or "").strip()
        if not q:
            continue
        n += 1
        try:
            t = dt.datetime.strptime((it.findtext("pubDate") or "").strip(), "%a, %d %b %Y %H:%M:%S %z").astimezone(UTC)
        except ValueError:
            t = now
        news = [{"ti": (e.findtext(HT + "news_item_title") or "").strip(), "u": (e.findtext(HT + "news_item_url") or "").strip(),
                 "s": (e.findtext(HT + "news_item_source") or "").strip()} for e in it.findall(HT + "news_item")[:1]]
        tr, x = traffic(it.findtext(HT + "approx_traffic")), pool.get(q)
        if x:
            if t - dt.datetime.fromisoformat(x["t"]) > dt.timedelta(hours=20):   # 다시 급등했으면 새 시각으로
                x["t"], x["tr"] = t.isoformat(timespec="minutes"), tr
            x["tr"], x["last"] = max(x["tr"], tr), now.isoformat(timespec="minutes")
            if news and (not x.get("news") or news[0]["ti"] != x["news"][0].get("ti")):
                x["news"] = news
        else:
            pool[q] = {"q": q, "tr": tr, "t": t.isoformat(timespec="minutes"), "last": now.isoformat(timespec="minutes"), "news": news}
    out = sorted(pool.values(), key=lambda x: x["t"], reverse=True)
    for x in out:
        x.pop("pic", None)
        x["news"] = (x.get("news") or [])[:1]      # 화면은 첫 기사만 쓴다
    return out, n


def main():
    now = dt.datetime.now(UTC)
    try:
        old = json.load(open(OUT, encoding="utf-8"))
    except (OSError, ValueError):
        old = json.loads(get(SEED, 30))
    tn, got = {}, 0
    for g in ("US", "JP", "KR"):
        prev = (old.get("trending") or {}).get(g) or []
        try:
            tn[g], n = merge(g, prev, now)
            got += n
            print(g, "받음", n, "· 7일", len(tn[g]))
        except Exception as e:
            tn[g] = prev
            print(g, "실패:", str(e)[:80])
    for g in ("JP", "US"):
        rows = [(x, x["q"]) for x in tn[g]] + [(e, e.get("ti")) for x in tn[g] for e in x["news"]]
        print(g, "번역", ko_all(rows))
    if not got:
        sys.exit(3)          # 하나도 못 받음 — 올리지 않는다
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc = {"updated": now.astimezone(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M KST"), "trending": tn}
    json.dump(doc, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
