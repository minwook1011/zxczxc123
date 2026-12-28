# -*- coding: utf-8 -*-
"""기업 창에 쓸 10년치(최대 40분기) 분기 재무 — 2026-12-22 사용자. 토큰 안 씀.

  결과  docs/data/{jp,us,kr}/q10/<코드>.json
        {"c":코드,"u":단위,"src":원천,"at":만든 날,"q":[{"p":"17.3Q","e":"2016-12","s":매출,"g":매출총이익,"sg":판관비,"o":영업이익,"n":순이익(지배주주)}, …]}
        오래된 것 → 최근. 없는 값은 null, 빠진 분기는 행이 없음(추정·보간 안 함). 분기 이름·단위는 각 나라 fs.json 과 같다.
        일본 행의 "x":1 = 회계 기준·연결 범위가 바뀐 두 누계의 차라 그 분기 값이 어긋날 수 있음(화면 주석용, 없어도 됨).
        미국에서 영업이익 항목이 없는 회사는 fs.json 처럼 세전이익을 넣고 맨 위에 "ob":1.

  일본  결산단신 XBRL(TDnet → 거래소 보관소). 매출·영업이익·순이익 = 요약(サマリー) 누계, 매출총이익·판관비 = 첨부 손익계산서 누계.
        분기 단독 = 누계 차. 누계 둘은 **같은 기준끼리만** 뺀다 —
          ① 이듬해 결산단신에 다시 실린 값(소급 반영)끼리 → ② 그해 결산단신끼리 → ③ 둘 다 안 되면 섞어서("x":1).
          중단사업·회계기준 변경으로 두 누계의 기준이 달라진 것이 전년 비교 칸에서 드러나면 다른 짝을 쓴다. 첨부에 3개월치가 실려 있으면 그 값.
        정정 결산단신(XBRL 있는 것)은 처음 것을 덮는다. 연결이 있으면 연결만, 없으면 개별.
        zip 은 메모리에서 읽고 버리고, 손익 숫자만 tools/xbrl_cache/_q10/<코드>.json.gz 에 남긴다(깃 제외) → 다시 돌리면 새 결산단신만 받음.
  미국  SEC companyfacts(us-gaap) — build_us_sc.py 의 merge·snap 그대로, 분기 수만 40개로.
  한국  DART 재무정보 일괄다운로드(opendart.fss.or.kr, 로그인·키 없음)의 분기별 손익계산서 zip — 계산은 tools/kr_q10.py.
        원본은 tools/xbrl_cache/_dart/, 뽑은 줄은 tools/xbrl_cache/_q10/_dart/ (둘 다 깃 제외). 전 종목이 한 파일이라 회사별이 아니라 통째로 다시 만든다.
        매출 = Revenue, 영업이익 = OperatingIncomeLoss, 순이익 = 지배기업 소유주 귀속(없으면 당기순이익). 자기 항목코드를 쓴 회사는 줄 이름으로 보충.
        최근 보고서가 연결이면 연결만, 아니면 별도만(섞지 않음). 1~3분기 = 3개월 칸, 4분기 = 연간 − 3분기 누적(같은 기준끼리).
        이듬해 보고서의 전기 칸(고친 값)을 먼저 쓰고, 네 분기 합이 연간과 맞는 짝을 고른다. 기준이 섞였거나 5% 넘게 다시 쓰인 분기는 "x":1.
        화면 분기(sc/fs.json, 없으면 all/co 의 네이버 분기)와 대조해 까닭 없이 어긋나면 그 회사는 뺀다. 매출 정의가 다른 곳(금융·지주)은 매출만 null.
        원화가 아닌 회사·6개월 결산 리츠는 못 만듦. 은행·보험·증권은 DART 가 2023년 3분기부터 줘서 분기가 짧다.

  python -X utf8 tools/build_q10.py jp [코드 …]     없는 파일만 만듦(이어받기). 코드를 주면 그 회사는 다시. 대상 = fs.json → co → small/co
  python -X utf8 tools/build_q10.py us [티커 …]     --all 이면 있는 것도 다시
  python -X utf8 tools/build_q10.py kr [코드 …]     새로 나온 zip 만 받고 전 종목 다시(3~4분). --rebuild 면 안 받고 계산만
  python -X utf8 tools/build_q10.py --fresh         새 결산이 나온 회사만 갱신(일본·미국). 바뀐 게 없으면 파일을 안 건드림
        묶음(30곳)마다 docs/data/{나라}/q10/index.json(코드 → 마지막 분기)도 다시 씀
  python -X utf8 tools/build_q10.py check           fs.json 과 대조 + 통계
  --rebuild  받지 않고 남겨 둔 숫자로 다시 계산만(일본)
"""
import gzip
import http.client
import io
import json
import os
import re
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "docs", "data")
KEEP = os.path.join(ROOT, "tools", "xbrl_cache", "_q10")
LOG = os.path.join(ROOT, "tools", "q10_log.txt")
KST = timezone(timedelta(hours=9))
NQ = 40
SINCE = "2016-11-01"          # 거래소 보관소가 약 10년치만 준다(2016-11 이전 zip 은 없음)


