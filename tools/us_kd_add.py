# -*- coding: utf-8 -*-
"""공시 태그 표(us_kd_wiki)에 없는 분기의 매출 구분 — 실적 보도자료(_us_rel)와 10-Q·10-K 본문(_us_add/sec.json)의 표에서 그대로 읽어 tools/us_kd_add.json 에 둔다.
  규칙
  · 숫자는 손으로 적지 않는다. 표의 줄 이름으로 찾아 읽고, 줄을 더한 값이 같은 표의 합계와 같을 때만 받는다.
  · 어느 분기 칸인지는 그 합계가 전사 매출(data/us/q10)과 맞는 분기로 정한다(분기 하나·회계연도 누계). 맞는 분기가 없으면 버린다.
  · 전사 매출과 기준이 다른 회사(ORD)만 칸 순서(이번·작년·누계·작년 누계)로 정한다.
  python -X utf8 tools/us_kd_add.py text <작업 기록 폴더 …>   read_url 응답에서 공시 본문을 꺼내 _us_add/sec.json 에 더한다
  python -X utf8 tools/us_kd_add.py [티커 …]                  us_kd_add.json 을 다시 만든다(뒤에 회사별 분기 수)
"""
import glob
import gzip
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XC = os.path.join(ROOT, "tools", "xbrl_cache")
REL, SEC, OUT = os.path.join(XC, "_us_rel"), os.path.join(XC, "_us_add", "sec.json"), os.path.join(ROOT, "tools", "us_kd_add.json")
D = date.fromisoformat
FN = r"(?:\s*\((?:\w|\*)\))*"      # 줄 이름 뒤 각주 번호
DBG = "-v" in sys.argv
RUN = r"[\s|$\d,.()%—–-]*"


def R(*names, m=None):
    return [(n, m or n) for n in names]


