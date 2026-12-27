# -*- coding: utf-8 -*-
"""「4Q26 일본 스크리닝」 판 — 2026-12-16 사용자: 4Q26 부터는 일본 주요 전 종목(sectors.json 1,758곳)에
  1단계 기준(build_jx.py)을 돌려 통과(발송)한 회사를 이 판에 올린다. 3Q26 판(build_q3.py)과 같은 칸.

  대상  jx.json 에서 판정 pass 이고 분기가 4Q26 이거나 12~2월에 발표한 회사(늦게 낸 7~9월 결산도 — 2026-12-24 사용자: 이번에 쌓인 건 전부 4Q26)
        + 그 철에 2단계 리포트를 쓴 회사. 규칙은 build_q3.board_q
  채움  회사마다 (1) qhist(분기 단독, 백만엔)에 4Q26 분기가 없으면 결산단신 XBRL 로 앞에 붙이고
        (2) px/<코드>.json(5년 일봉)이 없거나 하루 넘게 묵었으면 야후로 받고
        (3) co/<코드>.json 의 분기표(qs)·1년 주가(px)를 4Q26 까지 맞춘다(누르면 열리는 기업 창).
  결과  docs/data/jp/px/q4.json  {"updated", "cq": "4Q26", "n_universe", "items": {코드: {…3Q26 판과 같은 칸…, sc: {hit, gs, go}}}}
        리포트는 쓰지 않는다(2026-12-16 사용자: 리포트는 기다려).

  python tools/build_q4.py
"""
import html
import json
import os
import sys
import time
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_q3 as b3  # noqa: E402

ROOT = b3.ROOT
J = b3.J
TARGET = "4Q26"
OUT = os.path.join(J, "px", "q4.json")
QH = b3.QH


def dump(p, d):
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def fill_qhist(codes, qh, last=None):
    """qhist 에 TARGET 분기가 없는 회사 — 결산단신 XBRL 로 새 분기만 앞에 붙인다(없는 회사는 통째로)."""
    import qhist_xbrl as qx
    add = []
    for c in codes:
        rows = qh.get(c) if isinstance(qh.get(c), list) else []
        ks = [b3.qkey(r[0]) for r in rows if b3.qkey(r[0])]
        if ks and b3.qord(b3.cal_q(max(ks))) >= b3.qord((last or {}).get(c) or TARGET):
            continue
        try:
            r = qx.rows_of(c)
        except Exception as e:
            print("  qhist 실패", c, e)
            continue
        if not r:
            continue
        if not rows:
            qh[c] = r
            mine = set(qh.get("_xbrl", []))
            mine.add(c)
            qh["_xbrl"] = sorted(mine)
        else:
            top = max(ks)
            new = [x for x in r if b3.qkey(x[0]) and b3.qkey(x[0]) > top]
            if not new:
                continue
            qh[c] = new + rows
        add.append(c)
    if add:
        dump(QH, qh)
    return add


def fill_px(codes):
    """5년 일봉 — 없거나 마지막 날이 하루 넘게 묵은 회사만 build_px 로."""
    need = []
    today = date.today()
    for c in codes:
        p = os.path.join(J, "px", f"{c}.json")
        try:
            last = json.load(open(p, encoding="utf-8"))[-1][0]
            if (today - date.fromisoformat(last)).days <= 1:
                continue
        except Exception:
            pass
        need.append(c)
    if need:
        import build_px as bp
        idx_p = os.path.join(bp.OUT, "index.json")
        idx = b3.load(idx_p, {"items": {}}) or {"items": {}}
        for c in need:
            try:
                b = bp.bars(c)
            except Exception as e:
                print("  주가 실패", c, e)
                continue
            if not b["d"]:
                continue
            rows = [json.dumps([b["d"][i], b["o"][i], b["h"][i], b["l"][i], b["c"][i], b["v"][i]]) for i in range(len(b["d"]))]
            open(os.path.join(bp.OUT, f"{c}.json"), "w", encoding="utf-8").write("[\n" + ",\n".join(rows) + "\n]\n")
            idx["items"][c] = bp.judge(b)
            time.sleep(0.3)
        dump(idx_p, idx)
    return need


def fill_co(c, rows, about="", target=None):
    """기업 창 자료 — 분기표(qs)를 qhist 최근 8개 분기로(4Q26 이 안 들어 있으면 다시), 1년 주가는 px 에서."""
    p = os.path.join(J, "co", c + ".json")
    d = b3.load(p, {}) or {}
    ch = False
    qs0 = d.get("qs") or []
    if rows and not (qs0 and qs0[-1].get("cq") == (target or TARGET)):
        rr = [r for r in reversed(rows) if b3.qkey(r[0])][-12:]
        qs = []

        def g(a, b):
            return round((a / b - 1) * 100, 1) if a is not None and b and b > 0 else None
        for i, r in enumerate(rr):
            k = b3.qkey(r[0])
            rev, op, ni = r[1], r[2], (r[3] if len(r) > 3 else None)
            py = rr[i - 4] if i >= 4 else None
            pq = rr[i - 1] if i >= 1 else None
            qs.append({"label": b3.period(k), "cq": b3.cal_q(k), "rev": rev, "op": op, "ni": ni or None,
                       "opm": round(op / rev * 100, 1) if rev else None,
                       "yoy": {"rev": g(rev, py and py[1]), "op": g(op, py and py[2]), "ni": g(ni, py and py[3]) if ni else None},
                       "qoq": {"rev": g(rev, pq and pq[1]), "op": g(op, pq and pq[2]), "ni": g(ni, pq and pq[3]) if ni else None}})
        d["qs"], d["unit"], ch = qs[-8:], "백만엔", True
    try:   # 1년 주가 = px 5년 일봉의 최근 260거래일 → co 형식 [[1970-01-01부터 날수, 종가]]
        px = json.load(open(os.path.join(J, "px", f"{c}.json"), encoding="utf-8"))[-260:]
        cp = [[(date.fromisoformat(r[0]) - date(1970, 1, 1)).days, r[4]] for r in px]
        if cp and (not d.get("px") or d["px"][-1][0] < cp[-1][0]):
            d["px"], ch = cp, True
    except Exception:
        pass
    if about and not (d.get("note") or {}).get("about"):
        d["note"] = {**(d.get("note") or {}), "about": about}
        ch = True
    if ch:
        d["c"] = c
        dump(p, d)


