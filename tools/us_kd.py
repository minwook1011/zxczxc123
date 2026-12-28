# -*- coding: utf-8 -*-
"""미국 스크리닝 종목 창의 「데이터」 칸(docs/data/us/kd/<티커>.json) — 일본 kd 와 같은 틀(2026-12-23 사용자:
  「일본이랑 같은 방식으로 미국 기업 900개 전부, 10년치」). 숫자는 공시에 있는 것만, 추정·보간 없음.

  facts  전사 숫자 — SEC companyfacts(data.sec.gov). 분기 40개 + 10개 회계연도. 분기 이름은 data/us/q10 과 같음
         중간 자료 tools/xbrl_cache/_us_kd/<티커>.json.gz (깃 제외)
  make   전사 숫자 + 부문·제품·지역(tools/xbrl_cache/_us_wiki — us_kd_wiki.py) → docs/data/us/kd/<티커>.json · index.json

  python -X utf8 tools/us_kd.py facts [티커 …]    이어받기(있는 것은 건너뜀, 티커를 주면 다시)
  python -X utf8 tools/us_kd.py make  [티커 …]
"""
import gzip
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_q10 as Q10          # noqa: E402  us_quarters·us_ends
import build_us_sc as US         # noqa: E402  sec_get·facts_of·merge·snap·labels

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUS = os.path.join(ROOT, "docs", "data", "us")
KEEP = os.path.join(ROOT, "tools", "xbrl_cache", "_us_kd")
WIKI = os.path.join(ROOT, "tools", "xbrl_cache", "_us_wiki")
OUT = os.path.join(DUS, "kd")
KST = timezone(timedelta(hours=9))
D = date.fromisoformat

# 기간 값(분기 단독 = 3개월치 또는 누계 차감). 앞 태그가 본, 빈 분기만 뒤 태그
FLOW = {
    "rnd": ["ResearchAndDevelopmentExpense", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"],
    "sbc": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
    "da": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "DepreciationAmortizationAndAccretionNet"],
    "ocf": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets", "PaymentsForCapitalImprovements"],
    "bb": ["PaymentsForRepurchaseOfCommonStock"],
    "div": ["PaymentsOfDividendsCommonStock", "PaymentsOfDividends", "PaymentsOfOrdinaryDividends"],
    "nii": ["InterestIncomeExpenseNet"],
    "nonii": ["NoninterestIncome"],
    "prov": ["ProvisionForLoanLeaseAndOtherLosses", "ProvisionForLoanAndLeaseLosses", "ProvisionForCreditLosses", "ProvisionForLoanLossesExpensed", "FinancingReceivableExcludingAccruedInterestCreditLossExpenseReversal"],
    "prem": ["PremiumsEarnedNet", "PremiumsEarnedNetPropertyAndCasualty"],
    "ninv": ["NetInvestmentIncome"],
    "intr": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
}
# 잔액(분기 말)
STOCK = {
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "CashAndDueFromBanks"],
    "sti": ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "AvailableForSaleSecuritiesCurrent"],
    "ctot": ["CashCashEquivalentsAndShortTermInvestments"],
    "ac": ["AssetsCurrent"],
    "inventory": ["InventoryNet", "InventoryRealEstate", "RetailRelatedInventoryMerchandise", "RealEstateInventory"],
    "ar": ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"],
    "equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "total_assets": ["Assets"],
    "rpo": ["RevenueRemainingPerformanceObligation"],
    "defr": ["ContractWithCustomerLiability"],
    "defr_c": ["ContractWithCustomerLiabilityCurrent", "DeferredRevenueCurrent"],
    "ltd_nc": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"],
    "ltd_c": ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"],
    "debt_c": ["DebtCurrent"],
    "stb": ["ShortTermBorrowings", "CommercialPaper"],
    "ltd": ["LongTermDebt", "DebtLongtermAndShorttermCombinedAmount"],
    "conv": ["ConvertibleNotesPayableNoncurrent", "ConvertibleDebtNoncurrent", "ConvertibleLongTermNotesPayable", "SeniorLongTermNotes", "SeniorNotes", "LongTermNotesPayable"],
    "loans": ["FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLoss", "LoansAndLeasesReceivableNetReportedAmount", "NotesReceivableNet"],
    "deps": ["Deposits"],
    "aum": ["AssetsUnderManagementCarryingAmount"],
}


def load(p, d=None):
    try:
        if p.endswith(".gz"):
            return json.loads(gzip.open(p, "rb").read())
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def ciks():
    import us_xlsx_all as XA
    m = {t: str(o["cik"]) for t, o in (load(os.path.join(DUS, "scr.json"), {}).get("items") or {}).items() if o.get("cik")}
    return {**XA.MANUAL, **m, **EXTRA_CIK}


