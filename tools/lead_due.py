# -*- coding: utf-8 -*-
"""선행지표 발표 시각별 갱신 대상 · 미갱신 점검(2026-11-30 사용자).

  사용자: 「달력에 나온 날짜·시간대에 맞춰 업데이트하고, 한국 기준 오후 4시 반에 매일 싹 점검해서
           업데이트 안 한 거 있으면 알 수 있게」

  지표마다
    · 공표일 = 달력(lead_home)과 같은 규칙(lead_bt_q.avail_rule, 공용 통계는 파일의 next 날짜가 있으면 그 날)
    · 공표 시각(KST = JST) = 출처 기관으로 대충 묶음(SLOTS) — 일본 정부 통계 오전 8:30~8:50, 국토교통성 14:00,
      회사 월차·JNTO·협회는 오후~저녁
    · 받아야 할 달(want) = 공표 시각이 지난 가장 최근 자료 달
    · 원장의 마지막 달(last) < want 이면 「밀림」
  월차(회사)·연금·구글트렌드는 다른 자동 작업이 채우므로 점검만(own=False).

  python tools/lead_due.py                  지금 기준 밀린 것 전부(사람이 읽는 표)
  python tools/lead_due.py --slot 14        그 회차까지(10·14·18시 회차 — 14면 10·14) 직접 갱신 담당인데 밀린 것만, 기업 수 많은 순
  --limit 40                                 위에서 몇 개만(한 회차 작업량 제한)
  python tools/lead_due.py --now            30분 루프용: 공표 시각이 지났는데 안 들어온 직접 갱신 대상 중 25분 안에 안 본 것
  python tools/lead_due.py --tried K1 K2    받으러 가 봤는데 원천에 아직 없던 지표 키 기록(--now 가 25분 동안 건너뜀)
  python tools/lead_due.py --json           docs/data/jp/lead/due.json 도 씀(사이트·예약 작업용)
  python tools/lead_due.py --tg             밀린 게 있으면 텔레그램(100억 봇)으로 요약을 보냄
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lead_bt as B      # noqa: E402
import lead_bt_q as Q    # noqa: E402
import lead_release as RL   # noqa: E402  출처별 공표일·시각 표(tools/lead_release_times.json, 2026-12-02 전수조사)

KST = timezone(timedelta(hours=9))
ROOT, LEAD, MAC = B.ROOT, B.LEAD, B.MAC
OUT = os.path.join(LEAD, "due.json")
# 텔레그램 보낼 스크립트 — 2026-12-21 사용자: G드라이브(구글) 연결은 전부 원드라이브로.
# 개인 경로는 커밋 규칙상 코드에 적지 않는다 — 이 PC 의 사용자 환경변수 LEAD_TG_SCRIPT(원드라이브 동기화 폴더의
# vantage-0910\send_telegram.py)를 먼저 쓰고, 거기 봇 설정(telegram_bot.json, git 에 안 올라감)이 없으면 이 PC 의 100억 저장소로.
TG = [p for p in [os.environ.get("LEAD_TG_SCRIPT"), r"C:\dev\vantage-0910\send_telegram.py"] if p]
DRE = re.compile(r"(20\d\d)[-./년]\s*(\d{1,2})[-./월]\s*(\d{1,2})")

# (회차, 공표 시각 KST, 출처 단서) — 위에서부터 처음 맞는 것. 회차 = 그 지표를 받으러 가는 예약 작업 시각.
SLOTS = [
    (10, "08:30", ("総務省", "総務", "統計局", "家計調査", "消費者物価", "労働力", "サービス産業動態", "厚生労働省", "厚労省", "職業安定", "一般職業紹介")),
    (10, "08:50", ("財務省", "貿易統計", "日本銀行", "日銀", "企業物価", "サービス価格", "内閣府", "機械受注", "経済産業省", "経産省", "鉱工業",
                   "商業動態", "生産動態", "特定サービス", "e-Stat", "法務省", "出入国")),
    (10, "前夜", ("Census", "BLS", "FRED", "PPI", "US ", "미국", "Fed", "Wards", "BEA")),
    (10, "09:00", ("관세청", "산업통상", "무역협회", "한국")),
    (14, "14:00", ("国土交通省", "国交省", "建築着工", "住宅着工", "建設工事受注", "観光庁", "宿泊旅行", "百貨店協会", "チェーンストア",
                   "MOPS", "대만", "TSMC", "臺灣", "台湾")),
    (18, "16:15", ("JNTO", "政府観光局", "訪日外客")),
]
SLOT_DEFAULT = (18, "15:00~17:00")
RUN_AT = {10: "09:00", 14: "14:30", 18: "17:00"}   # 이 시각부터 「나왔어야 함」으로 보고 30분마다 다시 확인(2026-12-01 사용자)
TRIES = os.path.join(ROOT, "tools", "lead_due_tries.json")   # 받으러 가 봤는데 아직 없던 기록 {키|받을 달: [횟수, 마지막 시각]}
RETRY_MIN, MAX_TRIES = 25, 24   # 25분 안에 본 건 건너뜀 · 같은 달을 24번(30분 간격 약 이틀 근무시간) 못 찾으면 하루 한 번으로 늦추고 점검 알림에 표시


def slot_of(text):
    for s, t, keys in SLOTS:
        if any(k in text for k in keys):
            return s, t
    return SLOT_DEFAULT


def first_date(s):
    m = DRE.search(s or "")
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def last_month(pts):
    ms = [str(p[0])[:7] for p in pts or [] if p and len(p) > 1 and p[1] is not None]
    return max(ms) if ms else None


def slot_of_time(hhmm):
    h = int(hhmm[:2])
    return 10 if h < 12 else 14 if h < 16 else 18


def pub_rule(text, av, why, at):
    """출처 문구로 간행물을 찾아 공표일 규칙·시각을 덮어씀 → (av, why, 시각, 간행물 id)"""
    p = RL.match(text)
    if not p:
        return av, why, at, None
    if p.get("day"):
        av = (lambda e, p=p: RL.release_date(p, e).isoformat())
        why = f"{p['name']} — {p['note']}" if p.get("note") else p["name"]
    return av, why, p["time"], p["id"]


def want_month(av, exact, now, hhmm):
    """공표 시각이 지난 가장 최근 자료 달과 그 공표일. 오늘 공표분은 그 지표의 공표 시각(hhmm)이 지나야 셈."""
    cur = B.mi(now.date().isoformat()[:7])
    rel = []
    for m in range(cur - 4, cur + 2):
        try:
            rel.append([date.fromisoformat(av(m)), m])
        except ValueError:
            pass
    if exact and rel:   # 공표일이 정해진 달은 가장 가까운 추정을 바꿔 끼움(lead_home 과 같음)
        k = min(range(len(rel)), key=lambda i: abs((rel[i][0] - exact).days))
        if abs((rel[k][0] - exact).days) <= 20:
            rel[k][0] = exact
    hh, mm = map(int, hhmm.split(":"))
    best = None
    for d, m in rel:
        if d < now.date() or (d == now.date() and (now.hour, now.minute) >= (hh, mm)):
            if best is None or m > best[1]:
                best = (d, m)
    nxt = min((d for d, m in rel if d > now.date() or (d == now.date() and (now.hour, now.minute) < (hh, mm))), default=None)
    return best, nxt


def collect(now):
    ix = json.load(open(os.path.join(LEAD, "index.json"), encoding="utf-8"))
    alias = json.load(open(os.path.join(MAC, "index.json"), encoding="utf-8"))["alias"]
    rows = {}
    macro_users = {}
    for c in ix["cos"]:
        try:
            co = json.load(open(os.path.join(LEAD, c + ".json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        L = co.get("lead") or {}
        for it in L.get("items") or []:
            if it.get("nx"):   # 발표일을 원장이 직접 들고 있음(한국 — lead_kr.py)
                continue
            if it.get("daily"):    # 일별 시세(국제 대두값 등) — 매일 lead_soy·lead_brent 가 채움
                continue
            if it.get("annual"):   # 연 1회 공표(두붓집 수 등) — 월 단위 밀림 점검 대상 아님(2026-12-02)
                continue
            kind = it.get("kind") or ""
            name = it.get("t") or it.get("short") or ""
            how = " ".join(str(s.get("how") or "") + " " + str(s.get("freq") or "") for s in it.get("src") or [])
            rel = how.split("공표:")[-1] if "공표:" in how else how
            doc = " ".join(str(s.get("doc") or "") for s in it.get("src") or [])
            url = next((s.get("url") for s in it.get("src") or [] if s.get("url")), "")
            if kind == "monthly" or name.startswith("월차"):
                cat, own = "월차", True    # 2026-12-08: 월차를 채우는 자동 작업이 없었음 — 100억 월차 원장에 있는 회사는 lead_monthly_sync 가, 나머지는 30분 작업(jp_monthly)이 채움
            elif kind == "trends" or name.startswith("구글트렌드"):
                cat, own = "트렌드", False
            elif kind == "pension":
                cat, own = "연금", False
            else:
                cat, own = "원장", True
            av, why = Q.avail_rule(kind, name, rel)
            at0 = {"월차": "15:30", "트렌드": "09:00", "연금": "16:30"}.get(cat, "17:00")
            av, why, t, pid = pub_rule(doc + " " + name, av, why, at0) if own or cat == "연금" else (av, why, at0, None)
            s = slot_of_time(t)
            best, nxt = want_month(av, None, now, t)
            if not best:
                continue
            last = last_month(it.get("pts"))
            rows[f"i:{c}:{it.get('id')}"] = {"key": f"i:{c}:{it.get('id')}", "type": cat, "own": own, "n": name[:70], "cos": [c],
                                             "file": f"docs/data/jp/lead/{c}.json", "item": it.get("id"), "src": doc[:120], "url": url,
                                             "rule": why, "slot": s, "at": t, "pub": pid, "rel": best[0].isoformat(), "want": B.ms(best[1]),
                                             "last": last, "next": nxt.isoformat() if nxt else None}
        for m in L.get("macro") or []:
            a = alias.get(m.get("id"))
            if a:
                macro_users.setdefault(a["file"], set()).add(c)
    for f, users in macro_users.items():
        try:
            md = json.load(open(os.path.join(MAC, f), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        name = md.get("name") or f[:-5]
        av, why = Q.avail_rule("macro", name, md.get("release") or "")
        av, why, t, pid = pub_rule((md.get("src") or "") + " " + name + " " + f, av, why, "17:00")
        s = slot_of_time(t)
        ex = first_date(md.get("next"))
        if pid and "예상" in str(md.get("next")):   # 파일에 적힌 날짜가 추정이면 공표일 규칙을 쓴다(2026-12-07 — 가계조사 12/5(토) 추정이 규칙 12/8 을 덮어 「밀림」으로 잘못 나옴)
            ex = None
        best, nxt = want_month(av, ex, now, t)
        if not best:
            continue
        last = max((x for x in (last_month(se.get("pts")) for se in md.get("series") or []) if x), default=None)
        rows["m:" + f] = {"key": "m:" + f, "type": "공용", "own": True, "n": name[:70], "cos": sorted(users), "file": f"docs/data/jp/lead/macro/{f}",
                          "src": (md.get("src") or "")[:120], "url": md.get("url") or "", "rule": why + (f" · next {md['next']}" if md.get("next") else ""),
                          "slot": s, "at": t, "pub": pid, "rel": best[0].isoformat(), "want": B.ms(best[1]), "last": last, "next": nxt.isoformat() if nxt else None}
    for r in rows.values():
        r["late"] = (r["last"] or "0000-00") < r["want"]
        r["days"] = (now.date() - date.fromisoformat(r["rel"])).days
    return list(rows.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slot", type=int)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tg", action="store_true")
    ap.add_argument("--rel", action="store_true", help="지표별 다음 발표일 rel.json 만 다시 씀(매시간 배치용)")
    ap.add_argument("--all", action="store_true", help="밀리지 않은 것도 출력")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--now", action="store_true")
    ap.add_argument("--tried", nargs="*")
    a = ap.parse_args()
    now = datetime.now(KST)
    try:
        tries = json.load(open(TRIES, encoding="utf-8"))
    except (OSError, ValueError):
        tries = {}
    rows = collect(now)
    if a.tried is not None:
        want = {r["key"]: r["want"] for r in rows}
        for k in a.tried:
            t = tries.get(f"{k}|{want.get(k, '')}") or [0, ""]
            tries[f"{k}|{want.get(k, '')}"] = [t[0] + 1, now.isoformat(timespec="minutes")]
        json.dump(tries, open(TRIES, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print("기록", len(a.tried))
        return
    late = [r for r in rows if r["late"]]
    # 오래 밀린 건 원천이 끊긴 것일 수 있음(공표 중단·이력 없는 지표) — 120일 넘으면 따로
    stale = [r for r in late if r["days"] > 120]
    fresh = [r for r in late if r["days"] <= 120]
    def skip(r):
        t = tries.get(f"{r['key']}|{r['want']}")
        if not t:
            return False
        age = (now - datetime.fromisoformat(t[1])).total_seconds() if t[1] else 1e9
        # 24번(약 이틀)까진 30분마다, 그 뒤엔 공표일 추정이 틀린 것 — 버리지 않고 하루 한 번(20시간 간격)만 다시 봄
        return age < (RETRY_MIN * 60 if t[0] < MAX_TRIES else 20 * 3600)
    if a.now:
        sel = [r for r in fresh if r["own"] and not skip(r)]
        # 같은 원천(간행물)끼리 묶어 한 번 받아 여러 지표를 채우게 — 큰 묶음·오래 밀린 것부터(2026-12-08: 한 회차에 몇 개만 하고 끝나 169개가 한 번도 안 돌았음)
        grp = {}
        for r in sel:
            grp.setdefault(r.get("pub") or r["src"][:30], []).append(r)
        order = sorted(grp.values(), key=lambda g: (-max(x["days"] for x in g) // 7, -len(g)))
        sel = [r for g in order for r in sorted(g, key=lambda r: (-len(r["cos"]), r["n"]))]
    elif a.slot:
        sel = [r for r in fresh if r["own"] and r["slot"] <= a.slot]
    else:
        sel = rows if a.all else fresh
    if not a.now:
        sel.sort(key=lambda r: (-len(r["cos"]), r["type"] != "공용", -r["days"], r["n"]))
    if a.limit:
        sel = sel[:a.limit]
    for r in sel:
        print(f"[{r['slot']}시·{r['at']}] <{r.get('pub') or '-'}> {r['type']} {r['key']} {r['n']} | 받을 달 {r['want']}(공표 {r['rel']}) · 지금 {r['last']} · 기업 {len(r['cos'])} · {r['file']}")
    by = {}
    for r in fresh:
        by.setdefault(r["type"], 0)
        by[r["type"]] += 1
    print(f"\n지표 {len(rows)} · 밀림 {len(fresh)} {by} · 120일 넘게 끊김 {len(stale)}")
    if a.json:
        json.dump({"updated": now.isoformat(timespec="minutes"), "n": len(rows), "late": len(fresh),
                   "items": sorted(fresh, key=lambda r: (-r["days"], r["n"])),
                   "stale": [{k: r[k] for k in ("key", "n", "file", "want", "last", "rel")} for r in stale]},
                  open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    if a.json or a.rel:
        # 지표별 다음 발표일(사이트의 「다음 발표」 — 2026-12-07 사용자: 「각 지표들 발표일도 넣어줘」 「다 같게 표시되는디」)
        # [날짜, 시각, 규칙, 밀림(공표일 지났는데 미반영)=1, 받을 달] — 밀렸으면 날짜 = 지난 공표일, 아니면 다음 공표 예정일
        rules = []   # 규칙 문구는 여러 지표가 같이 쓰므로 번호로(파일 크기)

        def cell(r):
            t = (r["rule"] or "").split(" · next ")[0][:90]
            if t not in rules:
                rules.append(t)
            return [r["rel"] if r["late"] else (r["next"] or ""), r["at"], rules.index(t), 1 if r["late"] else 0,
                    r["want"] if r["late"] else B.ms(B.mi(r["want"]) + 1)]
        rel = {"updated": now.date().isoformat(), "r": rules, "i": {}, "m": {}}
        for r in rows:
            if r["type"] == "트렌드":      # 구글트렌드는 매일 다시 받는다(lead_trends_daily) — 화면이 따로 표시
                continue
            if r["key"].startswith("m:"):
                rel["m"][r["key"][2:]] = cell(r)
            else:
                rel["i"].setdefault(r["cos"][0], {})[r["item"]] = cell(r)
        json.dump(rel, open(os.path.join(LEAD, "rel.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if a.tg and fresh:
        own = [r for r in fresh if r["own"]]
        lines = [f"📅 선행지표 점검 {now:%m-%d %H:%M} — 밀린 지표 {len(fresh)}개 (직접 갱신 대상 {len(own)})"]
        for r in sorted(fresh, key=lambda r: (-len(r["cos"]), -r["days"]))[:15]:
            lines.append(f"· {r['n'][:40]} — {r['want']} 미반영(공표 {r['rel'][5:]}, {r['last'] or '없음'}까지) · {len(r['cos'])}곳")
        if len(fresh) > 15:
            lines.append(f"…외 {len(fresh) - 15}개")
        lines.append("https://minwook1011.github.io/zxczxc123/lead.html")
        for p in TG:
            if os.path.exists(p) and (os.path.exists(os.path.join(os.path.dirname(p), "telegram_bot.json")) or os.environ.get("TELEGRAM_BOT_TOKEN")):
                subprocess.run([sys.executable, p, "--text", "\n".join(lines)], cwd=os.path.dirname(p))
                break
        else:
            print("텔레그램 보낼 스크립트 없음:", TG)


if __name__ == "__main__":
    main()