def main():
    jx = b3.load(os.path.join(J, "jx.json"), {}) or {}
    jit = jx.get("items", {})
    res = (b3.load(os.path.join(J, "research", "index.json"), {}) or {}).get("items", {})
    scr = (b3.load(os.path.join(J, "scr.json"), {}) or {}).get("items", {})
    sec = (b3.load(os.path.join(J, "sectors.json"), {}) or {}).get("items", {})
    # 4Q26 부터 그 뒤 분기(1Q27 …)까지 — 사이트 스크리닝은 분기를 나누지 않고 한 판(2026-12-27 사용자). 회사마다 가장 늦은 분기를 쓴다
    new = lambda q: q and b3.qord(q) >= b3.qord(TARGET)
    last, rep = {}, {}
    pas = {c for c, v in jit.items() if v.get("st") == "pass" and new(b3.board_q(v.get("cq"), v.get("d")))}
    for c in pas:
        last[c] = b3.board_q(jit[c].get("cq"), jit[c].get("d"))
    for c, v in res.items():
        for q, x in sorted((y for y in b3.reports(v) if new(y[0])), key=lambda y: b3.qord(y[0])):
            rep[c] = x
            last[c] = max(last.get(c) or q, q, key=b3.qord)
    codes = sorted(pas | set(rep))
    qh = b3.load(QH, {}) or {}
    added = fill_qhist(codes, qh, last)
    got = fill_px(codes)
    ev = b3.load(b3.EVT, {}) or {}
    ko = b3.load(os.path.join(ROOT, "tools", "small_names_ko.json"), {}) or {}
    items = {}
    for c in codes:
        x = jit.get(c, {})
        r2 = rep.get(c) or {}
        nm, rt = x.get("n") or "", r2.get("title", "").replace(" 기업분석", "")
        if not nm or (rt and not any("가" <= ch <= "힣" for ch in nm)):   # 영어 이름뿐이면 리포트 제목의 한국어 이름
            nm = rt or nm or c
        if not any("가" <= ch <= "힣" for ch in nm) and isinstance(ko.get(c), str):
            nm = ko[c]
        o = {"n": html.unescape(nm), "d": max(x.get("d") or "", r2.get("ann") or "")}
        rows = b3.upto(qh.get(c), last[c]) if isinstance(qh.get(c), list) else []
        qs = b3.quarters(rows, {e.get("at"): e.get("note") for e in (ev.get(c) or []) if isinstance(e, dict)}) if rows else []
        if qs:
            q = qs[-1]
            o.update({"p": f"{q['k'][0] % 100:02d}.{q['k'][2]}Q", "cq": b3.cal_q(q["k"]), "per": b3.period(q["k"]),
                      "s": round(q["s"] / 100, 1), "op": round(q["op"] / 100, 1), "r": q["r"], "o": q["o"], "ot": q["ot"],
                      "opm": round(q["op"] / q["s"] * 100, 1) if q["s"] else None, "opm0": q["opm0"]})
            if q.get("m"):
                o["m"] = q["m"]
            o["h"] = [[b3.cal_q(z["k"]), z["r"], z["o"], z["ot"]] for z in qs[-12:-1]]
        s = scr.get(c, {})
        o["mc"] = s.get("mc") if s.get("mc") is not None else (x.get("mc") or (sec.get(c) or {}).get("mc"))
        o["pe"] = s.get("per") if s.get("per") is not None else (sec.get(c) or {}).get("per")
        o["cat"] = s.get("cat") or x.get("s") or (sec.get(c) or {}).get("s")
        if c in pas:
            o["sc"] = {"hit": x.get("hit") or [], "gs": x.get("gs"), "go": x.get("go"), "pdf": x.get("pdf")}
        sp = b3.spark(c)
        if sp:
            o.update(sp)
        b3.value(o, s, sp)
        o["n1"] = b3.next_day(c, o["d"])
        lead = b3.load(os.path.join(J, "lead", c + ".json"), {}) or {}
        try:
            fill_co(c, rows, lead.get("about", ""), last[c])
        except Exception as e:
            print("  기업 창 실패", c, e)
        items[c] = {k: v for k, v in o.items() if v is not None}
    out = {"updated": datetime.now(b3.KST).strftime("%Y-%m-%d %H:%M"), "cq": max(list(last.values()) + [TARGET], key=b3.qord), "n_universe": jx.get("n_universe"),
           "jx_updated": jx.get("updated"), "items": items}
    dump(OUT, out)
    print(f"{TARGET} 판 {len(items)}곳 (기준 통과 {len(pas)} · 리포트 {len(rep)}) · qhist 보충 {len(added)} · 주가 받음 {len(got)}")


if __name__ == "__main__":
    main()
