"""트레이딩 「시황」 탭 — 날짜별 상위 6 테마 달력 자료(2026-12-13 사용자).

  python -X utf8 tools/build_notes.py daily          오늘(index.json 기준일) 상위 6을 notes/index.json 에 적음(kr_trade.bat 이 부름)
  python -X utf8 tools/build_notes.py backfill 31    지난 31일 거래일마다 추천 점수를 그날 기준으로 다시 계산해 상위 6을 채움
  python -X utf8 tools/build_notes.py brief 20261211 그날 노트를 쓸 재료(상위 6·지수·테마 뉴스)를 표준 출력으로 — 노트 쓰는 작업이 읽음

출력  docs/data/kr/trade/notes/index.json  {updated, rule, days: {YYYYMMDD: {top: [{id,name,color,score,d1,w1,auto}], note: bool, head}}}
      docs/data/kr/trade/notes/<YYYYMMDD>.json  요약 노트(예약 작업 「트레이딩 시황 노트」가 씀)
점수는 build_trade.pick_score 와 같은 식. 지난날 계산은 그날까지의 일봉·수급만 씀. 자동 테마(테마 스캔)는 스캔이 시작된 12/04 부터만 있음.
"""
import concurrent.futures as cf
import datetime as dt
import glob
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trade as B  # noqa: E402

ND = os.path.join(B.OUT, "notes")
IDXF = os.path.join(ND, "index.json")
PAL = ["#ff6b6b", "#4dabf7", "#ffd43b", "#69db7c", "#b197fc", "#ffa94d", "#3bc9db", "#f783ac", "#a9e34b", "#e599f7", "#74c0fc", "#ffc078"]
RULE = ("그날 장 마감 기준 추천 점수 상위 6 테마. 점수 = 1주 수익률 30 + 오늘 10 + 외국인·기관 5일 순매수 강도 20 + 거래량 배수 15 + 1주 상승 비율 10 + 20일 신고가 10 + 특징주 기사 5. "
        "지난날은 그날까지 자료로 다시 계산. 자동 테마(테마 스캔)는 12/04 부터.")


def color(t):
    if t.get("color") and not t.get("auto"):
        return t["color"]
    return PAL[int(hashlib.md5(t["id"].encode()).hexdigest(), 16) % len(PAL)]


def load_idx():
    return B.load(IDXF, {"days": {}})


def save_idx(ix):
    ix["updated"] = dt.datetime.now(B.KST).strftime("%Y-%m-%d %H:%M")
    ix["rule"] = RULE
    for d in list(ix["days"]):
        ix["days"][d]["note"] = os.path.exists(os.path.join(ND, d + ".json"))
        if ix["days"][d]["note"]:
            try:
                ix["days"][d]["head"] = B.load(os.path.join(ND, d + ".json"), {}).get("headline", "")
            except Exception:
                pass
    ix["days"] = dict(sorted(ix["days"].items())[-400:])
    B.save(IDXF, ix)


def top6(themes):
    r = sorted(themes, key=lambda x: -(x.get("score") or -999))[:6]
    return [{"id": t["id"], "name": t["name"], "color": color(t), "score": t.get("score"), "d1": t["stats"].get("d1"), "w1": t["stats"].get("w1"), "auto": bool(t.get("auto"))} for t in r]


def daily():
    d = B.load(os.path.join(B.OUT, "index.json"), {})
    if not d.get("themes"):
        print("index.json 없음"); return
    day = str(d.get("asof") or "")[:10].replace("-", "")
    ix = load_idx()
    old = ix["days"].get(day, {})
    ix["days"][day] = dict(old, top=top6(d["themes"]))
    save_idx(ix)
    print("상위 6", day, [x["name"] for x in ix["days"][day]["top"]])


