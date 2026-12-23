# -*- coding: utf-8 -*-
"""선행지표 발표 일정 텔레그램(@mw_keydata_bot) — 2026-12-01 사용자.

  사용자: 「매주 일요일 저녁 6시에 그 일주일 달력 보내 주고, 매일 오전 5시에 그날 뭐뭐 지표 뜨는지 일정 보내 줘」
  2026-12-23 사용자: 일정은 주 1회, 월요일 06:00 에 그 주 일주일치만 — 매일 05시(--daily)는 작업 스케줄러에서 꺼 둠

  자료  docs/data/jp/lead/calendar.json(사이트 선행지표 달력, lead_home.py) + 연금 가입자 갱신일(6532 원장 lead.next)
  매일  (평일만, 2026-12-12 사용자: 주말에는 안 오게) 그날 나오는 지표를 시간대(lead_due.slot_of — 아침 정부 통계 / 오후 / 저녁 월차·JNTO)와 종류별로, 쓰는 기업 많은 순
  매주  월~일 7칸 달력 사진(날마다 개수·종류·주요 지표) + 한 줄 요약

  python tools/lead_cal_send.py --daily [YYYY-MM-DD]     (기본 오늘)
  python tools/lead_cal_send.py --weekly [YYYY-MM-DD]    (그 날이 든 주 월~일, 기본: 일요일이면 다음 주, 아니면 이번 주)
  --dry  보내지 않고 출력·사진만
"""
import argparse
import collections
import html
import json
import os
import sys
from datetime import date, datetime, timedelta

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lead_alert_send as S   # noqa: E402  (봇 토큰·보내기)
import lead_release as RL     # noqa: E402  (출처별 공표 시각, 2026-12-02 전수조사)

LEAD = S.LEAD
SITE = "https://minwook1011.github.io/zxczxc123/lead.html"
WD = "월화수목금토일"
CAT_ICON = {"통계": "📊", "무역": "🚢", "월차": "🏪", "다른 회사 월차": "🏭", "트렌드": "🔎", "연금": "👥"}


def md(d):
    return f"{d.month}/{d.day}({WD[d.weekday()]})"


def load():
    cal = json.load(open(os.path.join(LEAD, "calendar.json"), encoding="utf-8"))
    names = {}
    try:
        names = {x["c"]: x["n"] for x in json.load(open(os.path.join(LEAD, "cards.json"), encoding="utf-8"))["cards"]}
    except (OSError, ValueError, KeyError):
        pass
    ev, seen = [], {}
    for e in cal["ev"]:   # 같은 날 같은 이름(기업마다 따로 잡힌 같은 통계)은 하나로
        if e["k"] == "pension":
            continue
        k = (e["d"], e["n"])
        if k in seen:
            seen[k]["cos"] = seen[k]["cos"] + [c for c in e["cos"] if c not in seen[k]["cos"]]
            seen[k]["est"] = seen[k]["est"] and e["est"]
        else:
            seen[k] = dict(e)
            ev.append(seen[k])
    # 연금 가입자 갱신일 — 달력의 규칙 추정(5일) 대신 원장의 실제 예정일(둘째 영업일)
    try:
        nx = json.load(open(os.path.join(LEAD, "6532.json"), encoding="utf-8"))["lead"]["next"]
        pen = [e for e in cal["ev"] if e["k"] == "pension"]
        cos = sorted({c for e in pen for c in e["cos"]}, key=lambda c: (S.PENSION_FIRST.index(c) if c in S.PENSION_FIRST else 99, c))
        ev.append({"d": nx["date"], "k": "pension", "n": "연금 가입자 수 갱신", "cat": "연금", "est": False, "m": (nx.get("basis") or "")[:7],
                   "cos": cos or S.PENSION_FIRST, "bt": [], "src": "日本年金機構"})
    except (OSError, ValueError, KeyError):
        pass
    return ev, names