# scr.json 에 등록번호가 없는 외국 회사(위키 us_financials 응답의 cik 로 확인한 것만 넣는다)
EXTRA_CIK = {"CAMT": "0001109138", "BN": "0001001085"}      # BN 은 새 법인 번호에 숫자가 아직 없어 옛 번호
PRED = {"XOM": "0000034088"}      # 새 법인으로 바뀐 회사 — 옛 법인 공시를 앞에 이어 붙인다


def inst(d, tag):
    """잔액 {날짜: 값} — 나중 공시 우선"""
    out = {}
    u = (((d.get("facts") or {}).get("us-gaap") or {}).get(tag) or {}).get("units", {}).get("USD", [])
    for f in sorted(u, key=lambda f: f.get("filed", "")):
        if f.get("end") and not f.get("start") and f.get("val") is not None:
            out[f["end"]] = float(f["val"])
    return out


def near_get(m, e, tol=10):
    if e in m:
        return m[e]
    c = [x for x in m if abs((D(x) - D(e)).days) <= tol]
    return m[min(c, key=lambda x: abs((D(x) - D(e)).days))] if c else None


def stock(d, tags, ends):
    """태그 하나가 최근까지 이어지는 것을 본으로, 빈 날만 다음 태그"""
    out = {}
    ms = [inst(d, t) for t in tags]
    ms = [m for m in ms if m]
    for m in ms:
        for e in ends:
            if e not in out:
                v = near_get(m, e)
                if v is not None:
                    out[e] = v
        if len(out) >= len(ends) * 0.7 and tags is not STOCK["sti"]:      # 단기투자는 이름만 자주 바뀐다 — 끝까지 채운다
            break      # 뜻이 다른 태그를 섞지 않게 — 충분히 찼으면 그만
    return out


def annual(d, tags):
    """{회계연도 끝: 값} 350~380일 — 본 태그 하나 + 빈 해만 다음 태그"""
    out = {}
    for t in tags:
        for s, e, v, fl in sorted(US.facts_of(d, t), key=lambda x: x[3]):
            if 350 <= (D(e) - D(s)).days <= 380:
                k = next((x for x in out if abs((D(x) - D(e)).days) <= 10), None)
                if k is None or out[k][1] == t:
                    out[k or e] = (v, t)
    return {e: v for e, (v, t) in out.items()}


REV_A = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet"]


# 국제회계기준(IFRS) 태그 → 같은 뜻의 미국 태그. 앞이 본
IFRS = {
    "Revenues": ["Revenue", "RevenueFromContractsWithCustomers"], "NetIncomeLoss": ["ProfitLossAttributableToOwnersOfParent", "ProfitLoss"], "ProfitLoss": ["ProfitLoss"],
    "GrossProfit": ["GrossProfit"], "OperatingIncomeLoss": ["ProfitLossFromOperatingActivities"], "SellingGeneralAndAdministrativeExpense": ["SellingGeneralAndAdministrativeExpense"],
    "NetCashProvidedByUsedInOperatingActivities": ["CashFlowsFromUsedInOperatingActivities"],
    "PaymentsToAcquirePropertyPlantAndEquipment": ["PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"],
    "ResearchAndDevelopmentExpense": ["ResearchAndDevelopmentExpense"], "DepreciationDepletionAndAmortization": ["AdjustmentsForDepreciationAndAmortisationExpense", "DepreciationAndAmortisationExpense"],
    "ShareBasedCompensation": ["AdjustmentsForSharebasedPayments", "ExpenseFromSharebasedPaymentTransactionsWithEmployees"],
    "PaymentsForRepurchaseOfCommonStock": ["PaymentsToAcquireOrRedeemEntitysShares", "PurchaseOfTreasuryShares"],
    "PaymentsOfDividends": ["DividendsPaidToEquityHoldersOfParentClassifiedAsFinancingActivities", "DividendsPaidClassifiedAsFinancingActivities"],
    "CashAndCashEquivalentsAtCarryingValue": ["CashAndCashEquivalents"], "InventoryNet": ["Inventories"], "AccountsReceivableNetCurrent": ["CurrentTradeReceivables", "TradeAndOtherCurrentReceivables"],
    "StockholdersEquity": ["EquityAttributableToOwnersOfParent", "Equity"], "Assets": ["Assets"], "LongTermDebtNoncurrent": ["NoncurrentPortionOfNoncurrentBorrowings", "LongtermBorrowings", "NoncurrentPortionOfNoncurrentBondsIssued"],
    "ContractWithCustomerLiability": ["ContractLiabilities"], "ContractWithCustomerLiabilityCurrent": ["CurrentContractLiabilities"],
}