_v = [("Income from sales-type leases", "Income from sales-type leases"), ("Income from lease financing receivables(?:, loans and securities| and loans)", "Income from lease financing receivables and loans"), ("Other income", "Other income"), ("Golf revenues?|Golf operations", "Golf revenues")]
_kr = [("Total sales to retail customers without fuel", "Retail sales without fuel"), ("Supermarket fuel(?: sales)?", "Supermarket fuel"), ("Other sales", "Other sales")]
_zs = [("United States", "US"), ("Europe, Middle East and Africa", "Europe, Middle East and Africa"), ("Asia Pacific", "Asia Pacific (srt:AsiaPacificMember)"), ("Other", "Other")]
_ca = [("Prepared Food & Dispensed Beverage|Prepared Food & Fountain|Prepared food and fountain", "Prepared food and fountain"), ("Grocery & General Merchandise|Grocery & Other Merchandise|Grocery and other merchandise|Grocery and general merchandise", "Grocery and other merchandise"), ("Fuel", "Fuel"), ("Other", "Other")]
S = 1e3
M = 1e6
# (축, 단위, 줄[(찾을 이름, 붙일 줄 이름)], 합계 줄, 옵션) — cols: 부문이 가로로 놓인 표의 값 줄 이름
SPEC = {
    "CCL": [("product", M, [("Passenger ticket", "Passenger ticket"), ("Onboard and other", "Onboard and other")], "Total revenues|Revenues", {})],
    "CTAS": [("product", S, [("Uniform rental and facility services", "Uniform Rental and Facility Services"), ("Other", "Other")], "Total revenue", {})],
    "NKE": [("segment", M, [("TOTAL NIKE BRAND", "TOTAL NIKE BRAND"), ("Converse", "CONVERSE"), ("Corporate\\d?", "Corporate")], "TOTAL NIKE, INC\\. REVENUES", {}),
            ("geography", M, [(n + r" \| Footwear(?:(?!Total).)+?Total", n) for n in ("North America", "Europe, Middle East & Africa", "Greater China", "Asia Pacific & Latin America")] + [("Global Brand Divisions\\d?", "Global Brand Divisions"), ("Converse", "Converse"), ("Corporate\\d?", "Corporate")], "TOTAL NIKE, INC\\. REVENUES", {"win": 4000})],
    "ALGT": [("product", S, [("Passenger", "Passenger"), ("Third party products", "Third party products"), ("Fixed fee contracts", "Fixed fee contracts"), ("Cargo", "Cargo"), ("Resort and other|Other", "Other revenue")], "Total operating revenues", {"opt": {"Cargo"}})],
    "ALK": [("product", M, [("Passenger revenue", "Passenger"), ("(?:Mileage Plan|Loyalty program) other revenue", "Mileage plan other revenue"), ("Cargo and other(?: revenue)?", "Cargo and Freight")], "Total Operating Revenues?", {})],
    "CMI": [("segment", M, [(n, n) for n in ("Engine", "Components", "Distribution", "Power Systems", "Accelera")], None, {"cols": "Total sales", "tail": 3, "gap": "elim"})],
    "FISV": [("segment", M, [("Merchant Solutions \\(.Merchant.\\) ?\\d? \\| Revenue", "Merchant"), ("Financial Solutions \\(.Financial.\\) ?\\d? \\| Revenue", "Financial"), ("Corporate and Other ?\\d? \\| Revenue", "Corporate and Other")], "Total (?:Company|Revenue)[^|]*(?: \\| Revenue)?", {"back": 1})],
    "O": [("product", S, None, None, {"o": 1})],
    "LITE": [("product", M, [("Components", "Components"), ("Systems", "Systems")], "Total", {"qoq": 1, "anchor": "Net Revenue by Product Type"})],
    "ENSG": [("product", S, [("Service revenue", "Service"), ("Rental revenue", "Rental revenue")], "TOTAL REVENUE", {"mt": 0.009})],
    "CCI": [("product", M, [("Total site rental", "Site rental"), ("Services and other", "Services and other")], "Net revenues", {"seq": 1, "n": 7})],
    "CVI": [("segment", M, [("Petroleum", "Petroleum"), ("Renewables", "Renewables Segment"), ("Nitrogen Fertilizer", "Nitrogen Fertilizer")], None, {"cols": "Net sales", "tail": 1, "tol": 0.04})],
    "EL": [("product", M, [(n, n) for n in ("Skin Care", "Makeup", "Fragrance", "Hair Care", "Other")], "Subtotal|Total", {"n": 2, "tol": 0.002, "mt": 0.005}),
           ("geography", M, [("The Americas", "The Americas"), ("EUKEM", "EUKEM"), ("Asia/Pacific", "Asia/Pacific"), ("Mainland China", "Mainland China")], "Subtotal|Total", {"n": 2, "mt": 0.005})],
    "CASY": [("product", S, _ca, None, {"cols": "Revenue", "tail": 1})],
    "KIM": [("product", S, [("Revenues from rental properties(?:, net)?", "Revenues from rental properties, net"), ("Management and other fee income", "Management and Other Fee Incomes")], "Total revenues", {})],
    "SAFE": [("product", S, [("Interest income from sales-type leases", "Interest income from sales-type leases"), ("Operating lease income", "Operating lease income"), ("Hotel revenues", "Hotel revenues"), ("Interest income(?: - related party)?", "Interest income"), ("Other income", "Other income")], "Total revenues", {"opt": {"Hotel revenues", "Interest income"}})],
    "VICI": [("product", S, _v, "Total revenues", {})],
    "ADI": [("segment", S, [(n, n) for n in ("Industrial", "Automotive", "Communications", "Consumer")], "Total revenue", {})],
    "KR": [("product", M, _kr, "Total sales", {"soft": 1})],
    "SWBI": [("product", S, [("Handguns", "Handguns"), ("Long Guns", "Long Guns"), ("Other Products (?:&|and) Services", "Other products and services")], "Total (?:net )?sales", {})],
    "ZS": [("geography", S, _zs, "Total", {})],
    "ZEO": [("product", 1, [("Solar systems? installations, net", "Solar systems installations, net"), ("Roofing installations", "Roofing installations")], "Total net revenues", {})],
    "FLYW": [("product", S, [("Transactions", "Transactions"), ("Platform and other revenues", "Platform and other revenues")], "Total revenue", {}),
             ("geography", S, [(n, n) for n in ("Americas", "EMEA", "APAC")], "Total revenue", {})],
    "RJET": [("product", M, [("Regional jet service revenue", "Regional jet service revenue"), ("Lease revenue", "Lease revenue"), ("Other revenue", "Other revenue")], "Total revenues", {"ord": 1})],
    "FDX": [("segment", M, [("Express U\\.S\\. Domestic segment", "Express U.S. Domestic Segment"), ("Express International segment", "Express International Segment"), ("Corporate, other, and eliminations", "Corporate, other, and eliminations")], "TOTAL REVENUE", {"files": "2026-10-28", "ends": ["2026-03-31", "2026-06-30"]}),
            ("segment", M, [("Express U\\.S\\. Domestic segment: .+?Total revenue", "Express U.S. Domestic Segment"), ("Express International segment: .+?Total revenue", "Express International Segment"), ("Other and eliminations", "Corporate, other, and eliminations")], "Consolidated Revenue", {"files": "fdx-20260930", "win": 12000, "n": 2, "ends": ["2026-09-30", "2025-09-30"]})],
    "FITB": [("segment", M, None, None, {"fitb": 1})],
    "SEZL": [("product", M, None, None, {"sezl": 1})],
}
SRC = {"pr": "실적 보도자료", "sec": "분기·연간 보고서 본문", "both": "실적 보도자료와 분기·연간 보고서 본문"}
SRCX = {"FDX": "분기 보고서 부문 주석과 회사가 새 부문 기준으로 다시 낸 표(2026-10-28, 화물 자회사 분리 뒤 기준이라 옛 전사 매출과 다름)",
        "RJET": "분기·연간 보고서 본문(리퍼블릭항공 기준. 메사항공 합병은 2025년 11월 25일부터 반영)",
        "CMI": "분기·연간 보고서의 부문 주석과 실적 보도자료(부문끼리 거래 포함)",
        "FITB": "분기·연간 보고서의 부문 주석(순이자이익 + 비이자이익, 세금 효과 반영 기준)",
        "SEZL": "분기 보고서 본문(대출성 수익과 계약 매출을 가맹점·소비자로 나눔)"}