def slot(e):
    """공표 시각 'HH:MM'(연금은 '연금') — 출처 표에 없으면 '시각 미정'"""
    if e["cat"] == "연금":
        return "연금"
    if e["cat"] == "월차":
        return "15:30"
    p = RL.match((e.get("src") or "") + " " + e["n"] + " " + e.get("k", ""))
    return p["time"] if p else "시각 미정"


def slot_label(t):
    if t == "연금":
        return "👥 연금 (16:30 무렵 · 5분마다 확인, 뜨면 바로 알림)"
    if t == "시각 미정":
        return "⏰ 시각 미정"
    return f"⏰ {t}"


def slot_key(t):
    return "00:00" if t == "연금" else "99:99" if t == "시각 미정" else t


def daily(day, ev, names):
    es = [e for e in ev if e["d"] == day.isoformat()]
    head = f"📅 {md(day)} 선행지표 발표 일정"
    if not es:
        return head + "\n\n오늘은 예정된 지표 발표가 없어요.\n\n📅 달력 보기 " + SITE + "#cal/" + day.isoformat()
    by = collections.defaultdict(list)
    for e in es:
        by[slot(e)].append(e)
    out = [head + f" — {len(es)}개" + (" (날짜 추정 포함)" if any(e["est"] for e in es) else "")]
    for s in sorted(by, key=slot_key):
        L = sorted(by[s], key=lambda e: (e["cat"] != "연금", -len(e["cos"]), e["n"]))
        out.append(slot_label(s))
        lines = []
        for e in L[:8]:
            who = ", ".join(names.get(c, c) for c in e["cos"][:3]) + (f" 외 {len(e['cos']) - 3}곳" if len(e["cos"]) > 3 else "")
            mm = f" — {int(e['m'][5:])}월분" if e.get("m") else ""
            lines.append(f"• {CAT_ICON.get(e['cat'], '•')} {e['n'][:34]}{mm} · {who}")
        if len(L) > 8:
            cc = collections.Counter(e["cat"] for e in L[8:])
            lines.append(f"• 외 {len(L) - 8}개 (" + ", ".join(f"{k} {v}" for k, v in cc.most_common()) + ")")
        out.append("\n".join(lines))
    out.append("📅 달력 보기 " + SITE + "#cal/" + day.isoformat())
    return "\n\n".join(out)[:4000]


def week_of(day):
    mon = day - timedelta(days=day.weekday())
    return [mon + timedelta(days=i) for i in range(7)]


