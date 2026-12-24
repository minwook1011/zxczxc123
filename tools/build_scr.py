# -*- coding: utf-8 -*-
"""스크리닝 보기 숫자 — 2단계 이상 회사 전부(누적) → docs/data/jp/scr.json.

  100억 사이트 일본 스크리너와 같은 칸(2026-10-26 사용자): 시총·매출(TTM)·매출성장(TTM YoY)·1년·YTD·PER·ROE·영업이익률(TTM)·실적발표일.
  매출·이익 = tools/qhist/jp.json(분기 단독, 백만엔) 최근 4개 분기 합. 주가 = docs/data/jp/px/<코드>.json 5년 일봉(build_px.py, 분할 반영).
  시총·PER·1년·YTD 는 전부 그 일봉의 마지막 종가 기준(tools/jp_val.py, 2026-12-22) — 전에는 1단계 표를 만든 11월 값에 멈춰 있었다.
    sh = 주식 수(자기주식 뺌), eps = 주당이익(예전 PER 을 받은 날 종가 ÷ PER, 없으면 최근 4개 분기 순이익 ÷ 주식 수). build_q3·build_q4 가 이 둘로 다시 셈한다.
    pd = 종가 날짜. 기업 창(co/<코드>.json)의 1년 주가 px 도 같은 일봉으로 맞춘다.
  ROE = 최근 4개 분기 순이익 ÷ 최근 분기말 자기자본(결산단신 XBRL, build_xlsx 와 같은 자료). 분기가 바뀔 때만 다시 계산.

  python tools/build_scr.py
"""
import json
import os
import sys
import time
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jp_val as jv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JP = os.path.join(ROOT, "docs", "data", "jp")
OUT = os.path.join(JP, "scr.json")