ALIAS = {("FISV", "segment"): {"Merchant Segment": "Merchant", "Financial Segment": "Financial"},
         ("CVI", "segment"): {"Petroleum": "Petroleum Segment", "Nitrogen Fertilizer": "Nitrogen Fertilizer Segment"},
         ("FDX", "segment"): {"FedEx Freight segment": "FedEx Freight Segment"}}      # 공시 태그가 두 이름으로 적은 같은 부문


def load(p, d=None):
    try:
        return json.loads(gzip.open(p, "rb").read()) if p.endswith(".gz") else json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def flat(t):
    return re.sub(r"(\s*\|\s*)+", " | ", re.sub(r"[ \xa0\u2009]+", " ", re.sub(r"[\t\n]+", " | ", t.replace("’", "'"))))


def nums(run):
    """숫자 나열 → 값들. 비율(%)은 뺀다. 「—」는 0"""
    out = []
    for m in re.finditer(r"(\()?\s*\$?\s*\|?\s*(-?\d[\d,]*(?:\.\d+)?|—|–|-(?=\s|$))\s*(?:\|?\s*(\)))?\s*(?:\|?\s*(%))?", run):
        if m[4]:
            continue
        x = m[2]
        v = 0.0 if x in "—–-" else float(x.replace(",", ""))
        out.append(-v if m[1] and m[3] else v)
    return out


