# -*- coding: utf-8 -*-
"""선행지표 알림 — 지표가 잘 나오면 텔레그램으로 사진 2장 + 한 줄 설명 + 링크(2026-12-01 사용자).

  사용자: 「지표 잘 나오면 그 지표랑 주가 나온 사진, 지표랑 매출액 나온 사진 이렇게 주고,
           해당 지표가 왜 선행지표인지 간단하게 언급해 주고 링크 통해서 들어가서 볼 수 있게」

  찾기   기업 원장의 지표마다 「가장 최근 달」이 알림 기준에 걸렸는지 본다(lead_alert_rules 와 같은 계산).
         기준(--rule)  now = 한 달 z≥3 or 기울기 z≥2 (2026-11-26 확정)
                       new = 한 달 z≥2.5 or 기울기 z≥1.5 (2026-11-30 백테스트 후보)
         그리고(2026-12-26 사용자: 전년비만으로는 너무 많이 잡힘) 전월비 z≥2 — 전월비에서 「지난 1~3년 같은 달 전월비의 중앙값」을
               뺀 값이 평소의 2배 이상(연말처럼 해마다 오르는 달에 안 울리게). 백테스트(317곳, 최근 1년): 주 6.5건 → 1.0건, 3개월 뒤 초과수익 중앙값 −0.9% → −0.1%
         기울기 급증은 여기에 더해 이번 값 ≥ 직전 달 값 × 2(SL_X) — 둘을 합쳐 주 0.8건, 3개월 초과수익 중앙값 −0.5%. 기울기만으로 걸린 건 10년에 3건
         거름  매출 일치율 65%↑ · 최근 20거래일 TOPIX 대비 +5% 미만(이미 오른 건 늦음) · 반도체(semi)·소재(mats) 제외
               마지막 달이 3개월보다 오래된 지표 제외 · 한 번 보낸 (기업, 지표, 달)은 다시 안 보냄(tools/lead_alert_sent.json)
         「가속 중」 = 기울기가 3개월 연속 커짐(백테스트에서 이게 겹친 알림 성과가 더 좋았음) → 표시만, 기준 아님
  사진   사이트 lead.html#c/<코드> 를 로컬로 띄워(docs 폴더 정적 서버) 그 지표 칩을 누른 뒤
         ① 「01 선행지표」 카드(「지표만」 — 매출 없이, 2026-12-22 사용자) ② 「02 주가 × 선행지표」 카드를 스크린샷
  보내기 telegram_bot.json(저장소 맨 위, 깃에 안 올라감) {"token", "chat_id"} — sendMediaGroup(사진 2장, 첫 장에 설명)

  python tools/lead_alert_send.py                 찾아서 보냄
  python tools/lead_alert_send.py --dry           보내지 않고 사진·문구만 tools/lead_alert_out/ 에 저장
  python tools/lead_alert_send.py --rule new      후보 기준으로
  python tools/lead_alert_send.py --only 6723     그 기업만(시험용, 보낸 기록 무시)
  python tools/lead_alert_send.py --chat-id       봇에 말 건 대화방 번호를 찾아 telegram_bot.json 에 씀
  python tools/lead_alert_send.py --test          테스트 문장 한 줄 보내기
"""
import argparse
import collections
import functools
import http.server
import json
import math
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timedelta, timezone

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lead_bt as B             # noqa: E402
import lead_bt_q as Q           # noqa: E402
import lead_alert_rules as R    # noqa: E402
import lead_alert_bt as A       # noqa: E402