def own(d):
    """달러가 아닌 통화·IFRS 로 내는 회사 → 같은 틀로 바꾸고 통화를 돌려준다(환산 없음, 회사가 적은 통화 그대로)"""
    fs = d.get("facts") or {}
    g = fs.get("us-gaap") or {}

    def cur(x):
        u = ((x or {}).get("Assets") or {}).get("units") or {}
        return max(u, key=lambda k: (max(z["end"] for z in u[k]), len(u[k])), default=None)
    c, ci = cur(g), cur(fs.get("ifrs-full"))
    late = lambda x, k: max(z["end"] for z in x["Assets"]["units"][k])
    if ci and (not c or late(fs["ifrs-full"], ci) > late(g, c)):
        f, c = fs["ifrs-full"], ci
        g = {}
        for k, tags in IFRS.items():
            got = [f[t]["units"][c] for t in tags if c in (f.get(t) or {}).get("units", {})]
            if got:
                g[k] = {"units": {c: max(got, key=lambda v: (max(z["end"] for z in v), len(v)))}}
        fs["us-gaap"] = g
    if c and c != "USD":
        for x in g.values():
            x["units"] = {"USD": x["units"][c]} if c in x["units"] else {}
    return c or "USD"


def same_basis(d, rev, F, year=False):
    """연구개발비를 매출과 같은 보고서 기준으로(build_q10.us_same, 없으면 비움). 현금흐름 줄(주식보상·영업현금흐름·설비투자)은 회사 전체가 실제로 쓴 돈이고
    보고서마다 떼어 낸 사업을 넣고 빼는 방식이 달라 금액은 손대지 않고, 기준이 다른 기간의 매출 대비 비율만 빼게 적어 둔다 → {기간 끝: [비율을 뺄 항목]}"""
    nr = {}
    if not rev:
        return nr
    Q10.us_same(d, rev, F["rnd"], FLOW["rnd"], "연구개발비", year=year)
    for k, out in (("sbc", ("sbc",)), ("ocf", ("fcf",)), ("capex", ("capex", "fcf"))):
        m = dict(F[k])
        Q10.us_same(d, rev, m, FLOW[k], k, year=year)
        for e in F[k]:
            if m.get(e) is None or abs(m[e] - F[k][e]) > abs(F[k][e]) * 0.03:
                nr.setdefault(e, []).extend(x for x in out if x not in nr.get(e, []))
    return nr


