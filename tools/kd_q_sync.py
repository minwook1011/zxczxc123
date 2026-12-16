# -*- coding: utf-8 -*-
"""일본 스크리닝 종목 창(docs/data/jp/kd/<코드>.json)의 분기·연간 표를 결산단신 XBRL 로 자동 갱신.

2026-12-16 사용자: 「결산이 나오면 일본스크리닝 패널 분기 실적이 자동으로 들어가게 — 사이트에 있는 기업 전부」.
kd 파일은 처음 만들 때(2026-11-16) 한 번 손으로 채운 것이라 그 뒤 결산이 안 붙었다.

하는 일
  1. TDnet 공식 날짜별 목록(최근 N일)에서 kd 가 있는 회사의 결산단신(XBRL 첨부)을 찾는다.
  2. build_xlsx.collect 로 그 회사 결산단신 XBRL 을 읽어 분기 단독 값(누계 차분)·분기말 잔액을 만든다.
  3. kd 표에 이미 있는 분기와 값을 맞춰 본다 — 매출이 안 맞으면 그 회사는 건드리지 않고, 항목별로
     안 맞는 항목(요소 매핑이 다른 경우)은 새 분기에 넣지 않는다. 추정은 하지 않는다.
  4. 새 분기 행을 붙이고(tables.q), 4분기면 연간 실적 행(tables.a)도 붙인다. 매출·영업이익 차트 출처 문구와 asof 갱신.

사용
  python -X utf8 tools/kd_q_sync.py              최근 3일 결산단신 낸 회사
  python -X utf8 tools/kd_q_sync.py --days 40    따라잡기
  python -X utf8 tools/kd_q_sync.py 212A 3197    지정 회사(목록 안 봄)
  --dry  쓰지 않고 결과만
바뀐 게 없으면 exit 3.
"""
import json, os, re, sys
from datetime import datetime, timedelta, date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_xlsx as bx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KD = os.path.join(ROOT, "docs", "data", "jp", "kd")
LOG = os.path.join(ROOT, "tools", "kd_q_sync.log")
QL = re.compile(r"^(\d{2})\.([1-4])Q$")

# 항목별 후보(앞에서부터 겹치는 분기와 맞는 것을 쓴다)
PL = {
    "sales": [bx.PLMAP["revenue"]],
    "cogs": [bx.PLMAP["cogs"]],
    "gp": [bx.PLMAP["gp"]],
    "sga": [bx.PLMAP["sga"]],
    "op": [bx.PLMAP["op"]],
    "ord": [["OrdinaryIncome", "OrdinaryIncomeLoss"], bx.PLMAP["pbt"]],
    "net": [bx.PLMAP["ni_owner"], bx.PLMAP["ni"]],
}
BS = {
    "cash": [bx.BSMAP["cash"], ["CashAndCashEquivalents"]],
    "equity": [["ShareholdersEquity", "EquityAttributableToOwnersOfParentIFRS"], bx.BSMAP["total_equity"]],
    "total_assets": [bx.BSMAP["total_assets"]],
    "inventory": [bx.BSMAP["inventory"], "INV"],
    "st_debt": ["STD"],
    "lt_debt": ["LTD"],
    "lease": [["LeaseObligationsCL"], ["LeaseObligationsNCL"]],
}
YOY = ["sales", "gp", "sga", "op", "ord", "net", "cash", "inventory", "debt_total"]


def log(*a):
    s = datetime.now().strftime("%m-%d %H:%M ") + " ".join(str(x) for x in a)
    print(s)
    open(LOG, "a", encoding="utf-8").write(s + "\n")


def recent_codes(codes, days):
    """TDnet 공식 날짜별 목록에서 최근 days 일 결산단신(XBRL) 낸 kd 회사."""
    hit = {}
    today = datetime.now(bx.KST).date()
    for k in range(days):
        ymd = (today - timedelta(days=k)).strftime("%Y%m%d")
        keep = k >= 2
        for page in range(1, 60):
            u = f"https://www.release.tdnet.info/inbs/I_list_{page:03d}_{ymd}.html"
            f = os.path.join(bx.CACHE, "_tdnet", f"{ymd}_{page:03d}.html")
            raw = open(f, "rb").read() if keep and os.path.exists(f) else bx.get(u, tries=2)
            if not raw:
                break
            if keep and not os.path.exists(f):
                os.makedirs(os.path.dirname(f), exist_ok=True)
                open(f, "wb").write(raw)
            rows = re.findall(r"<tr>(.*?)</tr>", raw.decode("utf-8", "ignore"), re.S)
            if not any("kjCode" in r for r in rows):
                break
            for r in rows:
                m = re.search(r'kjCode[^>]*>([0-9A-Z]{4})0</td>', r)
                t = re.search(r'kjTitle[^>]*><a href="(\d{18})\.pdf"[^>]*>([^<]*)</a>', r)
                if m and t and m.group(1) in codes and "決算短信" in t.group(2) and "訂正" not in t.group(2) and ".zip" in r:
                    hit.setdefault(m.group(1), ymd)
    return hit