KST = timezone(timedelta(hours=9))
ROOT, LEAD, MAC = B.ROOT, B.LEAD, B.MAC
DOCS = os.path.join(ROOT, "docs")
SECRET = os.path.join(ROOT, "telegram_bot.json")
SENT = os.path.join(ROOT, "tools", "lead_alert_sent.json")
OUTD = os.path.join(ROOT, "tools", "lead_alert_out")
SITE = "https://minwook1011.github.io/zxczxc123/lead.html#c/"
RULESET = {"now": (3.0, 2.0), "new": (2.5, 1.5)}   # (한 달 z 문턱, 기울기 z 문턱)
SL_X = 2.0    # 기울기 급증은 이번 값이 직전 달 값의 2배 이상이어야 함(2026-12-26 사용자). 원가 지표는 절반 이하
MOM_Z = 2.0   # 전월비 z 문턱(둘 중 하나에 더해 꼭 넘어야 함)
RN = {"Z": "한 달 급등", "SL": "기울기 급증"}
# 연금 가입자 수(후생연금) — 기준과 상관없이 새 달이 들어오면 늘 보냄, 베이커런트·노스샌드가 맨 먼저(2026-12-01 사용자: 「이건 중요하니까」)
PENSION_FIRST = ["6532", "446A"]


# ---------- 신호 ----------
def mom_of(x, sgn, k):
    """k 달의 전월비 → (z, 실제 전월비, 평소 같은 달 전월비) 또는 None. 양수 지표는 %(z 는 로그로), 아니면 차이"""
    pos = min(x.values()) > 0
    mm = {j: (math.log(x[j] / x[j - 1]) * 100 if pos else x[j] - x[j - 1]) for j in x if (j - 1) in x}
    use = {}
    for j in mm:
        past = [mm[j - 12 * i] for i in (1, 2, 3) if (j - 12 * i) in mm]
        if past:
            use[j] = R.st.median(past)
    if k not in use:
        return None
    sa = {j: (mm[j] - use[j]) * (1 if sgn > 0 else -1) for j in use}
    z = R.zl([sa[j] for j in sorted(sa) if j < k], sa[k])
    if z is None:
        return None
    pc = (lambda v: (math.exp(v / 100) - 1) * 100) if pos else (lambda v: v)
    return round(z, 1) if sa[k] > 0 else min(round(z, 1), 0.0), round(pc(mm[k]), 1), round(pc(use[k]), 1), pos


def signal(x, sgn, zt, st_):
    """가장 최근 달 k 의 신호 → (k, [(종류, z)], 가속 중?, 전년비 g, 전월비) 또는 None"""
    g, _ = B.growth(x, "")
    if not g:
        return None
    if sgn < 0:
        g = {k: -v for k, v in g.items()}
    k = max(x)
    if k not in g or g[k] <= 0:
        return None
    hits = []
    ks = sorted(g)
    ad = {j: g[j] - (g[j - 1] + g[j - 2] + g[j - 3]) / 3 for j in ks if all((j - i) in g for i in (1, 2, 3))}
    if k in ad:
        z = R.zl([ad[j] for j in sorted(ad) if j < k], ad[k])
        if z is not None and z >= zt:
            hits.append(("Z", z))
    xs = sorted(x)
    m3 = {j: sum(x[j - i] for i in range(3)) / 3 for j in xs if all((j - i) in x for i in range(3))}
    pos = min(x.values()) > 0
    sl = {j: (math.log(m3[j] / m3[j - 3]) * 100 if pos else m3[j] - m3[j - 3]) * (1 if sgn > 0 else -1)
          for j in m3 if (j - 3) in m3 and (not pos or (m3[j] > 0 and m3[j - 3] > 0))}
    if k in sl and sl[k] > 0:
        z = R.zl([sl[j] for j in sorted(sl) if j < k], sl[k])
        jump = pos and (k - 1) in x and (x[k] / x[k - 1] if sgn > 0 else x[k - 1] / x[k]) >= SL_X
        if z is not None and z >= st_ and jump:
            hits.append(("SL", z))
    if not hits:
        return None
    mom = mom_of(x, sgn, k)
    if not mom or mom[0] < MOM_Z:
        return None
    acc = all((k - i) in sl for i in range(4)) and sl[k] > sl[k - 1] > sl[k - 2] > sl[k - 3]
    return k, hits, acc, g[k], mom


