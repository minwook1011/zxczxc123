# -*- coding: utf-8 -*-
"""기업 창(docs/data/jp/kd) 그래프를 10년으로 늘리는 앞쪽 자료 — 2026-12-22 사용자. 토큰 안 씀.

  결과  docs/data/jp/kd10/<코드>.json  {"c":코드,"at":만든 날,"t":{표 이름:[{"x":"17.3Q", 항목:값, …}, …]},"src":{표 이름:{항목:출처}}}
        kd 표에 이미 있는 분기보다 앞선 분기만. 화면(kd.js)은 「확대」할 때 이 행을 앞에 붙인다. kd 파일은 건드리지 않는다.
  bs    결산단신 XBRL(거래소 보관소, 2016-11 이후)의 분기말 잔액 — 현금·재고·차입금·순자산·총자산.
        zip 은 메모리에서 읽고 버리고 잔액 숫자만 tools/xbrl_cache/_bs10/<코드>.json.gz 에 남김(깃 제외) → 다시 돌리면 새것만 받음.
  규칙  kd 표에 이미 있는 분기와 겹쳐 놓고, 겹치는 분기의 90% 이상이 3% 안에서 맞는 읽는 법만 쓴다. 안 맞으면 그 항목은 넣지 않는다. 추정·보간 없음.

  python -X utf8 tools/kd_fill10.py get [코드 …]     받기(이어받기, 있는 것은 건너뜀)
  python -X utf8 tools/kd_fill10.py make [코드 …]    겹쳐 보고 kd10 만들기
"""
import gzip, io, json, os, re, sys, time, zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_q10 as q10

ROOT = q10.ROOT
KD = os.path.join(ROOT, "docs", "data", "jp", "kd")
OUT = os.path.join(ROOT, "docs", "data", "jp", "kd10")
KEEP = os.path.join(ROOT, "tools", "xbrl_cache", "_bs10")
QL = re.compile(r"^(\d\d)\.([1-4])Q$")
NEED = re.compile(r"Cash|Deposit|Inventor|Merchandise|Goods|WorkInProcess|RawMaterial|Suppl|Uncompleted|RealEstateForSale|Loan|Borrow|Bond|CommercialPaper|Lease|InterestBearing|^(Total)?Assets|Equity|NetAssets|Contract|Advances")
INST = re.compile(r"<xbrli:context\b[^>]*?\bid=\"([^\"]+)\"[^>]*>(.*?)</xbrli:context>", re.S)