def series(data, spec, src):
    D = data["PL" if src == "ytd" else "BS"]
    if spec == "INV":
        out = {}
        for n in bx.INV_PARTS:
            for kk, v in bx.pick(D, [n], src).items():
                out[kk] = out.get(kk, 0) + v
        return out
    if spec == "STD":
        out = {}
        for n in bx.BSMAP["st_debt"] + bx.CURRENT_LTD:
            for kk, v in bx.pick(D, [n], src).items():
                out[kk] = out.get(kk, 0) + v
        return out
    if spec == "LTD":
        out = {}
        for n in bx.BSMAP["lt_debt"] + bx.BSMAP["bonds"]:
            for kk, v in bx.pick(D, [n], src).items():
                out[kk] = out.get(kk, 0) + v
        return out
    return bx.pick(D, spec, src)


def lab(k):
    return "%02d.%dQ" % (k[0] % 100, k[1])


def key(x):
    m = QL.match(x or "")
    return (2000 + int(m.group(1)), int(m.group(2))) if m else None


def close(a, b, rel=0.02, ab=0.02):
    return a is not None and b is not None and abs(a - b) <= max(abs(b) * rel, ab)


def sync(code, dry=False):
    fp = os.path.join(KD, code + ".json")
    d = json.load(open(fp, encoding="utf-8"))
    T = d.get("tables") or {}
    q = T.get("q") or []
    have = {key(r.get("x")): r for r in q if key(r.get("x"))}
    if not have:
        return "분기 표 없음(반기·다른 형식)"
    last = max(have)
    data, used, fsm = bx.collect(code)
    if not used:
        return "결산단신 XBRL 없음"
    rev = bx.pick(data["PL"], bx.PLMAP["revenue"])
    if not rev:
        return "매출 요소 없음"
    new = sorted(k for k in rev if k > last and bx.standalone(rev, *k) is not None)
    if not new:
        return None
    # 단위 맞추기 — 겹치는 분기 매출로 배율 결정
    ov = [k for k in sorted(have)[-4:] if bx.standalone(rev, *k) is not None and have[k].get("sales")]
    if not ov:
        return "겹치는 분기 없음 — 매출 대조 불가"
    k0 = ov[-1]
    raw0 = bx.standalone(rev, *k0)
    if not raw0:
        return "매출 0"
    ratio = have[k0]["sales"] / raw0
    sc = next((s for s in (1e-8, 1e-6, 1e-9, 1e-7, 1e-5, 1e-4) if abs(ratio / s - 1) < 0.03), None)
    if sc is None:
        return "매출 안 맞음(%s kd %s vs XBRL %.0f)" % (lab(k0), have[k0]["sales"], raw0)
    bad = [k for k in ov if not close(bx.standalone(rev, *k) * sc, have[k]["sales"])]
    if bad:
        return "겹치는 분기 매출 안 맞음 " + ",".join(lab(k) for k in bad)
    nd = 2 if sc == 1e-8 else 1
    # 항목별 후보 중 겹치는 분기와 맞는 것
    use, skipped = {}, []
    for f, cands in list(PL.items()) + list(BS.items()):
        src = "ytd" if f in PL else "inst"
        chosen = None
        for c in cands:
            s = series(data, c, src)
            if not s:
                continue
            val = (lambda k, s=s: bx.standalone(s, *k)) if src == "ytd" else (lambda k, s=s: s.get(k))
            pairs = [(val(k), have[k].get(f)) for k in ov if have[k].get(f) is not None]
            pairs = [(a * sc, b) for a, b in pairs if a is not None]
            if not pairs:   # kd 에 이 항목이 원래 없으면 넣지 않는다
                break
            if all(close(a, b, 0.03, 0.03 if sc == 1e-8 else 3) for a, b in pairs):
                chosen = val
                break
        if chosen:
            use[f] = chosen
        elif any(have[k].get(f) is not None for k in ov):
            skipped.append(f)
    order = list(q[-1].keys())
    added = []
    for k in new:
        r = {"q": lab(k), "x": lab(k)}
        for f, fn in use.items():
            v = fn(k)
            r[f] = round(v * sc, nd) if v is not None else None
        if "st_debt" in use or "lt_debt" in use:
            r["debt_total"] = round((r.get("st_debt") or 0) + (r.get("lt_debt") or 0), nd)
        s_ = r.get("sales")
        if s_:
            for a, b in (("gp", "gpm"), ("op", "opm"), ("sga", "sga_ratio")):
                if r.get(a) is not None and b in order:
                    r[b] = round(r[a] / s_ * 100, 1)
        prev = have.get((k[0] - 1, k[1]))
        for f in YOY:
            if f + "_yoy" in order:
                a, b = r.get(f), (prev or {}).get(f)
                r[f + "_yoy"] = round((a / b - 1) * 100, 1) if a is not None and b and b > 0 else None
        r = {kk: r.get(kk) for kk in order} | {kk: v for kk, v in r.items() if kk not in order}
        q.append(r)
        have[k] = r
        added.append(lab(k))
    T["q"] = q
    # 연간(4분기)
    A = T.get("a")
    had_plan = A is not None and any(x.get("plan") for x in A)
    if A is not None:
        for k in new:
            if k[1] != 4:
                continue
            y = str(k[0])
            ytd = {}
            for f in ("sales", "op", "ord", "net"):
                for c in PL[f]:
                    v = bx.pick(data["PL"], c).get(k)
                    if v is not None:
                        ytd[f] = v
                        break
            if not ytd.get("sales"):
                continue
            row = {"year": y, "x": y}
            for f, v in ytd.items():
                row[f] = round(v * sc, nd) if v is not None else None
            if row.get("op") is not None and row["sales"]:
                row["opm"] = round(row["op"] / row["sales"] * 100, 1)
            p = next((a for a in A if a.get("year") == str(k[0] - 1)), None)
            for f in ("sales", "op", "net"):
                b = (p or {}).get(f)
                row[f + "_yoy"] = round((row[f] / b - 1) * 100, 1) if row.get(f) is not None and b and b > 0 else None
            A[:] = [a for a in A if a.get("year") not in (y, y + " 계획")] + [row]
            A.sort(key=lambda a: (int(re.match(r"\d+", a.get("year", "0")).group()), 1 if a.get("plan") else 0))
            added.append(y + " 연간")
    # 회사 계획(최신 결산단신 요약 XBRL 의 연간 예상) — 4분기면 다음 해, 아니면 이번 해 계획 행을 바꾼다
    if had_plan:
        try:
            import prep_data
            fc = prep_data.forecast(bx.zip_of(code, used[0]["doc"]))
        except Exception:
            fc = {}
        lk0 = max(have)
        fy = lk0[0] + (1 if lk0[1] == 4 else 0)
        if fc.get("매출"):
            k2 = sc / 1e-8
            pr = {"year": "%d 계획" % fy, "x": "%d 계획" % fy, "plan": 1, "kind": "회사 계획"}
            for f, kk in (("sales", "매출"), ("op", "영업이익"), ("ord", "경상이익"), ("net", "순이익")):
                pr[f] = round(fc[kk] * k2, nd) if fc.get(kk) is not None else None
            if pr.get("op") is not None and pr["sales"]:
                pr["opm"] = round(pr["op"] / pr["sales"] * 100, 1)
            act = next((x for x in A if x.get("year") == str(fy - 1)), None)
            for f in ("sales", "op", "net"):
                b2 = (act or {}).get(f)
                pr[f + "_yoy"] = round((pr[f] / b2 - 1) * 100, 1) if pr.get(f) is not None and b2 and b2 > 0 else None
            A[:] = [x for x in A if not x.get("plan")] + [pr]
            added.append(pr["year"])
    # 문구
    lk = max(have)
    lr = have[lk]
    for c in d.get("charts", []):
        if c.get("d") != "q" or not c.get("src"):
            continue
        if c.get("t") == "매출액" and lr.get("sales") is not None:
            yo = lr.get("sales_yoy")
            c["src"] = re.sub(r"\d{2}\.\dQ [−\-\d.,]+억엔(\([^)]*\))?", "%s %s억엔%s" % (lab(lk), round(lr["sales"], 1), "(%+.0f%%)" % yo if yo is not None else ""), c["src"])
        if c.get("t") == "영업이익" and lr.get("op") is not None:
            c["src"] = re.sub(r"\d{2}\.\dQ [−\-\d.,]+억엔", "%s %s억엔" % (lab(lk), round(lr["op"], 1)), c["src"])
    em = (fsm - 2) % 12 + 1 if fsm else None
    if em:
        d["latest"] = "%d년 %d월기 %s" % (lk[0], em, "4분기(연간)" if lk[1] == 4 else "%d분기" % lk[1])
    d["asof"] = used[0]["date"] or date.today().isoformat()
    if not dry:
        json.dump(d, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return "추가 " + ",".join(added) + (" · 안 맞아 뺀 항목 " + ",".join(skipped) if skipped else "")


def main():
    av = sys.argv[1:]
    if "--days" in av:
        i = av.index("--days"); days = int(av[i + 1]); del av[i:i + 2]
    else:
        days = 3
    args = [a for a in av if not a.startswith("--")]
    dry = "--dry" in sys.argv
    codes = {f[:-5] for f in os.listdir(KD) if f.endswith(".json")}
    if args:
        todo = [c for c in args if c in codes]
    else:
        todo = sorted(recent_codes(codes, days))
        log("최근 %d일 결산단신 낸 kd 회사 %d곳" % (days, len(todo)))
    changed = 0
    for c in todo:
        try:
            r = sync(c, dry)
        except SystemExit as e:
            r = "목록 못 받음 %s" % e
        except Exception as e:
            r = "오류 %r" % e
        if r:
            log(c, r)
            changed += r.startswith("추가")
    log("갱신 %d곳" % changed)
    sys.exit(0 if changed else 3)


if __name__ == "__main__":
    main()
