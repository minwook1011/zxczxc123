# -*- coding: utf-8 -*-
"""연금 가입자(후생연금) 5분 감시 — 2026-12-02 사용자: 「연금은 한 5분마다 확인」 「베이커런트·노스샌드부터 보내」.

  윈도 작업 스케줄러가 5분마다 부른다(Claude 토큰 안 씀).
  · 갱신 예정일(6532 원장 lead.next) 하루 전부터 실제로 바뀔 때까지만 연금기구 페이지의 「データ更新日」을 본다 — 그 밖의 날은 바로 끝.
  · 바뀐 걸 처음 본 시각을 tools/lead_pension_seen.json 에 남긴다(다음 달부터 뜨는 시간을 정확히 알기 위해).
  · 바뀌면 ① 베이커런트(6532)·노스샌드(446A) 값 조회 → 바로 사진 알림 ② 나머지 연금 기업 조회 → 요약 알림 ③ 사이트에 올림.

  python tools/lead_pension_watch.py          감시 1회
  python tools/lead_pension_watch.py --force  날짜 창과 상관없이 지금 확인
"""
import datetime as dt
import json
import os
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lead_update as U   # noqa: E402

ROOT = U.ROOT
LEAD = U.LEAD
SEEN = os.path.join(ROOT, "tools", "lead_pension_seen.json")
FIRST = ["6532", "446A"]
PY = sys.executable


def run(*a):
    return subprocess.run([PY, "-X", "utf8"] + list(a), cwd=ROOT)


def main():
    now = dt.datetime.now()
    co = json.load(open(os.path.join(LEAD, "6532.json"), encoding="utf-8"))
    known = (co.get("refs", {}).get("nk") or {}).get("date")       # 지금 원장에 반영된 연금기구 갱신일
    nxt = dt.date.fromisoformat(co["lead"]["next"]["date"])
    if "--force" not in sys.argv and not (nxt - dt.timedelta(days=1) <= now.date() <= nxt + dt.timedelta(days=7)):
        return
    import requests
    s = requests.Session()
    s.headers.update({"User-Agent": U.UA, "Accept-Language": "ja"})
    try:
        upd, _ = U.nk_page(s)
    except Exception as e:
        print(now.strftime("%m-%d %H:%M"), "연금기구 페이지 실패", e)
        return
    if known and upd.isoformat() <= known:
        print(now.strftime("%m-%d %H:%M"), "아직", upd)
        return
    # 바뀜 — 처음 본 시각 기록
    try:
        seen = json.load(open(SEEN, encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}
    seen.setdefault(upd.isoformat(), now.isoformat(timespec="minutes"))
    json.dump(seen, open(SEEN, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(now.strftime("%m-%d %H:%M"), "연금기구 갱신 확인", upd, "→ 베이커런트·노스샌드부터")
    run("tools/gpush.py", "--pull")
    run("tools/lead_update.py", *FIRST)
    run("tools/lead_alert_send.py", "--pension-only")               # 베이커런트·노스샌드 사진 알림(새 달만)
    idx = json.load(open(os.path.join(LEAD, "index.json"), encoding="utf-8"))
    rest = []
    for c in idx["cos"]:
        if c in FIRST:
            continue
        try:
            d = json.load(open(os.path.join(LEAD, c + ".json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if any(it.get("nenkin") or it.get("lk") for it in d["lead"]["items"]):
            rest.append(c)
    if rest:
        run("tools/lead_update.py", *rest)
        run("tools/lead_alert_send.py", "--pension-only")           # 나머지 요약
    run("tools/gpush.py", f"data: 연금 가입자 갱신 {upd}", "docs/data/jp/lead")


if __name__ == "__main__":
    main()
