# -*- coding: utf-8 -*-
"""2단계 리포트를 쓴 회사의 화면 데이터를 한 번에 채우고 점검한다 — 2026-12-22 사용자(닛토쿠: 리포트는 올랐는데 스크리닝 칸이 빔).

  research_queue.py attach 가 리포트를 올리자마자 fill([코드]) 를 부른다. 채우는 것:
    qhist(분기 단독, 결산단신 XBRL) → 매출총이익·판관비 → 분기별 리포트 보관("2q") → 5년 일봉 → 수익률 → 발표일·카부탄 분기
    → 스크리닝 표(scr) → 분기 성장률(qyoy)·분기 재무제표(fs) → 3Q26·4Q26 판 → 기업 창(co) → 10년 분기(q10) → 데이터 칸(kd) → 창 사이 연결(xlink)
  바뀐 파일은 tools/.fill_paths.json 에 적어 두고 다음 gpush 가 같이 올린다(부르는 쪽이 경로를 몰라도 됨).

  python -X utf8 tools/fill_report.py 6145 …            그 회사 채움
  python -X utf8 tools/fill_report.py --check [일수]     최근 N일(기본 7) 안에 쓴 리포트에서 빈 칸 찾기(0 이면 전부). 고치지 않음
  python -X utf8 tools/fill_report.py --fix [일수]       찾아서 채우고 남은 것만 다시 보여 줌
"""
import html
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_q3 as b3  # noqa: E402

ROOT, J = b3.ROOT, b3.J
PEND = os.path.join(ROOT, "tools", ".fill_paths.json")


def jl(*p):
    return b3.load(os.path.join(J, *p), {}) or {}


def dump(p, d):
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def top_cq(rows):
    ks = [b3.qkey(r[0]) for r in rows or [] if b3.qkey(r[0])]
    return b3.cal_q(max(ks)) if ks else None


def order(cq):   # "3Q26" → 정렬용 수
    return int(cq[2:]) * 4 + int(cq[0]) if cq else -1


def rep_cq(v):
    """그 회사 리포트 가운데 가장 새 분기"""
    return max(((v or {}).get("2q") or {}), key=order, default=None)


def step(name, fn, *a, **k):
    try:
        return fn(*a, **k)
    except SystemExit:
        return None
    except Exception as e:   # 한 단계가 막혀도 나머지는 채운다
        print(f"  [{name}] 실패 {type(e).__name__}: {e}")


