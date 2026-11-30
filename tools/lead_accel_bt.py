# -*- coding: utf-8 -*-
"""선행지표 알림 — 「기울기 가속」 기준 백테스트(2026-11-30 사용자).

  사용자: 「기울기가 가속되는 지표도 있으면 알림 오게 하고 싶은데, 백테스트 해 보고 몇 개나 걸리는지」

  기존 확정 기준(2026-11-26): Z3(한 달 z≥3) OR SL2(기울기 z≥2)
     거름 = 매출 일치율 65%↑ · 공표 전 20거래일 TOPIX 대비 +5% 미만 · 반도체(semi)·소재(mats) 제외
  여기에 가속 기준 후보를 더해 주당 몇 건 늘어나는지, 수익률은 어떤지 본다.

  기울기 sl = 원값 3개월선의 3개월 로그 변화(%) (lead_alert_rules 와 같음)
  가속 후보
    AC_Z2  기울기 변화(sl − 3개월 전 sl)의 z ≥ 2, 기울기 플러스, 전년비 플러스
    AC_3   기울기가 3개월 연속 커짐(sl[k] > sl[k-1] > sl[k-2] > sl[k-3]), 기울기 플러스, 전년비 플러스
    AC_3Z  AC_3 이면서 기울기 z ≥ 1 (평소보다 이미 가파름)

  python tools/lead_accel_bt.py <출력.json>
"""
import collections
import datetime as dt
import json
import math
import os
import statistics as st
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lead_bt as B            # noqa: E402
import lead_alert_rules as R   # noqa: E402

ACC = [("AC_Z2", "기울기 가속 z≥2"), ("AC_3", "기울기 3연속 커짐"), ("AC_3Z", "3연속 커짐 + 기울기 z≥1")]


def accel_hits(x, sgn):
    g, _ = B.growth(x, "")
    if not g:
        return {}
    if sgn < 0:
        g = {k: -v for k, v in g.items()}
    xs = sorted(x)
    m3 = {k: sum(x[k - i] for i in range(3)) / 3 for k in xs if all((k - i) in x for i in range(3))}
    pos = min(x.values()) > 0
    sl = {k: (math.log(m3[k] / m3[k - 3]) * 100 if pos else m3[k] - m3[k - 3]) * (1 if sgn > 0 else -1)
          for k in m3 if (k - 3) in m3 and (not pos or (m3[k] > 0 and m3[k - 3] > 0))}
    slk = sorted(sl)
    da = {k: sl[k] - sl[k - 3] for k in sl if (k - 3) in sl}
    dak = sorted(da)
    out = collections.defaultdict(list)
    for k in slk:
        if not (k in g and g[k] > 0 and sl[k] > 0):
            continue
        r = []
        if k in da:
            z = R.zl([da[j] for j in dak if j < k], da[k])
            if z is not None and z >= 2:
                r.append(("AC_Z2", z))
        if all((k - i) in sl for i in range(4)) and sl[k] > sl[k - 1] > sl[k - 2] > sl[k - 3]:
            r.append(("AC_3", 2.0))
            zs = R.zl([sl[j] for j in slk if j < k], sl[k])
            if zs is not None and zs >= 1:
                r.append(("AC_3Z", zs))
        if r:
            out[k] = r
    return out


