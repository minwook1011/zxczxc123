# -*- coding: utf-8 -*-
"""10-Q 를 내지 않는 외국 회사(SILC)의 분기 숫자 — 6-K 실적 보도자료 표 → tools/us_6k.json (2026-12-24 사용자: 「미국 기업에 SILC도 추가」)

  tools/us_6k.json  {CIK: {"tk", "q": [{"s","e" 분기 시작·끝, "filed" 발표일, "src" 원문, "d" {태그: 3개월 값}, "i" {태그: 분기 말 잔액}}]}}  단위 달러
        build_us_sc.sec_get 이 SEC companyfacts 응답에 끼워 넣는다(apply) → 스크리닝 판 · 10년 분기표(q10) · 데이터 그래프(us_kd) · 엑셀이 저절로 같이 씀
        이듬해 자료에 다시 실린 값이 다르면(회사가 고친 값) 고친 값을 쓴다

  새 분기 넣기  보도자료(EX-99.1) 글을 파일로 저장한 뒤 — 표 안 계산(매출−원가, 영업이익, 순이익, 자산=부채+자본)이 안 맞으면 넣지 않고 멈춤
    python -X utf8 tools/us_6k.py SILC <발표일 YYYY-MM-DD> <글 파일> <원문 주소>
    그다음  build_us_sc.py SILC → build_q10.py us SILC → us_kd.py facts SILC → us_kd.py make SILC → us_xlsx_all.py SILC
"""
import json
import os
import re
import sys

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "us_6k.json")
PRE = "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"
FLOW = [("Revenues", r"Sales\b"), ("CostOfRevenue", r"Cost of sales"), ("GrossProfit", r"Gross (?:profit|loss)"), ("ResearchAndDevelopmentExpense", r"Research and development"),
        ("SellingAndMarketingExpense", r"Selling and marketing"), ("GeneralAndAdministrativeExpense", r"General and administrative"), ("OperatingExpenses", r"Total operating expenses"),
        ("OperatingIncomeLoss", r"Operating (?:income|loss)"), (PRE, r"(?:Income|Loss)[^\t]*before"), ("IncomeTaxExpenseBenefit", r"Income tax"), ("NetIncomeLoss", r"Net (?:income|loss)")]
STOCK = [("CashAndCashEquivalentsAtCarryingValue", r"Cash and cash"), ("_dep", r"Short.term bank deposits"), ("MarketableSecuritiesCurrent", r"Marketable securities"),
         ("AccountsReceivableNetCurrent", r"Accounts receivables?: Trade"), ("InventoryNet", r"Inventories"), ("AssetsCurrent", r"Total current assets"), ("MarketableSecuritiesNoncurrent", r"Marketable securities"),
         ("Assets", r"Total assets"), ("AccountsPayableTradeCurrent", r"Trade accounts payable"), ("LiabilitiesCurrent", r"Total current liabilities"), ("Liabilities", r"Total liabilities(?! and)"), ("StockholdersEquity", r"Total shareholders.{1,3}equity")]
MAY_LACK = ("_dep", "MarketableSecuritiesNoncurrent")
NUM = re.compile(r"\(?\d[\d,]*(?:\.\d+)?|(?<=\t)[-—–](?=\t|$)")
START = {"03-31": "01-01", "06-30": "04-01", "09-30": "07-01", "12-31": "10-01"}


def load():
    try:
        return json.load(open(P, encoding="utf-8"))
    except OSError:
        return {}


def save(d):
    s = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace('{"s":', '\n{"s":')
    open(P, "w", encoding="utf-8", newline="\n").write(s + "\n")


def apply(d, cik):
    """companyfacts 응답 d 에 보도자료 분기 값을 끼워 넣음 — 같은 기간의 원래 값은 바꿔 놓는다"""
    q = (load().get(str(int(cik))) or {}).get("q")
    if not q or not d:
        return d
    g = d.setdefault("facts", {}).setdefault("us-gaap", {})
    for x in q:
        for k, flow in (("d", True), ("i", False)):
            for tag, v in x[k].items():
                l = g.setdefault(tag, {"units": {}})["units"].setdefault("USD", [])
                l[:] = [f for f in l if not (f.get("end") == x["e"] and (f.get("start") == x["s"] if flow else not f.get("start")))]
                l.append({**({"start": x["s"]} if flow else {}), "end": x["e"], "val": v, "filed": x["filed"], "form": "6-K", "add": 1})
    return d