def rd(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def roe_equity(code):
    """최근 분기말 자기자본(백만엔). 못 구하면 None."""
    import build_xlsx as bx
    data, used, fsm = bx.collect(code)
    if not used:
        return None
    BS = data["BS"]
    own = bx.pick(BS, ["EquityAttributableToOwnersOfParentIFRS"], "inst")
    if own:
        return own[max(own)] / 1e6
    te, nci = bx.pick(BS, bx.BSMAP["total_equity"], "inst"), bx.pick(BS, bx.BSMAP["nci"], "inst")
    if not te:
        return None
    k = max(te)
    sub = bx.pick(BS, ["SubscriptionRightsToShares"], "inst")
    return (te[k] - (nci.get(k) or 0) - (sub.get(k) or 0)) / 1e6


def reported():
    """2단계 리포트를 쓴 회사 — 1단계라도 스크리닝에 넣는다(2026-10-29 사용자)"""
    it = rd(os.path.join(JP, "research", "index.json"), {}).get("items", {})
    return {c for c, v in it.items() if (v.get("2") or {}).get("status") == "완료"}


def co_px(c, today):
    """텔레 단계 밖 회사 일봉 — co 파일이 없거나 3일 넘게 묵었으면 야후로 받는다(2026-11-02 사용자: 리포트 쓴 회사는 숫자도 다 채움)."""
    p = os.path.join(JP, "co", c + ".json")
    d = rd(p, {}) or {}
    px = d.get("px") or []
    if not px or (today - date(1970, 1, 1)).days - px[-1][0] > 3:
        import build_stage1 as b1
        new = b1.yahoo_px(c)[-b1.PX_DAYS:]
        time.sleep(0.3)
        if new:
            px = new
            json.dump({**d, "c": c, "px": px}, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return px


def co_fill(c, q, verdict=""):
    """리포트만 쓰고 텔레 단계에 없는 회사 — 누르면 빈 화면이던 것(2026-12-11 사용자: 타이미).
    co 파일에 분기표(qs)가 없으면 qhist(단독 분기, 백만엔)로, 회사 소개가 없으면 선행지표 원장 about 으로 채운다."""
    p = os.path.join(JP, "co", c + ".json")
    d = rd(p, {}) or {}
    ch = False
    if not d.get("qs") and q:
        import build_q3 as b3
        rows = [r for r in reversed(q) if b3.qkey(r[0])][-12:]
        qs = []
        for i, r in enumerate(rows):
            k = b3.qkey(r[0])
            rev, op, ni = r[1], r[2], (r[3] if len(r) > 3 else None)
            def g(a, b):
                return round((a / b - 1) * 100, 1) if a is not None and b and b > 0 else None
            py = rows[i - 4] if i >= 4 else None
            pq = rows[i - 1] if i >= 1 else None
            qs.append({"label": b3.period(k),"cq": b3.cal_q(k), "rev": rev, "op": op, "ni": ni or None,
                       "opm": round(op / rev * 100, 1) if rev else None,
                       "yoy": {"rev": g(rev, py and py[1]), "op": g(op, py and py[2]), "ni": g(ni, py and py[3]) if ni else None},
                       "qoq": {"rev": g(rev, pq and pq[1]), "op": g(op, pq and pq[2]), "ni": g(ni, pq and pq[3]) if ni else None}})
        d["qs"], d["unit"], ch = qs[-8:], "백만엔", True
    if not (d.get("note") or {}).get("about"):
        ld = rd(os.path.join(JP, "lead", c + ".json"), {}) or {}
        about = ld.get("about") or ""
        if about or verdict:
            d["note"] = {**(d.get("note") or {}), **({"about": about} if about else {}), **({"headline": verdict} if verdict and not (d.get("note") or {}).get("headline") else {})}
            ch = True
    if ch:
        d["c"] = c
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def eps_of(c, r, card, rows, s1_at):
    """예상 주당이익(엔) = PER 을 받은 날 종가 ÷ PER. (값, 받은 날). 못 구하면 (None, None)"""
    if r.get("per") and r["per"] > 0 and r.get("px"):
        near = [x for x in rows if x[0] <= s1_at][-40:]
        b = min(near, key=lambda x: abs(x[4] / r["px"] - 1), default=None)
        if b and abs(b[4] / r["px"] - 1) > 0.02:   # 그 뒤 분할 → 일봉(분할 반영) 쪽 종가로
            b = near[-1]
        return ((b[4] if b else r["px"]) / r["per"], b[0] if b else s1_at)
    if not r and card.get("per") and card["per"] > 0 and card.get("date"):   # 1단계 표에 있는 회사는 카드 값을 쓰지 않는다(6861 카드 PER 6.6 은 분할 전후가 섞인 값)
        d, hm = card["date"][:10], card["date"][11:16]
        if hm < "15:30":   # 장중에 온 카드는 전날 종가
            d = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
        b = jv.close_at(rows, d)
        if b:
            return b / card["per"], d
    return None, None


def sync_co_px():
    """기업 창 1년 주가(co/<코드>.json 의 px)를 5년 일봉(px/<코드>.json)의 최근 260거래일로. 바뀐 파일만 쓴다."""
    n = 0
    for f in sorted(os.listdir(os.path.join(JP, "co"))):
        c = f[:-5]
        if not f.endswith(".json") or not os.path.exists(os.path.join(JP, "px", f)):
            continue
        p = os.path.join(JP, "co", f)
        d = rd(p)
        rows = jv.rows_of(c)
        if d is None or not rows:
            continue
        px, old = jv.co_px(rows), d.get("px") or []
        if px == old or (old and old[-1][0] > px[-1][0]):
            continue
        d["px"] = px
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        n += 1
    print(f"기업 창 주가 {n}곳 새로")


def shares(c):
    """결산단신의 기말 발행주식수. 못 구하면 None."""
    import build_xlsx as bx
    data, used, fsm = bx.collect(c)
    return bx.shares_of(bx.zip_of(c, used[0]["doc"])) if used else None


def main(only=None):
    """only = 코드 집합이면 그 회사만 다시 계산해 기존 표에 끼운다(fill_report.py)."""
    rep = reported()
    global RIX
    RIX = rd(os.path.join(JP, "research", "index.json"), {}).get("items", {})
    tg = rd(os.path.join(JP, "pipeline.json"), {}).get("companies", {})
    rep |= set((rd(os.path.join(JP, "px", "q4.json"), {}) or {}).get("items", {}))   # 4Q26 판에 오른 회사(1단계 기준 통과)도 시총·매출·PER 을 채운다(2026-12-24, 전 상장사로 넓힘)
    pipe = {**{c: {"stage": 2, "cards": {}} for c in rep}, **tg}   # 리포트만 쓰고 텔레 단계에 없는 회사도 넣는다
    s1d = rd(os.path.join(JP, "stage1.json"), {})
    s1, s1_at = {r["c"]: r for r in s1d.get("rows", [])}, (s1d.get("updated") or "")[:10]
    qh = rd(os.path.join(ROOT, "tools", "qhist", "jp.json"), {})
    old = rd(OUT, {}).get("items", {})
    today = date.today()
    if not only:
        sync_co_px()   # 먼저 맞춰 두면 아래 co_px 가 야후를 다시 부르지 않는다
    tv = jv.tv_shares()
    out = dict(old) if only else {}
    for c, t in pipe.items():
        if only and c not in only:
            continue
        if t.get("stage", 1) < 2 and c not in rep:
            continue
        r, card = s1.get(c, {}), t["cards"].get(str(t["stage"])) or t["cards"].get("2") or {}
        o = {"mc": r.get("mc", card.get("mc")), "per": r.get("per", card.get("per")), "cat": r.get("cat")}
        if c not in tg:
            co_px(c, today)
            try:
                co_fill(c, qh.get(c) or [], ((RIX.get(c) or {}).get("2") or {}).get("verdict", ""))
            except Exception as e:
                print(" ", c, "상세 채우기 실패", e)
        rows = jv.rows_of(c)
        if not rows:   # 5년 일봉이 아직 없는 회사 — 기업 창 1년 주가로
            rows = [[(date(1970, 1, 1) + timedelta(days=x[0])).isoformat(), x[1], x[1], x[1], x[1], 0]
                    for x in (rd(os.path.join(JP, "co", c + ".json"), {}) or {}).get("px") or []]
        prev = old.get(c, {})
        sh = jv.pick_shares(c, tv, prev.get("sh"), prev.get("sh"))
        if rows and not sh:
            try:
                sh = shares(c)
            except Exception as e:
                print(" ", c, "주식수 실패", e)
        o.update(jv.rets(rows))
        if rows and sh:
            o["sh"], o["mc"] = sh, jv.mcap(sh, rows[-1][4])
        eps, eps_at = eps_of(c, r, card, rows, s1_at) if rows else (None, None)
        if eps:
            o["eps"], o["epsd"], o["per"] = round(eps, 3), eps_at, round(rows[-1][4] / eps, 1)
        q = qh.get(c) or []
        if len(q) >= 4:
            rev, op, ni = (sum(x[i] for x in q[:4]) for i in (1, 2, 3))
            o.update(q=q[0][0], rev=round(rev / 100, 1), opm=round(op / rev * 100, 1) if rev else None)
            if len(q) >= 8:
                pr = sum(x[1] for x in q[4:8])
                o["revg"] = round((rev / pr - 1) * 100, 1) if pr > 0 else None
            if not eps and rows and sh and ni > 0:   # 예상 PER 이 없으면 최근 4개 분기 순이익으로
                o["eps"], o["per"] = round(ni * 1e6 / sh, 3), round(rows[-1][4] * sh / (ni * 1e6), 1)
            eq = prev.get("eq") if prev.get("q") == o["q"] else None
            if eq is None:
                try:
                    eq = roe_equity(c)
                except Exception as e:
                    print(" ", c, "자기자본 실패", e)
            if eq:
                o["eq"] = round(eq)
                o["roe"] = round(ni / eq * 100, 1)
        out[c] = {k: v for k, v in o.items() if v is not None}
    json.dump({"updated": today.isoformat(), "items": out}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("스크리닝", len(out), "곳")


if __name__ == "__main__":
    main()
