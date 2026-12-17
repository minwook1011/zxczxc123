# -*- coding: utf-8 -*-
"""트레이딩 → 관심종목 탭(#trd/wl) 데이터. 2026-12-17 사용자 (종목 = 최근 10거래일 추천 테마의 대장 2개, 자동):
  첫 테마가 시장일 때 고른 대장들을 HTS 관심종목처럼 — 테마(노란 줄)별 종목명·현재가·대비·등락률·상대강도,
  누르면 일봉 차트, 아래엔 스크리닝 기준을 표로. 매매 규칙 = 10일선 닿으면 사고, 10일선 깨지거나 -7%면 손절.
입력: docs/data/kr/trade/(테마 점수·상대강도·추천·상위 6 기록, 회사 PC 08·13·16시 갱신)
출력: docs/data/kr/watch/index.json
자료: 네이버 일봉(fchart) · 종목 수급(trend). 토큰 안 씀. 장중에 돌리면 오늘 봉은 그 시각 가격.
예약: .github/workflows/watch.yml — 평일 08·10·14·16시(KST) GitHub Actions.
실행: python -X utf8 tools/build_watch.py
"""
import concurrent.futures as cf
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trade as B   # daily()·flows()·get() 재사용(import 만으로는 아무것도 안 돌아감)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRD = os.path.join(ROOT, "docs", "data", "kr", "trade")
OUT = os.path.join(ROOT, "docs", "data", "kr", "watch")
KST = dt.timezone(dt.timedelta(hours=9))
NROWS = 1300   # 차트 최대 5년(2026-12-17 사용자) — 종목별 파일 c/<코드>.json 로 따로
SL = 0.07


def load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return d


def sma(a, k):
    return sum(a[-k:]) / k if len(a) >= k else None


def ret(a, k):
    return round((a[-1] / a[-1 - k] - 1) * 100, 2) if len(a) > k and a[-1 - k] else None


def r2(v, n=2):
    return None if v is None else round(v, n)


def iv(v):
    return int(v) if v == int(v) else round(v, 2)


def stock(code, name, mk, rows, fl, idx_rows):
    cl = [r[4] for r in rows]
    if len(cl) < 2:
        return None
    o, h, l, c, v = rows[-1][1:6]
    pv = cl[-2]
    ma5, ma10, ma20, ma60 = sma(cl, 5), sma(cl, 10), sma(cl, 20), sma(cl, 60)
    d10 = (c / ma10 - 1) * 100 if ma10 else None
    d20 = (c / ma20 - 1) * 100 if ma20 else None
    if ma10 is None:
        st = "na"
    elif c < ma10:
        st = "brk"          # 10일선 아래(손절 신호)
    elif l <= ma10 * 1.003:
        st = "tch"          # 오늘 10일선 닿음
    elif d10 <= 3:
        st = "near"
    else:
        st = "up"
    # 최근 10거래일 안 10일선 닿은 날(그날 10일선 = 그날까지 10일 평균)
    last_t = None
    for i in range(len(rows) - 1, max(9, len(rows) - 11), -1):
        m = sum(cl[i - 9:i + 1]) / 10
        if rows[i][3] <= m * 1.003:
            last_t = rows[i][0]
            break
    below = 0
    for i in range(len(rows) - 1, 9, -1):
        if cl[i] < sum(cl[i - 9:i + 1]) / 10:
            below += 1
        else:
            break
    hi = max(r[2] for r in rows[-250:])
    hit = [i for i in range(max(1, len(rows) - 20), len(rows)) if rows[i][2] >= max(r[2] for r in rows[max(0, i - 250):i])]
    vol = [r[5] for r in rows]
    v20 = sum(vol[-21:-1]) / max(1, len(vol[-21:-1]))
    ix = [r[4] for r in idx_rows] if idx_rows else []
    f5 = round(sum(x[1] for x in fl[-5:]), 1) if fl else None
    i5 = round(sum(x[2] for x in fl[-5:]), 1) if fl else None
    f20 = round(sum(x[1] + x[2] for x in fl[-20:]), 1) if fl else None
    return [[int(r[0]), iv(r[1]), iv(r[2]), iv(r[3]), iv(r[4]), r[5]] for r in rows[-NROWS:]], {
        "n": name, "m": mk, "d": rows[-1][0], "c": iv(c), "chg": iv(c - pv), "pct": r2((c / pv - 1) * 100), "o": iv(o), "h": iv(h), "l": iv(l), "v": v,
        "amt": round(c * v / 1e8, 1), "vr": r2(v / v20) if v20 else None,
        "ma5": r2(ma5, 1), "ma10": r2(ma10, 1), "ma20": r2(ma20, 1), "ma60": r2(ma60, 1),
        "d10": r2(d10), "d20": r2(d20), "st": st, "stop": r2(ma10 * (1 - SL), 0) if ma10 else None, "lt": last_t, "below": below,
        "hi": iv(hi), "off": r2((c / hi - 1) * 100, 1), "nh20": bool(hit), "nhd": (len(rows) - 1 - hit[-1]) if hit else None,
        "r5": ret(cl, 5), "r20": ret(cl, 20), "r60": ret(cl, 60),
        "rsx": r2(ret(cl, 20) - ret(ix, 20)) if ret(cl, 20) is not None and ret(ix, 20) is not None else None,
        "f5": f5, "i5": i5, "fi20": f20, "fd": fl[-1][0] if fl else None,
    }