class Co:
    def __init__(s, t):
        f = load(os.path.join(XC, "_us_kd", t + ".json.gz"), {})
        late = (load(os.path.join(XC, "_us_kpi", "late.json"), {}) or {}).get(t) or {}      # SEC 숫자 창구보다 먼저 나온 분기(실적 발표문)
        s.t, s.E = t, sorted({r["end"] for r in f.get("q", [])} | {r["end"] for r in f.get("a", [])} | {r["end"] for r in late.values()})
        s.fye = sorted(r["end"] for r in f.get("a", []))
        s.an = {r["end"]: r.get("sales") for r in f.get("a", [])}
        if t == "RJET":      # 메사항공은 9월 결산, 리퍼블릭은 12월 결산
            s.fye = [e for e in s.E if e[5:7] == "12"]
        if t == "KR":      # 1분기(16주)는 SEC 숫자 창구의 분기 목록에 없다 — 회계연도 끝 + 112일
            s.E = sorted(set(s.E) | {(D(e) + timedelta(days=112)).isoformat() for e in s.fye})
        s.x = {**{r["end"]: x for x, r in late.items()}, **{r["end"]: r["x"] for r in f.get("q", [])}}
        s.qs = {r["p"]: r["s"] * 1e8 for r in load(os.path.join(ROOT, "docs", "data", "us", "q10", t + ".json"), {}).get("q", []) if r.get("s")}
        for x, r in late.items():
            if r.get("s"):
                s.qs.setdefault(x, r["s"] * 1e8)

    def last(s, d, a=5, b=110):
        c = [e for e in s.E if a <= (D(d) - D(e)).days <= b]
        return c[-1] if c else None

    def span(s, e, n):
        """분기 끝 e 까지 n 분기 → (열쇠, 매출). n=0 은 회계연도 처음부터"""
        i = s.E.index(e)
        if n == 0:
            p = [x for x in s.fye if x < e]
            if not p:
                return None
            n = i - s.E.index(p[-1])
        if i - n < 0 or n > 4 or n < 1 or abs((D(e) - D(s.E[i - n])).days - 91.3 * n) > 20 + (25 if s.t == "KR" else 0):
            return None
        st = (D(s.E[i - n]) + timedelta(days=1)).isoformat()
        v = [s.qs.get(s.x.get(z)) for z in s.E[i - n + 1:i + 1]]
        return f"{st}~{e} ({3 * n}M)", sum(v) if all(v) else s.an.get(e) if n == 4 and e in s.fye else None

    def cands(s, cur, any_=0):
        i, out = s.E.index(cur), {}
        for b in ([0, 4, 8] + ([1, 2, 3, 5, 6, 7] if any_ else [])):
            if i - b < 0:
                continue
            for n in ((1, 0) if b % 4 == 0 else (1,)):
                z = s.span(s.E[i - b], n)
                if z and z[1]:
                    out[z[0]] = z[1]
        return out

    def ordered(s, cur, k, lay=None):
        """칸 수 k 인 표의 칸 순서 후보 — 앞의 것부터 전사 매출과 맞춰 본다"""
        i = s.E.index(cur)
        g = lambda b, n: (s.span(s.E[i - b], n) if i >= b else None) or (None, None)
        if lay == "seq":      # 지난 분기부터 차례로
            return [[g(k - 1 - j, 1) for j in range(k)]]
        if lay == "qoq":      # 이번·직전·작년
            return [[g(b, 1) for b in (0, 1, 4)][:k]]
        L = [[(0, 1), (4, 1), (0, 0), (4, 0)][:k], [(0, 0), (4, 0), (8, 0), (12, 0)][:k], [(0, 1), (0, 0)][:k]]
        return [[g(*z) for z in l] for l in L]


def match(T, c, tol=0.0008):
    h = [k for k, v in c.items() if near(T, k, v, tol)]
    return h[0] if len(h) == 1 else None      # 둘 이상과 맞으면 정하지 않는다


def near(T, k, v, tol=0.0008):
    n = int(re.search(r"\((\d+)M", k)[1]) // 3      # 전사 매출은 분기마다 반올림돼 있다
    return bool(v) and abs(T - v) <= tol * T + n * (5.1e6 if v / n >= 1e9 else 5.5e5)


def fits(T, z, mult, o):
    """칸 순서 후보가 전사 매출과 맞나. soft: 전사 매출을 모르는 칸(KR 1분기)은 건너뛰되, 아는 칸이 하나는 있어야"""
    if not all(k for v, (k, w) in zip(T, z) if v):
        return False
    h = [near(v * mult, k, w, o.get("mt", 0.0008)) if w or not o.get("soft") else None for v, (k, w) in zip(T, z) if v]
    return any(h) and False not in h


def docs(t, urls, sec):
    d = os.path.join(REL, t)
    for f in sorted(os.listdir(d), reverse=True) if os.path.isdir(d) else []:
        yield "pr", f[:10], f, gzip.open(os.path.join(d, f), "rt", encoding="utf-8", errors="ignore").read()
    for u, e in urls.items():
        if u in sec:
            yield "sec", e, u, "\n".join(sec[u])