def backfill(ndays):
    cfg = B.load(B.CFG, {"themes": []})
    core = cfg["themes"]
    scans = sorted(glob.glob(os.path.join(B.TSD, "*.json")))
    k = B.market()["KOSPI"]["rows"]
    last = k[-1][0]
    cut = (dt.datetime.strptime(last, "%Y%m%d") - dt.timedelta(days=ndays)).strftime("%Y%m%d")
    days = [r[0] for r in k if r[0] >= cut]
    # 날마다 그날 기준 자동 테마(그날까지 스캔 5개)
    real_glob = B.glob.glob
    autos = {}
    for d in days:
        iso = f"{d[:4]}-{d[4:6]}-{d[6:]}"
        fs = [f for f in scans if os.path.basename(f)[:10] <= iso]

        class G:
            @staticmethod
            def glob(p, _fs=fs):
                return list(_fs) if p.endswith("*.json") and B.TSD in p else real_glob(p)
        B.glob = G
        try:
            autos[d] = B.auto_themes(set()) if fs else []
        finally:
            B.glob = __import__("glob")
    codes = sorted({c for t in core for g in t["chain"] for c in g["codes"]} | {c for a in autos.values() for t in a for g in t["chain"] for c in g["codes"]})
    print(f"거래일 {len(days)} ({days[0]}~{days[-1]}) · 종목 {len(codes)}")
    R, F = {}, {}

    def one(c):
        try:
            name, rows = B.daily(c)
            return c, name, rows, B.flows(c)
        except Exception as e:
            print("  못 받음", c, e)
            return c, None, None, None
    with cf.ThreadPoolExecutor(8) as ex:
        for c, name, rows, fl in ex.map(one, codes):
            if rows:
                R[c] = (name, rows); F[c] = fl or []
    # 특징주 기사(테마 아카이브) — 그날 앞 3일
    NEWS = {}
    for p in glob.glob(os.path.join(B.OUT, "news", "*", "*.json")):
        tid = os.path.basename(os.path.dirname(p))
        NEWS.setdefault(tid, []).extend(B.load(p, {"items": []})["items"])
    ix = load_idx()
    for d in days:
        S, PX, FL = {}, {}, {}
        for c, (name, rows) in R.items():
            rr = [r for r in rows if r[0] <= d]
            ff = [x for x in F[c] if x[0] <= d]
            if len(rr) < 30 or rr[-1][0] != d:
                continue
            st = B.stock_stats(c, name, rr, ff)
            if st:
                S[c] = st; PX[c] = {r[0]: r[4] for r in rr}; S[c]["_rows"] = rr; FL[c] = ff
        d3 = (dt.datetime.strptime(d, "%Y%m%d") - dt.timedelta(days=3)).strftime("%Y%m%d")
        out = []
        for t in core + autos[d]:
            if not any(c in S for g in t["chain"] for c in g["codes"]):
                continue
            summ, _ = B.theme_build(t, S, PX, FL, {})
            if summ["stats"]["n"] < 2:
                continue
            nw = [x for x in NEWS.get(t["id"], []) if d3 <= (x.get("d") or "")[:8] <= d]
            summ["stats"]["feat3"] = sum(1 for x in nw if "특징주" in x["t"])
            summ["score"] = B.pick_score(summ["stats"])
            out.append(summ)
        if not out:
            continue
        old = ix["days"].get(d, {})
        ix["days"][d] = dict(old, top=top6(out))
        print(d, " · ".join(f"{x['name']} {x['score']}" for x in ix["days"][d]["top"]))
    save_idx(ix)