def run_q10(c):
    """10년 분기 파일 — 결산단신 수십 개를 받으므로 따로 돌리고 4분에서 끊는다(다음 점검이 이어받음)"""
    import build_q10
    try:
        subprocess.run([sys.executable, "-X", "utf8", build_q10.__file__, "jp", c], cwd=ROOT, timeout=240, stdout=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        print(f"  [{c} 10년 분기] 시간 초과 — 다음 점검에서")


def rows_q10(c, want):
    """qhist 꼴 [기간, 매출, 영업이익, 순이익](백만엔, 새것부터) — build_xlsx 가 매출 과목을 못 읽는 회사(상사·항공·철도·공사 등)는 10년 분기 파일에서"""
    q = jl("q10", c + ".json").get("q") or []
    if not q or (want and order(q10_cq(q)) < order(want)):
        run_q10(c)
        q = jl("q10", c + ".json").get("q") or []
    out = []
    for r in q[-24:]:
        if r.get("s") is None or r.get("o") is None:
            continue
        fy, n = 2000 + int(r["p"][:2]), int(r["p"][3])
        m = (int(r["e"][5:7]) - 1 + 3 * (4 - n)) % 12 + 1
        out.append([f"{fy}/{m} {n}Q", round(r["s"] * 100), round(r["o"] * 100), round((r.get("n") or 0) * 100)])
    return out[::-1]


def fill_qhist(codes, res):
    import qhist_xbrl as qx
    qh, add = b3.load(b3.QH, {}) or {}, []
    for c in codes:
        rows = qh.get(c) if isinstance(qh.get(c), list) else []
        want = rep_cq(res.get(c))
        if len(rows) >= 4 and (not want or order(top_cq(rows)) >= order(want)):
            continue
        r = step(f"{c} 분기", qx.rows_of, c)
        if not r or (want and order(top_cq(r)) < order(want)):
            r = step(f"{c} 분기(10년 파일)", rows_q10, c, want) or r
        if not r:
            continue
        if rows:
            top = max(b3.qkey(x[0]) for x in rows if b3.qkey(x[0]))
            r = [x for x in r if b3.qkey(x[0]) and b3.qkey(x[0]) > top] + rows
            if len(r) == len(rows):
                continue
        else:
            qh["_xbrl"] = sorted(set(qh.get("_xbrl", [])) | {c})
        qh[c] = r
        add.append(c)
        dump(b3.QH, qh)   # 회사마다 바로 — 중간에 끊겨도 받은 만큼 남게
    return add


def about(c):
    """회사 소개 한두 문장 — 선행지표 원장 → tools/about.json(손으로 쓴 것) → 리포트 BM 장 첫 문장(회사 설명 꼴일 때만)"""
    a = (jl("lead", c + ".json") or {}).get("about") or (b3.load(os.path.join(ROOT, "tools", "about.json"), {}) or {}).get(c)
    p = os.path.join(ROOT, "docs", "research", c, "stage2.html")
    if a or not os.path.exists(p):
        return a or ""
    s = re.sub(r"(?s)<(script|style)\b.*?</\1>|<small\b.*?</small>|<sup\b.*?</sup>", "", open(p, encoding="utf-8").read())
    m = re.search(r"(?s)<h\d[^>]*>(?:(?!</h\d>).)*BM —(?:(?!</h\d>).)*</h\d>(.{0,8000})", s)
    for q in re.findall(r"(?s)<p\b[^>]*>(.*?)</p>", m[1] if m else "")[:3]:
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>|`", "", q))).strip()
        o = re.split(r"(?<=[가-힣])\s?\d{0,2}\s?\.\s", t + " ")[0].strip(" .")
        if 24 <= len(o) <= 170 and re.search(r"(회사|업체|제조사|장비사|상사|플랫폼|체인)(임|다|이다)?$", o):
            return o + "."
    return ""


def fill(codes, deep=None):
    """deep = {코드: deep.json 경로} (attach 가 HTML 옆 파일을 알려 줌)"""
    codes = sorted(set(codes))
    if not codes:
        return []
    import build_q4 as b4
    import build_qyoy
    import build_ret
    import build_ann
    import build_scr
    import build_xlink
    import kd_from_report
    import qhist_gp
    import res_quarters
    res = jl("research", "index.json").get("items", {})
    print(f"[채움] {', '.join(codes)}", flush=True)
    step("분기", fill_qhist, codes, res)
    step("매출총이익", qhist_gp.update, codes)
    step("분기별 보관", res_quarters.main)
    res = jl("research", "index.json").get("items", {})
    step("일봉", b4.fill_px, codes)
    ret = jl("ret.json").get("items", {})
    if [c for c in codes if c not in ret]:
        step("수익률", build_ret.main, [c for c in codes if c not in ret])
    ann = jl("ann.json").get("items", {})
    na = [c for c in codes if not (ann.get(c) or {}).get("ld") or (ann[c]["ld"] < ((res.get(c) or {}).get("2") or {}).get("ann", ""))]
    if na:
        step("발표일", build_ann.main, ["--codes", *na])
    qh = b3.load(b3.QH, {}) or {}
    for c in codes:   # 표를 만들기 전에 기업 창 분기표부터(4Q26 판은 b4.main 이 자기 것을 다시 맞춤)
        rows = qh.get(c) if isinstance(qh.get(c), list) else []
        step(f"{c} 기업 창", b4.fill_co, c, rows, about(c), top_cq(rows))
    step("스크리닝 표", build_scr.main, set(codes))
    step("분기 성장률", build_qyoy.main)
    step("3Q26 판", b3.main, set(codes))
    if any(b3.qord(q) >= b3.qord("4Q26") for c in codes for q, _ in b3.reports(res.get(c)) if q):
        step("4Q26 판", b4.main)
    for c in codes:
        q = jl("q10", c + ".json").get("q") or []
        if not q or (qh.get(c) and order(top_cq(qh[c])) > order(q10_cq(q))):
            run_q10(c)
    q3, q4 = jl("px", "q3.json").get("items", {}), jl("px", "q4.json").get("items", {})
    for c in codes:
        n = step(f"{c} 데이터 칸", kd_from_report.build, c, (deep or {}).get(c), (q3.get(c) or q4.get(c) or {}).get("n"), ((res.get(c) or {}).get("2") or {}).get("ann"))
        if n and n > 0:
            print(f"  {c} 데이터 칸 그래프 {n}개")
    import kd_next   # 원래 데이터가 있던 회사 — 새 결산단신·설명회 자료에서 이번 분기를 이어 붙임(못 읽은 것은 kd_due 할 일 목록으로, 2026-12-24)
    for c in codes:
        r = step(f"{c} 데이터 새 분기", kd_next.update, c)
        if r and r[0]:
            print(f"  {c} 데이터 새 분기 {r[0]}계열")
    step("창 연결", build_xlink.main)
    for c in codes:
        if c not in jl("px10", "index.json").get("items", {}):
            try:
                subprocess.run([sys.executable, "-X", "utf8", os.path.join(ROOT, "tools", "build_px10.py"), c], cwd=ROOT, timeout=60, stdout=subprocess.DEVNULL)
            except subprocess.TimeoutExpired:
                print(f"  [{c} 10년 주봉] 시간 초과 — 다음 점검에서")
    old = b3.load(PEND, []) or []
    P = ["docs/data/jp/" + f for f in ("scr.json", "qyoy.json", "fs.json", "ret.json", "ann.json", "kq.json", "xlink.json", "px/q3.json", "px/q4.json", "px/index.json", "q10/index.json", "kd/index.json", "px10/index.json")]
    P += ["tools/qhist/jp.json", "tools/qhist/gp.json"] + [f"docs/data/jp/{d}/{c}.json" for c in codes for d in ("co", "px", "px10", "q10", "kd")]
    P += ["tools/about.json"] + [f"docs/research/{c}" for c in codes]
    dump(PEND, sorted(set(old) | {p for p in P if os.path.exists(os.path.join(ROOT, p))}))
    return codes


def q10_cq(q):
    """q10 마지막 행의 끝 달 → 달력 분기"""
    y, m = q[-1]["e"].split("-")
    return f"{(int(m) - 1) // 3 + 1}Q{y[2:]}"


def check(codes):
    """{코드: [빈 칸 이름]}"""
    res, scr, qy, fs = jl("research", "index.json").get("items", {}), jl("scr.json").get("items", {}), jl("qyoy.json"), jl("fs.json")
    q3, q4, ret, ann = jl("px", "q3.json").get("items", {}), jl("px", "q4.json").get("items", {}), jl("ret.json").get("items", {}), jl("ann.json").get("items", {})
    kd, lead, q10 = jl("kd", "index.json"), jl("lead", "index.json").get("cos", {}), jl("q10", "index.json").get("items", {})
    px10 = jl("px10", "index.json").get("items", {})
    qh, out = b3.load(b3.QH, {}) or {}, {}
    due = jl("kd_due.json").get("items", {})
    for c in codes:
        v, m = res.get(c) or {}, []
        want, rows = rep_cq(v), qh.get(c) or []
        s, co, b = scr.get(c) or {}, jl("co", c + ".json"), (q4 if want and b3.qord(want) >= b3.qord("4Q26") else q3).get(c) or q4.get(c) or {}
        for bad, t in ((not v.get("2q"), "분기 탭"), (not rows, "분기 실적"), (rows and want and order(top_cq(rows)) < order(want), "이번 분기 실적"),
                       (s.get("rev") is None, "표 매출"), (s.get("mc") is None, "시가총액"), (s.get("per") is None, "PER"),
                       (not qy.get(c), "분기 성장률"), (not fs.get(c), "분기 재무제표"), ("s" not in b, "판 카드 숫자"), ("sp" not in b, "판 주가"),
                       (not co.get("qs"), "기업 창 분기표"), (not co.get("px"), "기업 창 주가"), (not (co.get("note") or {}).get("about"), "회사 소개"),
                       (not os.path.exists(os.path.join(J, "px", c + ".json")), "5년 일봉"), (c not in ret, "수익률"), (not (ann.get(c) or {}).get("ld"), "발표일"),
                       (c not in q10, "10년 분기"), (c not in px10, "10년 주봉"), (c not in kd, "데이터 칸"), (c not in lead, "선행지표")):
            if bad:
                m.append(t)
        w = due.get(c)
        if w and w.get("st") != "대기":
            m.append(f"데이터 그래프 {w['n']}개가 {w['last']}에서 멈춤")
        elif w:
            m.append(f"데이터 자료 기다림({w.get('due')})")
        if m:
            out[c] = m
    return out


def recent(days):
    lim = (datetime.now(b3.KST) - timedelta(days=days)).strftime("%Y-%m-%d") if days else ""
    return [c for c, v in jl("research", "index.json").get("items", {}).items()
            if ((v or {}).get("2") or {}).get("status") == "완료" and ((v["2"].get("written") or "")[:10] >= lim)]


def show(codes):
    bad = check(codes)
    res = jl("research", "index.json").get("items", {})
    print(f"리포트 {len(codes)}곳 · 빈 칸 있는 곳 {len(bad)}")
    for c, m in bad.items():
        print(f"  {c} {res[c]['2'].get('title', '')[:24]} ({res[c]['2'].get('written', '')[:10]}): {', '.join(m)}")
    return bad


def main(a):
    if a[:1] in (["--check"], ["--fix"]):
        codes = recent(int(a[1]) if len(a) > 1 else 7)
        bad = show(codes)
        if a[0] == "--fix" and bad:
            fill([c for c, m in bad.items() if set(m) - {"선행지표", "PER"}])
            print("— 채운 뒤")
            show(codes)
        return
    fill(a)
    show(a)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import gitlock
    with gitlock.held():
        main(sys.argv[1:])