NDAYS = 10   # 최근 몇 거래일 추천을 담나


def auto_groups(T, NT, PK, themes):
    """관심종목 = 사이트가 최근 10거래일 추천 상위 3에 올린 테마의 대장 2개(2026-12-17 사용자: 내 목록이 아니라 네 대장들).
    추천 기록(picks.json)이 없는 날은 시황 달력(notes/index.json) 상위 3(점수 > 0). 대장 = 그날 기록한 대장, 없으면 지금 대장,
    트레이딩 테마에서 빠진 테마는 테마 상세 파일의 상대강도 상위 2. 순서 = 최근 추천일 → 그날 순위."""
    days = sorted(set(PK) | set(NT))[-NDAYS:]
    seen = {}
    for d in days:
        xs = PK.get(d) or [x for x in NT.get(d, {}).get("top", [])[:3] if (x.get("score") or 0) > 0]
        for r, x in enumerate(xs[:3]):
            g = seen.setdefault(x["id"], {"tid": x["id"], "name": x.get("name"), "pk": [], "lead": None})
            g["pk"].append(d); g["last"] = d; g["lr"] = r
            if x.get("lead"):
                g["lead"] = x["lead"]
    out = []
    for g in sorted(seen.values(), key=lambda g: (g["last"], -g["lr"]), reverse=True):
        t = themes.get(g["tid"])
        lead = g["lead"] or (t or {}).get("lead")
        if not lead:
            rs = (load(os.path.join(TRD, "t", f"{g['tid']}.json"), {}) or {}).get("rs") or {}
            lead = [c for c, _ in sorted(rs.items(), key=lambda kv: -(kv[1].get("sc") or 0))[:2]]
        if lead:
            out.append({"name": (t or {}).get("name") or g["name"], "tid": g["tid"], "codes": lead[:2], "pk": g["pk"], "exact": bool(g["lead"])})
    return out