def load(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def log(*a):
    s = datetime.now(KST).strftime("%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(s + "\n")


def path(mk, code):
    return os.path.join(DATA, mk, "q10", code + ".json")


def write(mk, code, unit, src, rows, **more):
    """분기 내용이 그대로면 안 건드림 → 바뀌었으면 True"""
    p = path(mk, code)
    old = load(p, {}) or {}
    if old.get("q") == rows and old.get("src") == src:
        return False
    os.makedirs(os.path.dirname(p), exist_ok=True)
    o = {"c": code, "u": unit, "src": src, "at": datetime.now(KST).strftime("%Y-%m-%d"), **more, "q": rows}
    with open(p + ".part", "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(p + ".part", p)
    return True


def index(mk, codes=None):
    """q10/index.json — {"at":날짜, "items":{코드: 마지막 분기}} 화면이 이걸 보고 파일이 있는 회사만 부름. codes 를 주면 그 회사만 고침"""
    d, p = os.path.join(DATA, mk, "q10"), path(mk, "index")
    if not os.path.isdir(d):
        return
    old = load(p, {}) or {}
    it = dict(old.get("items") or {}) if codes is not None else {}
    for c in codes if codes is not None else [f[:-5] for f in os.listdir(d) if f.endswith(".json") and f != "index.json"]:
        q = (load(path(mk, c), {}) or {}).get("q")
        if q:
            it[c] = q[-1]["p"]
        else:
            it.pop(c, None)
    it = dict(sorted(it.items()))
    if it == old.get("items"):
        return
    with open(p + ".part", "w", encoding="utf-8") as f:
        json.dump({"at": datetime.now(KST).strftime("%Y-%m-%d"), "items": it}, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(p + ".part", p)


# ==================== 일본 ====================
LIST = "https://webapi.yanoshin.jp/webapi/tdnet/list/{code}.json?limit=3000"
ZIPS = ["https://www2.jpx.co.jp/disc/{code}0/0812{rest}.zip", "https://www.release.tdnet.info/inbs/0812{rest}.zip"]


CONN = {}        # 프로세스마다 서버별 연결 하나를 이어 씀


class Down(Exception):
    """서버가 답하지 않음 — 그 회사는 만들지 않고 다음에 다시"""


def get(url, tries=5):
    """받기 — 404·403 은 없는 것(None), 그 밖의 실패는 물러났다 다시, 끝내 안 되면 Down"""
    host, p = url.split("/", 3)[2:]
    for i in range(tries):
        try:
            c = CONN.get(host)
            if c is None:
                c = CONN[host] = http.client.HTTPSConnection(host, timeout=15)
            c.request("GET", "/" + p, headers={"User-Agent": "Mozilla/5.0"})
            r = c.getresponse()
            b = r.read()
            if r.status == 200:
                return b
            if r.status in (404, 403, 410):
                return None
        except Exception:
            pass
        c = CONN.pop(host, None)       # 끊긴 연결은 버리고 새로
        if c:
            c.close()
        time.sleep(2 * 2 ** i if i else 0.3)
    raise Down(url)


def jp_filings(code, official=False):
    """XBRL 이 붙은 결산단신 전부(정정 포함) [{doc, date, title}] 오래된 것부터"""
    raw = get(LIST.format(code=code))
    try:
        items = json.loads(raw or b"{}").get("items", [])
    except ValueError:
        raise Down("목록 " + code)
    out = {}
    for it in items:
        t = it.get("Tdnet", it) if isinstance(it, dict) else {}
        m = re.search(r"(\d{18})\.pdf", t.get("document_url", ""))
        if m and "決算短信" in t.get("title", "") and t.get("url_xbrl") and t.get("pubdate", "") >= SINCE:
            out[m.group(1)] = {"doc": m.group(1), "date": t["pubdate"][:16], "title": t["title"]}
    if official:                       # 발표 직후 1주 — 중계 목록이 늦어 공식 목록을 같이 봄(build_xlsx)
        import build_xlsx as bx
        for f in bx.official(code):
            out.setdefault(f["doc"], dict(f, date=f["date"] + " 23:59"))
    return sorted(out.values(), key=lambda f: (f["date"], f["doc"]))


CTX = re.compile(r"<xbrli:context\b[^>]*?\bid=\"([^\"]+)\"[^>]*>(.*?)</xbrli:context>", re.S)
FACT = re.compile(r"<ix:nonfraction\b([^>]*?)(?:/>|>(.*?)</ix:nonfraction>)", re.S | re.I)
ATTR = re.compile(r"([\w:]+)\s*=\s*\"([^\"]*)\"")
PLF = re.compile(r"/\d{7}-[a-z]([a-z])(pl|pc|ci)\d+-.*-ixbrl\.htm$")
SUM = re.compile(r"Sales|Revenue|OperatingIncome|OperatingProfit|NetIncome|^Profit|OrdinaryIncome")


def contexts(s):
    out = {}
    for i, b in CTX.findall(s):
        a, e = re.search(r"startDate>\s*([\d-]{10})", b), re.search(r"endDate>\s*([\d-]{10})", b)
        if a and e:
            out[i] = (a.group(1), e.group(1), [m.split(":")[-1].strip() for m in re.findall(r"<xbrldi:explicitMember\b[^>]*>([^<]*)<", b)])
    return out


def facts(s):
    for at, txt in FACT.findall(s):
        a = {k.lower(): v for k, v in ATTR.findall(at)}
        if a.get("xsi:nil") == "true":
            continue
        t = re.sub(r"<[^>]*>", "", txt or "").strip()
        num = re.sub(r"[^\d.]", "", t)
        if "zero" in a.get("format", "") or t in ("－", "-", "―", "—", "‐"):
            v = 0.0
        elif num and num != ".":
            try:
                v = float(num) * 10 ** int(a.get("scale") or 0)
            except ValueError:
                continue
        else:
            continue
        yield a.get("name", "").split(":")[-1], a.get("contextref", ""), (-v if a.get("sign") == "-" else v), a.get("unitref", "")


def read_zip(b):
    """결산단신 zip → {"cur":[시작,끝], "pri":[시작,끝], "con":연결 1/개별 0, "S":{요약 항목:[이번 누계, 전년 누계]}, "A":{첨부 손익 항목:[…]}, "Q":{첨부에 3개월치를 따로 실은 항목:[…]}}"""
    z = zipfile.ZipFile(io.BytesIO(b))
    names = [n for n in z.namelist() if n.endswith("ixbrl.htm")]
    text = lambda n: z.read(n).decode("utf-8", "ignore")
    o = {"cur": None, "pri": None, "con": None, "S": {}, "A": {}, "Q": {}}
    sm = next((n for n in names if "/Summary/" in n), None)
    if sm:
        s = text(sm)
        cx = contexts(s)
        got = {}
        for nm, c, v, u in facts(s):
            if c not in cx or nm.startswith("ChangeIn") or not SUM.search(nm) or "PerShare" in nm or u.upper() == "PURE" or "RatioOf" in nm or "ToNetSales" in nm:
                continue
            a, e, mem = cx[c]
            if "ResultMember" not in mem or not c.startswith(("Current", "Prior")) or len(mem) > 2:
                continue
            con = 0 if "NonConsolidatedMember" in mem else 1
            k = 0 if c.startswith("Current") else 1
            got.setdefault(con, {}).setdefault(nm, [None, None])
            if got[con][nm][k] is None:
                got[con][nm][k] = v
            got[con].setdefault("_p", [None, None])[k] = [a, e]
        if got:
            con = 1 if 1 in got and got[1]["_p"][0] else 0 if 0 in got else 1
            o["con"] = con
            o["cur"], o["pri"] = got[con].pop("_p")
            o["S"] = got[con]
    pls = [(PLF.search(n), n) for n in names]
    pls = [(m.group(1), m.group(2), n) for m, n in pls if m]
    if o["con"] is None and pls:
        o["con"] = 1 if any(c == "c" for c, _, _ in pls) else 0
    pls = [(k, n) for c, k, n in pls if (c == "c") == bool(o["con"])]
    allc = None
    for kind, n in sorted(pls, key=lambda x: (x[0] == "ci", x[1])):
        s = text(n)
        cx, fl = contexts(s), list(facts(s))
        if any(c not in cx for _, c, _, _ in fl):
            if allc is None:
                allc = {}
                for m in names:
                    if "/Attachment/" in m:
                        allc.update(contexts(text(m)))
            cx = {**allc, **cx}
        if o["cur"] is None:           # 요약이 없는 정정본 — 가장 긴 이번 기간
            pp = sorted({cx[c][:2] for _, c, _, _ in fl if c in cx and not [x for x in cx[c][2] if x != "NonConsolidatedMember"]}, key=lambda x: (x[1], -int(x[0].replace("-", ""))), reverse=True)
            if pp:
                o["cur"] = list(pp[0])
                o["pri"] = next((list(x) for x in pp if x[1][:4] == str(int(pp[0][1][:4]) - 1) and x[0][5:] == pp[0][0][5:]), None)
        for nm, c, v, _ in fl:
            if c not in cx or [x for x in cx[c][2] if x != "NonConsolidatedMember"]:
                continue
            k, D = next((i for i, w in enumerate((o["cur"], o["pri"])) if w and list(cx[c][:2]) == list(w)), None), o["A"]
            if k is None:              # 누계와 같은 날 끝나는 3개월치(IFRS·미국 기준 회사가 자주 실음)
                k, D = next((i for i, w in enumerate((o["cur"], o["pri"])) if w and cx[c][1] == w[1] and ym(w[1], True) - ym(cx[c][0]) == 2), None), o["Q"]
            if k is not None:
                x = D.setdefault(nm, [None, None])
                if x[k] is None:
                    x[k] = v
    return o


def jp_keep(code):
    try:
        return json.loads(gzip.open(os.path.join(KEEP, code + ".json.gz"), "rb").read())
    except (OSError, ValueError, EOFError):
        return {}


def jp_facts(code, official=False):
    """남겨 둔 숫자 + 새 결산단신 → [{date, title, cur, pri, con, S, A}] 오래된 것부터"""
    K = jp_keep(code)
    n = 0
    fl = jp_filings(code, official)
    for f in fl:
        d = f["doc"]
        if d in K:
            continue
        b, local = None, os.path.join(ROOT, "tools", "xbrl_cache", code, d + ".zip")
        if os.path.exists(local):
            b = open(local, "rb").read()
        if not b or b[:2] != b"PK":
            us = [u.format(code=code, rest=d[4:]) for u in ZIPS]
            old = f["date"][:10] < (datetime.now(KST) - timedelta(days=28)).strftime("%Y-%m-%d")
            for u in us[:1] if old else us[::-1]:
                b = get(u)
                if b and b[:2] == b"PK":
                    break
        x = {}
        if b and b[:2] == b"PK":
            try:
                x = read_zip(b)
            except zipfile.BadZipFile:
                x = {}
        elif f["date"][:10] >= (datetime.now(KST) - timedelta(days=28)).strftime("%Y-%m-%d"):
            continue                   # 막 나온 것 — 아직 안 올라왔으면 다음에 다시(없음으로 적지 않음)
        K[d] = dict(x, date=f["date"], title=f["title"])
        n += 1
    if n:
        os.makedirs(KEEP, exist_ok=True)
        with gzip.open(os.path.join(KEEP, code + ".json.gz"), "wb") as g:
            g.write(json.dumps(K, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return K


OP = [r"^OperatingIncome(IFRS|US)?$", r"^OperatingProfit(IFRS|US)?$", r"^OperatingProfitLoss(IFRS|US)?$", r"^OperatingIncomeLoss(IFRS|US)?$"]
NI = [r"^ProfitAttributableToOwnersOfParent(IFRS|US)?$", r"^ProfitLossAttributableToOwnersOfParent(IFRS|US)?$",
      r"^NetIncomeAttributableTo.*US$", r"^NetIncome(US|IFRS)?$", r"^ProfitLoss$"]
REV_A = ["NetSales", "RevenueIFRS", "NetSalesIFRS", "Revenue2IFRS", "SalesRevenueIFRS", "OperatingRevenueIFRS", "OperatingRevenue1", "OperatingRevenue2", "Revenue", "Revenues",
         "OperatingRevenuesSE", "NetSalesOfCompletedConstructionContracts", "OrdinaryIncomeBNK", "OperatingIncomeINS"]
GP = ["GrossProfit", "GrossProfitIFRS", "GrossProfitNetGP", "OperatingGrossProfit", "OperatingGrossProfitNetGP", "GrossProfitOnCompletedConstructionContracts"]
SGA = ["SellingGeneralAndAdministrativeExpenses", "SellingGeneralAndAdministrativeExpensesIFRS", "TotalSellingGeneralAndAdministrativeExpenses"]


def values(x):
    """한 결산단신 → [이번 누계, 전년 누계], 각각 {s,g,sg,o,n, _q:{공시된 3개월치}, _a:매출이 요약에 없어 첨부에서 읽음}"""
    S, A, Q = x.get("S") or {}, x.get("A") or {}, x.get("Q") or {}
    rx = lambda D, ps, k: next((D[n][k] for p in ps for n in D if re.search(p, n) and D[n][k] is not None), None)
    nm = lambda D, ns, k: next((D[n][k] for n in ns if n in D and D[n][k] is not None), None)
    out = []
    rev = [n for n in S if re.search(r"Sales|Revenue", n) and "Income" not in n]      # 요약의 첫 줄이 그 회사의 매출
    for k in (0, 1):
        o = {"s": next((S[n][k] for n in rev if S[n][k] is not None), None), "o": rx(S, OP, k), "n": rx(S, NI, k),
             "g": nm(A, GP, k), "sg": nm(A, SGA, k)}
        if o["s"] is None:
            o["s"] = nm(A, REV_A, k)
            o["_a"] = 1
        if o["o"] is None:
            o["o"] = rx(A, OP, k)
        if o["n"] is None:
            o["n"] = rx(A, NI[:2] if x.get("con") else NI, k)
        # 3개월치 — 누계가 요약과 같은(백만엔 안) 첨부 줄을 찾아 그 줄의 3개월 값을 씀
        o["_q"] = {"g": nm(Q, GP, k), "sg": nm(Q, SGA, k)}
        for i, pat in (("s", r"Sales|Revenue"), ("o", r"^Operating(Income|Profit)"), ("n", r"Owners|^ProfitLoss|^NetIncome")):
            o["_q"][i] = next((Q[n][k] for n in Q if o[i] is not None and Q[n][k] is not None and re.search(pat, n)
                               and (A.get(n) or [None, None])[k] is not None and abs(A[n][k] - o[i]) <= 1.5e6), None)
        for d in (o, o["_q"]):         # 판관비를 음수로 적는 IFRS 결산단신이 있음(미쓰비시상사 2Q)
            d["sg"] = abs(d["sg"]) if d["sg"] is not None else None
        o["_y"] = not re.search(r"四半期|中間", x.get("title", ""))
        out.append(o)
    return out


def ym(s, end=False):
    """날짜 → 달 번호. 21일 시작(2/21~)은 다음 달 시작, 월초·중순 끝(~2/20 은 그달)은 그달로"""
    y, m, d = int(s[:4]), int(s[5:7]), int(s[8:10])
    i = y * 12 + m - 1
    if end:
        return i - 1 if d < 10 else i
    return i + 1 if d >= 15 else i


def gaap(x):
    """그 결산단신의 회계기준 — I(IFRS) · U(미국) · J(일본)"""
    t = "".join(x.get("S") or {}) + " " + x.get("title", "")
    return "I" if re.search(r"IFRS|ＩＦＲＳ|国際", t) else "U" if re.search(r"US\b|米国", " ".join(x.get("S") or {}) + " " + x.get("title", "")) else "J"


def jp_rows(K, info=None):
    info = info if info is not None else {}
    V = {}                            # (연결, 시작달, 개월) → {"OJ": 그해 값, "RJ": 이듬해 다시 실린 값, …} 뒷글자 = 회계기준(다른 기준끼리는 안 뺌)
    for x in sorted(K.values(), key=lambda x: x["date"]):
        if not x.get("cur"):
            continue
        cp, ga = values(x), gaap(x)
        for k, w in ((0, x["cur"]), (1, x.get("pri"))):
            if not w or all(cp[k][i] is None for i in "son"):
                continue
            a, n = ym(w[0]), ym(w[1], True) - ym(w[0]) + 1
            c = V.setdefault((x["con"], a, n), {})
            old, new = c.get("OR"[k] + ga) or {}, cp[k]
            m = {i: new[i] if new[i] is not None else old.get(i) for i in ("s", "g", "sg", "o", "n")}   # 정정본이 나중 → 덮음
            if new.get("_a") and old.get("s") is not None:
                m["s"] = old["s"]      # 요약 없는 정정본의 첨부 매출은 항목이 다를 수 있음(세븐&아이: 매출 vs 영업수익)
            if m["o"] and m["o"] > 0 and m["g"] is not None and m["sg"] and m["g"] < m["sg"] and abs(m["g"] - m["sg"] + m["o"]) <= 0.005 * m["o"]:
                m["o"] = -m["o"]        # 공시 XBRL 에 손실 부호가 빠짐(테라드론 26년 1월 결산 정정본) — 매출총이익 − 판관비로 확인
            m["_q"] = {i: v if v is not None else (old.get("_q") or {}).get(i) for i, v in new["_q"].items()}
            m["_y"] = new["_y"]
            c["OR"[k] + ga] = m

    def moved(con, a, n):
        """a 해의 n개월·n-3개월 매출이 이듬해 비교 칸에서 다시 쓰였나 → (n 바뀜, n-3 바뀜, 비율 차)"""
        p, q = V.get((con, a, n)) or {}, V.get((con, a, n - 3)) or {}
        try:
            g = lambda c, b: next(c[b + z]["s"] for z in "IUJ" if b + z in c)
            x, y = g(p, "R") / g(p, "O"), g(q, "R") / g(q, "O")
        except (KeyError, TypeError, ZeroDivisionError, StopIteration):
            return False, False, 0.0
        return abs(x - 1) > 0.003, abs(y - 1) > 0.003, abs(x - y)

    rows = {}
    for (con, a, n), c in V.items():
        if n not in (3, 6, 9, 12):
            continue
        prv = V.get((con, a, n - 3)) or {} if n > 3 else {}
        cand = []                      # (기준, 매출 어긋남 비율, 분기 단독 값)
        def alone(x, y):
            q = x["_q"]
            return {i: x[i] if n == 3 else q[i] if q.get(i) is not None else x[i] - y[i] if y and x[i] is not None and y[i] is not None else None
                    for i in ("s", "g", "sg", "o", "n")}
        for b in ("RI", "RU", "RJ", "OI", "OU", "OJ"):
            if b not in c or (n > 3 and b not in prv and c[b]["_q"].get("s") is None):
                continue
            v, err = alone(c[b], prv.get(b)), 0.0
            if n > 3 and c[b]["_q"].get("s") is None:      # 3개월치가 실려 있으면 기준 걱정 없음
                # 한쪽 누계만 다시 쓰였으면 그 사이에 기준이 바뀐 것: 뒤(n)만 바뀜 → R 짝이 어긋남, 앞(n-3)만 바뀜 → O 짝이 어긋남
                m1, m0, j = moved(con, a, n)
                if (b[0] == "R" and m1 and not m0) or (b[0] == "O" and m0 and not m1):
                    err = j
                if b[0] == "O":        # 이듬해 값이 아직 없으면 그해 결산단신의 전년 비교 칸으로 같은 것을 봄
                    m1, m0, k = moved(con, a - 12, n)
                    if m1 != m0:
                        err = max(err, k)
                err = abs(err * prv[b]["s"] / v["s"]) if v["s"] and prv[b]["s"] else err
            cand.append((b, err, v))
        if not cand and prv:           # 기준이 같은 짝이 없음(결산단신이 빠진 해) — 있는 것끼리
            z = next(((b1 + g, b0 + g) for g in "IUJ" for b1, b0 in ("OR", "RO") if b1 + g in c and b0 + g in prv), None)
            if z:
                cand.append(("M", 9.0, alone(c[z[0]], prv[z[1]])))
        if not cand:
            continue
        good = [x for x in cand if x[1] <= 0.05] or sorted(cand, key=lambda x: x[1])[:1]
        r = {i: next((v[i] for _, _, v in good if v[i] is not None), None) for i in ("s", "g", "sg", "o", "n")}
        r["_alt"] = [(v["g"], v["sg"]) for _, _, v in cand if v["g"] is not None]
        r["_y3"] = n == 3 and any(x["_y"] for x in c.values())
        if good[0][1] > 0.05:          # 기준이 바뀐 두 누계의 차 — 다른 짝이 없으면 쓰되 표시("x":1)
            r["x"] = 1
            info.setdefault("mix", []).append(f"{(a + n - 1) // 12}-{(a + n - 1) % 12 + 1:02d}")
        if r["s"] is not None and r["s"] <= 0:      # 누계가 줄어듦 = 기준이 다른 두 누계
            info.setdefault("neg", []).append(f"{(a + n - 1) // 12}-{(a + n - 1) % 12 + 1:02d}")
            r["s"] = None
        if all(r[i] is None for i in "son"):
            continue
        e = a + n - 1
        fy = (a + 11) // 12
        rows.setdefault(e, []).append((con, a, dict(p=f"{fy % 100:02d}.{n // 3}Q", e=f"{e // 12}-{e % 12 + 1:02d}", **r)))
    out = []
    for e in sorted(rows):
        out.append(max(rows[e], key=lambda x: (x[0], x[1]))[2])   # 연결 우선, 결산기 바뀐 해는 새 결산기
    # 통기 결산단신인데 기간이 3개월로 적힌 것 — 결산기 변경이면 맞지만, 12개월 값을 3개월로 잘못 적은 회사도 있음(3914)
    for r in [r for r in out if r["_y3"] and r["s"]]:
        i = out.index(r)
        near = sorted(x["s"] for x in out[max(0, i - 4):i + 5] if x["s"] and x is not r)
        if near and r["s"] > 2 * near[len(near) // 2]:
            out.remove(r)
    out = out[-NQ:]
    # 매출총이익 − 판관비 = 영업이익이 늘 맞는 회사에서 안 맞는 분기 = 줄을 잘못 읽었거나 분류가 바뀐 것 → 다른 짝, 없으면 판관비 null
    fit = lambda g, sg, o: abs(g - sg - o) <= max(5e6, abs(g) * 0.02)
    full = [r for r in out if None not in (r["g"], r["sg"], r["o"])]
    strict = full and sum(fit(r["g"], r["sg"], r["o"]) for r in full) >= 0.7 * len(full)
    for r in out:
        big = lambda g: r["s"] is not None and g is not None and g > r["s"] * 1.001
        bad = big(r["g"]) or (strict and r in full and not fit(r["g"], r["sg"], r["o"]))
        if bad:
            a = next((a for a in r["_alt"] if not big(a[0]) and a[1] is not None and r["o"] is not None and fit(a[0], a[1], r["o"])), None)
            r["g"], r["sg"] = a or (None if big(r["g"]) else r["g"], None)
        elif r["sg"] is not None and r["sg"] < 0:
            r["sg"] = None
    # 10년 안에서 연결 ↔ 개별이 바뀐 회사는 그대로 둔다(그때 공시한 기준)
    f = lambda v: None if v is None else (round(v / 1e8, 2) if abs(v) < 1e9 else round(v / 1e8, 1)) + 0.0
    return [{"p": r["p"], "e": r["e"], **{i: f(r[i]) for i in ("s", "g", "sg", "o", "n")}, **({"x": 1} if r.get("x") else {})} for r in out]


def jp_one(a):
    code, mode = a
    try:
        K = jp_keep(code) if mode == "rebuild" else jp_facts(code, official=mode == "fresh")
        info = {}
        rows = jp_rows(K, info)
        if not rows:
            return code, 0, False, "분기 자료 없음(결산단신 %d건)" % len(K)
        return code, len(rows), write("jp", code, "억엔", "결산단신 XBRL", rows), json.dumps(info) if info else ""
    except Down as e:
        return code, -1, False, "못 받음 " + str(e)[:80]
    except Exception as e:
        return code, -1, False, "오류 " + repr(e)[:160]


def jp_targets():
    fs = [c for c in load(os.path.join(DATA, "jp", "fs.json"), {}) if not c.startswith("_")]
    ls = lambda *p: sorted(f[:-5] for f in os.listdir(os.path.join(DATA, *p)) if f.endswith(".json") and not f.startswith("_"))
    out, seen = [], set()
    for c in fs + ls("jp", "co") + ls("jp", "small", "co"):
        if c not in seen and re.fullmatch(r"[0-9A-Z]{4}", c):
            seen.add(c)
            out.append(c)
    return out


def run(name, fn, jobs, pool):
    """묶음으로 돌리며 진행을 q10_log.txt 에 남김"""
    t0, ok, bad, chg, streak, now = time.time(), 0, [], 0, 0, []
    with pool as ex:
        for i, (code, n, ch, msg) in enumerate(ex.map(fn, jobs), 1):
            now.append(code)
            chg += bool(ch)
            if n > 0:
                ok += 1
            else:
                bad.append([code, msg])
            streak = streak + 1 if n < 0 else 0
            if i % 30 == 0 or i == len(jobs):
                index(name, now)
                log(f"{name} {i}/{len(jobs)} · 만듦 {ok} · 바뀜 {chg} · 못 함 {len(bad)} · {round((time.time() - t0) / 60, 1)}분", " ".join(x[0] for x in bad if x[0] in now))
                now = []
            if streak >= 40:           # 서버가 막음 — 여기서 멈추고 다음에 이어받기
                log(name, "서버가 계속 답하지 않아 멈춤 — 다시 돌리면 이어감")
                ex.shutdown(wait=False, cancel_futures=True)
                break
    index(name)
    miss = load(os.path.join(KEEP, "_miss.json"), {}) or {}
    m = miss.setdefault(name, {})
    for j in jobs:
        m.pop(j[0] if isinstance(j, (tuple, list)) else j, None)
    m.update({c: s for c, s in bad})
    os.makedirs(KEEP, exist_ok=True)
    json.dump(miss, open(os.path.join(KEEP, "_miss.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return chg


def jp(codes, mode=""):
    if not codes:
        miss = (load(os.path.join(KEEP, "_miss.json"), {}) or {}).get("jp", {})
        codes = [c for c in jp_targets() if mode == "rebuild" or (not os.path.exists(path("jp", c)) and not miss.get(c, "").startswith("분기 자료 없음"))]
    if mode == "rebuild":
        codes = [c for c in codes if os.path.exists(os.path.join(KEEP, c + ".json.gz"))]
    return run("jp", jp_one, [(c, mode) for c in codes], ProcessPoolExecutor(6 if mode == "rebuild" else 3))


# ==================== 미국 ====================
US_OLD = {"XOM": [34088]}      # 지주사 전환 등으로 SEC 등록번호가 바뀐 회사의 옛 번호
BANK_REV = ["RevenuesNetOfInterestExpense"]
MORE_REV = ["RegulatedAndUnregulatedOperatingRevenue", "RealEstateRevenueNet", "OperatingLeasesIncomeStatementLeaseRevenue", "OperatingLeaseLeaseIncome",
            "ElectricUtilityRevenue", "HealthCareOrganizationRevenue", "OilAndGasRevenue", "RevenueMineralSales"]


def us_quarters(facts):
    """us_screen.quarters 와 같되 4분기 = 연간 − 9개월을 **같은 기준끼리** 뺀다.
    (원래 것은 둘 다 가장 나중 공시값 → 몇 해 뒤 다시 쓴 연간 값에서 옛 9개월을 빼 델 2020년 판관비 같은 이상값이 나왔음)"""
    D = lambda x: date.fromisoformat(x)
    q, fy, nine, six = {}, {}, {}, {}
    for s, e, v, fl in sorted(facts or [], key=lambda x: x[3]):
        n = (D(e) - D(s)).days
        if 80 <= n <= 100:
            q[e] = v
        elif 350 <= n <= 380:
            fy.setdefault((s, e), []).append((fl, v))
        elif 260 <= n <= 285:
            nine.setdefault((s, e), []).append((fl, v))
        elif 170 <= n <= 190:
            six.setdefault((s, e), []).append((fl, v))
    for (s, e), L in fy.items():       # 3개월 칸에 연간 값을 잘못 적은 것(TSCO·HSIC·VTRS)
        if e in q and q[e] and any(abs(q[e] - v) <= abs(v) * 0.001 for _, v in L) and any(ss == s and abs(N[-1][1] - q[e]) > abs(q[e]) * 0.05 for (ss, _), N in nine.items()):
            del q[e]
    near = lambda a, b, n: abs((D(b) - D(a)).days - n) <= 8
    for (s, e), L in six.items():      # 3개월 칸이 빠진 분기 — 같은 해 누계에서(6개월 − 1분기, 9개월 − 6개월)
        q1 = next((x for x in q if near(s, x, 91)), None)
        if e not in q and q1:
            q[e] = L[0][1] - q[q1]
    for (s, e), L in nine.items():
        h = next((k for k in six if k[0] == s and near(k[1], e, 91)), None)
        if e not in q and h:
            q[e] = L[0][1] - six[h][0][1]
        q1, q2 = next((x for x in q if near(s, x, 91)), None), next((x for x in q if near(s, x, 182)), None)
        if q1 and not q2 and not h and e in q and near(q1, e, 182):          # 2분기 보고서가 SEC 자료에 없는 회사(다우)
            q[(D(q1) + (D(e) - D(q1)) / 2).isoformat()] = L[0][1] - q[q1] - q[e]
    late = lambda L, e: next((v for fl, v in reversed(L) if fl and 300 <= (D(fl) - D(e)).days <= 480), None)     # 이듬해 보고서에 다시 실린 값
    for (s, e), L in sorted(fy.items()):
        if e in q:
            continue
        m = next(((ee, N) for (ss, ee), N in nine.items() if ss == s and 80 <= (D(e) - D(ee)).days <= 100), None)
        if m:
            o1, o0, r1, r0 = L[0][1], m[1][0][1], late(L, e), late(m[1], m[0])
            # 둘 다 다시 실렸으면 그 짝(9개월만 바뀌었으면 연간은 이미 새 기준). 연간만 바뀌었으면 그해 짝
            chg = lambda r, o: abs(r - o) > abs(o) * 0.003
            q[e] = r1 - r0 if r1 is not None and r0 is not None and not (chg(r1, o1) and not chg(r0, o0)) else o1 - o0
            continue
        three = [vv for ee, vv in q.items() if s < ee < e]
        if len(three) == 3:
            q[e] = L[0][1] - sum(three)
    return q


PART = ("SalesRevenueGoodsNet", "SalesRevenueServicesNet")      # 총매출이 아니라 제품·서비스 한쪽만일 수 있는 태그


# 「고객 계약 매출」 태그가 총매출의 일부뿐인 회사(같은 보고서의 총매출 Revenues 가 5% 넘게 큼) — 총매출 태그를 본으로.
# 유니언퍼시픽은 화물 매출만, 아이언마운틴은 서비스 매출만, 인터랙티브브로커스는 수수료만 들어 있었고 팩트셋은 단위가 틀린 태그였다(2026-12-28 SEC 원자료로 확인)
TOTAL = {"APLD", "BH", "CREX", "EQPT", "FDS", "IREN", "IRM", "MSGE", "RITM", "RJET", "SRE", "TLN", "UNP", "VICR", "VNOM", "WULF"}


# 「고객 계약 매출」이 수수료·관리비뿐인 금융회사와 임대 리츠 — 순이익이 매출보다 크게 나오던 곳(2026-12-28). FEE 는 순영업수익, RENT 는 임대 매출을 쓴다
FEE = {"AXP", "HBAN", "IBKR", "MTB", "NTRS"}
RENT = {"CPT"}


def us_rev(d, tk=""):
    """US.merge(REV_TAGS) 와 같되, 빈 분기를 제품·서비스 매출 태그로 채우게 됐는데 총매출 태그에도 값이 있으면 본 태그의 가까운 분기들과 크기가 맞는 쪽으로
    — 넷앱은 2017년 1·4월 분기에, 핼리버튼·티모바일 등은 2016년 4분기에 제품 매출만 총매출로 들어가 있었음(2026-12-28).
    코카콜라처럼 제품 매출 태그가 곧 총매출인 회사는 그대로다"""
    import build_us_sc as US
    qs = [(t, us_quarters(US.facts_of(d, t))) for t in US.REV_TAGS]
    qs = sorted([x for x in qs if x[1]], key=lambda x: (max(x[1]), len(x[1])), reverse=True)
    if not qs:
        return {}
    if tk in TOTAL:
        qs.sort(key=lambda x: x[0] != "Revenues")
        reg = us_quarters(US.facts_of(d, "RegulatedAndUnregulatedOperatingRevenue"))      # 셈프라 — 2025년부터 총매출을 이 태그로 적는다
        if reg and max(reg) >= max(max(q) for _, q in qs):
            qs.insert(0, ("RegulatedAndUnregulatedOperatingRevenue", reg))
    day = lambda e: date.fromisoformat(e).toordinal()
    base = [(day(e), v) for e, v in qs[0][1].items() if v and v > 0]
    out, have = dict(qs[0][1]), {day(e) for e in qs[0][1]}

    def fit(q):      # 본 태그와 겹치는 분기에서 얼마나 다른가(중간값). 겹치는 분기가 없으면 None
        r = sorted(abs(v / b - 1) for e, v in q.items() for k, b in base if abs(day(e) - k) <= 10 and v)
        return r[len(r) // 2] if r else None
    for n, (t, q) in enumerate(qs[1:], 1):
        for e, v in q.items():
            k = day(e)
            if any(abs(k - h) <= 10 for h in have):
                continue
            if t in PART and v and v > 0:
                alt = [(fit(q2), w) for t2, q2 in qs[n + 1:] if t2 not in PART for x, w in q2.items() if abs(day(x) - k) <= 10 and w and w > 0]
                near = sorted(base, key=lambda b: abs(b[0] - k))[:4]
                if alt and near:
                    m, alt = sorted(b[1] for b in near)[len(near) // 2], [(fit(q), v)] + alt
                    rest = [w for t2, q2 in qs if t2 in PART and t2 != t for x, w in q2.items() if abs(day(x) - k) <= 10 and w]
                    both = [w for _, w in alt[1:] if any(abs(v + r - w) <= w * 0.01 for r in rest)]
                    if both:      # 제품 + 서비스 = 총매출이면 한쪽만 든 것이 확실하다
                        v = both[0]
                    elif all(f is not None for f, _ in alt) and max(f for f, _ in alt) > 0.005:      # 겹치는 분기가 있으면 그 분기에 본 태그와 더 같은 쪽
                        v = min(alt, key=lambda z: z[0])[1]
                    else:
                        v = min(alt, key=lambda z: max(z[1] / m, m / z[1]))[1]
            out[e] = v
            have.add(k)
    return out


# 매출원가 태그에 원가의 일부만 적던 때(이 달까지) — 센틴은 의료비를 뺀 서비스 원가만, 아이큐비아는 대신 낸 비용(매출에는 들어 있음)을 뺀 원가만
PARTCOST = {"CNC": "2021-12", "IQV": "2018-12"}
# 매출총이익 태그가 총매출이 아닌 일부 사업 것이라 비우는 회사와 첫 달 — 비글라리는 식당 원가만, 테라울프는 원가를 빼도 공시 매출총이익과 안 맞음
#   나이소스는 총매출과 같은 값을 매출총이익 태그에 적음
NOGROSS = {"BH": "0", "NI": "0", "WULF": "2024-07"}
# 매출원가 태그가 연료비·전력 구입비·원유 구입비·운송비 같은 일부 비용뿐인 전력·에너지 회사(손익계산서 줄 이름을 하나씩 확인, 2026-12-28) — 회사가
# 매출총이익을 따로 적은 분기만 남기고 비운다. 정유사 CVI·DK·VLO·MPC, 발전사 NRG, 유전 서비스·폐기물 회사는 운영비까지 든 총원가라 그대로 둔다
FUELCOST = {"ATO", "CHRD", "CNP", "COP", "CVX", "DINO", "DVN", "EQT", "HPK", "KMI", "KNTK", "LNG", "LNT", "MUR", "OKE", "OXY",
            "PEG", "PNW", "PSX", "REI", "SMC", "SO", "TRGP", "WEC", "WES"}


# 한 분기만 어긋난 곳 — 원문 값을 하나씩 확인해 적음(억달러, None = 비움)
#   필립모리스 16.4Q 매출은 소비세를 포함한 값 → 매출원가 24.99 + 매출총이익 44.72 = 소비세를 뺀 순매출. 크레인 22.4Q 는 옛 기준 9개월(15.49)에서
#   사업을 떼어 낸 새 기준 연간(17.77)을 뺀 값 → 2023년 연간 보고서의 옛 기준 연간 20.35 − 15.49, 원가 13.21 − 10.11
#   같은 분기의 매출은 옛 기준, 이익은 사업을 떼어 낸 뒤(또는 합병 뒤) 기준이던 곳 — 둘 다 실린 나중 보고서의 값으로: 펜테어·리비티·나이트스위프트·
#   어스트라나·로리에이트. 에퀴닉스 23.1Q·CCC 22.3Q 는 나중 보고서가 다른 분기 매출에 날짜를 잘못 붙인 것 → 원래 보고서 값
#   에이티앤티 17.1~17.3Q 는 2019년 연간 보고서가 2018년 분기 값에 2017년 날짜를 붙인 것 → 그 전 보고서 값(영업이익은 us_basis 가 맞춘다). 매출총이익은 단말기 원가만 뺀 값이라 뺀다
#   L3해리스 25.4Q 원가는 연간 값 · 스타벅스 19.3Q 는 원가 정의가 바뀜 · 시보 16.4Q 는 합병 전후 기준이 섞임 · 코드에너지 25.1Q 는 원가 일부만
ONEOFF = {("PM", "16.4Q"): {"s": 69.7}, ("CR", "22.4Q"): {"s": 4.86, "g": 1.75, "o": 0.486},
          ("PNR", "17.1Q"): {"s": 6.83, "g": 2.24, "sg": None, "o": 0.619, "n": 0.877},
          ("RVTY", "21.1Q"): {"s": 10.3, "g": 6.93, "sg": None, "o": 4.55}, ("RVTY", "21.2Q"): {"s": 9.11, "g": 5.74, "sg": None, "o": 3.08},
          ("KNX", "16.4Q"): {"s": 2.89, "o": 0.2247}, ("ASTH", "17.1Q"): {"s": 0.8534, "g": 0.2573, "o": 0.1568},
          ("LAUR", "19.1Q"): {"s": 2.12, "g": None, "o": -0.5486}, ("LAUR", "19.2Q"): {"s": 3.71, "g": None, "o": 0.5198},
          ("EQIX", "23.1Q"): {"s": 20.0, "g": 9.92, "o": 3.84}, ("CCC", "22.3Q"): {"s": 1.99, "g": 1.46, "o": 0.1705},
          ("T", "17.1Q"): {"s": 393.65, "n": 34.69}, ("T", "17.2Q"): {"s": 398.37, "n": 39.15}, ("T", "17.3Q"): {"s": 396.68, "g": None, "n": 30.29}, ("T", "18.3Q"): {"g": None},
          ("LHX", "25.4Q"): {"g": None}, ("SBUX", "19.3Q"): {"g": None}, ("CBOE", "16.4Q"): {"g": None}, ("CHRD", "25.1Q"): {"g": None}}


def us_cost(d, ends):
    """매출원가. 총원가 태그가 없고 제품 원가와 서비스 원가를 따로 적은 분기는 둘을 더한다
    — 핼리버튼은 제품 원가만 빠져 매출총이익률이 77~81% 로 나왔음(2026-12-28)"""
    import build_us_sc as US
    q = {t: {e: v for e, v in US.snap(us_quarters(US.facts_of(d, t)), ends).items() if v > 0} for t in US.COST_TAGS}
    out = US.snap(US.merge(US.COST_TAGS, d), ends)
    (a, b, g, s) = (q[t] for t in US.COST_TAGS)
    for e in ends:
        if e in g and e in s and e not in a and e not in b and abs(g[e] - s[e]) > g[e] * 0.001:      # 같은 값이면 한 원가를 두 태그로 적은 것
            out[e] = g[e] + s[e]
        elif e in out and out[e] <= 0:
            v = [x[e] for x in (a, b, g, s) if e in x]
            out.pop(e)
            if v:
                out[e] = v[0]
    return out


def us_cand(F, e):
    """분기 끝 e 의 값 후보 [(값, (보고서들, 기간들))] — 3개월치, 그리고 연간·누계에서 앞 누계를 뺀 것"""
    D, o = date.fromisoformat, []
    for a, b, v, fl in F:
        if abs((D(b) - D(e)).days) > 10:
            continue
        n = (D(b) - D(a)).days
        if 80 <= n <= 100:
            o.append((v, ((fl,), (n,))))
        elif n > 150:
            o += [(v - v2, ((fl, f2), (n, (D(b2) - D(a2)).days))) for a2, b2, v2, f2 in F if a2 == a and 80 <= (D(b) - D(b2)).days <= 102]
    return o


def us_match(rev, out, R, cand, name):
    """매출과 같은 보고서의 값인지 — out 의 값이 실린 보고서들의 매출이 지금 매출과 모두 3% 넘게 다르면, 지금 매출이 실린 보고서의 값으로 바꾸고 없으면 비운다.
    R(e) = 매출 후보, cand(e, 매출) = (지금 값이 나올 수 있는 후보, 바꿔 넣을 수 있는 후보), 후보는 [(값, 보고서)]."""
    pct = sorted(v / rev[e] for e, v in out.items() if rev.get(e))
    mid = pct[len(pct) // 2] if pct else 0
    for e in list(out):
        S, rc = rev.get(e), R(e)
        ok, al = {b for v, b in rc if S and abs(v - S) <= abs(S) * 0.006}, {}
        for v, b in rc:
            al.setdefault(b, []).append(v)
        if not ok:
            continue
        c, full = cand(e, S)
        hit = [b for v, b in c if abs(v - out[e]) <= max(abs(out[e]) * 0.006, 6e4)]
        if not hit or any(b in ok or b not in al for b in hit) or min(abs(v / S - 1) for b in hit for v in al[b]) <= 0.03:
            continue
        good = [(max(b[0]), v) for v, b in full if b in ok]      # 가장 나중 보고서, 그 안에서는 평소 비율에 가까운 쪽
        v = max(good, key=lambda x: (x[0], -abs(x[1] / S - mid)))[1] if good else None
        log(f"us {name} 기준 다름: {e} {out[e] / 1e6:.0f} → {'빈칸' if v is None else f'{v / 1e6:.0f}'}")
        if v is not None:
            out[e] = v
        else:
            del out[e]


def us_basis(d, rev, out, gross):
    """매출과 이익이 **같은 보고서 기준**인지 — 사업을 판 회사는 옛 분기 매출이 새 기준으로 다시 실리는데 원가·이익은 옛 기준만 남아
    엑스피오 24% · 하니웰 66% 같은 이익률이 나왔다(2026-12-28)"""
    import build_us_sc as US
    R = [f for t in dict.fromkeys(US.REV_TAGS + US.BANK_TAGS) for f in US.facts_of(d, t)]
    G = US.facts_of(d, "GrossProfit" if gross else "OperatingIncomeLoss")
    C = [US.facts_of(d, t) for t in US.COST_TAGS] if gross else []

    def cand(e, S):
        full = us_cand(G, e) + [(S - v, b) for F in C[:2] + (C[2:] if C and not (C[2] and C[3]) else []) for v, b in us_cand(F, e)]
        return full + [(S - v, b) for F in C[2:] for v, b in us_cand(F, e)], full
    us_match(rev, out, lambda e: us_cand(R, e), cand, "매출총이익" if gross else "영업이익")


US_SGA = (["SellingGeneralAndAdministrativeExpense"], ("SellingAndMarketingExpense", "GeneralAndAdministrativeExpense"))      # 판관비, 또는 판매비 + 일반관리비


def us_same(d, rev, out, tags, name, pair=None, year=False):
    """판관비·연구개발비 같은 비용도 매출과 같은 보고서 기준으로 — 델 20.1Q 매출은 VM웨어를 뗀 200.8 인데 판관비는 떼기 전 48.9 라
    매출총이익 47.1 보다 컸다(2026-12-28). year=True 면 연간 값"""
    import build_us_sc as US
    D = date.fromisoformat
    of = us_cand if not year else lambda F, e: [(v, ((fl,), (365,))) for a, b, v, fl in F if 350 <= (D(b) - D(a)).days <= 380 and abs((D(b) - D(e)).days) <= 10]
    R = [f for t in dict.fromkeys(US.REV_TAGS + US.BANK_TAGS) for f in US.facts_of(d, t)]
    F = [US.facts_of(d, t) for t in tags]
    P = [US.facts_of(d, t) for t in pair] if pair else []

    def cand(e, S):
        c = [x for f in F for x in of(f, e)]
        if P and all(P):
            c += [(v + w, b) for v, b in of(P[0], e) for w, x in of(P[1], e) if x == b]
        return c, c
    us_match(rev, out, lambda e: of(R, e), cand, name)


def us_outlier(rev, d, tags):
    """이웃 분기와 자릿수가 다른 매출 — **같은 태그** 안의 다른 공시 조합(다른 보고서의 3개월치, 연간 − 9개월)이 이웃과 맞으면 그것으로.
    맞는 조합이 없으면 실제 급변(코로나 등)으로 보고 그대로 두되, 3개월치로 공시된 적이 없는 값이면 뺀다. → {분기 끝: (연간 제출일, 9개월 제출일)}"""
    import build_us_sc as US
    D = date.fromisoformat
    done, es = {}, sorted(rev)
    for i, e in enumerate(es):
        nb = [rev[x] for x in es[max(0, i - 2):i] + es[i + 1:i + 3] if rev.get(x) and x not in done and abs((D(x) - D(e)).days) < 230]
        if len(nb) < 2:
            continue
        lo, hi, now = min(nb), max(nb), rev[e]
        if lo <= 0 or lo * 0.45 <= now <= hi * 2.2 or hi > lo * 2.5:
            continue
        mid, alt, direct = sorted(nb)[len(nb) // 2], [], False
        for t in tags:
            c, F = [], US.facts_of(d, t)
            for a, b, v, fl in F:
                if abs((D(b) - D(e)).days) > 10:
                    continue
                n = (D(b) - D(a)).days
                if 80 <= n <= 100:
                    c.append((v, None))
                    direct |= abs(v - now) <= abs(v) * 0.001
                if 350 <= n <= 380 or (80 <= n <= 100 and v == now):      # 3개월 칸에 적힌 연간 값(LHX)도 9개월을 뺀다
                    c += [(v - v2, (fl, f2)) for a2, b2, v2, f2 in F if v2 >= 0 and 260 <= (D(b2) - D(a2)).days <= 285 and 80 <= (D(b) - D(b2)).days <= 100]
            if any(abs(v - now) <= abs(now) * 0.001 for v, _ in c):       # 지금 값이 나온 태그만
                alt += [x for x in c if lo * 0.6 <= x[0] <= hi * 1.6]
        if alt:
            v, done[e] = min(alt, key=lambda x: abs(x[0] - mid))
            log(f"us 매출 다른 조합: {e} {now / 1e6:.0f} → {v / 1e6:.0f}")
            rev[e] = v
        elif not direct and not lo * 0.35 <= now <= hi * 2.8:
            log(f"us 매출 뺌: {e} {now / 1e6:.0f}")
            del rev[e]
    return done


def us_ends(ends):
    """분기 끝 날짜 → 그 분기 마지막 달. 52·53주 회계는 끝 날짜가 달을 넘나들어(애플 4/1, 델 2/3) 해마다 같은 달이 되게 맞춤"""
    out = {}
    for e in sorted(ends, reverse=True):
        d = date.fromisoformat(e)
        n = next((x for x in out if abs((date.fromisoformat(x) - d).days - 364) <= 12), None)
        if n:
            out[e] = f"{int(out[n][:4]) - 1}{out[n][4:]}"
        else:
            out[e] = ((d - timedelta(days=8)) if d.day <= 7 else d).strftime("%Y-%m")
    return out


def us_fund(t, cik, raw=None):
    """build_us_sc.fund 와 같은 규칙 — 분기 40개, 판관비 추가. raw 에 dict 를 주면 {분기 끝 달: 반올림 전 값(달러)}를 담아 준다(엑셀이 화면과 같은 값을 쓰게)"""
    import build_us_sc as US
    tk = t                             # 아래에서 t 를 태그 이름으로도 쓴다
    US.quarters = us_quarters          # merge 도 같은 기준끼리 빼게(이 실행 안에서만)
    d = US.sec_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json")
    if not d:
        return None, 0
    g = d.setdefault("facts", {}).setdefault("us-gaap", {})
    for old in US_OLD.get(t, []):
        x = US.sec_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{old:010d}.json") or {}
        for tag, v in ((x.get("facts") or {}).get("us-gaap") or {}).items():
            for un, l in v.get("units", {}).items():
                g.setdefault(tag, {"units": {}})["units"].setdefault(un, []).extend(l)
    Q = lambda tag: us_quarters(US.facts_of(d, tag))
    ni = US.merge(["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"], d)
    rev = us_rev(d, t)
    if t in FEE:                       # 순영업수익 = 회사가 적은 값, 없는 분기는 순이자이익 + 비이자이익
        x, y = Q("InterestIncomeExpenseNet"), Q("NoninterestIncome")
        rev = {**{e: x[e] + y[e] for e in x if e in y}, **US.merge(BANK_REV, d)} or rev
    elif t in RENT:
        rev = US.merge(["RealEstateRevenueNet", "OperatingLeaseLeaseIncome"], d) or rev
    late = lambda r: not r or (ni and (date.fromisoformat(max(ni)) - date.fromisoformat(max(r))).days > 60)
    if late(rev):                      # 매출 태그가 끊긴 회사(은행·전력·리츠) — 은행은 순영업수익, 없으면 순이자이익 + 비이자이익
        b = US.merge(BANK_REV, d)
        if late(b):
            x, y = Q("InterestIncomeExpenseNet"), Q("NoninterestIncome")
            b = {e: x[e] + y[e] for e in x if e in y}
        if late(b):
            b = US.merge(US.REV_TAGS + MORE_REV, d)
        if not late(b):
            rev = b
    b = Q("RegulatedAndUnregulatedOperatingRevenue")      # 전력·수도 — 영업수익 총액. 계약 매출 태그보다 분기가 더 차 있으면 이쪽
    if b and rev and max(b) >= max(rev) and sum(e >= sorted(b)[-NQ:][0] for e in b) > sum(e >= sorted(b)[-NQ:][0] for e in rev):
        rev = b
    if not rev:
        return [], 0
    if (datetime.now(KST).date() - date.fromisoformat(max(rev))).days > 400:
        return "매출 항목이 " + max(rev)[:7] + " 에서 끊김", 0
    swap = {e: h for e, h in us_outlier(rev, d, US.REV_TAGS).items() if h} if rev else {}
    ends = sorted(rev)
    ends = [e for i, e in enumerate(ends) if i == len(ends) - 1 or (date.fromisoformat(ends[i + 1]) - date.fromisoformat(e)).days > 10][-NQ:]   # 같은 분기를 6/27·6/30 두 날짜로 적은 회사(ITT)
    op, ob = US.snap(Q("OperatingIncomeLoss"), ends), 0
    if ends[-1] not in op:             # 영업이익을 안 쓰는 회사 — 전 기간 세전이익(섞지 않음)
        pre = US.snap(US.merge(US.PRE_TAGS, d), ends)
        if ends[-1] in pre:
            op, ob = pre, 1
    ni = US.snap(ni, ends)
    gp = US.snap(Q("GrossProfit"), ends)
    if len(gp) < len(ends):            # 매출총이익 줄이 없는 분기 — 매출 − 매출원가(둘 다 공시값). 겹치는 분기가 맞을 때만 섞음
        cost = us_cost(d, ends)
        both = [e for e in gp if e in cost]
        if len(gp) < len(ends) // 2 or (both and all(abs(rev[e] - cost[e] - gp[e]) <= abs(rev[e]) * 0.005 for e in both)):
            for e in ends:
                if e not in gp and e in cost:
                    gp[e] = rev[e] - cost[e]
    sg = US.snap(Q("SellingGeneralAndAdministrativeExpense"), ends)
    if len(sg) < len(ends) // 2:       # 판매비·일반관리비를 따로 내는 회사는 합
        a, b = US.snap(US.merge(["SellingAndMarketingExpense"], d), ends), US.snap(US.merge(["GeneralAndAdministrativeExpense"], d), ends)
        for e in ends:
            if e not in sg and e in a and e in b:
                sg[e] = a[e] + b[e]
    near = lambda a, b, n: abs((date.fromisoformat(b) - date.fromisoformat(a)).days - n) <= 10
    for e, (f1, f0) in swap.items():   # 매출을 다른 조합으로 고친 4분기 — 나머지 줄도 같은 두 보고서끼리
        for out, tags in ((op, US.PRE_TAGS if ob else ["OperatingIncomeLoss"]), (gp, ["GrossProfit"]), (sg, ["SellingGeneralAndAdministrativeExpense"]), (ni, ["NetIncomeLoss", "ProfitLoss"])):
            if e not in ends:
                continue
            for t in tags:
                F = US.facts_of(d, t)
                if any(near(a, b, 90) and near(b, e, 0) for a, b, _, _ in F):
                    break              # 3개월치로 공시된 값이 있으면 그대로
                y = [v for a, b, v, fl in F if fl == f1 and near(a, b, 364) and near(b, e, 0)]
                m = [v for a, b, v, fl in F if fl == f0 and near(a, b, 273) and near(b, e, 91)]
                if y and m:
                    out[e] = y[0] - m[0]
                    break
    last, lab = us_ends(ends), US.labels(ends)      # 분기 이름은 fs.json 과 같은 방식(2026-12-22)
    one = lambda e: ONEOFF.get((tk, US.fs_p(lab[e])), {})
    for e in ends:
        rev[e] = one(e)["s"] * 1e8 if one(e).get("s") else rev[e]
    us_basis(d, rev, gp, True)
    us_basis(d, rev, op, False)
    sg0 = set(sg)
    us_same(d, rev, sg, US_SGA[0], "판관비", US_SGA[1])
    if tk in FUELCOST:
        own = US.snap(Q("GrossProfit"), ends)
        gp = {e: v for e, v in gp.items() if e in own}
    for e in [e for e in gp if e[:7] <= PARTCOST.get(tk, "") or e[:7] >= NOGROSS.get(tk, "9")]:
        del gp[e]
    rows = []
    for e in ends:
        if rev[e] is None or rev[e] <= 0:
            continue
        w = {"s": rev[e], "g": gp.get(e), "sg": sg.get(e), "o": op.get(e), "n": ni.get(e)}
        w.update({k: x if x is None else x * 1e8 for k, x in one(e).items()})
        v = {k: US.amt(x) for k, x in w.items()}
        if v["g"] is not None and v["g"] > v["s"] * 1.001:      # 매출과 다른 기준의 줄
            v["g"] = None
        if v["sg"] is not None and v["sg"] < 0:
            v["sg"] = None
        if raw is not None:
            raw[last[e]] = {k: x if v[k] is not None else None for k, x in w.items()}
        ns = {"ns": 1} if v["sg"] is None and (e in sg0 and e not in sg or "sg" in one(e)) else {}      # 매출과 기준이 달라 비운 판관비 — 화면(cofin.js)이 매출총이익 − 영업이익으로 채우지 않게
        rows.append({"p": US.fs_p(lab[e]), "e": last[e], **{k: x + 0.0 if x is not None else None for k, x in v.items()}, **ns})
    # 결산월을 바꾼 회사(페덱스 5월 → 12월, 퍼거슨 7월 → 12월)는 같은 이름의 분기가 두 줄(8월 끝·9월 끝) — 지금 결산월과 맞는 쪽만(2026-12-28)
    for r in [r for r in rows if sum(x["p"] == r["p"] for x in rows) > 1]:
        if (int(r["e"][5:]) - int(rows[-1]["e"][5:])) % 3:
            rows.remove(r)
            (raw or {}).pop(r["e"], None)
    return rows, ob


def us_one(a):
    t, cik = a
    try:
        rows, ob = us_fund(t, cik)
        if rows is None:
            return t, -1, False, "못 받음"
        if isinstance(rows, str):
            return t, 0, False, rows
        if not rows:
            return t, 0, False, "분기 매출 없음"
        u, more = "억달러", {"ob": 1} if ob else {}
        return t, len(rows), write("us", t, u, "SEC companyfacts", rows, **more), ""
    except Exception as e:
        return t, -1, False, "오류 " + repr(e)[:160]


def us(codes, mode=""):
    import build_us_sc as US
    from us_alias import NO_SEC
    tg = [c for c in load(os.path.join(DATA, "us", "sc", "fs.json"), {}) if not c.startswith("_")]
    cik = {t: o["cik"] for t, o in ((load(os.path.join(DATA, "us", "scr.json"), {}) or {}).get("items", {})).items() if o.get("cik")}
    if any(t not in cik for t in codes or tg):
        m = {v["ticker"].upper(): v["cik_str"] for v in (US.fetch("https://www.sec.gov/files/company_tickers.json", US.SEC_UA) or {}).values()}
        for t in codes or tg:
            c = cik.get(t) or m.get(t.upper()) or m.get(t.upper().replace(".", "-"))
            if c:
                cik[t] = c
    todo = codes or [t for t in tg if mode == "all" or not os.path.exists(path("us", t))]
    return run("us", us_one, [(t, cik[t]) for t in todo if t in cik and t not in NO_SEC], ThreadPoolExecutor(3))


# ==================== 한국 ====================
def kr_screen(codes, K):
    """화면이 이미 가진 분기 {코드: [(분기, 매출, 영업이익)]} — sc/fs.json, 없으면 전 종목 창의 네이버 분기"""
    fs = load(os.path.join(DATA, "kr", "sc", "fs.json"), {}) or {}
    out = {}
    for c in codes:
        if c in fs:
            out[c] = [(r["p"], r["v"][0], r["v"][1]) for r in fs[c]]
            continue
        f = (load(os.path.join(DATA, "kr", "all", "co", c + ".json"), {}) or {}).get("fq") or {}
        g = lambda k, i: ((f.get("rows") or {}).get(k) or [None] * 99)[i]
        out[c] = [(K.fp(K.mi(k["t"].replace(".", "-"))), g("매출액", i), g("영업이익", i)) for i, k in enumerate(f.get("cols") or []) if not k.get("e")]
    return out


def kr_verdict(rows, scr, alt, fin, K):
    """화면 분기와 대조 → ("" | "drop" | "nosales", 어긋난 것, [같음, 까닭 있음, 까닭 없음])"""
    by, bad, n, same = {r["p"]: r for r in rows}, [], [0, 0, 0], 0
    for p, *v in scr:
        r = by.get(p)
        for j, k in enumerate("so"):
            if not r or v[j] is None or r[k] is None:
                continue
            tol = max(1.05, abs(v[j]) * 0.01)
            if abs(v[j] - r[k]) <= tol:
                n[0] += 1
                same += k == "s"
            elif r.get("x") or any(a[j] is not None and abs(a[j] / 1e8 - v[j]) <= tol for a in alt.get(K.mi(r["e"]), [])):
                n[1] += 1                      # 고치기 전·후 값 가운데 하나와 같음
            else:
                n[2] += 1
                bad.append((p, k, v[j], r[k]))
    ks = [b[1] for b in bad]
    if not bad:
        return "", bad, n
    if "o" in ks:
        return "drop", bad, n
    if fin or (len(ks) >= 3 and not same):     # 매출 정의가 다름(금융, 지분법이익을 매출에 넣는 지주사)
        return "nosales", bad, n
    return ("" if len(ks) >= 3 else "drop"), bad, n      # 3분기 넘게 매출만 다르고 그 전은 같음 = 회사가 매출 범위를 바꿈(LG에너지솔루션 2026)


def kr(codes, mode=""):
    import kr_q10 as K
    if mode != "rebuild" and not K.download(log):
        log("kr 다 받지 못해 멈춤 — 다시 돌리면 이어감")
        return 0
    K.extract_all()
    fs = load(os.path.join(DATA, "kr", "sc", "fs.json"), {}) or {}
    main = {c for c in fs if not c.startswith("_")} | set((load(os.path.join(DATA, "kr", "fin10", "_index.json"), {}) or {}).get("targets") or [])
    tg = set(codes) or main | set((load(os.path.join(DATA, "kr", "all", "index.json"), {}) or {}).get("items") or {})
    A = K.load_all(tg)
    scr = kr_screen(tg, K)
    st, miss, chg, made = {}, {}, 0, {}
    for c in sorted(tg):
        why, rows = "", []
        if c not in A:
            why = "DART 자료 없음"
        else:
            info, fin = {}, any(f[4] for f in A[c][1])
            rows = K.company(A[c][1], info)
            if rows is None:
                why, rows = "원화 아님", []
            elif info.get("half"):
                why = "6개월 결산"
            elif not rows:
                why = "분기 값 없음"
            else:
                v, bad, n = kr_verdict(rows, scr.get(c) or [], info.get("alt", {}), fin, K)
                for i, k in enumerate(("같음", "까닭 있음", "까닭 없음")):
                    st[k] = st.get(k, 0) + n[i]
                if v == "drop":
                    why, rows = "대조 어긋남 " + json.dumps(bad[:3], ensure_ascii=False), []
                elif v == "nosales":
                    rows = [dict(r, s=None, g=None, sg=None) for r in rows]
                    st["매출 뺌"] = st.get("매출 뺌", 0) + 1
        if rows:
            made[c] = len(rows)
            chg += write("kr", c, "억원", "DART 정기보고서", rows)
        else:
            miss[c] = why
            if os.path.exists(path("kr", c)):
                os.remove(path("kr", c))
    index("kr", None if not codes else codes)
    m = load(os.path.join(KEEP, "_miss.json"), {}) or {}
    m["kr"] = miss if not codes else {**m.get("kr", {}), **miss}
    json.dump(m, open(os.path.join(KEEP, "_miss.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    for nm, T in (("시총·거래대금 상위", tg & main), ("전체", tg)):
        why = {}
        for c in T & set(miss):
            k = miss[c].split(" [")[0]
            why[k] = why.get(k, 0) + 1
        log(f"kr {nm} {len(T)}곳 · 만듦 {len(T & set(made))} · 40분기 {sum(made.get(c) == NQ for c in T)} · 못 함 {why}")
    log(f"kr 바뀜 {chg} · 화면 분기 대조 {st}")
    return chg


# ==================== 새 결산만 ====================
def jp_tail(codes=None):
    """결산단신 XBRL 로 새 분기 단독 값을 못 만드는 회사(연간 도중 비연결→연결로 바뀜 · 발표 직후 XBRL 목록이 늦음)는
    카부탄 3개월 결산표(kq.json — build_ann.py)의 매출·영업이익·순이익으로 끝을 잇는다. 나중에 XBRL 로 다시 만들어지면 그 값이 덮는다(2026-12-24)."""
    kq, done = load(os.path.join(DATA, "jp", "kq.json"), {}) or {}, []
    ix = (load(path("jp", "index"), {}) or {}).get("items") or {}
    for c in codes if codes is not None else ix:
        rows = kq.get(c)
        d = load(path("jp", c), {}) if rows and c in ix else None
        if not d or not d.get("q"):
            continue
        n0 = len(d["q"])
        for lp, a, o, n, _d in rows:
            m, z = re.match(r"(\d\d)\.(\d\d)-(\d\d)$", lp), d["q"][-1]
            if not m or (int(m[3]) - int(m[2])) % 12 != 2 or a is None:
                continue
            e, b = (2000 + int(m[1]) + (m[3] < m[2])) * 12 + int(m[3]), int(z["e"][:4]) * 12 + int(z["e"][5:7])
            y, q = int(z["p"][:2]), int(z["p"][3])
            if e != b + 3:                     # 바로 다음 분기만 이어 붙임
                continue
            y, q = (y + 1, 1) if q == 4 else (y, q + 1)
            d["q"].append({"p": f"{y:02d}.{q}Q", "e": f"{(e - 1) // 12}-{(e - 1) % 12 + 1:02d}", "s": a, "g": None, "sg": None, "o": o, "n": n, "x": 1})
        if len(d["q"]) > n0:
            d["q"], d["src"] = d["q"][-NQ:], "결산단신 XBRL · 최근 분기는 카부탄 3개월 결산표"
            with open(path("jp", c) + ".part", "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(path("jp", c) + ".part", path("jp", c))
            done.append(c)
    if done:
        index("jp", done)
        log("끝 분기 이음 " + " ".join(done))
    return done


def fresh():
    """일본 = TDnet 공식 목록에서 마지막 실행 뒤 결산단신을 낸 회사 · 미국 = fs.json 최근 분기가 q10 보다 새것인 회사"""
    st = load(os.path.join(KEEP, "_fresh.json"), {}) or {}
    today = datetime.now(KST).date()
    days = min(28, (today - date.fromisoformat(st["jp"])).days + 2) if st.get("jp") else 10
    import kd_q_sync
    hit = sorted(kd_q_sync.recent_codes(set(jp_targets()), days))
    n = jp(hit, "fresh") if hit else 0
    jp_tail()
    U = load(os.path.join(DATA, "us", "sc", "fs.json"), {}) or {}
    late = [t for t, q in U.items() if q and not t.startswith("_") and q[-1]["p"] > (((load(path("us", t), {}) or {}).get("q") or [{}])[-1].get("p") or "")]
    m = us(late) if late else 0
    st["jp"] = today.isoformat()
    os.makedirs(KEEP, exist_ok=True)
    json.dump(st, open(os.path.join(KEEP, "_fresh.json"), "w"))
    log(f"fresh: 일본 {len(hit)}곳 확인·{n}곳 갱신 · 미국 {len(late)}곳 확인·{m}곳 갱신")


# ==================== 대조 ====================
def check(mk):
    fs = load(os.path.join(DATA, mk, *(["fs.json"] if mk == "jp" else ["sc", "fs.json"])), {}) or {}
    d = os.path.join(DATA, mk, "q10")
    files = [f for f in os.listdir(d) if f.endswith(".json") and f != "index.json"] if os.path.isdir(d) else []
    ln, size, bad, cmp_n, noq = [], 0, {}, 0, 0
    for f in files:
        size += os.path.getsize(os.path.join(d, f))
        q = load(os.path.join(d, f))["q"]
        ln.append(len(q))
        c = f[:-5]
        if c not in fs:
            continue
        cmp_n += 1
        by = {r["p"]: r for r in q}
        for r in fs[c]:
            x = by.get(r["p"])
            if not x:
                bad.setdefault(c, []).append((r["p"], "없음", r["v"], None))
                continue
            for i, k in enumerate(("s", "o", "n")):
                v = r["v"][i]
                if v is None or x[k] is None:
                    if v is not None and x[k] is None:
                        bad.setdefault(c, []).append((r["p"], k, v, None))
                    continue
                if abs(v - x[k]) > max(0.15, abs(v) * 0.01, 0.002 * abs(r["v"][0] or 0)):
                    bad.setdefault(c, []).append((r["p"], k, v, x[k]))
    ln.sort()
    print(f"{mk}: {len(files)}곳 · 중앙값 {ln[len(ln) // 2] if ln else 0}분기 · 40분기 {sum(x == NQ for x in ln)}곳 · 20분기 미만 {sum(x < 20 for x in ln)}곳 · {size / 1e6:.1f}MB · fs 대조 {cmp_n}곳 중 어긋남 {len(bad)}곳")
    return bad


if __name__ == "__main__":
    A = sys.argv[1:]
    mode = "rebuild" if "--rebuild" in A else ""
    cs = [x for x in A[1:] if not x.startswith("--")]
    if "--fresh" in A:
        fresh()
    elif A[:1] == ["tail"]:
        print(jp_tail(cs or None))
    elif A[:1] == ["jp"]:
        jp(cs, mode)
    elif A[:1] == ["us"]:
        us(cs, "all" if "--all" in A else "")
    elif A[:1] == ["kr"]:
        kr(cs, mode)
    elif A[:1] == ["check"]:
        for mk in cs or ("jp", "us", "kr"):
            b = check(mk)
            for c, l in list(b.items())[:40]:
                print(" ", c, len(l), l[:4])
    else:
        print(__doc__)