def weekly_html(days, ev, names):
    today = date.today()
    cols = []
    for d in days:
        es = sorted([e for e in ev if e["d"] == d.isoformat()], key=lambda e: (e["cat"] != "연금", -len(e["cos"]), e["n"]))
        cc = collections.Counter(e["cat"] for e in es)
        chips = "".join(f'<span class="ch">{CAT_ICON.get(k, "")} {html.escape(k)} {v}</span>' for k, v in cc.most_common())
        items = "".join(f'<li><b>{html.escape(e["n"][:22])}</b><small>{len(e["cos"])}곳{" · 추정" if e["est"] else ""}</small></li>' for e in es[:9])
        more = f'<li class="more">외 {len(es) - 9}개</li>' if len(es) > 9 else ""
        cls = "col" + (" today" if d == today else "") + (" we" if d.weekday() >= 5 else "")
        cols.append(f'<div class="{cls}"><div class="dh"><span>{WD[d.weekday()]}</span><b>{d.month}/{d.day}</b><em>{len(es)}개</em></div>'
                    f'<div class="chips">{chips}</div><ul>{items}{more}</ul></div>')
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#0f131c;font-family:'Malgun Gothic',sans-serif;color:#e7e9ee}}
#wk{{display:inline-block;padding:22px 24px;background:#151a25;border-radius:14px;width:1460px}}
h3{{margin:0 0 4px;font-size:22px}} p{{margin:0 0 16px;color:#8b93a7;font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(7,1fr);gap:10px}}
.col{{background:#1b2130;border-radius:10px;padding:12px;min-height:420px}} .col.today{{outline:2px solid #2fbf8f}} .col.we{{opacity:.75}}
.dh{{display:flex;align-items:baseline;gap:6px;margin-bottom:8px}} .dh span{{color:#8b93a7}} .dh b{{font-size:20px}} .dh em{{margin-left:auto;font-style:normal;color:#2fbf8f;font-weight:700}}
.chips{{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:8px}} .ch{{font-size:11px;background:#252c3b;border-radius:6px;padding:2px 6px;color:#c9cede}}
ul{{list-style:none;margin:0;padding:0}} li{{padding:5px 0;border-top:1px solid #252c3b;font-size:12.5px}} li b{{display:block;font-weight:600}} li small{{color:#8b93a7;font-size:11px}}
li.more{{color:#8b93a7}}
</style></head><body><div id="wk"><h3>선행지표 주간 달력 · {days[0].month}/{days[0].day} ~ {days[-1].month}/{days[-1].day}</h3>
<p>날마다 나오는 외부 지표 · 쓰는 기업 많은 순 · 「추정」= 공표 규칙으로 잡은 날 · 초록 테두리 = 오늘</p><div class="grid">{''.join(cols)}</div></div></body></html>"""


def weekly(days, ev, names, outp):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": 1560, "height": 900}, device_scale_factor=2)
        pg.set_content(weekly_html(days, ev, names))
        pg.query_selector("#wk").screenshot(path=outp)
        br.close()
    es = [e for e in ev if days[0].isoformat() <= e["d"] <= days[-1].isoformat()]
    per = collections.Counter(e["d"] for e in es)
    top = sorted(es, key=lambda e: -len(e["cos"]))[:5]
    cap = [f"🗓 이번 주 선행지표 달력 ({md(days[0])} ~ {md(days[-1])}) — {len(es)}개"]
    if per:
        d0, n0 = per.most_common(1)[0]
        cap.append(f"• 가장 많은 날: {md(date.fromisoformat(d0))} {n0}개")
    pen = [e for e in es if e["cat"] == "연금"]
    if pen:
        cap.append(f"• 👥 연금 가입자 갱신: {md(date.fromisoformat(pen[0]['d']))} (베이커런트·노스샌드 먼저 알림)")
    if top:
        cap.append("• 기업 많이 걸린 지표: " + ", ".join(f"{e['n'][:16]}({md(date.fromisoformat(e['d']))}, {len(e['cos'])}곳)" for e in top[:3]))
    cap.append("📅 달력 보기 " + SITE + "#cal/" + days[0].isoformat())
    return "\n\n".join(cap)[:1000]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--daily", nargs="?", const="")
    ap.add_argument("--weekly", nargs="?", const="")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    ev, names = load()
    tok, chat, _ = S.secret()
    send = not a.dry and tok and chat
    if a.daily is not None:
        day = date.fromisoformat(a.daily) if a.daily else date.today()
        # 주말(토·일)에는 그날 일정을 보내지 않는다(2026-12-12 사용자) — 일요일 18시 다음 주 달력(--weekly)은 그대로
        if day.weekday() >= 5:
            print(f"{md(day)} 주말이라 그날 일정은 보내지 않음")
            send_d = False
            txt = None
        else:
            send_d = send
            txt = daily(day, ev, names)
            print(txt)
        if send_d:
            print("보냄" if S.tg("sendMessage", tok, {"chat_id": chat, "text": txt, "disable_web_page_preview": "true"}).get("ok") else "실패")
    if a.weekly is not None:
        day = date.fromisoformat(a.weekly) if a.weekly else (date.today() + timedelta(days=1) if date.today().weekday() == 6 else date.today())
        days = week_of(day)
        os.makedirs(S.OUTD, exist_ok=True)
        outp = os.path.join(S.OUTD, f"week_{days[0].isoformat()}.png")
        cap = weekly(days, ev, names, outp)
        print(cap, "\n→", outp)
        if send:
            r = S.tg("sendPhoto", tok, {"chat_id": chat, "caption": cap}, {"photo": outp})
            print("보냄" if r.get("ok") else f"실패 {r}")


if __name__ == "__main__":
    main()
