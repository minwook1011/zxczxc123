# -*- coding: utf-8 -*-
"""아티스트 팬 규모(대용) — 공식 유튜브 채널 구독자 수를 매일 기록해 월별 증가율을 낸다(2026-12-07 사용자: 「팬클럽 수 증가율도 월별로」).

  팬클럽 회원 수는 어느 팀도 공개하지 않는다(2026-12-07 조사) → 공식 유튜브 구독자 수를 대용으로 쓴다.
  · 원장 co.fc.cards[] = {nm, yt: 채널 주소 꼬리(@handle 또는 channel/UC…), d: [[날짜, 구독자]], pts: [[YYYY-MM, 그 달 마지막 값]]}
  · 유튜브 채널 정보(/about) 페이지의 구독자 수를 읽는다 — 유튜브가 3자리로 반올림해 보여 줌(919K = 91.9만).
  · 같은 날 두 번 돌면 덮어씀. 못 읽으면 건너뜀(값을 지어내지 않음).
  python tools/lead_fans.py            원장에 co.fc 가 있는 회사 전부
"""
import datetime as dt
import glob
import json
import os
import re
import sys
import time

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAD = os.path.join(ROOT, "docs", "data", "jp", "lead")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
MUL = {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}


def subs(s, tail):
    """채널 정보(/about) 페이지의 aboutChannelViewModel 「subscriberCountText」 = 그 채널 자신의 구독자 수(채널 첫 화면의 숫자는 추천 채널 것이 섞여 있어 안 씀)"""
    t = s.get("https://www.youtube.com/" + tail.rstrip("/") + "/about", timeout=30).text
    title = re.search(r'<meta property="og:title" content="([^"]+)"', t)
    title = title.group(1) if title else None
    i = t.find("aboutChannelViewModel")
    m = re.search(r'"subscriberCountText":"([\d.,]+)([KMB]?) subscribers"', t[i:] if i >= 0 else "")
    if not m:
        return None, title
    return int(round(float(m.group(1).replace(",", "")) * MUL[m.group(2)])), title


def main():
    today = dt.date.today().isoformat()
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    for f in sorted(glob.glob(os.path.join(LEAD, "*.json"))):
        if len(os.path.basename(f)) != 9:
            continue
        try:
            d = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        fc = d.get("fc")
        if not fc or not fc.get("cards"):
            continue
        ch = False
        for c in fc["cards"]:
            if not c.get("yt"):
                continue
            try:
                v, title = subs(s, c["yt"])
            except Exception as e:
                print(d["c"], c["nm"], "실패", str(e)[:80])
                continue
            time.sleep(2)
            if not v:
                print(d["c"], c["nm"], "구독자 못 읽음", title)
                continue
            D = [x for x in c.get("d") or [] if x[0] != today] + [[today, v]]
            D.sort()
            c["d"] = D[-800:]
            last = {}
            for day, n in D:
                last[day[:7]] = n
            c["pts"] = sorted([k, n] for k, n in last.items())
            ch = True
            print(d["c"], c["nm"], v)
        if ch:
            fc["asof"] = today
            json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