def brief(day):
    """노트 재료 — 상위 6, 지수, 테마별 그날 앞뒤 뉴스(아카이브)·대장주"""
    ix = load_idx()
    e = ix["days"].get(day)
    if not e:
        print("그날 상위 6 없음 — 먼저 daily/backfill"); return
    tr = B.load(os.path.join(B.ROOT, "docs", "data", "kr", "all", "trend.json"), {})
    dn = B.dnum(day)
    mk = {}
    for m in ("KOSPI", "KOSDAQ"):
        ser = (tr.get("idx") or {}).get(m, {}).get("ser") or []
        row = [r for r in ser if r[0] <= dn]
        if len(row) >= 2:
            mk[m] = {"c": row[-1][1], "d1": round((row[-1][1] / row[-2][1] - 1) * 100, 2)}
    mh = B.load(os.path.join(B.OUT, "mkt.json"), {"days": {}})["days"].get(day)
    T = {t["id"]: t for t in B.load(os.path.join(B.OUT, "index.json"), {}).get("themes", [])}
    d0 = (dt.datetime.strptime(day, "%Y%m%d") - dt.timedelta(days=2)).strftime("%Y%m%d")
    themes = []
    for x in e["top"]:
        nw = []
        for p in glob.glob(os.path.join(B.OUT, "news", x["id"], "*.json")):
            nw += [n for n in B.load(p, {"items": []})["items"] if d0 <= n["d"][:8] <= day]
        nw.sort(key=lambda n: n["d"], reverse=True)
        t = T.get(x["id"], {})
        themes.append(dict(x, desc=t.get("desc", ""), why=t.get("why"), kw=t.get("kw", []),
                           chain=[{"name": g["name"], "codes": g["codes"]} for g in t.get("chain", [])],
                           news=[{"d": n["d"], "t": n["t"], "o": n.get("o"), "u": n["u"]} for n in nw[:25]]))
    print(json.dumps({"date": day, "market": mk, "flow": mh, "top": themes}, ensure_ascii=False, indent=1))


def fix(day):
    """쓴 노트 점검 — 종목 코드를 전 종목 명단과 맞춤(이름으로 코드 바로잡기, 못 찾으면 코드 비움), 테마 순서·점수를 상위 6과 맞춤, 달력 갱신"""
    p = os.path.join(ND, day + ".json")
    n = B.load(p, None)
    if not n:
        print("노트 없음", day); return
    ka = B.load(os.path.join(B.ROOT, "docs", "data", "kr", "all", "index.json"), {}).get("items", {})
    byname = {v.get("n"): c for c, v in ka.items()}
    byname.update({k: v for k, v in {"삼성SDS": "018260", "한글과컴퓨터": "030520", "POSCO홀딩스": "005490", "포스코홀딩스": "005490", "LG엔솔": "373220"}.items() if v in ka})   # 흔한 다른 이름
    top = {x["id"]: x for x in load_idx()["days"].get(day, {}).get("top", [])}
    bad = []
    for t in n.get("themes", []):
        x = top.get(t.get("id"))
        if x:
            t.update(name=x["name"], score=x["score"], d1=x["d1"], w1=x["w1"])
        for s_ in t.get("stocks", []):
            c, nm = str(s_.get("code") or ""), s_.get("n") or ""
            if c in ka and (not nm or ka[c].get("n") == nm or nm in ka[c].get("n", "") or ka[c].get("n", "") in nm):
                continue
            if nm in byname:
                s_["code"] = byname[nm]
            else:
                bad.append(f"{nm}({c})"); s_["code"] = ""
        for k in ("news", "x", "global"):
            t[k] = [a for a in t.get(k, []) if a.get("t")]
    order = list(top)
    if order:
        n["themes"].sort(key=lambda t: order.index(t["id"]) if t.get("id") in order else 99)
        for i, t in enumerate(n["themes"]):
            t["rank"] = i + 1
    B.save(p, n, pretty=True)
    save_idx(load_idx())
    print("점검", day, "· 코드 못 찾음:", ", ".join(bad) or "없음", "· 테마", [t["name"] for t in n["themes"]])


if __name__ == "__main__":
    a = sys.argv[1:] or ["daily"]
    if a[0] == "backfill":
        backfill(int(a[1]) if len(a) > 1 else 31)
    elif a[0] == "fix":
        for d in a[1:]:
            fix(d)
    elif a[0] == "brief":
        brief(a[1])
    else:
        daily()