def rowsets(tx, rows, total, o):
    """[(줄별 숫자 {이름: [칸…]}, 합계 [칸…])]"""
    out = []
    if "cols" in o:
        for m in re.finditer(r"\| " + o["cols"] + r" (" + RUN + ")", tx):
            head = tx[max(0, m.start() - 420):m.start()]
            pos = []
            for rx, nm in rows:
                h = list(re.finditer(r"(?:^|\| )(?:" + rx + r")(?= \|)", head, re.I))
                if h:
                    pos.append((h[-1].start(), nm))
            if len(pos) < 2:
                continue
            od, v, w = [n for _, n in sorted(pos)], nums(m[1]), len(pos) + o["tail"]
            for i in range(0, len(v) - w + 1, w):
                g = v[i:i + w]
                out.append(({n: [g[j]] for j, n in enumerate(od)}, [g[-1]], [sum(g[:len(od)]) + (g[-2] if o.get("gap") else 0)]))
        return out
    first = r"(?:^|\| |\. |\) |: )(?:" + rows[0][0] + ")" + FN + r" (?=[|$\d(])"
    for m in re.finditer(first, tx, re.I):
        seg, p, got = tx[m.start():m.start() + o.get("win", 1600)], 0, {}
        for rx, nm in rows:
            h = re.compile(r"(?:^|\| |\. |\) |: |\d |- )(?:" + rx + ")" + FN + r" (" + RUN + ")", re.I).search(seg, max(0, p - 2))
            v = nums(h[1]) if h else []
            if not v:
                if nm in o.get("opt", ()):
                    continue
                break
            got[nm], p = v, h.end()
        else:
            tm = re.compile(r"(?:^|\| |\d )(?:" + total + ")" + FN + r" (" + RUN + ")", re.I)
            h = tm.search(seg, max(0, p - 2))
            if o.get("back") and not h:
                h = tm.search(tx)
            T = nums(h[1]) if h else []
            for nm, v in got.items():      # 비율 칸에 % 표시가 없는 줄(ZS) — 한 칸 건너 100 이하 정수면 비율로 보고 뺀다
                if T and len(v) == 2 * len(T) and all(x <= 100 and x == int(x) for x in v[1::2]) and min(v[::2]) > 100:
                    got[nm] = v[::2]
            n = min([len(T)] + [len(v) for v in got.values()] + [o.get("n", 99)])
            if n:
                out.append(({k: v[:n] for k, v in got.items()}, T[:n], [sum(v[i] for v in got.values()) for i in range(n)]))
    return out


def fitb(tx, c, cands):
    """부문이 가로로 놓인 표 — 순이자이익 줄과 비이자이익 합계 줄을 더한다"""
    names = ["Commercial Banking", "Consumer and Small Business Banking", "Wealth and Asset Management", "General Corporate and Other"]
    for m in re.finditer(r"Net interest income \(FTE\)" + FN + " (" + RUN + ")", tx):
        a = nums(m[1])
        h = re.compile(r"Total noninterest income (" + RUN + ")").search(tx, m.end(), m.end() + 2500)
        b = nums(h[1]) if h else []
        if len(a) == 5 and len(b) == 5 and abs(sum(a[:4]) - a[4]) <= 2 and abs(sum(b[:4]) - b[4]) <= 2:
            k = match((a[4] + b[4]) * M, cands, 0.004)
            if k:
                yield k, {n: (a[i] + b[i]) * M for i, n in enumerate(names)}, (a[4] + b[4]) * M


def sezl(tx, c, cands):
    g = {}
    for lab, nm in (("Lending-based income derived from merchants and partners", "Lending-based income, merchants"), ("Lending-based income derived from consumers", "Lending-based income, consumers"),
                    ("Revenue from contracts with customers derived from merchants and partners", "Contract revenue, merchants"), ("Revenue from contracts with customers derived from consumers", "Contract revenue, consumers")):
        m = re.search(lab + r" totaled \$([\d.]+) million and \$([\d.]+) million for the three months[^$]*\$([\d.]+) million and \$([\d.]+) million for the (?:six|nine) months", tx)
        if not m:
            return
        g[nm] = [float(m[i]) for i in range(1, 5)]
    for i in range(4):
        T = sum(v[i] for v in g.values()) * M
        k = match(T, cands, 0.003)
        if k:
            yield k, {n: v[i] * M for n, v in g.items()}, T