def nums(s):
    out = []
    for m in NUM.findall("\t" + s.replace("$", "\t")):
        out.append(0 if m in "-—–" else int(round(float(m.strip("(").replace(",", "")) * 1000)) * (-1 if m[0] == "(" else 1))
    return out


def parse(t):
    """보도자료 글 → (분기 끝, {태그: [이번 분기, 작년 같은 분기]}, {태그: [분기 말, 앞 연말]})"""
    t = re.sub(r"Statements\s+of\s+Operations", "Statements of Operations", re.sub(r"Balance\s+Sheets", "Balance Sheets", t))
    i = t.index("Total current assets")
    s0 = t.index("Statements of Operations", i)
    b, s = t[t.rindex("Balance Sheets", 0, i):s0], t[s0:t.find("Reconciliation", s0)]
    mo = {"March": "03-31", "June": "06-30", "September": "09-30", "December": "12-31"}[re.search(r"ended\s+(March|June|September|December)\s+3[01]", s).group(1)]
    head = re.search(r"\n((?:20\d\d\t?)+)\n", s).group(1).split()
    out = []
    for txt, rows, n in ((s, FLOW, len(head)), (b, STOCK, 2)):
        o, pos = {}, 0
        for tag, rx in rows:
            m = re.compile(r"(?:^|\n)" + rx + r"[^\t\n]*(?:\n[^\t\n]*)?\t([^\n]*)").search(txt, pos)
            v = nums(m.group(1)) if m else []
            if len(v) != n:
                if tag in MAY_LACK and not m:
                    continue
                raise SystemExit(f"{tag} 줄을 못 읽음: {m and m.group(0)!r}")
            o[tag], pos = v[:2], m.end()
        out.append(o)
    f, k = out
    for j in (0, 1):
        z = lambda a: f[a][j]
        ok = (abs(z("Revenues") - z("CostOfRevenue") - z("GrossProfit")) <= 1000 and abs(z("GrossProfit") - z("OperatingExpenses") - z("OperatingIncomeLoss")) <= 1000
              and abs(z(PRE) - z("IncomeTaxExpenseBenefit") - z("NetIncomeLoss")) <= 1000 and abs(k["Assets"][j] - k["Liabilities"][j] - k["StockholdersEquity"][j]) <= 1000)
        if not ok:
            raise SystemExit("표 안 계산이 안 맞음 — 넣지 않음")
    dep, sec = k.pop("_dep", [0, 0]), k["MarketableSecuritiesCurrent"]
    k["ShortTermInvestments"] = [dep[0] + sec[0], dep[1] + sec[1]]
    return f"{head[0]}-{mo}", f, k


def main():
    tk, filed, path, src = sys.argv[1:5]
    d = load()
    c = next(k for k, v in d.items() if isinstance(v, dict) and v.get("tk") == tk)
    e, f, k = parse(open(path, encoding="utf-8").read())
    Q = {x["e"]: x for x in d[c]["q"]}
    for end, key, vals in ((f"{int(e[:4]) - 1}{e[4:]}", "d", f), (f"{int(e[:4]) - 1}-12-31", "i", k)):   # 앞 기간을 고쳐 냈으면 고친 값
        for tag, v in vals.items():
            if end in Q and Q[end][key].get(tag) != v[1]:
                print("고친 값", end, tag, Q[end][key].get(tag), "→", v[1])
                Q[end][key][tag] = v[1]
    Q[e] = {"s": f"{e[:4]}-{START[e[5:]]}", "e": e, "filed": filed, "src": src.split("/data/")[-1], "d": {a: v[0] for a, v in f.items()}, "i": {a: v[0] for a, v in k.items()}}
    d[c]["q"] = [Q[x] for x in sorted(Q)]
    save(d)
    print(tk, e, "매출", Q[e]["d"]["Revenues"], "영업이익", Q[e]["d"]["OperatingIncomeLoss"], "· 분기", len(Q))


if __name__ == "__main__":
    main()