def pre20(c, bx):
    """최근 20거래일 TOPIX 대비 초과수익(%)"""
    raw = Q.daily(c + ".T")
    if not raw or len(raw) < 25:
        return None
    px = Q.Px(raw)
    a = px.c[-1] / px.c[-21] - 1
    b = bx.c[-1] / bx.c[-21] - 1
    return round((a - b) * 100, 1)


def release_map():
    """지표 키 → {rel: 이번 자료 공표일, next: 다음 공표 예정일} (lead_due 와 같은 규칙 — 달력의 날짜)"""
    import lead_due as D
    try:
        return {r["key"]: {"rel": r["rel"], "next": r["next"]} for r in D.collect(datetime.now(KST))}
    except Exception as e:   # 날짜를 못 구해도 알림은 보냄
        print("공표일 계산 실패:", e)
        return {}


def mdw(d):
    if not d:
        return ""
    t = date.fromisoformat(d)
    return f"{t.month}/{t.day}({'월화수목금토일'[t.weekday()]})"


def rel_line(a):
    r = a.get("rel") or {}
    parts = []
    if r.get("rel"):
        parts.append(f"이번 발표 {mdw(r['rel'])}")
    if r.get("next"):
        parts.append(f"다음 발표 {mdw(r['next'])} 예정")
    return "• " + " · ".join(parts) if parts else ""