def keep(code):
    try:
        with gzip.open(os.path.join(KEEP, code + ".json.gz"), "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, EOFError):
        return {}


def save(code, K):
    os.makedirs(KEEP, exist_ok=True)
    p = os.path.join(KEEP, code + ".json.gz")
    with gzip.open(p + ".part", "wt", encoding="utf-8") as f:
        json.dump(K, f, separators=(",", ":"))
    os.replace(p + ".part", p)


def read_bs(b):
    """zip → {"end":분기말, "con":1/0, "B":{항목:값}} — 가장 늦은 시점의 값만. 연결이 있으면 연결"""
    z = zipfile.ZipFile(io.BytesIO(b))
    got = {}
    for n in z.namelist():
        if not n.endswith("ixbrl.htm") or "/Summary/" in n:
            continue
        s = z.read(n).decode("utf-8", "ignore")
        cx = {}
        for i, t in INST.findall(s):
            e = re.search(r"instant>\s*([\d-]{10})", t)
            mem = [m.split(":")[-1].strip() for m in re.findall(r"<\w+:explicitMember\b[^>]*>([^<]*)<", t)]
            if e and (not mem or mem == ["NonConsolidatedMember"]) and "typedMember" not in t:
                cx[i] = (e.group(1), 0 if mem else 1)
        if not cx:
            continue
        for nm, c, v, u in q10.facts(s):
            if c in cx and NEED.search(nm) and "PerShare" not in nm:
                got.setdefault(cx[c][1], {}).setdefault(cx[c][0], {}).setdefault(nm, v)
    if not got:
        return None
    # 자산 총액이 있는 가장 늦은 날 = 분기말(현금흐름표의 기말 현금도 같은 날)
    has = lambda B: any(re.match(r"(Total)?Assets(IFRS|US)?$", k) for k in B)
    for con in (1, 0):
        ds = [d for d, B in got.get(con, {}).items() if has(B)]
        if ds:
            e = max(ds)
            return {"end": e, "con": con, "B": got[con][e]}
    return None


def get_one(code):
    K, new = keep(code), 0
    try:
        for f in q10.jp_filings(code):
            if K.get(f["doc"], {}).get("v") == 2 or K.get(f["doc"], {}).get("B"):
                continue
            b = next((x for x in (q10.get(u.format(code=code, rest=f["doc"][4:])) for u in q10.ZIPS) if x), None)
            try:
                r = read_bs(b) if b else None
            except (zipfile.BadZipFile, ValueError) as e:
                r = None
            K[f["doc"]] = dict(r or {}, v=2, date=f["date"], title=f["title"][:60])
            new += 1
        if new:
            save(code, K)
        return code, len(K), new, ""
    except q10.Down as e:
        if new:
            save(code, K)
        return code, len(K), new, "못 받음 " + str(e)[:70]
    except Exception as e:
        return code, len(K), new, "오류 " + repr(e)[:120]


# ---------- 읽는 법 후보(앞에서부터, 겹치는 분기와 맞는 첫 번째) ----------
def first(B, *ns):
    return next((B[n] for n in ns if n in B), None)


def add(B, ns):
    v = [B[n] for n in ns if n in B]
    return sum(v) if v else None


INV = ["MerchandiseAndFinishedGoods", "Merchandise", "FinishedGoods", "WorkInProcess", "RawMaterialsAndSupplies", "RawMaterials", "Supplies",
       "CostsOnUncompletedConstructionContracts", "RealEstateForSale", "RealEstateForSaleInProcess", "SemiFinishedGoods", "SemiFinishedGoodsAndWorkInProcess"]
ST = ["ShortTermLoansPayable", "ShortTermBorrowings", "CommercialPapersLiabilities", "CurrentPortionOfLongTermLoansPayable", "CurrentPortionOfBonds",
      "CurrentPortionOfConvertibleBonds", "ShortTermBondsPayable", "BorrowingsCLIFRS", "BondsAndBorrowingsCLIFRS", "ShortTermLoansPayableAndCurrentPortionOfLongTermLoansPayable"]
LT = ["LongTermLoansPayable", "LongTermBorrowings", "BondsPayable", "ConvertibleBondTypeBondsWithSubscriptionRightsToSharesNCL", "BorrowingsNCLIFRS", "BondsAndBorrowingsNCLIFRS",
      "BondsPayableNCLIFRS", "BondsWithSubscriptionRightsToSharesNCL"]
LSC, LSN = ["LeaseObligationsCL", "LeaseLiabilitiesCLIFRS"], ["LeaseObligationsNCL", "LeaseLiabilitiesNCLIFRS"]
IFR = ["BondsBorrowingsAndLeaseLiabilitiesCLIFRS", "BondsBorrowingsAndLeaseLiabilitiesNCLIFRS", "InterestBearingLiabilitiesCLIFRS", "InterestBearingLiabilitiesNCLIFRS", "InterestBearingDebtCLIFRS", "InterestBearingDebtNCLIFRS"]


def zero(v, B):     # 차입금 줄이 하나도 없는 대차대조표 = 0 (줄이 있는데 이름을 모르면 None)
    return v if v is not None else (0.0 if not any(re.search(r"Loan|Borrow|Bond|InterestBearing", n) and not re.search(r"Receivable|Allowance", n) for n in B) else None)


CAND = {
    "cash": [lambda B: first(B, "CashAndDeposits", "CashAndCashEquivalentsIFRS"), lambda B: first(B, "CashAndCashEquivalents", "CashAndCashEquivalentsIFRS"),
             lambda B: first(B, "CashAndDueFromBanksAssetsBNK", "CashAndDepositsAssetsINS", "CashAndBankDepositsAssetsSEC")],
    "inventory": [lambda B: first(B, "Inventories", "InventoriesCAIFRS", "InventoriesIFRS"), lambda B: add(B, INV), lambda B: first(B, "Inventories") if "Inventories" in B else add(B, INV),
                  lambda B: add(B, INV[:3]), lambda B: first(B, "MerchandiseAndFinishedGoods", "Merchandise")],
    "st_debt": [lambda B: zero(add(B, ST), B), lambda B: zero(add(B, ST + LSC), B), lambda B: first(B, "ShortTermLoansPayable", "BorrowingsCLIFRS")],
    "lt_debt": [lambda B: zero(add(B, LT), B), lambda B: zero(add(B, LT + LSN), B), lambda B: first(B, "LongTermLoansPayable", "BorrowingsNCLIFRS")],
    "debt_total": [lambda B: zero(add(B, ST + LT), B), lambda B: zero(add(B, ST + LT + LSC + LSN), B), lambda B: add(B, IFR), lambda B: add(B, IFR + ST + LT + LSC + LSN),
                   lambda B: zero(add(B, [n for n in ST + LT if "Bond" not in n]), B)],
    "lease": [lambda B: add(B, LSC + LSN)],
    "equity": [lambda B: first(B, "NetAssets", "EquityIFRS"), lambda B: first(B, "ShareholdersEquity", "EquityAttributableToOwnersOfParentIFRS"), lambda B: first(B, "EquityAttributableToOwnersOfParentIFRS")],
    "total_assets": [lambda B: first(B, "Assets", "AssetsIFRS")],
}


def yq(x):
    m = QL.match(str(x or ""))
    return (int(m[1]), int(m[2])) if m else None


def ends(code):
    """분기 이름 ← 분기말 달(q10 파일). q10 이 없는 분기는 결산월로 이어 셈"""
    q = (q10.load(q10.path("jp", code), {}) or {}).get("q") or []
    by = {r["e"]: r["p"] for r in q if QL.match(r["p"])}
    return by


def bal(code):
    """{분기: {항목: 값}} — 연결 우선, 정정본이 나중이면 덮음"""
    by, out = ends(code), {}
    for d in sorted(keep(code).values(), key=lambda d: d.get("date", "")):
        if not d.get("B"):
            continue
        e = d["end"]
        i = int(e[:4]) * 12 + int(e[5:7]) - 1 - (1 if int(e[8:10]) < 10 else 0)
        p = by.get("%d-%02d" % (i // 12, i % 12 + 1))
        if p and (p not in out or d["con"] >= out[p][0]):
            out[p] = (d["con"], d["B"])
    return out


def near(a, b, tol):
    return abs(a - b) <= max(abs(b) * 0.03, tol)


def match(have, val, unit):
    """겹치는 분기 대조 → (맞은 수, 겹친 수)"""
    pr = [(val[p] * unit, v) for p, v in have.items() if val.get(p) is not None]
    return sum(near(a, b, 0.06 if unit <= 1e-8 else 3) for a, b in pr), len(pr)


def unit_of(d, rows, code):
    """kd 표의 단위 — q10(억엔) 매출과 대조"""
    q = {r["p"]: r["s"] for r in (q10.load(q10.path("jp", code), {}) or {}).get("q") or [] if r.get("s")}
    pr = [r["sales"] / q[r["x"]] for r in rows if r.get("sales") and q.get(r.get("x"))]
    if not pr:
        return None
    m = sorted(pr)[len(pr) // 2]
    return next((1e-8 * k for k in (1, 100, 0.1, 0.01, 10, 1000) if abs(m / k - 1) < 0.03), None)


def make_one(code):
    d = q10.load(os.path.join(KD, code + ".json"), {}) or {}
    rows = [r for r in (d.get("tables") or {}).get("q") or [] if yq(r.get("x"))]
    if len(rows) < 2:
        return code, {}, "분기 표 없음"
    u = unit_of(d, rows, code)
    if not u:
        return code, {}, "매출 대조 불가"
    B, f0 = bal(code), min(yq(r["x"]) for r in rows)
    res, src, rep, nd = {}, {}, {}, 2 if u <= 1e-8 else 1
    for k, cs in CAND.items():
        have = {r["x"]: r[k] for r in rows if isinstance(r.get(k), (int, float))}
        if not have:
            continue
        best = None
        for j, c in enumerate(cs):
            val = {p: c(b) for p, (_, b) in B.items()}
            ok, n = match(have, val, u)
            if n >= 3 and ok / n >= 0.9:
                best = val
                break
        if not best:
            rep[k] = "안 맞음"
            continue
        rep[k] = 0
        o = {yq(p)[0] * 4 + yq(p)[1]: (p, v) for p, v in best.items() if v is not None}
        for i, (p, v) in o.items():         # 양옆 분기와 4배 넘게 다른 외톨이 = 그 분기만 항목 이름이 달라 빠진 것 → 비움
            a, b = (o.get(i - 1) or [0, None])[1], (o.get(i + 1) or [0, None])[1]
            if a and b and min(a, b) * u > 20 * u / 1e-8 and (v < 0.25 * min(a, b) or v > 4 * max(a, b)):
                best[p] = None
        for p, v in best.items():
            if v is not None:
                res.setdefault(p, {})[k] = round(v * u, nd)
                rep[k] += yq(p) < f0
        src[k] = "결산단신 XBRL"
    return code, (res, src), rep


def write(code, table, res, src):
    """kd10 파일의 한 표에 항목을 합쳐 씀"""
    p = os.path.join(OUT, code + ".json")
    o = q10.load(p, {}) or {"c": code, "t": {}, "src": {}}
    T = {r["x"]: r for r in o["t"].get(table) or []}
    ks = {k for r in res.values() for k in r}
    for r in T.values():
        for k in ks:
            r.pop(k, None)
    for x, r in res.items():
        T.setdefault(x, {"x": x}).update(r)
    o["t"][table] = [T[x] for x in sorted(T, key=lambda x: yq(x) or (0, 0)) if len(T[x]) > 1]
    o["src"].setdefault(table, {}).update(src)
    old = q10.load(p)
    if old and {k: old.get(k) for k in ("t", "src")} == {k: o[k] for k in ("t", "src")}:
        return False
    o["at"] = datetime.now().strftime("%Y-%m-%d")
    os.makedirs(OUT, exist_ok=True)
    with open(p + ".part", "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(p + ".part", p)
    return True


def index():
    """kd10/index.json — {코드: 내용 지문}. 화면이 이걸 보고 파일이 있는 회사만 부름"""
    import hashlib
    ix = {f[:-5]: hashlib.md5(open(os.path.join(OUT, f), "rb").read()).hexdigest()[:8] for f in sorted(os.listdir(OUT)) if f.endswith(".json") and f != "index.json"}
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump(ix, f, separators=(",", ":"))


def codes(av):
    return [a for a in av if not a.startswith("-")] or sorted(f[:-5] for f in os.listdir(KD) if f.endswith(".json") and f != "index.json")


def main():
    cmd, cs = sys.argv[1], codes(sys.argv[2:])
    t0 = time.time()
    if cmd == "get":
        cs = [c for c in cs if len(sys.argv) > 2 or not all(x.get("v") == 2 or x.get("B") for x in keep(c).values() or [{}])]
        print("받을 회사", len(cs), flush=True)
        with ProcessPoolExecutor(3) as ex:
            for i, (c, n, new, err) in enumerate(ex.map(get_one, cs), 1):
                if err or i % 20 == 0 or len(cs) < 9:
                    print(f"{i}/{len(cs)} {c} 결산단신 {n} 새로 {new} {err} · {time.time() - t0:.0f}초", flush=True)
    elif cmd == "make":
        tot, bad = {}, {}
        for c in cs:
            _, r, rep = make_one(c)
            if not r:
                bad.setdefault(rep, []).append(c)
                continue
            if r[0] and "--dry" not in sys.argv:
                write(c, "q", *r)
            for k, v in rep.items():
                t = tot.setdefault(k, [0, 0, 0, []])
                if v == "안 맞음":
                    t[1] += 1
                    t[3].append(c)
                else:
                    t[0] += 1
                    t[2] += v
            if len(cs) < 9:
                print(c, rep)
        if "--dry" not in sys.argv:
            index()
        for k, (a, b, n, l) in tot.items():
            print(f"{k}: 늘림 {a}곳(앞쪽 평균 {n / max(a, 1):.0f}분기) · 안 맞음 {b}곳 {l[:14]}")
        print({k: (len(v), v[:12]) for k, v in bad.items()})


if __name__ == "__main__":
    main()
