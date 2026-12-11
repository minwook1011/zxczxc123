# -*- coding: utf-8 -*-
"""스몰캡 스크리닝 회사 이름을 한국어로 — tools/small_names_ko.json(코드 → 한국어 이름) 캐시를 채운다.

2026-12-11 사용자: 스몰캡 스크리닝 일본어 이름을 한국어로(일본어를 못 읽음).
  1) 사이트에 이미 있는 한국어 이름(sectors·jx·q3·px·stage1·월차)을 먼저 쓰고
  2) 없으면 구글 번역(gtx, ja→ko)으로 옮겨 캐시에 남긴다. 한 번 옮긴 이름은 다시 묻지 않는다.
build_small.py 가 이름을 정할 때 이 캐시를 본다. 따로: python tools/small_names_ko.py
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", "small_names_ko.json")
DATA = os.path.join(ROOT, "docs", "data", "jp")
HANGUL = re.compile("[가-힣]")


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def site_names():
    out = {}
    srcs = [("jx.json", lambda d: d.get("items", {})), ("px/q3.json", lambda d: d.get("items", {})),
            ("sectors.json", lambda d: d.get("items", {})), ("px/index.json", lambda d: d.get("items", {})),
            ("stage1.json", lambda d: {r["c"]: r for r in d.get("rows", [])}),
            ("monthly/hub.json", lambda d: {x["c"]: x for x in d.get("items", [])})]
    for f, get in srcs:
        for c, v in get(load(os.path.join(DATA, f), {})).items():
            n = (v or {}).get("n")
            if n and HANGUL.search(n) and c not in out:
                out[c] = n
    return out


def gtx(lines):
    q = "\n".join(lines)
    url = "https://translate.googleapis.com/translate_a/single?" + urllib.parse.urlencode({"client": "gtx", "sl": "ja", "tl": "ko", "dt": "t", "q": q})
    r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
    txt = "".join(seg[0] for seg in r[0] if seg and seg[0])
    out = [x.strip() for x in txt.split("\n")]
    return out if len(out) == len(lines) else None


def tidy(n):
    n = re.sub(r"\s*(주식회사|㈜|\(주\))\s*", "", n).strip()
    return n


def fill(items):
    """items = {코드: 일본어 이름}. 캐시를 채우고 {코드: 한국어 이름}을 돌려준다"""
    cache = load(CACHE, {})
    site = site_names()
    todo = []
    for c, jn in items.items():
        if c in site:
            cache[c] = site[c]
        elif c not in cache and jn:
            todo.append((c, jn))
    for i in range(0, len(todo), 40):
        part = todo[i:i + 40]
        try:
            tr = gtx([jn for _, jn in part])
        except Exception as e:
            print("  번역 실패", e)
            tr = None
        if tr is None:   # 줄 수가 어긋나면 하나씩
            tr = []
            for _, jn in part:
                try:
                    tr.append((gtx([jn]) or [""])[0])
                except Exception:
                    tr.append("")
                time.sleep(0.3)
        for (c, _), k in zip(part, tr):
            if k and HANGUL.search(k):
                cache[c] = tidy(k)
        time.sleep(0.5)
    json.dump(dict(sorted(cache.items())), open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return cache


if __name__ == "__main__":
    p = os.path.join(DATA, "small", "index.json")
    d = load(p, {})
    it = d.get("items", {})
    ko = fill({c: v.get("jn") or v.get("n") for c, v in it.items()})
    n = 0
    for c, v in it.items():
        if ko.get(c):
            v["n"] = ko[c]
            n += 1
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"한국어 이름 {n}/{len(it)}")