def main(out_path):
    # lead_alert_rules 의 기준 목록·판정에 가속 후보를 끼워 넣고 그대로 돌린다
    base_hits = R.hits
    R.RULES = R.RULES + [(a, n, n) for a, n in ACC]
    R.RID = {r[0]: i for i, r in enumerate(R.RULES)}

    def hits2(x, sgn):
        h = base_hits(x, sgn)
        for k, v in accel_hits(x, sgn).items():
            h.setdefault(k, []).extend(v)
        return h
    R.hits = hits2
    R.main(out_path)
    d = json.load(open(out_path, encoding="utf-8"))
    ind, cos, rid = d["ind"], d["cos"], [r["id"] for r in d["rules"]]
    W0, W1 = "2016-01-04", "2026-10-26"
    nweeks = d["weeks"]
    R52 = (dt.date.fromisoformat(W1) - dt.timedelta(weeks=51)).isoformat()

    def week(s):
        t = dt.date.fromisoformat(s)
        return (t - dt.timedelta(days=t.weekday())).isoformat()

    def ok(e):
        t = ind[e[2]]
        hr = t.get("hr")
        if not hr or hr[0] / hr[1] < 0.65:
            return False
        if e[5] is None or e[5] >= 5:
            return False
        sec = (cos.get(t["c"], {}).get("sec") or "").split("/")[0]
        return sec not in ("semi", "mats") and W0 <= e[0] <= "2026-11-01"

    E = [e for e in d["ev"] if ok(e)]

    def combo(ids, label):
        S = {rid.index(i) for i in ids}
        # 같은 회사·지표·공표일은 한 건으로
        evs = {}
        for e in E:
            if e[3] in S:
                evs.setdefault((ind[e[2]]["c"], ind[e[2]]["k"], e[0]), e)
        L = list(evs.values())
        wk = collections.Counter(week(e[0]) for e in L)
        wkc = [wk.get((dt.date.fromisoformat(W0) + dt.timedelta(weeks=j)).isoformat(), 0) for j in range(nweeks)]
        rec = [n for j, n in enumerate(wkc) if (dt.date.fromisoformat(W0) + dt.timedelta(weeks=j)).isoformat() >= R52]
        ret = []
        for h in (3, 4, 5):  # 1M 3M 6M 초과수익
            v = [e[7][h] for e in L if e[7][h] is not None]
            ret.append(None if not v else (round(st.mean(v), 2), round(st.median(v), 2), round(sum(1 for a in v if a > 0) / len(v) * 100, 1)))
        row = {"n": label, "cnt": len(L), "wk": round(len(L) / nweeks, 1), "rec": round(sum(rec) / len(rec), 1),
               "zero": round(sum(1 for n in wkc if n == 0) / nweeks * 100), "max": max(wkc), "ret": ret}
        return row, L

    rows = []
    base, Lb = combo(["Z3", "SL2"], "기존: Z3 or SL2")
    rows.append(base)
    kb = {(ind[e[2]]["c"], ind[e[2]]["k"], e[0]) for e in Lb}
    for a, n in ACC:
        rows.append(combo([a], n + " 단독")[0])
        r, L = combo(["Z3", "SL2", a], "기존 + " + n)
        new = [e for e in L if (ind[e[2]]["c"], ind[e[2]]["k"], e[0]) not in kb]
        r["new"] = round(len(new) / nweeks, 1)
        rn = []
        for h in (3, 4, 5):
            v = [e[7][h] for e in new if e[7][h] is not None]
            rn.append(None if not v else (round(st.mean(v), 2), round(st.median(v), 2), round(sum(1 for a2 in v if a2 > 0) / len(v) * 100, 1)))
        r["new_ret"] = rn
        rows.append(r)
    print()
    print(f"{'기준':<30}{'건수':>6}{'주평균':>7}{'최근1년':>8}{'0건주%':>7}{'주최대':>7} | 초과수익 평균/중앙/승률: 1M · 3M · 6M")
    fm = lambda z: "-" if not z else f"{z[0]:+.1f}/{z[1]:+.1f}/{z[2]:.0f}%"
    for r in rows:
        print(f"{r['n']:<30}{r['cnt']:>6}{r['wk']:>7}{r['rec']:>8}{r['zero']:>7}{r['max']:>7} | " + " · ".join(fm(z) for z in r["ret"]))
        if "new" in r:
            print(f"{'   └ 새로 늘어난 것만':<30}{'':>6}{r['new']:>7}{'':>8}{'':>7}{'':>7} | " + " · ".join(fm(z) for z in r["new_ret"]))
    json.dump(rows, open(out_path.replace(".json", "_summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get("TEMP", "."), "accel_bt.json"))