def realty(tx, c, cands):
    """부동산 종류별 임대수익(마지막 칸 = 합계) + 금융채권 이자 + 대출·우선주 이자"""
    for m in re.finditer(r"\| Retail (" + RUN + ")", tx):
        seg, g = tx[m.start():m.start() + 900], {}
        for lab, nm in (("Retail", "Retail"), ("Industrial", "Industrial (o:ProductAndServiceIndustrialSegmentMember)"), (r"Other \(2\)", "Other"), ("Interest income on financing receivables", "Interest income on financing receivables"),
                        ("Interest and dividend income on loans and preferred equity investments", "Interest and dividend income on loans and preferred equity investments")):
            h = re.search(r"\| " + lab + " (" + RUN + ")", seg)
            v = nums(h[1]) if h else []
            if not v:
                break
            g[nm] = v[-1] * S
        else:
            h = re.search(r"Total revenue (" + RUN + ")", seg)
            T = nums(h[1])[0] * S if h and nums(h[1]) else 0
            k = match(T, cands) if T and abs(sum(g.values()) / T - 1) < 0.005 else None
            if k:
                yield k, g, T


def nine(c, A):
    """1~3분기를 다 읽은 해는 9개월 누계를 더해서 둔다(4분기 = 연간 − 9개월)"""
    for fy in c.fye:
        i = c.E.index(fy)
        z = [c.span(e, 1) for e in c.E[i + 1:i + 4]]
        n = c.span(c.E[i + 3], 3) if len(z) == 3 else None
        if n and all(z) and not all(k in A["tot"] for k, _ in z):      # 1분기 표가 없으면 6개월 누계 + 3분기
            z = [c.span(c.E[i + 2], 2), z[2]]
        if n and all(z) and n[0] not in A["tot"] and all(k in A["tot"] for k, _ in z):
            A["tot"][n[0]] = sum(A["tot"][k] for k, _ in z)
            for m in A["rev"].values():
                if any(k in m for k, _ in z):
                    m[n[0]] = sum(m.get(k, 0) for k, _ in z)


def build(t, sec, log):
    c, res = Co(t), {}
    urls = {}
    for f in glob.glob(os.path.join(XC, "_us_wiki", t + "__*.json")):
        for x in load(f, {}).get("filings", []):
            urls[x["url"]] = x["period_end"]
    for u in sec:      # 목록에 없는 공시는 파일 이름의 날짜로
        m = re.search(r"/" + t.lower() + r"-(\d{4})(\d\d)(\d\d)", u)
        if u not in urls and m:
            urls[u] = "-".join(m.groups())
    for ax, mult, rows, total, o in SPEC[t]:
        A, used = res.get(ax) or {"rev": {}, "tot": {}}, set()
        for kind, d0, name, raw in docs(t, urls, sec):
            if o.get("files") and o["files"] not in name:
                continue
            cur = c.last(d0) if kind == "pr" else min(c.E, key=lambda e: abs((D(e) - D(d0)).days))
            if not cur or kind == "sec" and abs((D(cur) - D(d0)).days) > 10:
                continue
            tx, cd = flat(raw), c.cands(cur, o.get("any"))
            if o.get("anchor"):
                i = tx.find(o["anchor"])
                if i < 0:
                    continue
                tx = tx[i:i + 900]
            got = []
            if o.get("fitb") or o.get("sezl") or o.get("o"):
                got = list((fitb if o.get("fitb") else sezl if o.get("sezl") else realty)(tx, c, cd))
            else:
                for g, T, s in rowsets(tx, rows, total, o):
                    lay = "seq" if o.get("seq") else "qoq" if o.get("qoq") else None
                    od = [z for z in c.ordered(cur, len(T), lay) if len(z) == len(T)]
                    best = next((z for z in od if fits(T, z, mult, o)), None)
                    ks = [(D(e) - timedelta(days=89)).replace(day=1).isoformat() + f"~{e} (3M)" for e in o["ends"]] if o.get("ends") else [z[0] for z in od[1 if kind == "sec" and cur in c.fye else 0]] if o.get("ord") and od else [z[0] for z in best] if best else None
                    for i, v in enumerate(T):
                        if DBG and v and not (ks and i < len(ks) and ks[i]) and not match(v * mult, cd):
                            print("  ?", t, ax, name[-26:], cur, "칸", i, "합", round(s[i]), "표 합계", v, "후보", {k[11:]: round(w / mult) for k, w in list(cd.items())[:4]})
                        if not v or abs(s[i] - v) > max(o.get("tol", 0.0006) * abs(v), 1.1 * len(g) if mult == M else 2):
                            continue
                        k = (ks[i] if i < len(ks) else None) if ks else match(v * mult, cd)
                        if k:
                            got.append((k, {n: x[i] * mult for n, x in g.items()}, v * mult))
            if t == "CASY":
                got += list(casy(tx, c, cd))
            for k, g, T in got:
                if k in A["tot"]:
                    if abs(A["tot"][k] / T - 1) > 0.001:
                        log.append((t, ax, k, "합계가 문서마다 다름", A["tot"][k], T, name[-24:]))
                    continue
                used.add(kind)
                A["tot"][k] = round(T)
                for n, x in g.items():
                    A["rev"].setdefault(n, {})[k] = round(x)
        nine(c, A)
        if A["tot"]:
            A["src"] = SRCX.get(t) or "공시 주석과 " + SRC["both" if len(used) != 1 else used.pop()]
            if (t, ax) in ALIAS:
                A["alias"] = ALIAS[t, ax]
            res[ax] = A
    return res


