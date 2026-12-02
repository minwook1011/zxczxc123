# -*- coding: utf-8 -*-
"""연금 가입자(후생연금) 5분 감시 — 2026-12-02 사용자: 「연금은 한 5분마다 확인」 「베이커런트·노스샌드부터 보내」.

  윈도 작업 스케줄러가 5분마다 부른다(Claude 토큰 안 씀).
  · 갱신 예정일(6532 원장 lead.next) 하루 전부터 실제로 바뀔 때까지만 연금기구 페이지의 「データ更新日」을 본다 — 그 밖의 날은 바로 끝.
  · 바뀐 걸 처음 본 시각을 tools/lead_pension_seen.json 에 남긴다(다음 달부터 뜨는 시간을 정확히 알기 위해).
  · 바뀌면 ① 베이커런트(6532)·노스샌드(446A) 값 조회 → 사이트에 올림 → 사이트 반영 확인 → 사진 알림 ② 나머지 연금 기업 조회 → 올림 → 요약 알림.

  python tools/lead_pension_watch.py          감시 1회
  python tools/lead_pension_watch.py --force  날짜 창과 상관없이 지금 확인
"""
import datetime as dt
import json
import os
import subprocess
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lead_update as U   # noqa: E402

ROOT = U.ROOT
LEAD = U.LEAD
SEEN = os.path.join(ROOT, "tools", "lead_pension_seen.json")
FIRST = ["6532", "446A"]
PY = sys.executable
SITE = "https://minwook1011.github.io/zxczxc123/data/jp/lead/"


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
    print(now.strftime("%m-%d %H:%M"), "연금기구 갱신 확인", upd, "→ 베이커런트·노스샌드부터", flush=True)
    # 순서(2026-12-02 사용자: 「사이트에 업데이트하고 올려야지」): 값 조회 → 사이트에 올림 → 사이트 반영 확인 → 알림
    run("tools/lead_update.py", *FIRST)
    push(upd, FIRST)
    wait_live(upd)
    run("tools/lead_alert_send.py", "--pension-only")               # 베이커런트·노스샌드 사진 알림(새 달만)
    rest = pension_cos()
    if rest:
        run("tools/lead_update.py", *rest)
        push(upd, rest)
        run("tools/lead_alert_send.py", "--pension-only")           # 나머지 요약


def pension_cos():
    idx = json.load(open(os.path.join(LEAD, "index.json"), encoding="utf-8"))
    rest = []
    for c in idx["cos"]:
        if c in FIRST:
            continue
        try:
            d = json.load(open(os.path.join(LEAD, c + ".json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if any(it.get("kind") == "pension" for it in d["lead"]["items"]):
            rest.append(c)
    return rest


def git(*a, cwd=ROOT):
    return subprocess.run(["git"] + list(a), cwd=cwd, capture_output=True, text=True, encoding="utf-8")


def push(upd, codes):
    """이 체크아웃(main)이 원격과 엇갈려 있어도 되게 — 원격 최신(origin/main)으로 임시 작업 폴더를 만들어
    연금 지표·갱신일만 덮어 커밋·푸시(다른 작업의 변경은 그대로 둠). 밀리면 3번까지 다시."""
    W = os.path.join(os.path.dirname(ROOT), "_wt_pension")
    for i in range(3):
        git("worktree", "remove", "--force", W)
        git("worktree", "prune")
        git("fetch", "-q", "origin")
        r = git("worktree", "add", "-q", "--detach", W, "origin/main")
        if r.returncode:
            print("작업 폴더 실패", r.stderr[:200])
            return False
        n = 0
        for c in codes:
            src, dst = os.path.join(LEAD, c + ".json"), os.path.join(W, "docs", "data", "jp", "lead", c + ".json")
            try:
                s, d = json.load(open(src, encoding="utf-8")), json.load(open(dst, encoding="utf-8"))
            except (OSError, ValueError):
                continue
            sp = {it["id"]: it for it in s["lead"]["items"] if it.get("kind") == "pension"}
            if not sp or (d.get("refs") or {}).get("nk") == (s.get("refs") or {}).get("nk"):
                continue
            d["lead"]["items"] = [sp.get(it["id"], it) if it.get("kind") == "pension" else it for it in d["lead"]["items"]]
            d.setdefault("refs", {})["nk"] = s["refs"]["nk"]
            d["lead"]["next"] = s["lead"]["next"]
            json.dump(d, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            n += 1
        ok = True
        if n:
            git("add", "docs/data/jp/lead", cwd=W)
            git("-c", "user.name=minwook1011", "-c", "user.email=minwook1011@users.noreply.github.com", "commit", "-q", "-m",
                f"data: 연금 가입자 갱신 {upd} ({n}곳)\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>", cwd=W)
            ok = git("push", "-q", "origin", "HEAD:main", cwd=W).returncode == 0
        git("worktree", "remove", "--force", W)
        print("사이트에 올림" if ok else "푸시 밀림 — 다시", n, "곳", flush=True)
        if ok:
            return True
        time.sleep(10)
    return False


def wait_live(upd, mins=8):
    """사이트(GitHub Pages)에 새 갱신일이 보일 때까지 최대 mins분 기다림 — 알림 링크를 눌렀을 때 새 값이 보이게"""
    import requests
    for i in range(mins * 3):
        try:
            d = requests.get(f"{SITE}6532.json?t={time.time()}", timeout=15).json()
            if (d.get("refs") or {}).get("nk", {}).get("date") == upd.isoformat():
                print("사이트 반영 확인", dt.datetime.now().strftime("%H:%M"), flush=True)
                return True
        except Exception:
            pass
        time.sleep(20)
    print("사이트 반영 아직 — 알림은 먼저 보냄", flush=True)
    return False

if __name__ == "__main__":
    main()