def find(rule, only=None):
    zt, st_ = RULESET[rule]
    ix = json.load(open(os.path.join(LEAD, "index.json"), encoding="utf-8"))
    alias = json.load(open(os.path.join(MAC, "index.json"), encoding="utf-8")).get("alias", {})
    cards = {x["c"]: x for x in json.load(open(os.path.join(LEAD, "cards.json"), encoding="utf-8"))["cards"]}
    bx = Q.Px(Q.daily("1306.T"))
    cur = B.mi(date.today().isoformat()[:7])
    out, macf = [], {}
    rel = release_map()
    for c in ([only] if only else ix["cos"]):
        cd = cards.get(c, {})
        if not only and (cd.get("sec") or "").split("/")[0] in ("semi", "mats"):
            continue
        try:
            co = json.load(open(os.path.join(LEAD, c + ".json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        det = {}
        try:
            for xx in json.load(open(os.path.join(LEAD, "detail", c + ".json"), encoding="utf-8"))["items"]:
                det[xx["key"]] = xx
        except (OSError, ValueError, KeyError):
            pass
        items = {"i:" + str(it.get("id")): it for it in co["lead"]["items"]}
        mac = co["lead"].get("macro") or []
        mac_ok = [m for m in mac if alias.get(m.get("id"))]          # 사이트가 m0, m1 … 로 붙이는 순서(lead.js loadMacro)
        chip = {("i:" + str(it.get("id"))): str(it.get("id")) for it in co["lead"]["items"]}
        chip.update({("m:" + m["id"]): "m" + str(i) for i, m in enumerate(mac_ok)})
        mmeta = {("m:" + m["id"]): m for m in mac}
        pre = None
        for key, name, kind, pts, unit in B.indicators(c, co, alias, macf):
            if key == "mon" or key not in chip:
                continue
            x = B.monthly(pts)
            if len(x) < 30 or max(x) < cur - 3:
                continue
            meta = items.get(key) or mmeta.get(key) or {}
            sgn, _ = Q.direction(name, kind, meta.get("role"))
            dt_ = det.get(key) or next((v for kk, v in det.items() if kk.startswith(key)), None)
            hr = [dt_["lags"][0]["h"], dt_["lags"][0]["n"]] if dt_ and dt_.get("lags") and dt_["lags"][0]["n"] >= 10 else None
            if not only and (not hr or hr[0] / hr[1] < 0.65):
                continue
            s = signal(x, sgn, zt, st_)
            if not s:
                continue
            if pre is None:
                pre = pre20(c, bx)
            if not only and (pre is None or pre >= 5):
                continue
            k, hits, acc, g, mom = s
            rk = f"i:{c}:{key[2:]}" if key.startswith("i:") else "m:" + (alias.get(key[2:]) or {}).get("file", "")
            out.append({"c": c, "n": cd.get("n") or co.get("n"), "sec": cd.get("s") or "", "key": key, "chip": chip[key], "name": name, "rel": rel.get(rk),
                        "short": meta.get("short") or meta.get("name") or name, "why": meta.get("why") or "", "m": B.ms(k),
                        "hits": [(h, round(z, 1)) for h, z in hits], "acc": acc, "g": round(g, 1), "mom": mom, "hr": hr, "pre": pre, "cost": sgn < 0,
                        "score": max(z for _, z in hits) * (1.3 if acc else 1.0) * (1.2 if hr and hr[0] / hr[1] >= 0.75 else 1.0)})
    out.sort(key=lambda a: -a["score"])
    return out


def pension_new(sent):
    """새 달이 들어온 연금 가입자 지표 [{c, n, chip, m, v, mom, yoy, extra}] — PENSION_FIRST 먼저, 나머지는 전년비 큰 순"""
    ix = json.load(open(os.path.join(LEAD, "index.json"), encoding="utf-8"))
    cur = B.mi(date.today().isoformat()[:7])
    out = []
    for c in ix["cos"]:
        try:
            co = json.load(open(os.path.join(LEAD, c + ".json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        pens = [it for it in co["lead"]["items"] if it.get("kind") == "pension" and it.get("pts")]
        if not pens:
            continue
        it = next((x for x in pens if x.get("id") == "pen"), pens[0])
        pts = {str(p[0])[:7]: p for p in it["pts"] if p and p[1] is not None}
        m = max(pts)
        if B.mi(m) < cur - 3 or f"pen|{c}|{m}" in sent:
            continue
        v = pts[m][1]
        pm, py = B.ms(B.mi(m) - 1), B.ms(B.mi(m) - 12)
        nx = (co["lead"].get("next") or {}).get("date")
        a = {"c": c, "n": co.get("n"), "chip": str(it.get("id")), "m": m, "v": v, "short": it.get("short") or "연금 가입자 수",
             "rel": {"rel": None, "next": nx if nx and nx > date.today().isoformat() else None},
             "mom": v - pts[pm][1] if pm in pts else None, "yoy": round((v / pts[py][1] - 1) * 100, 1) if py in pts and pts[py][1] else None,
             "why": it.get("why") or "", "extra": []}
        for g in pens:   # 그룹 합계 등 다른 연금 지표도 한 줄씩
            if g is it:
                continue
            gp = {str(p[0])[:7]: p for p in g["pts"] if p and p[1] is not None}
            if m in gp:
                gv = gp[m][1]
                a["extra"].append(f"{g.get('short') or '그룹'}: {gv:,}명" + (f" (전월 {gv - gp[pm][1]:+,})" if pm in gp else ""))
        out.append(a)
    out.sort(key=lambda a: (PENSION_FIRST.index(a["c"]) if a["c"] in PENSION_FIRST else 99, -(a["yoy"] or -999)))
    return out


def pension_caption(a):
    mom = f"전월 {a['mom']:+,}명" if a["mom"] is not None else ""
    yoy = f"전년 {a['yoy']:+.1f}%" if a["yoy"] is not None else ""
    lines = [f"👥 연금 가입자 갱신 · {a['n']} ({a['c']})",
             f"• {a['short']} — {a['m'][:4]}년 {int(a['m'][5:])}월분: {a['v']:,}명" + (" (" + " · ".join(x for x in (mom, yoy) if x) + ")" if mom or yoy else "")]
    lines += ["• " + x for x in a["extra"]]
    if rel_line(a):
        lines.append(rel_line(a))
    if a["why"]:
        lines.append(f"• 선행지표인 이유: {a['why'][:200]}")
    lines.append(f"🔗 {SITE}{a['c']}")
    return "\n\n".join(lines)[:1000]   # 한 줄씩 띄워 읽기 쉽게(2026-12-01 사용자)


# ---------- 사진 ----------
class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def fin_html(a, n=10):
    """최근 n분기 매출액·영업이익(이익률)·순이익 표 — docs/data/jp/lead/fin/<코드>.json(결산단신 분기 단독, 억엔)"""
    try:
        q = json.load(open(os.path.join(LEAD, "fin", a["c"] + ".json"), encoding="utf-8"))["q"]
    except (OSError, ValueError, KeyError):
        return None
    q = [r for r in q if r.get("s") is not None]
    if len(q) < 2:
        return None
    by = {r["p"]: r for r in q}

    def prev_year(p):   # "26.2Q" → "25.2Q"
        try:
            return f"{int(p[:2]) - 1:02d}{p[2:]}"
        except ValueError:
            return None
    rows = q[-n:]

    def cell(r, k):
        v = r.get(k)
        if v is None:
            return "<td>—</td>"
        py = by.get(prev_year(r["p"]) or "")
        y = ""
        if py and py.get(k) not in (None, 0) and py[k] > 0:
            g = (v / py[k] - 1) * 100
            y = f'<small class="{"up" if g >= 0 else "dn"}">{g:+.0f}%</small>'
        elif py and py.get(k) is not None and py[k] <= 0 < v:
            y = '<small class="up">흑전</small>'
        extra = f'<small class="m">{v / r["s"] * 100:.1f}%</small>' if k == "o" and r.get("s") else ""
        return f'<td class="{"neg" if v < 0 else ""}"><b>{v:,.1f}</b>{y}{extra}</td>'
    head = "".join(f"<th>{r['p']}</th>" for r in rows)
    body = "".join(f"<tr><th class='rh'>{lab}</th>{''.join(cell(r, k) for r in rows)}</tr>" for lab, k in (("매출액", "s"), ("영업이익", "o"), ("순이익", "n")))
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#0f131c;font-family:'Malgun Gothic',sans-serif;color:#e7e9ee}}
#fin{{display:inline-block;padding:22px 26px;background:#151a25;border-radius:14px}}
h3{{margin:0 0 4px;font-size:18px}} p{{margin:0 0 14px;color:#8b93a7;font-size:13px}}
table{{border-collapse:collapse;font-variant-numeric:tabular-nums}}
th,td{{padding:8px 11px;text-align:right;border-bottom:1px solid #252c3b;font-size:14px;white-space:nowrap}}
thead th{{color:#8b93a7;font-weight:600}} thead th:last-child,td:last-child{{background:#2a1820}}
th.rh{{text-align:left;color:#c9cede}} td b{{display:block;font-weight:600}} td.neg b{{color:#ff7b7b}}
small{{display:block;font-size:11px;margin-top:2px}} .up{{color:#ff6b6b}} .dn{{color:#5aa2ff}} .m{{color:#8b93a7}}
</style></head><body><div id="fin"><h3>{a['n']} ({a['c']}) · 분기 실적</h3><p>결산단신 분기 단독 · 억 엔 · 아래 작은 글씨 = 전년 같은 분기 대비, 영업이익은 이익률 · 오른쪽이 최신</p>
<table><thead><tr><th></th>{head}</tr></thead><tbody>{body}</tbody></table></div></body></html>"""


def shots(alerts, outd):
    from playwright.sync_api import sync_playwright
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=DOCS))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/lead.html"
    os.makedirs(outd, exist_ok=True)
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            pg = br.new_page(viewport={"width": 1180, "height": 1400}, device_scale_factor=2, color_scheme="light", bypass_csp=True)
            for a in alerts:
                pg.goto("about:blank")
                pg.goto(f"{base}#c/{a['c']}")
                pg.wait_for_selector("#lchips .ichip", timeout=30000)
                sel = f'#lchips .ichip[data-li="{a["chip"]}"]'
                try:
                    pg.wait_for_selector(sel, timeout=8000)
                    pg.click(sel)
                except Exception:
                    print("  칩 못 찾음:", a["c"], a["chip"], a["short"])
                pg.add_style_tag(content="*{animation:none!important;transition:none!important}.rv{opacity:1!important;transform:none!important}")
                for b in pg.query_selector_all('#prange button[data-v="3Y"]'):
                    b.click()
                pg.click('#lso button[data-v="1"]')   # 첫 장은 「지표만」 — 매출 막대·매출 YoY 없이(2026-12-22 사용자)
                pg.wait_for_timeout(1800)
                pg.evaluate("""() => { for (const e of document.querySelectorAll('body *')) { const p = getComputedStyle(e).position; if (p === 'fixed' || p === 'sticky') e.style.position = 'static'; } }""")
                # 첫 장 숫자 칸에서도 매출이 들어간 칸(매출과의 R · 매출 추정)은 숨김
                pg.evaluate("""() => { for (const b of document.querySelectorAll('#ls .ls-box')) { const t = b.querySelector('span'); if (t && t.textContent.includes('매출')) b.style.display = 'none'; } }""")
                # 첫 사진 맨 위에 기업 이름·코드·지표 이름(2026-12-01 사용자)
                pg.evaluate("""(t) => { const g = document.querySelector('#lc .lead-grid'); if (!g) return;
                  const h = document.createElement('div');
                  h.style.cssText = 'padding:14px 18px 6px;font-size:22px;font-weight:700;line-height:1.35';
                  h.innerHTML = '<span></span><small style="display:block;font-size:14px;font-weight:500;opacity:.7"></small>';
                  h.firstChild.textContent = t[0]; h.lastChild.textContent = t[1];
                  g.prepend(h); }""", [f"{a['n']} ({a['c']})", a.get("short") or ""])
                a["img"] = []
                for i, cid in enumerate(("#lc .lead-grid", "#mc .card-b")):   # 지표만 차트+수치 / 주가×지표 차트(칩·설명 목록은 뺌)
                    el = pg.query_selector(cid)
                    if el:
                        f = os.path.join(outd, f"{a['c']}_{a['chip']}_{i + 1}.png")
                        el.scroll_into_view_if_needed()
                        pg.wait_for_timeout(400)
                        el.screenshot(path=f)
                        a["img"].append(f)
                h = fin_html(a)   # ③ 분기 재무 10개(매출액·영업이익·순이익) — 2026-12-01 사용자
                if h:
                    pg.set_content(h)
                    f = os.path.join(outd, f"{a['c']}_{a['chip']}_3.png")
                    pg.query_selector("#fin").screenshot(path=f)
                    a["img"].append(f)
            br.close()
    finally:
        srv.shutdown()


# ---------- 문구 ----------
def caption(a):
    sig = " · ".join(f"{RN[h]} z {z}" for h, z in a["hits"])
    hr = f"매출 일치율 {round(a['hr'][0] / a['hr'][1] * 100)}%" if a["hr"] else ""
    lines = [f"📈 {a['n']} ({a['c']})" + (f" · {a['sec']}" if a['sec'] else ""),
             f"• 지표: {a['short']} — {a['m'][:4]}년 {int(a['m'][5:])}월분",
             f"• 신호: {sig}" + (" · 🚀 가속 중" if a["acc"] else "") + f" · 전년비 {'개선 ' if a['cost'] else ''}{a['g']:+.1f}%",
             f"• 전월비 {a['mom'][1]:+,.1f}{'%' if a['mom'][3] else ''} (평소 이맘때 {a['mom'][2]:+,.1f}{'%' if a['mom'][3] else ''}) · 평소 변화폭의 {a['mom'][0]:g}배",
             ]
    if rel_line(a):
        lines.append(rel_line(a))
    if a["why"]:
        lines.append(f"• 선행지표인 이유: {a['why'][:220]}")
    tail = " · ".join(v for v in (hr, f"최근 20일 주가 TOPIX 대비 {a['pre']:+.1f}%" if a["pre"] is not None else "") if v)
    if tail:
        lines.append("• " + tail)
    lines.append(f"🔗 {SITE}{a['c']}")
    return "\n\n".join(lines)[:1000]   # 한 줄씩 띄워 읽기 쉽게(2026-12-01 사용자)


# ---------- 텔레그램 ----------
def secret():
    try:
        d = json.load(open(SECRET, encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    tok = os.environ.get("LEAD_BOT_TOKEN") or d.get("token") or ""
    chat = os.environ.get("LEAD_BOT_CHAT") or str(d.get("chat_id") or "")
    return tok, chat, d


def tg(method, tok, data=None, files=None):
    # chat_id 가 「a,b」처럼 여러 방이면 방마다 보냄(2026-12-09 사용자: 100억 방에도 알림) — 모두 성공해야 ok
    if data and "," in str(data.get("chat_id") or ""):
        res = {"ok": True}
        for c in [x.strip() for x in str(data["chat_id"]).split(",") if x.strip()]:
            r = tg(method, tok, dict(data, chat_id=c), files)
            if not r.get("ok"):
                res = r
        return res
    url = f"https://api.telegram.org/bot{tok}/{method}"
    if files:
        bd = uuid.uuid4().hex
        body = b""
        for k, v in (data or {}).items():
            body += f"--{bd}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
        for k, path in files.items():
            body += f"--{bd}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{os.path.basename(path)}\"\r\nContent-Type: image/png\r\n\r\n".encode()
            body += open(path, "rb").read() + b"\r\n"
        body += f"--{bd}--\r\n".encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={bd}"})
    else:
        req = urllib.request.Request(url, data=urllib.parse.urlencode(data or {}).encode() if data is not None else None)
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def send(a, tok, chat):
    imgs = a.get("img") or []
    cap = pension_caption(a) if a.get("pension") else caption(a)
    if not imgs:
        return tg("sendMessage", tok, {"chat_id": chat, "text": cap, "disable_web_page_preview": "true"})
    media = [{"type": "photo", "media": f"attach://p{i}"} for i in range(len(imgs))]
    media[0]["caption"] = cap
    return tg("sendMediaGroup", tok, {"chat_id": chat, "media": json.dumps(media, ensure_ascii=False)}, {f"p{i}": f for i, f in enumerate(imgs)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rule", default="now", choices=list(RULESET))
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--max", type=int, default=10, help="한 번에 보낼 최대 개수(점수 순)")
    ap.add_argument("--chat-id", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--pension-only", action="store_true", help="연금 가입자 알림만(lead_pension_watch)")
    a = ap.parse_args()
    tok, chat, d = secret()
    if a.chat_id:
        if not tok:
            sys.exit("telegram_bot.json 에 token 이 없음")
        ups = tg("getUpdates", tok).get("result") or []
        ids = []   # 봇에 말 건 방 + 봇이 초대된 단체방(기존 방은 남기고 새 방을 덧붙임)
        for u in ups:
            for k in ("message", "my_chat_member", "channel_post"):
                if u.get(k) and u[k]["chat"]["id"] not in ids:
                    if k == "my_chat_member" and u[k].get("new_chat_member", {}).get("status") in ("left", "kicked"):
                        continue
                    ids.append(u[k]["chat"]["id"])
        if not ids:
            sys.exit("봇에 아직 말 건 기록이 없음 — 텔레그램에서 봇에 아무 말이나(단체방은 /start@봇이름) 보낸 뒤 다시")
        have = [x.strip() for x in str(d.get("chat_id") or "").split(",") if x.strip()]
        add = [str(i) for i in ids if str(i) not in have]
        d["chat_id"] = ",".join(have + add)
        json.dump(d, open(SECRET, "w", encoding="utf-8"), ensure_ascii=False)
        print("방", len(have), "→", len(have) + len(add), "곳")
        return
    if a.test:
        print(tg("sendMessage", tok, {"chat_id": chat, "text": "✅ 선행지표 알림 봇 연결됨"}).get("ok"))
        return
    try:
        sent = json.load(open(SENT, encoding="utf-8"))
    except (OSError, ValueError):
        sent = {}
    now = datetime.now(KST).isoformat(timespec="minutes")
    outd = os.path.join(OUTD, datetime.now(KST).strftime("%Y%m%d_%H%M"))
    # ① 연금 가입자 — 늘, 맨 먼저(베이커런트·노스샌드는 사진, 나머지는 한 통에 요약)
    pen = [] if a.only else pension_new(sent)
    pen_cos = set()
    if pen:
        top = [x for x in pen if x["c"] in PENSION_FIRST]
        rest = [x for x in pen if x["c"] not in PENSION_FIRST]
        for x in top:
            x["pension"] = True
        print("연금 새 달:", [(x["c"], x["m"]) for x in pen])
        if top:
            shots(top, outd)
        if a.dry or not (tok and chat):
            for x in top:
                open(os.path.join(outd, f"{x['c']}_pension.txt"), "w", encoding="utf-8").write(pension_caption(x))
        else:
            for x in top:
                r = send(x, tok, chat)
                print("  연금 보냄" if r.get("ok") else "  연금 실패", x["c"], "" if r.get("ok") else r)
                if r.get("ok"):
                    sent[f"pen|{x['c']}|{x['m']}"] = now
                    pen_cos.add(x["c"])
                time.sleep(1.2)
            if rest:
                lines = [f"👥 연금 가입자 갱신 — 그 밖의 {len(rest)}곳 (전년비 큰 순)"]
                for x in rest[:30]:
                    lines.append(f"· {x['n']} ({x['c']}) {x['m'][2:].replace('-', '.')} {x['v']:,}명" + (f" · 전월 {x['mom']:+,}" if x["mom"] is not None else "") + (f" · 전년 {x['yoy']:+.1f}%" if x["yoy"] is not None else ""))
                r = tg("sendMessage", tok, {"chat_id": chat, "text": "\n".join(lines)[:4000], "disable_web_page_preview": "true"})
                print("  연금 요약 보냄" if r.get("ok") else "  연금 요약 실패", "" if r.get("ok") else r)
                if r.get("ok"):
                    for x in rest:
                        sent[f"pen|{x['c']}|{x['m']}"] = now
            json.dump(sent, open(SENT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    if a.pension_only:
        return
    # ② 기준에 걸린 지표
    al = find(a.rule, a.only)
    if not a.only:
        al = [x for x in al if f"{x['c']}|{x['key']}|{x['m']}" not in sent]
    # 한 기업에 여러 지표가 걸리면 점수 높은 하나만
    seen, pick = set(), []
    for x in al:
        if x["c"] not in seen:
            seen.add(x["c"])
            pick.append(x)
    pick = pick[:a.max]
    print(f"기준 {a.rule} + 전월비 z≥{MOM_Z:g} · 걸린 지표 {len(al)} · 보낼 기업 {len(pick)}")
    for x in pick:
        print(" ", x["c"], x["n"], "|", x["short"], x["m"], x["hits"], "전월비", x["mom"][:3], "가속" if x["acc"] else "", "hr", x["hr"], "pre", x["pre"])
    if not pick:
        return
    shots(pick, outd)
    if a.dry or not (tok and chat):
        for x in pick:
            open(os.path.join(outd, f"{x['c']}_{x['chip']}.txt"), "w", encoding="utf-8").write(caption(x))
        print("보내지 않음(--dry 이거나 토큰·chat_id 없음) →", outd)
        return
    for x in pick:
        r = send(x, tok, chat)
        ok = r.get("ok")
        print("  보냄" if ok else "  실패", x["c"], "" if ok else r)
        if ok:
            for y in al:   # 같은 기업에서 같이 걸린 다른 지표도 보낸 걸로
                if y["c"] == x["c"]:
                    sent[f"{y['c']}|{y['key']}|{y['m']}"] = now
        time.sleep(1.2)
    json.dump(sent, open(SENT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)


if __name__ == "__main__":
    main()