_S = {}


def one(t):
    if not _S:
        _S.update(load(SEC, {}) or {})
    log = []
    return build(t, _S, log), log


def casy(tx, c, cands):
    """연간 보고서의 구분별 매출 표 — 합계 줄에 이름이 없어 마지막 줄 숫자 뒤쪽 절반이 합계"""
    for m in re.finditer(r"Total revenue by category \| (.{0,900})", tx):
        g, p = {}, 0
        for rx, nm in [_ca[2], _ca[1], _ca[0], _ca[3]]:
            h = re.compile(r"(?:^|\| )(?:" + rx + ") (" + RUN + ")", re.I).search(m[1], max(0, p - 2))
            if not h:
                break
            g[nm], p = nums(h[1]), h.end()
        n = len(g.get("Fuel", []))
        if len(g) == 4 and len(g["Other"]) >= 2 * n:
            T, g["Other"] = g["Other"][n:2 * n], g["Other"][:n]
            for i in range(n):
                k = match(T[i] * S, cands)
                if k and abs(sum(v[i] for v in g.values()) - T[i]) <= 2:
                    yield k, {a: v[i] * S for a, v in g.items()}, T[i] * S


def text(args):
    os.makedirs(os.path.dirname(SEC), exist_ok=True)
    O = load(SEC, {}) or {}
    for a in args:
        for f in [a] if a.endswith(".jsonl") else glob.glob(a + "/**/*.jsonl", recursive=True):
            for ln in open(f, encoding="utf-8", errors="replace"):
                if "tool_result" not in ln or "sec.gov/Archives" not in ln:
                    continue
                try:
                    y = json.loads(ln)["message"]["content"]
                except Exception:
                    continue
                for x in y if isinstance(y, list) else []:
                    z = x.get("content") if x.get("type") == "tool_result" else None
                    for s in [z] if isinstance(z, str) else [w.get("text", "") for w in z or [] if w.get("type") == "text"]:
                        if s.startswith('{"url"'):
                            try:
                                d = json.loads(s)
                            except Exception:
                                continue
                            if d.get("text") and d["text"] not in O.setdefault(d["url"], []):
                                O[d["url"]].append(d["text"])
    json.dump(O, open(SEC, "w", encoding="utf-8"), ensure_ascii=False)
    print("공시 본문", len(O))


def main(args):
    if args[:1] == ["text"]:
        return text(args[1:])
    out, log = load(OUT, {}) or {}, []
    ts = args or list(SPEC)
    with ProcessPoolExecutor(3 if len(ts) > 3 else 1) as ex:      # 한 회사씩 따로 읽으므로 나눠 돌린다
        rs = list(ex.map(one, ts))
    for t, (r, lg) in zip(ts, rs):
        log += lg
        if r:
            out[t] = r
        for ax, *_ in SPEC[t]:
            a = r.get(ax) or {"tot": {}}
            print(t, ax, "분기", len(k3 := sorted(k[11:21] for k in a["tot"] if "(3M)" in k)), " ".join(z[2:7] for z in k3), "| 누계", len(a["tot"]) - len(k3))
    json.dump(out, open(OUT, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=0, sort_keys=True)
    for x in log:
        print("!", x)


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a != "-v"])
