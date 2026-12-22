# -*- coding: utf-8 -*-
"""새 회사 한 곳의 선행지표를 기존 668곳과 같은 방식(백테스트)으로 찾기 — 2026-12-22 사용자(「기존 방식 그대로, 백테스트까지」).

  방식·규칙은 tools/lead_cand_data/BRIEF.md(시차는 BRIEF2.md 2절) 그대로. 이 파일은 앞뒤의 기계적인 일만 한다.

  python -X utf8 tools/lead_one.py --todo              2단계 리포트가 있는데 아직 백테스트를 안 한 회사(리포트 새 것부터)
  python -X utf8 tools/lead_one.py --prep 6145 …       실적 40분기(fin40·fin) 만들기 — 10년 분기 파일 + 결산단신 공표일
      → 사람(에이전트) 몫: 리포트를 읽고 plan.json(데이터 보기 전) → cands.json(긴 이력)
  python -X utf8 tools/lead_one.py --apply 6145 …      채점(lead_cand) → 원장 반영(lead_cand_apply) → 화면 자료(lead_detail)
  python -X utf8 tools/lead_one.py --finish            전체 한 번: lead_bt → lead_overview → lead_home
"""
import json
import os
import re
import subprocess
import sys

T = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, T)
J = os.path.join(os.path.dirname(T), "docs", "data", "jp")
LEAD, D = os.path.join(J, "lead"), os.path.join(T, "lead_cand_data")


def jl(*p):
    try:
        return json.load(open(os.path.join(*p), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def dump(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".part", "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(p + ".part", p)


def todo():
    it, cos, out = jl(J, "research", "index.json").get("items", {}), jl(LEAD, "index.json").get("cos", {}), []
    for c, v in it.items():
        r = v.get("2") or {}
        if r.get("status") == "완료" and not os.path.exists(os.path.join(D, c, "score.json")):
            out.append(((r.get("written") or "")[:10], c, (r.get("title") or "")[:30], "원장 있음" if c in cos else "원장 없음 → 먼저 tools/lead_new.py"))
    return sorted(out, reverse=True)


def prep(c):
    import lead_new
    q = jl(J, "q10", c + ".json").get("q") or []
    pub = {r[0][2:4] + "." + r[0][-2:]: r[1] for r in lead_new.rows_of(c, q, 48)}
    rel = jl(LEAD, c + ".json").get("rel") or {}
    rows = [{"p": r["p"], "end": r["e"], "pub": pub.get(r["p"]) or rel.get(r["p"]), "s": r.get("s"), "o": r.get("o"), "n": r.get("n")} for r in q[-40:]]
    if not rows:
        return print(c, "10년 분기 파일이 없음 — tools/fill_report.py 먼저")
    for p in (os.path.join(D, "fin40", c + ".json"), os.path.join(LEAD, "fin40", c + ".json")):
        dump(p, {"c": c, "q": rows})
    dump(os.path.join(LEAD, "fin", c + ".json"), {"c": c, "q": rows[-20:]})
    print(c, "실적", len(rows), "분기 · 공표일", sum(1 for r in rows if r["pub"]), "·", rows[0]["p"], "~", rows[-1]["p"])


def check(c):
    """데이터 보기 전에 정한 plan 과 cands 가 맞는지 — 규칙을 어기면 반영하지 않는다"""
    pl, cs = jl(D, c, "plan.json"), jl(D, c, "cands.json")
    P = pl.get("cands") if isinstance(pl, dict) else pl
    bad = []
    if not P or not cs:
        return ["plan.json 또는 cands.json 이 없음"]
    if len(P) > 6:
        bad.append("후보가 6개를 넘음")
    ok = {str(x["id"]): int(x.get("dir") or 1) for x in P}
    ok.update({str(x["id"]): int(x.get("dir") or 1) for x in (pl.get("replaced") or [] if isinstance(pl, dict) else []) if isinstance(x, dict) and x.get("id")})
    for x in cs:
        if str(x["id"]) not in ok:
            bad.append(f'{x["id"]}: plan 에 없는 후보')
        elif ok[str(x["id"])] != int(x.get("dir") or 1):
            bad.append(f'{x["id"]}: 방향이 plan 과 다름')
        if any(not re.fullmatch(r"\d{4}-\d{2}", str(p[0])) for p in x.get("pts") or []):
            bad.append(f'{x["id"]}: 달 형식이 YYYY-MM 이 아님')
        if re.search(r"[ぁ-んァ-ヶ]", x.get("name") or "") or re.search(r"[ぁ-んァ-ヶ]", x.get("why") or ""):
            bad.append(f'{x["id"]}: 이름·이유에 일본어')
    return bad


def apply(c):
    import lead_bt_q
    import lead_cand
    bad = check(c)
    if bad:
        return print(c, "멈춤 —", " · ".join(bad))
    if not lead_bt_q.daily("1306.T"):   # 채점은 캐시만 읽으므로 여기서 받아 둔다(7일 안이면 그대로)
        return print(c, "멈춤 — TOPIX 주가를 못 받음(다음 회차에 다시)")
    if not lead_bt_q.daily(c + ".T"):
        print(c, "주가를 못 받음 — 실적 일치율만 채점")
    s = lead_cand.score(c)
    G = {"hold": "보류", "na": "보류"}
    items = [{"key": r["key"], "name": r["name"], "grade": G.get(r["grade"], r["grade"]), "er": round(r["er"] * 100) if r.get("er") is not None else None, "hits": r.get("hits"), "ne": r["ne"],
              "span": (r.get("span") or [None])[0], "pbest": r.get("pbest"), "h2": r.get("h2"), "src": r.get("src") or "", "why": r.get("why") or "", "release": r.get("awhy") or "", "flags": []} for r in s["items"]]
    co = jl(LEAD, c + ".json")
    e = {"b": "new", "c": c, "name": co.get("n"), "sec": (co.get("sec") or "").split("/")[-1], "grade": items[0]["grade"] if items else "보류", "nf": s["n_quarters_fin"], "items": items}
    ap = os.path.join(D, "_result_all.json")
    al = json.load(open(ap, encoding="utf-8"))
    json.dump([x for x in al if x["c"] != c] + [e], open(ap, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    rp = os.path.join(D, c, "_result.json")
    dump(rp, [e])
    py = [sys.executable, "-X", "utf8"]
    subprocess.run(py + [os.path.join(T, "lead_cand_apply.py"), "--result", rp], check=True)
    os.remove(rp)
    subprocess.run(py + [os.path.join(T, "lead_detail.py"), c], check=True)
    if e["grade"] not in ("확정", "유망"):
        print(c, "미달·보류 — 원장 lead.weak {why, watch, d} 를 적을 것(BRIEF2.md 3절)")


def main(a):
    if a[:1] == ["--todo"]:
        L = todo()
        print(f"백테스트 안 한 회사 {len(L)}곳")
        for x in L:
            print(" ", *x)
    elif a[:1] == ["--prep"]:
        for c in a[1:]:
            prep(c)
    elif a[:1] == ["--apply"]:
        for c in a[1:]:
            apply(c)
    elif a[:1] == ["--finish"]:
        for f in ("lead_bt.py", "lead_overview.py", "lead_home.py"):
            subprocess.run([sys.executable, "-X", "utf8", os.path.join(T, f)], check=True)
    else:
        print(__doc__)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main(sys.argv[1:])