def one_facts(t, cik):
    q10 = load(os.path.join(DUS, "q10", t + ".json"), {}) or {}
    d = US.sec_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json")
    if not d:
        return "못 받음"
    if t in PRED:
        o = US.sec_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{PRED[t]}.json") or {}
        g = d.setdefault("facts", {}).setdefault("us-gaap", {})
        for tag, x in ((o.get("facts") or {}).get("us-gaap") or {}).items():
            u = g.setdefault(tag, {**x, "units": {}})["units"]
            for k, v in x["units"].items():
                u[k] = v + u.get(k, [])
    cur = own(d)
    if not ((d.get("facts") or {}).get("us-gaap")):
        return "us-gaap 없음"
    # 분기 끝 날짜: 순이익·매출·영업현금흐름의 분기 끝
    base = {}
    for tg in (["NetIncomeLoss", "ProfitLoss"], US.REV_TAGS, ["NetCashProvidedByUsedInOperatingActivities"]):
        for e in US.merge(tg, d):
            if not any(abs((D(e) - D(x)).days) <= 10 for x in base):
                base[e] = 1
    ends = sorted(base)[-44:]
    if not ends and not annual(d, ["NetIncomeLoss", "ProfitLoss"]):
        return "분기 없음"
    mon, lab = (Q10.us_ends(ends), US.labels(ends)) if ends else ({}, {})
    byp = {r["e"]: r["p"] for r in q10.get("q", [])}
    rows = {}
    for e in ends:
        p = byp.get(mon[e]) or US.fs_p(lab[e])
        rows[e] = {"x": p, "e": mon[e], "end": e}
    F = {}
    if ends and not q10.get("q"):      # 스크리닝 분기 표가 없는 회사는 매출·이익도 여기서
        for k, tags in (("sales", REV_A), ("op", ["OperatingIncomeLoss"]), ("gp", ["GrossProfit"]), ("sga", ["SellingGeneralAndAdministrativeExpense"]), ("net", ["NetIncomeLoss", "ProfitLoss"])):
            F[k] = US.snap(US.merge(tags, d), ends)
    for k, tags in FLOW.items():
        F[k] = US.snap(US.merge(tags, d), ends)
    S = {r["e"]: r["s"] * 1e8 for r in q10.get("q", []) if r.get("s")}
    nr = same_basis(d, {e: S[mon[e]] for e in ends if mon[e] in S}, F)
    for k, tags in STOCK.items():
        F[k] = stock(d, tags, ends)
    for k, m in F.items():
        for e, v in m.items():
            rows[e][k] = v
    for e, v in nr.items():
        rows[e]["nr"] = v
    # 회계연도
    fy = annual(d, ["NetIncomeLoss", "ProfitLoss"])
    fye = fill_years(fiscal_ends(fy, d), d)
    fy = net_years(fye, fy, d, q10.get("q") or [])
    fye = fye[-11:]
    ya = []
    A = {"net": fy, "op": annual(d, ["OperatingIncomeLoss"]), "gp": annual(d, ["GrossProfit"]), "sga": annual(d, ["SellingGeneralAndAdministrativeExpense"])}
    sales = {}
    for tg in REV_A:      # 태그마다 있는 해가 다르다(새 수익 기준) — 큰 쪽이 전체 매출
        for e, v in annual(d, [tg]).items():
            k = next((x for x in sales if abs((D(x) - D(e)).days) <= 10), e)
            sales[k] = max(v, sales.get(k, v))
    A["sales"] = sales
    for k, tags in FLOW.items():
        A[k] = annual(d, tags)
    chk = dict(A["rnd"])
    for k in ("op", "gp", "sga", "rnd", "sbc", "ocf", "capex"):      # 연간 매출은 태그 가운데 큰 쪽(대개 처음 보고서)이라 비용도 그 보고서 것으로(다나허 2017년 매출 183 ↔ 판관비 50 · 61)
        m = US.snap(A[k], sorted(sales))
        A[k] = {**{e: v for e, v in A[k].items() if not any(abs((D(e) - D(x)).days) <= 10 for x in m)}, **m}
    for k, tg in (("op", "OperatingIncomeLoss"), ("gp", "GrossProfit"), ("sga", "SellingGeneralAndAdministrativeExpense")):
        Q10.us_same(d, sales, A[k], [tg], "연간 " + k, year=True)
    for e, v in list(A["op"].items()):      # 부호를 거꾸로 낸 연간 영업이익(온투 2020·2021년) — 분기 넷의 합과 크기가 같고 부호만 반대일 때만
        m = Q10.us_ends([e])[e]
        z = [r for r in sorted(q10.get("q", []), key=lambda r: r["e"]) if r["e"] <= m][-4:]
        if len(z) == 4 and z[-1]["e"] == m and all(r.get("o") is not None for r in z):
            t4 = sum(r["o"] for r in z) * 1e8
            if v * t4 < 0 and abs(v + t4) <= abs(v) * 0.02:
                A["op"][e] = -v
    nr = same_basis(d, sales, A, year=True)
    for e in fye:
        r = {"end": e}
        if near_get(nr, e):
            r["nr"] = near_get(nr, e)
        if near_get(chk, e) != near_get(A["rnd"], e):      # 분기 넷의 합을 맞춰 보는 데는(us_kd_make.screen) 바꾸기 전 값
            r["rnd0"] = near_get(chk, e)
        for k, m in A.items():
            v = near_get(m, e)
            if v is not None:
                r[k] = v
        for k, tags in STOCK.items():
            v = stock(d, tags, [e]).get(e)
            if v is not None:
                r[k] = v
        ya.append(r)
    os.makedirs(KEEP, exist_ok=True)
    o = {"t": t, "cik": cik, "cur": cur, "at": datetime.now(KST).strftime("%Y-%m-%d"), "q": [rows[e] for e in ends], "a": ya}
    with gzip.open(os.path.join(KEEP, t + ".json.gz"), "wb") as f:
        f.write(json.dumps(o, ensure_ascii=False).encode())
    return ""


def fiscal_ends(fy, d):
    """회계연도 끝만 — 최근 12개월 합계를 분기마다 공시하는 회사(아마존)는 매출도 같이 있는 달만 남긴다"""
    es = sorted(fy)
    if not any((D(b) - D(a)).days < 300 for a, b in zip(es, es[1:])):
        return es
    sale = {e for tg in REV_A + ["IncomeTaxExpenseBenefit", "InterestExpense"] for e in annual(d, [tg])}
    n = {}
    for e in es:
        if any(abs((D(e) - D(x)).days) <= 10 for x in sale):
            m = Q10.us_ends([e])[e][5:]
            n[m] = n.get(m, 0) + 1
    if not n:
        return es
    m = max(n, key=n.get)
    return [e for e in es if Q10.us_ends([e])[e][5:] == m]