def main():
    now = dt.datetime.now(KST)
    T = load(os.path.join(TRD, "index.json"), {}) or {}
    NT = (load(os.path.join(TRD, "notes", "index.json"), {}) or {}).get("days", {})
    PK = (load(os.path.join(TRD, "picks.json"), {}) or {}).get("days", {})
    TRN = load(os.path.join(ROOT, "docs", "data", "kr", "all", "trend.json"), {}) or {}
    ALL = (load(os.path.join(ROOT, "docs", "data", "kr", "all", "index.json"), {}) or {}).get("items", {})
    themes = {t["id"]: t for t in T.get("themes", [])}
    ranked = sorted(T.get("themes", []), key=lambda t: -(t.get("score") or 0))
    cfg = {"groups": auto_groups(T, NT, PK, themes)}
    codes = []
    for g in cfg["groups"]:
        for c in g["codes"]:
            if c not in codes:
                codes.append(c)

    # 지수(상대강도 기준) + 종목 일봉·수급 — 동시에
    def job(c):
        n, rows = B.daily(c, NROWS + 30)
        try:
            fl = B.flows(c) if c not in ("KOSPI", "KOSDAQ") else []
        except Exception:
            fl = []
        return c, n, rows, fl
    got = {}
    with cf.ThreadPoolExecutor(6) as ex:
        for c, n, rows, fl in ex.map(job, ["KOSPI", "KOSDAQ"] + codes):
            got[c] = (n, rows, fl)
    mkt = {}
    for k in ("KOSPI", "KOSDAQ"):
        rows = got[k][1]
        if len(rows) >= 2:
            mkt[k] = {"c": rows[-1][4], "pct": r2((rows[-1][4] / rows[-2][4] - 1) * 100), "d": rows[-1][0], "r20": ret([r[4] for r in rows], 20)}
    S, CH = {}, {}
    for c in codes:
        n, rows, fl = got[c]
        it = ALL.get(c, {})
        mk = it.get("m") or "KS"
        res = stock(c, it.get("n") or n, mk, rows, fl, got["KOSDAQ" if mk == "KQ" else "KOSPI"][1])
        s = res[1] if res else None
        if s:
            CH[c] = res[0]
        if not s:
            print("  일봉 없음", c, file=sys.stderr)
            continue
        ts = T.get("stocks", {}).get(c, {})
        s["rs"] = {k: v.get("sc") for k, v in (ts.get("rs") or {}).items()}
        S[c] = s

    # 테마(노란 줄) 상태: 점수·순위·이번 주 상위 6 횟수·처음 든 날·오늘 추천
    days = sorted(NT)
    last_d = days[-1] if days else now.strftime("%Y%m%d")
    ld = dt.date(int(last_d[:4]), int(last_d[4:6]), int(last_d[6:]))
    mon = (ld - dt.timedelta(days=ld.weekday())).strftime("%Y%m%d")
    recent = days[-20:]
    groups = []
    for g in cfg["groups"]:
        tid = g.get("tid")
        t = themes.get(tid)
        tf = (load(os.path.join(TRD, "t", f"{tid}.json"), {}) or {}) if tid else {}
        for c in g["codes"]:   # 트레이딩 테마에 없는 종목은 테마 상세 파일의 상대강도로
            if c in S and tid and tid not in S[c]["rs"] and (tf.get("rs") or {}).get(c):
                S[c]["rs"][tid] = tf["rs"][c].get("sc")
        top = {d: [x["id"] for x in NT[d].get("top", [])] for d in recent}
        wk = [d for d in recent if d >= mon and tid in top[d]]
        apps = [d for d in recent if tid in top[d]]
        lastn = next((x for d in reversed(days) for x in NT[d].get("top", []) if x["id"] == tid), None)
        pk = [x["id"] for x in PK.get(T.get("asof", ""), [])]
        st = (t or {}).get("stats", {})
        groups.append({
            "name": g["name"], "tid": tid, "pk": g.get("pk", []), "exact": g.get("exact"), "codes": [c for c in g["codes"] if c in S],
            "tname": (t or {}).get("name") or (lastn or {}).get("name") or g["name"], "color": (t or lastn or {}).get("color"),
            "live": bool(t), "score": r2((t or {}).get("score"), 1), "rank": (ranked.index(t) + 1) if t else None, "nth": len(ranked),
            "d1": st.get("d1", (lastn or {}).get("d1") if not t else None), "w1": st.get("w1", (lastn or {}).get("w1") if not t else None),
            "lead": (t or {}).get("lead", []), "wk": len(wk), "wkd": wk, "first": apps[0] if apps else None,
            "top6": (top.get(last_d, []).index(tid) + 1) if tid in top.get(last_d, []) else None, "pick": (pk.index(tid) + 1) if tid in pk else None,
        })

    bar_d = max((s["d"] for s in S.values()), default="")
    live = now.weekday() < 5 and bar_d == now.strftime("%Y%m%d") and dt.time(9, 0) <= now.time() < dt.time(15, 31)
    R = T.get("rule", {})
    out = {
        "fmt": 2,   # 자료 형식 번호 — 바꾸면 docs/wl.js 의 FMT 도 같이 올림(옛 화면이 열려 있으면 새로고침)
        "updated": now.strftime("%Y-%m-%d %H:%M"), "bar": bar_d, "live": live, "trade_asof": T.get("asof"), "trade_upd": T.get("updated"), "notes_d": last_d, "mon": mon,
        "market": mkt, "trend": {"score": TRN.get("score"), "label": TRN.get("label")},
        "groups": groups, "stocks": S,
        "rules": {
            "my": "10일선 닿으면 산다 · 10일선이 깨지거나(종가가 10일선 아래) 산 값에서 -7%면 손절.",
            "ma": "10일선 = 오늘 포함 최근 10거래일 종가 평균(HTS와 같음). 장중 갱신분은 그 시각 가격이라 장 끝나면 바뀐다.",
            "st": "상태: 닿음 = 오늘 저가가 10일선까지 내려왔고 지금가는 10일선 위 · 근처 = 10일선 위 3% 안 · 위 = 3% 넘게 위 · 깨짐 = 지금가가 10일선 아래.",
            "rs": "상대강도(테마 안 0~100) — " + R.get("rs", ""),
            "rsx": "지수 대비 = 20거래일 수익률 − 같은 기간 코스피(유가)·코스닥(코스닥) 수익률, %p.",
            "pick": "추천 테마 점수 — " + R.get("pick", ""),
            "top6": "상위 6 = 시황 탭 달력의 그날 추천 점수 상위 6 테마. 이번 주 = 월~금 횟수.",
            "trend": TRN.get("rule", ""),
            "bt": "백테스트(백테스트 결과 탭): 추천 대장주 10일선 매수·손절 -7%는 2023년 이후 상승·중간장에선 무작위 종목보다 나았고(건당 +2.1%, 20일선 닿으면 매도), 하락장에선 무작위보다 못했다(건당 -0.6%). 지금 시장 추세 점수가 낮으면 비중을 줄일 것.",
        },
    }
    os.makedirs(os.path.join(OUT, "c"), exist_ok=True)
    for c, rows in CH.items():   # 차트용 일봉(최대 5년)
        p = os.path.join(OUT, "c", f"{c}.json")
        txt = json.dumps({"c": c, "rows": rows}, separators=(",", ":"))
        if (open(p, encoding="utf-8").read() if os.path.exists(p) else "") != txt:
            with open(p, "w", encoding="utf-8") as f:
                f.write(txt)
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"관심종목 {len(S)}종목 · 테마 {len(groups)}개 · 봉 {bar_d} · {'장중' if live else '종가'} · {out['updated']}")


if __name__ == "__main__":
    main()