def fill_years(es, d):
    """순이익 태그가 없는 회계연도 되살리기 — 부킹 2016~2020년처럼 다른 이름으로 낸 해는 매출까지 통째로 빠졌다.
    중간이 빈 회사만, 매출과 영업현금흐름이 둘 다 있고 결산 달이 같은 해만 넣는다"""
    if not any((D(b) - D(a)).days > 400 for a, b in zip(es, es[1:])):
        return es
    sale = {}
    for tg in REV_A:
        sale.update(annual(d, [tg]))
    ocf = annual(d, FLOW["ocf"])
    add = []
    for e in sorted(sale):
        if not es[0] < e < es[-1] or near_get(ocf, e) is None or any(abs((D(e) - D(x)).days) < 300 for x in es + add):
            continue
        if min(abs((D(e) - D(x)).days % 365.25 - k) for x in es for k in (0, 365.25)) > 10:
            continue
        add.append(e)
    return sorted(es + add)


def net_years(fye, fy, d, q):
    """연간 순이익 — 주주총회 안내서(DEF 14A)의 「보수와 성과」 표는 백만 단위로 태그한 곳이 많아 연간 보고서 값을 덮어썼다(아리스타 2021~2025년이 0).
    연간 보고서의 순이익이 있으면 그것. 없는 해는 안내서 값·보통주 순이익·전체 순이익 가운데 분기 넷의 합과 2% 안에서 맞는 것.
    분기 넷이 없는 해는 보통주 순이익이 다른 해에 두 번 이상 맞고 한 번도 어긋나지 않은 회사만 그것으로"""
    def pick(tag, proxy):
        g = ((d.get("facts") or {}).get("us-gaap") or {}).get(tag) or {}
        u = {k: [r for r in v if ("14A" in (r.get("form") or "")) == proxy] for k, v in (g.get("units") or {}).items()}
        return annual({"facts": {"us-gaap": {tag: {**g, "units": u}}}}, [tag])
    own10, px = pick("NetIncomeLoss", False), pick("NetIncomeLoss", True)
    alt, pl = pick("NetIncomeLossAvailableToCommonStockholdersBasic", False), pick("ProfitLoss", False)
    q = sorted((r for r in q if r.get("e")), key=lambda r: r["e"])

    def four(e):
        m = Q10.us_ends([e])[e]
        z = [r for r in q if r["e"] <= m][-4:]
        return sum(r["n"] for r in z) * 1e8 if len(z) == 4 and z[-1]["e"] == m and all(r.get("n") is not None for r in z) else None
    fit = lambda v, t: v is not None and t is not None and abs(v - t) <= max(abs(t) * 0.02, 2.1e6)
    S = {e: four(e) for e in fye}
    hit = [fit(near_get(alt, e), t) for e, t in S.items() if t is not None and near_get(alt, e) is not None]
    out = {}
    for e in fye:
        v = near_get(own10, e)
        if v is None:
            t = S[e]
            v = next((x for x in (near_get(px, e), near_get(alt, e), near_get(pl, e)) if fit(x, t)), None)
            if v is None and near_get(px, e) is None:
                v = near_get(pl, e)
            if v is None and t is None and len(hit) >= 2 and all(hit):
                v = near_get(alt, e)
        if v is not None:
            out[e] = v
    return out


def tickers():
    return [s["tk"] for s in load(os.path.join(DUS, "all.json"))["stocks"]]


def facts(codes):
    US.quarters = Q10.us_quarters
    C = ciks()
    todo = codes or [t for t in tickers() if not os.path.exists(os.path.join(KEEP, t + ".json.gz"))]
    bad, n, t0 = {}, 0, time.time()

    def one(t):
        if t not in C:
            return t, "등록번호 없음"
        try:
            return t, one_facts(t, C[t])
        except Exception as e:
            return t, "오류 " + repr(e)[:140]
    with ThreadPoolExecutor(3) as ex:
        for t, why in ex.map(one, todo):
            n += 1
            if why:
                bad[t] = why
            if n % 100 == 0:
                print(n, "/", len(todo), round(time.time() - t0), "초", flush=True)
    print("완료", n - len(bad), "· 빠짐", len(bad), bad)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "facts":
        facts([x.upper() for x in a[1:]])
    elif a and a[0] == "make":
        import us_kd_make
        us_kd_make.main([x.upper() for x in a[1:]])
    else:
        print(__doc__)
