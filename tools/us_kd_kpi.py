# -*- coding: utf-8 -*-
"""실적발표 자료(8-K EX-99)에서 사업 지표(점포·가입자·기존점·수주 …)를 뽑아 tools/xbrl_cache/_us_kpi/<티커>.json 에 둔다.
  · 원문은 위키 read_url 이 저장한 파일을 그대로 읽는다(숫자를 옮겨 적지 않음).
  · 줄 하나 = 이름 + 숫자들. 이번 분기 값과 전년 동기 값이 같이 실리므로,
    「이번 자료의 전년 동기 값 = 1년 전 자료의 그때 값」이 맞는 줄만 쓴다. 안 맞으면 버린다.
  python -X utf8 tools/us_kd_kpi.py links <기록 폴더 …>   8-K 목록 응답 → 자료 주소
  python -X utf8 tools/us_kd_kpi.py docs <기록 폴더 …>    read_url 응답 → 원문 보관
  python -X utf8 tools/us_kd_kpi.py build [티커 …]        지표 뽑기      (--all = 걸러 내기 전 줄까지 보기)
"""
import glob
import gzip
import hashlib
import json
import math
import os
import re
import sys
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CA = os.path.join(ROOT, "tools", "xbrl_cache")
REL, KPI, KEEP = os.path.join(CA, "_us_rel"), os.path.join(CA, "_us_kpi"), os.path.join(CA, "_us_kd")
LINK = os.path.join(CA, "_us_todo", "links.json")
TENQ = os.path.join(CA, "_us_10q")
D = date.fromisoformat


def load(p, d=None):
    try:
        return json.loads(gzip.open(p, "rb").read()) if p.endswith(".gz") else json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def payloads(args, mark, done=None):
    """기록 폴더의 저장 파일·기록(jsonl)에서 응답 JSON 꺼내기"""
    for a in args:
        for p in glob.glob(os.path.join(a, "**", "*.txt"), recursive=True):
            if done is not None:      # 이미 읽은 파일은 건너뛴다(크기로 구분)
                z = os.path.getsize(p)
                if done.get(os.path.basename(p)) == z:
                    continue
            try:
                t = open(p, encoding="utf-8", errors="replace").read()
            except OSError:           # 메모리가 모자라면 가끔 못 연다 — 다음에 다시
                continue
            if done is not None:
                done[os.path.basename(p)] = z
            if mark in t[:200000]:
                yield from cut(t)
        for p in glob.glob(os.path.join(a, "**", "*.jsonl"), recursive=True):
            if done is not None:
                z = os.path.getsize(p)
                if done.get(os.path.basename(p)) == z:
                    continue
                done[os.path.basename(p)] = z
            for ln in open(p, encoding="utf-8", errors="replace"):
                if "tool_result" not in ln or mark not in ln:
                    continue
                try:
                    c = json.loads(ln)["message"]["content"]
                except Exception:
                    continue
                for x in c if isinstance(c, list) else []:
                    y = x.get("content") if isinstance(x, dict) and x.get("type") == "tool_result" else None
                    for t in ([y] if isinstance(y, str) else [z.get("text", "") for z in y or [] if z.get("type") == "text"]):
                        yield from cut(t)


def cut(t):
    t = t.lstrip()
    if not t.startswith("{"):
        return
    try:
        d = json.loads(t)
    except Exception:
        return
    yield from (d["batch"] if isinstance(d.get("batch"), list) else [d])


def links(args):
    L = load(LINK, {}) or {}
    al = {s["tk"] for s in json.load(open(os.path.join(ROOT, "docs", "data", "us", "all.json"), encoding="utf-8"))["stocks"]}
    for b in payloads(args, '"exhibits"'):
        tk = b.get("ticker")
        if tk not in al or not b.get("filings"):
            continue
        m = L.setdefault(tk, {})
        for f in b["filings"]:
            if "2.02" in str(f.get("items", "")) and f.get("exhibits"):
                m[f["date"]] = [x["url"] for x in f["exhibits"]]
    L = {k: v for k, v in L.items() if k in al}
    json.dump(L, open(LINK, "w", encoding="utf-8"))
    print("회사", len(L), "· 발표", sum(len(v) for v in L.values()))


def hist(a):
    """10년치 실적발표 첨부(EX-99) 주소 — SEC 전문 검색 창구에서 8-K 항목 2.02 만. 결과는 links_old.json(회사 → 발표일 → 주소들), 이어받기 됨"""
    import threading
    import time
    import urllib.request as R
    from concurrent.futures import ThreadPoolExecutor
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import us_kd
    of = os.path.join(CA, "_us_todo", "links_old.json")
    C, O, L = us_kd.ciks(), load(of, {}) or {}, load(LINK, {}) or {}
    pre = {"DIS": "0001001039", "XOM": "0000034088", "CI": "0000701221", "LIN": "0000884905"}      # 새 법인으로 바뀐 회사의 옛 번호
    lk, last = threading.Lock(), [0.0]

    def get(u):
        for k in range(8):
            with lk:      # 다 합쳐 초당 5건
                w = last[0] + 0.2 - time.time()
                if w > 0:
                    time.sleep(w)
                last[0] = time.time()
            try:
                return json.load(R.urlopen(R.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=40))
            except Exception:
                time.sleep(0.3 + 0.4 * k)
        return None

    def one(tk):
        m, h0 = {}, L.get(tk) or {}
        end = min(h0) if len(h0) >= 11 else date.today().isoformat()      # 최근 3년 주소는 links.json 에 있다
        for cik in [C.get(tk)] + [pre.get(tk)]:
            if not cik:
                continue
            fr = 0
            while True:
                d = get(f"https://efts.sec.gov/LATEST/search-index?q=quarter&forms=8-K&ciks={int(cik):010d}&startdt=2016-10-01&enddt={end}&from={fr}")
                if d is None:
                    return tk, None
                h = d["hits"]
                for x in h["hits"]:
                    s = x["_source"]
                    if "2.02" in (s.get("items") or []) and str(s.get("file_type", "")).startswith("EX-99"):
                        ac, fn = x["_id"].split(":", 1)
                        m.setdefault(s["file_date"], {})[f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{ac.replace('-', '')}/{fn}"] = (str(s["file_type"]), int(s.get("sequence") or 0))
                fr += 100
                if fr >= h["total"]["value"] or not h["hits"]:
                    break
        return tk, {d: sorted(v, key=lambda u: v[u]) for d, v in sorted(m.items())}
    st = sorted(json.load(open(os.path.join(ROOT, "docs", "data", "us", "all.json"), encoding="utf-8"))["stocks"], key=lambda s: -(s.get("mcap") or 0))
    todo = [s["tk"] for s in st if s["tk"] not in O and C.get(s["tk"]) and (not a or s["tk"] in a)]
    bad = []
    with ThreadPoolExecutor(4) as ex:
        for i, (tk, m) in enumerate(ex.map(one, todo), 1):
            if m is None:
                bad.append(tk)
            else:
                O[tk] = m
            if i % 25 == 0 or i == len(todo):
                json.dump(O, open(of, "w", encoding="utf-8"))
                print(i, "/", len(todo), "못 받음", len(bad), flush=True)
    print("회사", len(O), "· 번호 없음", [s["tk"] for s in st if not C.get(s["tk"])], "· 못 받음", bad)


def rd(p):
    """받아 둔 원문 — 은행 표의 「.56」 은 0.56 으로 읽는다"""
    return re.sub(r"(?<![\d.])\.(?=\d)", "0.", gzip.open(p, "rt", encoding="utf-8").read())


def docs(args):
    os.makedirs(REL, exist_ok=True)
    L = load(LINK, {}) or {}
    U = {}
    for tk, m in L.items():      # 구글처럼 티커가 둘인 회사는 둘 다에 넣는다
        for d, us in m.items():
            for i, u in enumerate(us):
                U.setdefault(u, []).append((tk, d, i))
    n = nq10 = 0
    L10 = {v[0]: (tk, d) for tk, m in (load(os.path.join(CA, "_us_todo", "links_10q.json"), {}) or {}).items() for d, v in m.items()}
    sf = os.path.join(CA, "_us_todo", "docs_done.json")
    done = load(sf, {}) or {}
    for b in payloads(args, "sec.gov/Archives", done):
        u = b.get("url")
        if u in L10 and b.get("text"):      # 분기보고서는 찾는 말 앞뒤 대목만 받아 따로 모은다
            tk, d = L10[u]
            os.makedirs(os.path.join(TENQ, tk), exist_ok=True)
            p = os.path.join(TENQ, tk, d + ".txt.gz")
            old = gzip.open(p, "rt", encoding="utf-8").read() if os.path.exists(p) else ""
            if b["text"] not in old:
                gzip.open(p, "wt", encoding="utf-8").write(old + "\n…\n" + b["text"])
                nq10 += 1
            continue
        at = int(b.get("offset") or 0)      # 긴 원문을 이어 받은 뒷부분
        for tk, d, i in U.get(u, []) if len(b.get("text") or "") > 1500 else []:
            os.makedirs(os.path.join(REL, tk), exist_ok=True)
            p = os.path.join(REL, tk, f"{d}_{i}.txt.gz")
            old = gzip.open(p, "rt", encoding="utf-8").read() if at and os.path.exists(p) else ""
            if at and at <= len(old) < at + len(b["text"]) or not at and not os.path.exists(p):
                gzip.open(p, "wt", encoding="utf-8").write(old[:at] + b["text"])
                n += 1
    json.dump(done, open(sf, "w", encoding="utf-8"))
    print("새 원문", n, "· 회사", len(os.listdir(REL)), "· 분기보고서 대목", nq10)


def plan(start, per=36, skip=()):
    """아직 안 받은 자료 주소를 4개씩 한 줄로, 시총 큰 순서로 묶음 파일에 — 받기는 위키 read_url"""
    L = load(LINK, {}) or {}
    st = sorted(json.load(open(os.path.join(ROOT, "docs", "data", "us", "all.json"), encoding="utf-8"))["stocks"], key=lambda s: -(s.get("mcap") or 0))
    ls = []
    for s in st:
        tk = s["tk"]
        rs = sorted(L.get(tk, {}).items(), reverse=True)[:12]
        u = [us[0] for d, us in rs if not os.path.exists(os.path.join(REL, tk, f"{d}_0.txt.gz"))]
        u = [x for x in u if x not in skip]
        ls += [",".join(u[i:i + 3]) for i in range(0, len(u), 3)]
        u = [x for d, us in rs for i, x in enumerate(us[1:3], 1) if not re.search(r"presentation|slides|deck|transcript", x, re.I) and not os.path.exists(os.path.join(REL, tk, f"{d}_{i}.txt.gz"))]
        u = [x for x in u if x not in skip]
        ls += [",".join(u[i:i + 2]) for i in range(0, len(u), 2)]
    k = 0
    for i in range(0, len(ls), per):
        open(os.path.join(CA, "_us_todo", f"doc_{start + k}.txt"), "w").write("\n".join(ls[i:i + per]))
        k += 1
    print("줄", len(ls), "· 묶음", start, "~", start + k - 1)


NUM = re.compile(r"\(?-?\$?\s?\d[\d,]*(?:\.\d+)?\)?")


# 재무제표·주당 숫자·조정 항목 줄은 이미 전사 숫자로 있으니 뺀다
FIN = re.compile(r"\b(net (income|earnings|loss|cash|revenues?|sales|interest|change|increase|decrease)|income tax|tax(es)?\b|per (diluted |common |basic )?share|eps|ebitda|ebit\b|diluted|basic|shares? outstanding|weighted|depreciation|amortization|stock-based|share-based|compensation|goodwill|intangible|accounts (receivable|payable)|accrued|deferred|prepaid|retained|treasury|paid-in|comprehensive|equity|liabilit|total assets|current assets|other assets|cash|securities|purchases? of|proceeds|repayment|repurchase|issuance|dividend|investing|financing|operating (income|expense|loss|activities|lease|profit|margin|cost)|gross (profit|margin)|cost of|costs?\b|expenses?\b|income\b|earnings|interest|impairment|restructuring|acquisition-related|non-gaap|adjust|gain|loss(es)? (on|from)|provision for|total revenues?|debt|borrowings|notes payable|property|equipment|inventor|allowance|minority|noncontrolling|other, net|litigation|legal|reconcil|free cash flow|capital expenditures?|additions to|effect of|foreign (currency|exchange)|proforma|pro forma|receivable|payable|leases?\b|beginning of)", re.I)
KEEPW = re.compile(r"\btons\b|shipments|carloads|volumes?\b|same[- ]|comparable|comp(s|arable)? |funds from operations|\bffo\b|backlog|orders|bookings|per (barrel|boe|mcf|ton|gallon|unit|user|room|square|asm|day|member|available|passenger|subscriber|customer)|net interest margin|efficiency ratio|combined ratio|loss ratio|expense ratio|net new|net add|retention|recurring|assets under|net (charge|flows)|deposits|loans|tier 1|production|occupancy|premiums?|noi\b|net operating income|remaining performance|billings|stores?\b|restaurants?|cafe|cost per|costs? per|unit costs?", re.I)


TOK = re.compile(r"^\$?\(?-?\$?\d[\d,]*\.?\d*\)?[%MBK]?\)?$")


def tail(ln):
    """'이름 12.3 45.6 7%' 꼴 — 뒤에서부터 숫자 토막을 떼어 낸다"""
    w = ln.split()
    k = len(w)
    while k > 1 and (TOK.match(w[k - 1]) or w[k - 1] in ("$", "%", "—", "–", "-")):
        k -= 1
    lab = " ".join(w[:k])
    if len(w) - k < 2 or not 4 < len(lab) < 90 or not lab[0].isalpha():
        return None
    return {1: lab, 2: "\t".join(w[k:])}


QTR = re.compile(r"\b(three|3) months|quarters? ended|(first|second|third|fourth|1st|2nd|3rd|4th) (fiscal )?quarter|\b(12|13|14|16|17|twelve|thirteen|fourteen) weeks|\b[1-4]Q ?'?\d\d|\bQ[1-4]\b", re.I)
CUM = re.compile(r"\b(six|nine|twelve|6|9) months|(two|three|four) quarters ended|years? ended|year[- ]to[- ]date|\b(24|26|28|36|39|40|52|53|twenty|thirty|fifty)[- ]?(four|six|eight|nine|two|three)? weeks|full[- ]year", re.I)


GLUE = re.compile(r"([A-Z][A-Za-z](?:[^\d\n]|\d(?![\d,.]*%?(?:\s|$))){1,80}?(?:\(\d\))?)((?:\s+(?:\(?\$?-?\d[\d,.]*(?:\s?%)?\)?|[-–—])){3,})(?=\s|$)")


NAN = float("nan")
DASH = re.compile(r"(?:(?<=\t)|^)\s*\$?\s*(?:[-—–]+|N/?M|n/?m|N/A|\*)\s*(?=(\t\s*%)?(?:\t|$))")


def cells(rest):
    """한 줄의 숫자들 — 빈칸(—, NM)은 자리만 지킨다(NaN). 지우면 뒤 칸이 앞으로 밀려 작년 값으로 읽힌다. 「— %」 는 0"""
    if not re.fullmatch(r"[\s\d()%\t.,$—–-]*", rest):
        rest = re.sub(r"\((\d)\)", " ", rest)
    rest, v = DASH.sub(lambda m: " \x02 " if m[1] else " \x01 ", rest), []
    for m in re.finditer(NUM.pattern + "|[\x01\x02]", rest):
        x = m[0]
        if x in "\x01\x02":
            v.append(NAN if x == "\x01" else 0.0)
            continue
        y = x.replace(",", "").replace("$", "").replace(" ", "")
        try:
            v.append(-float(y.strip("()-")) if y[0] in "(-" else float(y.strip("()-")))
        except ValueError:
            pass
    return v


def lines(t):
    """[(이름, [숫자…], %줄, $줄, 윗제목)]"""
    out, head, cum, near, mat = [], [], False, 0, False
    L = []
    for ln in t.split("\n"):
        if len(ln) > 260 and "\t" not in ln and len(re.findall(r"\d", ln)) > 40:
            L += [(re.sub(r"(\b[1-4]Q ?'?\d\d\b|\bQ[1-4][- ]?'?(20)?\d\d\b)[\s,]*", "", m[1]).strip() or "-") + "\t" + "\t".join(re.sub(r"\s+%", "%", m[2]).split()) for m in GLUE.finditer(ln)]
        else:
            L.append(ln)
    for ln in L:
        ln = ln.replace("\u200b", "").replace("\xa0", " ").strip()
        m = re.match(r"^([A-Za-z][^\t]{2,110}?)[\s\t]*(?:\((?:\d|[a-z])\)\s*)*\t(.+)$", ln)
        if not m and len(ln) < 260:      # 탭 없이 칸이 벌어진 줄(주주서한 등) — 숫자 둘 이상으로 끝나야
            m = tail(ln)
        v = []
        if m:
            lab, rest = re.sub(r"\s+", " ", m[1]).strip(" :.…$"), m[2]
            if not (re.search(r"\b(19|20)\d\d\b", rest) and not re.search(r"\d{1,3},\d{3}|\d\.\d", rest)) and not re.search(r"[A-Za-z]{4,}", rest):
                v = cells(rest)
        if len(re.findall(r"\b[1-4](?:st|nd|rd|th) Qtr\b", ln)) >= 7:
            mat, cum = True, False
            continue
        if mat and re.search(r"months ended", ln, re.I):
            mat = False
        if mat and m:      # 작년 1~4분기·연간, 올해 1~n분기·누계 — 올해 마지막 분기와 작년 같은 분기만 쓴다
            q = len(v) - 6
            if 1 <= q <= 4:
                out.append((lab, [v[4 + q], v[q - 1]], False, "$" in rest, " / ".join(head)))
            elif 3 < len(ln) < 120 and not v:
                head = (head + [ln[:80]])[-4:]
            continue
        if len(ln) < 260 and (len(v) < 2 or not m):      # 누계(6·9개월·연간) 표에 들어가면 다음 3개월 표가 나올 때까지 버린다
            if QTR.search(ln) and not re.search(r"(two|three|four) quarters ended", ln, re.I):
                cum, near = False, 3
            elif CUM.search(ln):
                cum = near <= 0      # 「3개월」 바로 아래 「9개월」 은 한 표의 두 칸 제목이다
            near -= 1
        elif len(v) >= 2:
            near = 0
        if len(v) >= 2:
            if not cum and any(q == q for q in v):
                out.append((lab, v, rest.count("%") >= 2 and "$" not in rest, "$" in rest, " / ".join(head)))
        elif 3 < len(ln) < 120 and re.match(r"^[A-Za-z(]", ln) and not ln.endswith("."):
            head = (head + [re.sub(r"\s+", " ", ln)[:80]])[-4:]
    return out


def full(f):
    """f["q"] 뒤에 아직 숫자가 안 올라온 분기를 이름만 잇는다(전기·가스·리츠처럼 여러 회사를 묶어 내는 공시는 SEC 창구에 늦게 뜬다)"""
    q = list(f.get("q") or [])
    today = date.today()
    while q and (today - D(q[-1]["end"])).days > 105 and len(q) < 60:
        a = q[-1]
        y, m = int(a["end"][:4]), int(a["end"][5:7]) + 3
        y, m = (y + 1, m - 12) if m > 12 else (y, m)
        end = (date(y + m // 12, m % 12 + 1, 1) - timedelta(days=1)).isoformat()
        if (D(a["end"]) + timedelta(days=1)).day != 1:      # 토요일 같은 요일에 끝나는 회사(로스스토어 8/1 → 10/31)
            end = (D(a["end"]) + timedelta(days=91)).isoformat()
        if D(end) >= today:
            break
        n = nq(a["x"])
        q.append({"x": f"{n // 4:02d}.{n % 4 + 1}Q", "e": end[:7], "end": end, "late": 1})
    return q


def late():
    """창구에 늦는 분기의 매출·영업이익·순이익 — 실적 발표문 손익표에서, 옆 칸의 1년 전 값이 우리 값과 맞는 줄만"""
    out = {}
    for p in sorted(glob.glob(os.path.join(KEEP, "*.json.gz"))):
        tk = os.path.basename(p)[:-8]
        f = load(p)
        L = [r for r in full(f or {}) if r.get("late")]
        if not L or not os.path.isdir(os.path.join(REL, tk)):
            continue
        old = {r["p"]: r for r in (load(os.path.join(ROOT, "docs", "data", "us", "q10", tk + ".json"), {}) or {}).get("q", [])}
        R = read(tk)
        for r in L:
            y = old.get(back(r["x"]))
            if not y or r["x"] not in R:
                continue
            g = {}
            for k, rx in (("s", r"revenues?|net sales"), ("o", r"operating income|income from operations"), ("n", r"net (income|earnings)|earnings")):
                if not y.get(k) or (k != "s" and abs(y[k]) < abs(y.get("s") or 0) * 0.03):
                    continue
                for lab, v, pct, usd, h in R[r["x"]]:
                    if pct or not re.search(rx, lab, re.I) or re.search(r"per |adjusted|margin|before", lab, re.I):
                        continue
                    for x in (0.01, 1e-5):
                        if abs(v[1] * x - y[k]) <= max(0.006, abs(y[k]) * 0.0006) and abs(v[0]) > 5:
                            g.setdefault(k, {}).setdefault(round(v[0] * x, 2), 0)
                            g[k][round(v[0] * x, 2)] += 1
            z = {k: max(m, key=m.get) for k, m in g.items() if len(m) == 1 or sorted(m.values())[-1] > sorted(m.values())[-2]}
            if z.get("s"):
                out.setdefault(tk, {})[r["x"]] = {"e": r["e"], "end": r["end"], **z}
        if tk in out:      # 가운데 못 읽은 분기는 빈칸으로 — 축이 붙어 보이지 않게
            for r in L:
                if r["x"] < max(out[tk]):
                    out[tk].setdefault(r["x"], {"e": r["e"], "end": r["end"]})
        print(tk, [r["x"] for r in L], out.get(tk))
    json.dump(out, open(os.path.join(KPI, "late.json"), "w", encoding="utf-8"))
    print("회사", len(out))


def read(tk):
    """{분기: [줄…]} — 발표일 직전에 끝난 분기"""
    f = load(os.path.join(KEEP, tk + ".json.gz"))
    if not f:
        return {}
    out = {}
    for p in sorted(glob.glob(os.path.join(REL, tk, "*.txt.gz"))):
        d = os.path.basename(p)[:10]
        q = [r for r in full(f) if 5 <= (D(d) - D(r["end"])).days <= 110]
        if q:
            out.setdefault(q[-1]["x"], []).extend(lines(rd(p)))
    return out


def back(x, n=1):
    return f"{int(x[:2]) - n:02d}{x[2:]}"


def nq(x):
    return int(x[:2]) * 4 + int(x[3])


def ytd(s):
    """누계 줄(해마다 쌓였다 되돌아감)인가"""
    up = dn = 0
    for x, v in s.items():
        a, b = s.get(f"{x[:2]}.1Q"), s.get(f"{x[:2]}.3Q")
        if x.endswith("3Q") and a and b:
            if b / a > 2.2:
                up += 1
            else:
                dn += 1
    return up > dn


def series(R):
    """[{l: 이름, h: 윗제목, s: {분기: 값}, ok, n, pct, usd}] — 전년 값이 1년 전 자료와 맞는 줄만"""
    P = {}
    for x, ls in R.items():
        cnt = {}
        for lab, v, pct, usd, h in ls:
            k = re.sub(r"[^a-z0-9%$]+", " ", re.sub(r"/ ?\(?(decrease|decline|loss)\)?|\((decrease|decline|loss)\)|\(\d\)", "", lab.lower().replace("coffeehouse", "store"))).strip()
            i = cnt[k] = cnt.get(k, -1) + 1
            if i < 6:
                P.setdefault((k, i), {})[x] = (v, pct, usd, h, lab)
    out, seen = [], set()

    def chain(m, L):
        """직전 분기 값을 나란히 적는 표 — 이웃한 두 발표가 서로 맞는 칸만"""
        pr = [(x, nx(x, -1)) for x in m if nx(x, -1) in m]
        bst = (0, {}, None)
        if len(pr) < 4:
            return bst
        for a in range(min(L, 3)):
            for b in range(min(L, 6)):
                if a == b:
                    continue
                ok = [(x, y) for x, y in pr if m[y][0][a] and abs(m[x][0][b] - m[y][0][a]) <= abs(m[y][0][a]) * 0.002]
                if len(ok) >= len(pr) * 0.75 and len(ok) > bst[0]:
                    s = {}
                    for x, y in ok:
                        s[x], s[y] = m[x][0][a], m[y][0][a]
                    bst = (len(ok), s, (a, "q", b))
        return bst

    def fit(m, a, b):
        """확인된 쌍 수와, 확인된 점만"""
        n, s = 0, {}
        for x, c in m.items():
            y = back(x)
            if y in m:
                n += 1
                try:
                    p, v = c[0][b], m[y][0][a]
                    w = c[0][a]
                except IndexError:
                    continue
                if v != 0 and w == w and abs(p - v) <= abs(v) * 0.002:
                    s[x], s[y] = w, v
        if n >= 3 and len([x for x in s if back(x) in s]) >= n * 0.75:
            for x, c in m.items():      # 짝이 되는 1년 전 자료를 못 받은 분기 — 같은 줄이 다른 해에 맞았으니 그 자료에 적힌 두 값을 쓴다
                if x not in s and back(x) not in m and max(a, b) < len(c[0]) and -min(a, b) <= len(c[0]):
                    ok = sorted(v for q, v in s.items() if q in m)
                    lo, hi = ok[0], ok[-1]
                    g = max((hi - lo) * 0.75, abs(hi) * 0.15)
                    if all(lo - g <= z <= hi + g and (z > 0 or lo <= 0) for z in (c[0][a], c[0][b])):
                        s[x] = c[0][a]
                        s.setdefault(back(x), c[0][b])
        return n, s
    def nx(x, n):
        q = nq(x) - 1 + n
        return f"{q // 4:02d}.{q % 4 + 1}Q"

    def roll(m, L):
        """최근 5개 분기를 나란히 적는 표 — 이웃한 두 발표에서 겹치는 4개 분기가 똑같아야"""
        pr = [(x, nx(x, 1)) for x in m if nx(x, 1) in m]
        bst = (0, {}, None)
        if L < 5 or len(pr) < 3:
            return bst
        for a in range(L - 4):
            for rv in (0, 1):
                g = lambda x: m[x][0][a:a + 5][::-1] if rv else m[x][0][a:a + 5]
                ok = [(x, y) for x, y in pr if len(set(g(x))) > 2 and sum(abs(p - q) <= abs(q) * 0.002 for p, q in zip(g(x)[1:], g(y)[:4])) >= 3]
                if len(ok) >= max(3, len(pr) * 0.75) and len(ok) > bst[0]:
                    s = {}
                    for x in sorted({z for w in ok for z in w}):
                        for j, v in enumerate(g(x)):
                            s[nx(x, j - 4)] = v      # 나중 발표가 고친 값 우선
                    bst = (len(ok), s, (a, "5R" if rv else "5"))
        return bst

    def grow(m, L):
        """전년 값 대신 증감률만 적는 표 — 1년 전 자료 값으로 계산한 증감률이 적힌 증감률과 맞는 칸"""
        pr = [(x, back(x)) for x in m if back(x) in m]
        bst = (0, {}, None)
        if len(pr) < 4:
            return bst
        for a in range(min(L, 6)):
            for b in range(L):
                if a == b:
                    continue
                s = {}
                for x, y in pr:
                    v, w, g = m[y][0][a], m[x][0][a], m[x][0][b]
                    if v > 0 and w > 0 and abs(g) < 300 and v != w and abs((w / v - 1) * 100 - g) <= (0.12 if g % 1 else 0.6):
                        s[x], s[y] = w, v
                if len(s) > len(bst[1]):
                    bst = (len(pr), s, (a, "%", b))
        return bst
    for (k, i), m in P.items():
        c = m[max(m)]
        lab = c[4]
        if len(m) < 3 or (FIN.search(lab) and not KEEPW.search(lab)):
            continue
        L = min(len(z[0]) for z in m.values())
        fam = [(0, 1), (1, 0), (-1, 0), (0, -1)] + [(0, q) for q in range(2, min(L, 7))] + [(-1, -q) for q in range(2, min(L, 7))] + [(-q, 0) for q in range(2, min(L, 6))]
        got = []
        best = max((fit(m, a, b) + ((a, b),) for a, b in fam if a % L != b % L), key=lambda z: len(z[1]), default=None)
        if best:
            got.append(best)
        if L >= 4:
            got.append(fit(m, -2, -1) + ((-2, -1),))      # 맨 오른쪽 두 칸 = 기말 잔량(점포 수 등)
        z = roll(m, L)
        if z[2]:
            got.insert(0, z)
        elif (not best or len(best[1]) < 5) and L >= 2:
            z = chain(m, L)
            if z[2]:
                got.append(z)
            z = grow(m, L)
            if z[2] and len(z[1]) >= z[0] * 0.75:
                got.append(z)
        for n, s, ab in got:
            s = {x: v for x, v in s.items() if v == v}
            if len(s) < 5 or n < 3 or len(s) < n * 0.6:
                continue
            s = dict(sorted(s.items()))
            z = tuple(s.values())
            if len(set(z)) < 3 or ytd(s) or z[-6:] in seen:
                continue
            seen.add(z[-6:])
            out.append({"l": lab, "h": c[3], "s": s, "n": n, "at": ab, "pct": c[1], "usd": c[2]})
    return out


def nk(lab):
    return re.sub(r"[^a-z0-9%$]+", " ", re.sub(r"/ ?\(?(decrease|decline|loss)\)?|\((decrease|decline|loss)\)|\(\d\)", "", lab.lower().replace("coffeehouse", "store"))).strip()


def sig(v):
    """뜻있는 숫자가 몇 자리인가 — 자리가 많을수록 우연히 같을 일이 없다"""
    return len(f"{abs(v):.10g}".replace(".", "").strip("0"))


def same(a, b, t=0.0015):
    return b != 0 and abs(a - b) <= abs(b) * t


STOP = {"the", "of", "and", "in", "for", "per", "at", "end", "period", "total", "number", "quarter", "average", "millions", "thousands", "a", "to", "as", "s"}


def wset(k):
    return {w for w in k.split() if w not in STOP and not w.isdigit()} or set(k.split())


def follow(R, z, skip=()):
    """고른 줄 하나를 옛 분기로 잇는다. 나중 자료에 적힌 「1년 전 값」이 그때 자료의 「이번 값」과 같은 줄만 따라가고,
    그런 짝이 없는 분기는 이름·자리·범위가 모두 맞는 줄이 하나뿐일 때만 쓴다. → (이은 값, 짝이 맞은 수)"""
    s = dict(z["s"])
    a, b = (list(z["at"]) + [None, None])[:2] if isinstance(z["at"], (list, tuple)) else (0, 1)
    base = {"5": (a + 4 if a >= 0 else a, a), "5R": (a, a + 4)}.get(b, (a, b if isinstance(b, int) else None))
    lay, K, ords, hit = {}, {nk(z["l"]): 0}, {}, 0
    W = wset(nk(z["l"]))
    pc = bool(z.get("pct")) or z.get("u") in ("%", "%p")
    N = {}
    sq = lambda t: "q" if re.search("sequential|quarter[- ]over|linked", t[-150:], re.I) else "y" if re.search("year[- ]over|y/y|yoy", t[-150:], re.I) else ""
    hz = sq(z.get("h") or "")
    for x, ls in R.items():
        c = {}
        for lab, v, pct, usd, h in ls:
            k = nk(lab)
            if hz and sq(h) and sq(h) != hz:      # 전분기 증감률 표와 1년 전 증감률 표를 섞지 않는다
                continue
            w = wset(k)
            if re.search(r"billion to|million to|guidance|outlook|\bto \$?\d[\d.,]*%? ?(billion|million)?$|full year 20", h[-90:], re.I) and "months" not in h[-90:]:
                continue
            if k and len(W & w) / len(W | w) >= 0.34:
                i = c[k] = c.get(k, -1) + 1
                N.setdefault(x, []).append((k, i, v, pct, len(W & w) / len(W | w)))

    def rng(x, v):
        y = sorted(s, key=lambda q: abs(nq(q) - nq(x)))[:6]
        m = [s[q] for q in y]
        lo, hi = min(m), max(m)
        if pc or lo < 0:
            g = max(hi - lo, abs(hi) * 0.5, 2 if pc else 0)
            return lo - 2 * g <= v <= hi + 2 * g
        return v > 0 and lo * 0.55 <= v <= hi * 1.8

    def prior(k, v, cur, f, x):
        """그 줄에서 1년 전 값이 든 칸"""
        L = len(v)
        o = lay.get((k, L)) or lay.get(k) or {}
        js = [q for q in o if o[q] >= max(o.values()) * 0.25] or ([(base[0], base[1])] if base[1] is not None else [])
        return {round(v[j] * f, 4) for i, j in js if -L <= i < L and -L <= j < L and i % L != j % L and same(v[i] * f, cur) and rng(back(x), v[j] * f)}
    for turn in (0, 1, 2):
        for x in sorted(N, reverse=True):
            y = back(x)
            if x in skip:
                continue
            got = {}
            if x in s:
                for k, i, v, pct, sm in N[x]:
                    L = len(v)
                    for f in (1, 1000, 0.001):
                        if f != 1 and sig(s[x]) < 4:
                            continue
                        for c in {base[0], 0, 1, -1, L - 2, 4}:
                            if not -L <= c < L or not same(v[c] * f, s[x]):
                                continue
                            if k not in K and not (sig(s[x]) >= 3 and sm >= 0.5 or sig(s[x]) >= 4):
                                continue
                            if y in s:
                                for j in range(L):
                                    if j != c % L and same(v[j] * f, s[y]):
                                        for q in ((k, L), k):
                                            o = lay.setdefault(q, {})
                                            o[(c if c >= 0 else c, j)] = o.get((c, j), 0) + 1
                                        K[k] = K.get(k, 0) + 1
                                        ords.setdefault(k, {})[x] = i
                                        break
                            else:
                                for p in prior(k, v, s[x], f, x):
                                    got.setdefault(p, []).append((k in K, k, i))
                if y not in s and not got and turn:      # 나중에 조금 고쳐 적은 값 — 이름이 같은 줄이 하나뿐이면 그 줄의 1년 전 값
                    g = {}
                    for k, i, v, pct, sm in N[x]:
                        if k in K and abs(v[0] - s[x]) <= (1 if pc else abs(s[x]) * 0.1):
                            for p in prior(k, v, v[0], 1, x):
                                g.setdefault(p, []).append((True, k, i))
                    got = g if len(g) == 1 else {}
                if y not in s and y in N:      # 그때 자료에 같은 이름 줄이 있는데 그 값이 없으면(누계 칸 등) 버린다
                    own = [w for k, i, v, pct, sm in N[y] if k in K for w in v[:6]]
                    if own:
                        got = {p: r for p, r in got.items() if any(abs(p - w * f) <= (1 if pc else abs(p) * 0.1) for w in own for f in ((1,) if pc else (1, 1000, 0.001)))}
                if y not in s and got:
                    n = max(len(set((r[1], r[2]) for r in rs)) for rs in got.values())
                    g = {p: rs for p, rs in got.items() if len(set((r[1], r[2]) for r in rs)) == n}
                    got = g if len(g) == 1 and n > 1 else got
                    if len(got) > 1:      # 같은 이름이 여러 줄(사업부별)이면 늘 오던 순서의 줄
                        g = {p: [r for r in rs if r[0] and ords.get(r[1]) and max(ords[r[1]].values(), key=list(ords[r[1]].values()).count) == r[2]] for p, rs in got.items()}
                        g = {p: rs for p, rs in g.items() if rs}
                        got = g if len(g) == 1 else {}
                    if got:
                        p, rs = next(iter(got.items()))
                        if rs[0][0] or sig(s[x]) >= 4:
                            s[y] = p
                            hit += 1
                            K.setdefault(rs[0][1], 0)
            elif turn:      # 앞뒤로 이어 줄 자료가 없는 분기
                for k, i, v, pct, sm in N[x]:
                    if k not in K or pct != pc and pc:
                        continue
                    o = lay.get((k, len(v))) or {}
                    o = max(o, key=o.get) if o else None
                    if not o or not -len(v) <= o[0] < len(v):
                        continue
                    c, p = v[o[0]], v[o[1]]
                    if y in s and not same(p, s[y], 0.03):
                        continue
                    if rng(x, c) and (y in s or rng(y, p)):
                        got.setdefault((c, p), []).append((k, i))
                if len(got) > 1:
                    got = {q: r for q, r in got.items() if any(ords.get(k) and set(ords[k].values()) == {i} and len(ords[k]) > 2 for k, i in r)}
                if len(got) == 1:
                    (c, p), r = next(iter(got.items()))
                    s[x] = c
                    s.setdefault(y, p)
    return dict(sorted(s.items())), hit


def legit(R, z, x, val):
    """표에서 온 값이 제자리 값인가 — 그 분기 자료에 있거나, 없으면 1년 뒤 자료의 「1년 전」 칸에 있어야"""
    W, y = wset(nk(z["l"])), f"{int(x[:2]) + 1:02d}{x[2:]}"
    ok = lambda lab: len(W & wset(nk(lab))) / len(W | wset(nk(lab))) >= 0.34
    hit = lambda a: any(same(a * f, val) or a == val for f in (1, 1000, 0.001))
    if x in R and any(ok(lab) and any(hit(a) for a in v) for lab, v, *_ in R[x]):
        return True
    if y not in R:
        return True
    at = z["at"] if isinstance(z["at"], (list, tuple)) else (0, 1)
    if not all(isinstance(q, int) for q in at) and any(ok(lab) and any(hit(a) for a in v) for w in R if 0 < nq(w) - nq(x) <= 3 for lab, v, *_ in R[w]):
        return True      # 다섯 분기 표에서 1년 뒤 분기가 나오기 전 자료에도 있는 값
    if val and sig(val) >= 3 and z["s"].get(y) == val:      # 1년 뒤 값과 똑같다 = 새로 생긴 줄의 이번 값을 1년 전으로 잘못 읽은 것
        return False
    if not all(isinstance(q, int) for q in at):      # 다섯 분기 표 등 — 뒤 네 분기 자료 어디든
        q = nq(x)
        return any(ok(lab) and any(hit(a) for a in v) for w in R if 0 < nq(w) - q <= 4 for lab, v, *_ in R[w])
    big = nz = 0
    for lab, v, *_ in R[y]:
        if ok(lab):
            big += any(hit(a) for a in v)
            nz += any(-len(v) <= b < len(v) and hit(v[b]) for b in {at[1], 1, 2} if not any(a != a for a in v[:max(b, 0)]))
    return bool(nz or not big)


LONG1 = re.compile(r"(?im)^\W*[^\n$.]{0,60}(?:(?:six|nine|twelve) months|(?:26|39|52|53) weeks|(?:fiscal )?years?) ended[^\n$.]{0,60}(?:three months|(?:12|13|14) weeks|(?:fiscal )?quarters?) ended[^\n]*$")


def ytdfix(T, z):
    """누계(연간)가 앞, 분기가 뒤에 있는 표에서 누계 칸을 집었으면 분기 칸으로 바꾼다. 어느 칸인지 모르면 뺀다"""
    out, lb = {}, z["l"][:40]
    rx = re.compile(r"(?m)^\W*" + re.escape(lb) + r"[^\n]*$")
    for x, y in z["s"].items():
        new = y
        for q, k in ((x, 0), (f"{int(x[:2]) + 1:02d}{x[2:]}", 1)):
            t, hit = T.get(q) or "", False
            hs = [h for h in LONG1.finditer(t)] if x[3] != "1" else []
            for m in rx.finditer(t) if hs else []:
                c = cells(m[0].strip()[len(lb):])
                if len(c) <= k or not same(c[k], y, 1e-6):
                    continue
                if len(c) < 4:      # 잔액처럼 칸이 둘뿐인 줄에는 누계가 없다
                    hit = True
                    break
                h = next((h for h in reversed(hs) if h.end() <= m.start() < h.end() + 4000), None)
                if h and re.search(r"(?i)(months|weeks|quarters?|years?) ended", t[h.end():m.start()]):
                    h = None
                if h:
                    d = [w for w in re.findall(r"20\d\d", " ".join(t[h.end():m.start()].split("\n")[:4]))][:len(c)]
                    j = d.index(d[k], k + 1) if len(d) == len(c) and d[k] in d[k + 1:] else None
                    new = c[j] if j is not None and c[j] == c[j] else None
                hit = True
                break
            if hit:
                break
        if new is not None:
            out[x] = new
    return out


def rebase(R, z):
    """1년 뒤 자료의 「1년 전」 칸이 우리 값과 다르면 그 값으로 바꾼다 — 사업 매각·구분 변경으로 고쳐 적었거나 우리가 딴 분기 칸을 집은 것.
    앞 분기 칸을 1년 전 칸으로 읽은 값(세 분기 뒤 값과 똑같고 그때 자료에 없는 것)은 뺀다"""
    at, s0, k0 = z["at"], z["s"], nk(z["l"])
    if not isinstance(at, (list, tuple)) or not isinstance(at[0], int):
        return s0
    a, b, pc, s = at[0] + (4 if len(at) > 1 and at[1] == "5" and at[0] >= 0 else 0), at[1] if len(at) > 1 and isinstance(at[1], int) else None, z.get("pct") or z.get("u") in ("%", "%p"), dict(s0)
    row = {x: [w for lab, w, *_ in ls if nk(lab) == k0 and -len(w) <= a < len(w)] for x, ls in R.items()}
    nxt = lambda x: f"{int(x[:2]) + 1:02d}{x[2:]}"
    dup = lambda x: sig(s[x]) >= 3 and not pc and any(q != x and s[q] == s[x] and abs(nq(q) - nq(x)) <= 6 for q in s)
    for turn in (0, 1) if b is not None else ():
        P, good, bad = {}, {}, {}
        for x, v in s.items():
            y = nxt(x)
            if y not in s or sig(s[y]) < 3:
                continue
            t = 1e-6 if dup(x) else 0.03
            g = next((g for t0 in (s[y], s0[y]) if (g := {(len(w), w[b]) for w in row.get(y, []) if -len(w) <= b < len(w) and same(w[a], t0)})), None)
            if not g:
                continue
            if any(abs(p - v) <= 0.5 if pc else same(v, p, t) for L, p in g):
                for L in {L for L, p in g}:
                    good[L] = good.get(L, 0) + 1
            elif len({p for L, p in g}) == 1:
                L, p = min(g)
                bad[L] = bad.get(L, 0) + 1
                if p == p and p * v > 0 and (pc or 0.4 <= p / v <= 2.5):
                    P[x] = (L, p)
        vs = [p for L, p in P.values()]
        # 그 칸이 정말 1년 전 칸인지: 맞는 분기가 여럿 있어야. 같은 값이 두 분기에 나오면 연말 잔액 칸
        s = {x: P[x][1] if x in P and vs.count(P[x][1]) == 1 and good.get(P[x][0], 0) >= max(2, bad[P[x][0]] // 2) else v for x, v in s.items()}
    by = {nq(x): x for x in s}
    for x in list(s):
        q = by.get(nq(x) + 3)
        if sig(s[x]) < 3 or not q or q not in s or s[q] != s[x] or any(same(w[a], s[x], 1e-6) for w in row.get(x, [])):
            continue
        if row.get(x) or not any(sum(same(c, s[x], 1e-6) for c in w) > 1 for w in row.get(nxt(x), [])):
            s.pop(x)
    # 표의 둘째 칸이 늘 앞 분기인 지표: 그 칸 값이 1년 전 값으로 들어간 분기(앞 분기 자료가 없어 위에서 못 잡은 것)를 뺀다
    m = [same(w[a + 1], s[by[nq(y) - 1]], 1e-6) for y in s if by.get(nq(y) - 1) in s for w in row.get(y, []) if same(w[a], s[y]) and len(w) > a + 2]
    if a >= 0 and len(m) >= 4 and sum(m) >= len(m) * 0.6:
        for x in list(s):
            y = nxt(x)
            if sig(s[x]) >= 3 and y in s and by.get(nq(y) - 1) not in s and not row.get(x) and any(len(w) > a + 2 and same(w[a], s[y]) and w[a + 1] == s[x] and w[a + 2] != s[x] for w in row.get(y, [])):
                s.pop(x)
    return s


def _in(ls, v, rx):
    """그 이름이 든 줄에 이 숫자가 그대로 있나 → 줄 번호들 (그 분기 자료가 없으면 None)"""
    if ls is None:
        return None
    a = abs(v)
    f = {q for k in range(4) for w in [f"{a:,.{k}f}"] if abs(float(w.replace(",", "")) - a) < 1e-6 * max(a, 1) for q in (w, w.replace(",", ""))}
    nx = re.compile(r"(?<![\d.,])(?:" + "|".join(map(re.escape, f)) + r")(?!\d|,\d|\.\d)")
    return [i for i, ln in enumerate(ls) if rx.search(ln) and nx.search(ln)]


def guard(TX, z, R, far2, late=()):
    """표에서 새로 이은 칸 점검 — ① 자기 분기·1년 뒤 자료 어디에도 그 줄 그 숫자가 없으면 ② 이웃과 크기가 동떨어졌는데 두 자료가 같이 뒷받침하지 않으면
    ③ 1년 뒤 자료에만 있는데 그 표가 2년 넘게 떨어진 해를 견주면(코로나 때 「2021 vs 2019」) ④ 자기 분기 자료의 1년 전 칸에 적힌 숫자면 뺀다"""
    s, s0, o = z["s"], z["s0"], {}
    pc = z.get("pct") or z.get("u") in ("%", "%p")
    w = re.findall(r"[A-Za-z]{3,}", z["l"])[:3]
    rx = re.compile(".*".join(map(re.escape, w)) or ".", re.I)
    L = {x: t.split("\n") for x, t in TX.items()}
    at, k0 = z["at"], nk(z["l"])
    p, q1 = (at[0], at[1]) if len(at) > 1 and isinstance(at[0], int) and isinstance(at[1], int) else (0, 1)
    for x, v in s.items():
        if x in s0:
            o[x] = v
            continue
        y = f"{int(x[:2]) + 1:02d}{x[2:]}"
        a, b = _in(L.get(x), v, rx), _in(L.get(y), v, rx)
        row = lambda q: any(nk(lab) == k0 and any(same(n, v, 1e-6) for n in c) for lab, c, *_ in R.get(q, []))
        a, b = a or row(x), b or row(y)
        if not a and not b:
            continue
        W = [c for lab, c, *_ in R.get(x, []) if nk(lab) == k0 and len(c) > max(p, q1) and min(p, q1) >= -len(c)]
        if W and sig(v) >= 2 and any(same(c[q1], v, 1e-6) for c in W) and not any(same(c[p], v, 1e-6) for c in W):
            continue
        nb = sorted(abs(u) for q, u in s.items() if q != x and abs(nq(q) - nq(x)) <= 5)
        m = nb[len(nb) // 2] if nb else 0
        if not pc and m and not 0.4 <= abs(v) / m <= 2.5 and not (a and b):
            continue
        if not a:
            if x in late:
                continue
            if sig(v) >= 3 and s.get(back(x)) == v:
                far2[x] = far2.get(x, 0) + 1
                continue
            far = []
            for i in b if isinstance(b, list) else ():
                for j in range(i, max(-1, i - 60), -1):
                    d = list(dict.fromkeys(int(q) for q in re.findall(r"\b(?:20|[1-4]Q ?'?(?:20)?|Q[1-4] ?'?(?:20)?|FY ?'?(?:20)?)([12]\d)\b(?![.,]\d|%)", " ".join(L[y][max(0, j - 1):j + 1]))))
                    if len(d) >= 2:
                        far.append(abs(d[0] - d[1]) >= 2)
                        break
            if far and all(far):
                far2[x] = far2.get(x, 0) + 1
                continue
        o[x] = v
    return o


def _long(tk):
    pf = os.path.join(KPI, "pick", tk + ".json")
    v = load(pf, []) or []
    R = read(tk) if any(z.get("at") != "글" for z in v) else {}
    TX = texts(tk) if v else {}
    T = {x: nums(t) for x, t in TX.items()} if any(z.get("at") == "글" for z in v) else {}
    out, got, W, far2 = [], [], rare(T) if T else None, {}
    for z in v:
        z.setdefault("s0", z["s"])      # 처음 고른 값은 남겨 두고 늘 거기서 다시 잇는다
        if z.get("at") == "글":
            z["s"], g = echo(T, {**z, "s": z["s0"]}, W=W)
            got.append((z, g))
            continue
        z["s0"] = {x: v for x, v in z["s0"].items() if legit(R, z, x, v)}
        s, hit = follow(R, {**z, "s": z["s0"]})
        s = {x: v for x, v in s.items() if x in z["s0"] or legit(R, z, x, v)}
        out.append((z["ko"], len(z["s0"]), len(s), hit))
        z["s"] = guard(TX, {**z, "s": rebase(R, {**z, "s": ytdfix(TX, {**z, "s": s})})}, R, far2)
    late = {x for x, n in far2.items() if n >= 2}      # 지표 둘 이상이 걸린 분기 = 그 자료가 통째로 2년 전과 견준 것
    for z in v if late else ():
        if z.get("at") != "글":
            z["s"] = guard(TX, z, R, {}, late)
    seen = {}
    for z, g in got:                   # 두 지표가 같은 분기에 같은 숫자를 집었으면 어느 문장인지 못 가린 것 — 둘 다 뺀다
        for x, n in g.items():
            seen[(x, n)] = seen.get((x, n), 0) + 1
    for z, g in got:
        z["s"] = {x: n for x, n in z["s"].items() if x not in g or seen[(x, n)] < 2}
        out.append((z["ko"], len(z["s0"]), len(z["s"]), len(g)))
    json.dump(v, open(pf, "w", encoding="utf-8"), ensure_ascii=False)
    return tk, out


def _sig(tk):
    """이 회사의 원문 수와 고른 값 — 달라진 것이 없으면 다시 잇지 않는다"""
    v = load(os.path.join(KPI, "pick", tk + ".json"), []) or []
    n = [os.path.getsize(p) for p in glob.glob(os.path.join(REL, tk, "*.gz"))]
    return f"h{len(n)}-{sum(n)}-" + hashlib.md5(json.dumps([[z["ko"], z.get("s0", z["s"])] for z in v], sort_keys=True).encode()).hexdigest()[:12]


def longer(codes):
    """고른 지표를 받아 둔 옛 자료로 잇는다 — pick/<티커>.json 의 s 를 늘린다"""
    from concurrent.futures import ProcessPoolExecutor
    lf = os.path.join(CA, "_us_todo", "longed.json")
    sg = load(lf, {}) or {}
    todo = codes or [t for t in sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(KPI, "pick", "*.json"))) if sg.get(t) != _sig(t)]
    n = m = 0
    with ProcessPoolExecutor(int(os.environ.get("KPI_JOBS", 2))) as ex:
        for i, (tk, o) in enumerate(ex.map(_long, todo, chunksize=4)):
            sg[tk] = _sig(tk)
            if i % 40 == 39:
                json.dump(sg, open(lf, "w", encoding="utf-8"))
            n += sum(r[1] for r in o)
            m += sum(r[2] for r in o)
            if codes:
                print(tk, o, flush=True)
    json.dump(sg, open(lf, "w", encoding="utf-8"))
    print("회사", len(todo), "· 점", n, "→", m)


NUMW = re.compile(r"(\()?(?:([-−])\s?)?(\$)?\s?(\d[\d,]*\.?\d*)\s?(%|percent\b|basis points|bps|thousand\b|million\b|billion\b|trillion\b)?", re.I)
SC = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
DOWN = re.compile(r"decreas|declin|\bdown\b|lower|loss(es)? of|lost|fell|reduc|negative|contract(ed|ion)", re.I)
UP = re.compile(r"increas|\bup\b|grew|growth|higher|rose|gain|added|improv", re.I)


def words(t):
    return re.findall(r"[a-z]+(?:[-'’][a-z]+)*|#|\$|%|\||;", re.sub(r"\d[\d,.]*", "#", t.lower().replace("\t", " | ")))


def nums(text):
    """글 속 숫자마다 (값, 뒤에 붙은 말, 앞 말 여덟, 뒷말 여섯, 부호)"""
    out = []
    for m in NUMW.finditer(text):
        try:
            v = float(m[4].replace(",", "").rstrip("."))
        except ValueError:
            continue
        u = (m[5] or "").lower().replace("percent", "%")
        a, b = text[max(0, m.start() - 110):m.start()], text[m.end():m.end() + 80]
        a = re.split(r"[.;•]\s|\n", a)[-1] if "\t" not in a[-60:] else a.split("\n")[-1]
        b = re.split(r"[.;•]\s|\n", b)[0]
        c = a[-45:]
        dn, up = [x.end() for x in DOWN.finditer(c)], [x.end() for x in UP.finditer(c)]
        neg = bool(m[2]) or bool(m[1] and re.match(r"\s?%?\)", b)) or bool(dn and (not up or dn[-1] > up[-1]))
        out.append((v * SC.get(u, 1), u, words(a)[-8:], words(b)[:6], neg, bool(m[3]), m.start()))
    return out


DULL = {"#", "|", "the", "of", "a", "and", "in", "to", "%", "$", ";"}


def rare(T):
    """말마다 드문 정도 0~1 — 어디에나 나오는 말(revenue, increased)보다 azure 같은 말이 결정적이다"""
    c, n = {}, 0
    for ls in T.values():
        for z in ls:
            n += 1
            for w in set(z[2]) | set(z[3]):
                c[w] = c.get(w, 0) + 1
    return {w: math.log((n + 1) / (k + 1)) / math.log(n + 2) for w, k in c.items()}


def near(p, q, W=None):
    """두 자리의 앞뒤 말이 얼마나 닮았나 0~1"""
    if p[1] != q[1] and not {p[1], q[1]} <= {"", "%"} or p[5] != q[5]:
        return 0
    s = t = 0
    A, B = p[2][::-1], q[2][::-1]
    for i, w in enumerate(A):
        z = (W.get(w, 1) if W else 1) / (1 + i * 0.35) * (0.3 if w in DULL else 1)
        t += z
        if w in B[max(0, i - 2):i + 3]:
            s += z * (1 if i < len(B) and B[i] == w else 0.75)
    for i, w in enumerate(p[3]):
        z = (W.get(w, 1) if W else 1) * 0.7 / (1 + i * 0.4) * (0.3 if w in DULL else 1)
        t += z
        if w in q[3][max(0, i - 1):i + 2]:
            s += z
    return s / t if t else 0


def echo(T, z, low=0.85, gap=0.15, W=None, bad=0.1):
    """문장으로 적는 지표를 옛 분기로 — 가까운 분기 문장과 앞뒤 말이 가장 닮은 숫자 하나. 두 번째 후보(다른 값)와 차이가 없으면 비운다.
    먼저 아는 분기를 하나씩 가리고 맞혀 봐서 틀리는 지표(비슷한 문장이 여럿인 것)는 아예 잇지 않는다"""
    s, ctx, got = dict(z["s"]), {}, {}
    fmt = {}
    for x, v in s.items():
        for n in T.get(x, []):
            if same(n[0], abs(v), 1e-6):
                ctx.setdefault(x, []).append(n)
                fmt[(n[1], n[5])] = fmt.get((n[1], n[5]), 0) + 1
    if len(ctx) < 3:
        return s, got
    if len(ctx) < 5:      # 본보기가 적으면 더 닮아야
        low, gap = low + 0.05, gap + 0.05
    pct = z.get("u") in ("%", "%p")

    def tops(cx):
        rep = lambda c, x: sum(max((near(c, d, W) for d in cx[q]), default=0) for q in cx if q != x) / max(1, len(cx) - 1)
        return {x: sorted(cs, key=lambda c: -rep(c, x))[:2] for x, cs in cx.items()}

    def pick(x, best, s):
        nb = sorted(best, key=lambda q: abs(nq(q) - nq(x)))[:5]
        nb = [c for q in nb for c in best[q]]
        y = [abs(s[q]) for q in sorted(s, key=lambda q: abs(nq(q) - nq(x)))[:4]]
        rk = {}
        key = {w for c in nb for w in c[2] + c[3]} - DULL
        need = min(1, len(key))
        for n in T[x]:
            if len(key.intersection(n[2] + n[3])) < need:      # 겹치는 말이 거의 없으면 볼 것도 없다(빠르게)
                continue
            if not pct and not min(y) * 0.45 <= n[0] <= max(y) * 1.9 or pct and n[0] > max(y) * 3 + 15 or (n[1], n[5]) not in fmt:
                continue
            r = sorted((near(c, n, W) for c in nb), reverse=True)[:3]
            r = sum(r) / len(r)
            k = -n[0] if n[4] and pct else n[0]
            if not pct and sig(k) >= 4 and k in s.values():      # 다른 분기 값이 나란히 적힌 표
                continue
            if r > rk.get(k, (0,))[0]:
                rk[k] = (r, n)
        o = sorted(rk.items(), key=lambda q: -q[1][0])
        if o and o[0][1][0] >= low and (len(o) < 2 or o[0][1][0] - o[1][1][0] >= gap):
            return o[0][0], o[0][1][1]

    ok = no = 0
    for x in sorted(ctx, key=nq)[-8:]:
        r = pick(x, tops({q: c for q, c in ctx.items() if q != x}), {q: v for q, v in s.items() if q != x})
        if r:
            ok, no = (ok + 1, no) if same(r[0], s[x], 1e-6) else (ok, no + 1)
    if ok < 2 or no > bad * (ok + no):
        return s, got
    best = tops(ctx)
    for x in sorted((q for q in T if q not in s), key=lambda q: -nq(q)):
        r = pick(x, best, s)
        if r:
            s[x] = got[x] = r[0]
            best[x] = [r[1]]
    return dict(sorted(s.items())), got


def texts(tk):
    f, T = load(os.path.join(KEEP, tk + ".json.gz")), {}
    for p in sorted(glob.glob(os.path.join(REL, tk, "*.gz"))):
        q = [r for r in full(f or {}) if 5 <= (D(os.path.basename(p)[:10]) - D(r["end"])).days <= 110]
        if q:
            T[q[-1]["x"]] = T.get(q[-1]["x"], "") + "\n" + rd(p).replace("\xa0", " ")
    return T


def _cand(tk):
    R = read(tk)
    c = [r for r in series(R) if max(r["s"]) >= max(R)] if R else []      # 최근 발표에도 있는 줄만
    json.dump(c, open(os.path.join(KPI, "cand", tk + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    return tk, len(R), len(c)


def cand(codes):
    """걸러 낸 후보 줄 → _us_kpi/cand/<티커>.json. 원문이 새로 들어온 회사만(티커를 주거나 ALL 이면 다시)"""
    from concurrent.futures import ProcessPoolExecutor
    od = os.path.join(KPI, "cand")
    os.makedirs(od, exist_ok=True)

    def old(tk):
        p = os.path.join(od, tk + ".json")
        f = glob.glob(os.path.join(REL, tk, "*.gz"))
        return f and (not os.path.exists(p) or os.path.getmtime(p) < max(map(os.path.getmtime, f)))
    al = sorted(os.listdir(REL))
    todo = al if codes == ["ALL"] else codes or [t for t in al if old(t)]
    with ProcessPoolExecutor(2) as ex:
        for tk, q, c in ex.map(_cand, todo, chunksize=2):
            print(tk, q, "분기", c, "줄", flush=True)


def ask(per, start, every=False):
    """고르기 묶음 — 후보 줄을 번호로 보여 준다. 고른 결과(번호·한국어 이름·단위·배수)만 받고 숫자는 여기서 넣는다"""
    od = os.path.join(CA, "_us_todo")
    st = sorted(json.load(open(os.path.join(ROOT, "docs", "data", "us", "all.json"), encoding="utf-8"))["stocks"], key=lambda s: -(s.get("mcap") or 0))
    k, buf, n = start, [], 0
    L = load(LINK, {}) or {}
    af = os.path.join(od, "asked.json")
    asked = load(af, {}) or {}
    wait = []
    for s in st:
        tk = s["tk"]
        w = [f"{d}_{i}" for d, us in sorted(L.get(tk, {}).items(), reverse=True)[:12] for i, x in enumerate(us[:3]) if not i or not re.search(r"presentation|slides|deck|transcript", x, re.I)]
        if sum(not os.path.exists(os.path.join(REL, tk, x + ".txt.gz")) for x in w) > max(1, len(w) * 0.15) and not every:
            wait.append(tk)      # 아직 받는 중 — 다 모이면 고른다
            continue
        c = load(os.path.join(KPI, "cand", tk + ".json"), []) or []
        hv = load(os.path.join(KPI, "pick", tk + ".json"), []) or []
        if not c or len(hv) > 4 or len(c) < asked.get(tk, -5) * 1.3 + 5:
            continue      # 이미 골랐거나, 물어봤는데 쓸 것이 없던 회사(후보가 크게 늘면 다시 묻는다)
        asked[tk] = len(c)
        q = (load(os.path.join(ROOT, "docs", "data", "us", "q10", tk + ".json"), {}) or {}).get("q") or [{}]
        buf.append(f"\n## {tk} {s.get('en') or s['name']} | latest quarter sales = {q[-1].get('s')} (x100 million USD)" + (f" | already have: {', '.join(z['ko'] for z in hv)}" if hv else ""))
        for i, r in enumerate(c[:70]):
            buf.append(f"{i} | {r['l'][:80]} | {'%' if r['pct'] else '$' if r['usd'] else ''} | {r['h'][-110:]} | {len(r['s'])}q | {', '.join(f'{v:g}' for v in list(r['s'].values())[-5:])}")
        n += 1
        if n % per == 0:
            open(os.path.join(od, f"pick_{k}.txt"), "w", encoding="utf-8").write("\n".join(buf))
            k, buf = k + 1, []
    if buf:
        open(os.path.join(od, f"pick_{k}.txt"), "w", encoding="utf-8").write("\n".join(buf))
        k += 1
    json.dump(asked, open(af, "w", encoding="utf-8"))
    print("회사", n, "· 묶음", start, "~", k - 1, "· 자료 기다림", len(wait))


KW = re.compile(re.sub(r"\n\s*", "", r"""subscri|\busers?\b|active (people|users|accounts|customers|clients)|\bDAP\b|\bMAU|\bDAU|net add|net (new|account)|churn|\bAR[PM]U|\bARPA|\bARR\b|recurring|retention|remaining performance|\bRPO\b|backlog|book-to-bill|bookings|billings|\borders\b|
    payments? volume|cross-border|processed trans|transactions|\bGMV|gross (merchandise|booking|transaction)|nights|rooms?\b|RevPAR|occupan|ADR\b|comparable|same[- ](store|property|center|restaurant|facility)|like-for-like|traffic|ticket|stores?\b|warehouses?\b|restaurants|members|membership|renewal rate|
    production|MBOE|\bBOE|per barrel|per day|realized price|per pound|per ounce|\bounces|\bpounds|\btons?\b|tonnes|throughput|utiliz|GWh|gigawatt|\bGW\b|\bMW\b|deliver(ed|ies)|shipments?|\bunits\b|volumes?\b|price/mix|organic|constant currency|average (price|revenue|selling)|capacity|
    leas(ed|es|ing)|square feet|rent (growth|change)|spreads?\b|net effective|NOI\b|FFO|procedures|installed base|placements|net interest margin|\bNIM\b|efficiency ratio|combined ratio|\bAUM|assets under|net (in)?flows|deposits|loans|CET1|charge-off|premiums written|policies|customers|clients|merchants|drivers|trips|miles|load factor|passengers|cruise|headcount|employees"""), re.I)


def _say(job):
    """한 회사의 발표문에서 지표가 든 문장·줄만 — job = (티커, 이름, 최근 몇 분기, 분기마다 몇 자, 이것만 볼 말, 볼 분기)"""
    tk, nm, last, room, only, want = job
    f = load(os.path.join(KEEP, tk + ".json.gz"))
    Q = {}
    for p in sorted(glob.glob(os.path.join(REL, tk, "*.gz"))):
        q = [r for r in full(f) if 5 <= (D(os.path.basename(p)[:10]) - D(r["end"])).days <= 110]
        if q and (not want or q[-1]["x"] in want):
            Q.setdefault(q[-1]["x"], []).append(rd(p))
    out, rx = [], re.compile(only, re.I) if only else KW
    for x in sorted(Q)[-last:]:
        got, seen, z = [], set(), 0
        for t in Q[x]:
            for ln in t.replace("\xa0", " ").split("\n"):
                tab = "\t" in ln
                for w in [ln] if tab else re.split(r"(?<=[a-z)%\"”][.;]) +(?=[A-Z•])", ln):
                    w = re.sub(r"[ \t]+", " ", w).strip()
                    if not 12 < len(w) < 700 or not rx.search(w) or not re.search(r"\d", re.sub(r"\b20\d\d\b", "", w)):
                        continue
                    if re.search(r"\bexpects?\b|guidance|outlook|forward-looking|anticipat|conference call|webcast|weighted|per diluted|GAAP|dividend|repurchase|founded|headquarter|is a leading", w, re.I):
                        continue
                    key = re.sub(r"\W+", "", w)[:60]
                    if key in seen or z + len(w) > room:
                        continue
                    seen.add(key)
                    got.append(("| " if tab else "") + w[:420])
                    z += len(got[-1])
        if got:
            out.append(f"### {x}\n" + "\n".join(got))
    return tk, out if len(out) >= (1 if want else 4) else [], f"\n## {tk} {nm}\n" + "\n".join(out)


def _five(job):
    """최근 다섯 분기 발표문에서 숫자가 든 줄 — 맨 최근 것은 넉넉히, 앞 네 분기는 맨 최근 줄과 닮은 줄만"""
    tk, nm, have = job
    T = texts(tk)
    qs = sorted(T)[-5:]
    if len(qs) < 4:
        return tk, ""
    U = {}
    for x in qs:
        u, seen = [], set()
        for ln in T[x].split("\n"):
            if len(ln) > 260 and "\t" not in ln and len(re.findall(r"\d", ln)) > 40:      # 한 줄로 뭉친 표
                u += ["| " + m[0].strip() for m in GLUE.finditer(ln)]
            u += [("| " if "\t" in ln else "") + re.sub(r"\s+", " ", w.replace("\t", " ")).strip() for w in ([ln] if "\t" in ln else re.split(r"\s?[•●▪◦■]\s?|(?<=[a-z)%”\"\d][.;])\s+(?=[A-Z])|(?<=[a-z\d%][,.]”)\s+|\s(?=“)", ln))]
        z = []
        for w in u:
            k = re.sub(r"\W+", "", w)[:70]
            if not 10 < len(w) < 420 or k in seen or not re.search(r"\d", re.sub(r"\b20\d\d\b|\(\d\)", "", w)):
                continue
            if re.search(r"\bexpects?\b|guidance|outlook|forward-looking|anticipat|conference call|webcast|weighted|diluted|dividend|repurchase|founded|headquarter|per share|\bEPS\b|\bEBITDA|(six|nine|twelve) months|http|www\\.|telephone|\\(\\d{3}\\)".replace("\\\\", "\\"), w, re.I):
                continue
            if w[0] == "|" and FIN.search(w) and not KEEPW.search(w) or re.search(r"year[- ]to[- ]date", w, re.I) and "quarter" not in w:
                continue
            seen.add(k)
            z.append(w)
        U[x] = z
    new, out = U[qs[-1]], []
    sc = lambda w: 2 * bool(KW.search(w)) + bool(re.search(r"%|percent|growth|ratio", w))
    keep, room = set(), 6500
    for i in sorted(range(len(new)), key=lambda i: (-sc(new[i]), i)):
        if sc(new[i]) and room > len(new[i]):
            keep.add(i)
            room -= len(new[i])
    new = [w for i, w in enumerate(new) if i in keep]
    dull = DULL | {"was", "were", "by", "for", "from", "compared", "quarter", "third", "first", "second", "fourth", "fiscal", "year", "million", "billion", "increase", "increased", "decreased", "an", "at"}
    bag = [(set(words(w)) - dull, sc(w)) for w in new]
    for x in qs:
        got = new
        if x != qs[-1]:
            rk = []
            for i, w in enumerate(U[x]):      # 새 분기 줄과 말이 겹치거나 지표 말이 든 줄부터
                b = set(words(w)) - dull
                m = max((len(g & b) / min(len(g), len(b)) * (1 + q) / 3 for g, q in bag if len(g & b) >= min(2, len(g), len(b)) and g and b), default=0)
                rk.append((-(sc(w) / 2 + m * 1.5), i, w))
            keep, room = set(), 4800
            for r, i, w in sorted(rk):
                if r < -0.9 and room > len(w):
                    keep.add(i)
                    room -= len(w)
            got = [w for i, w in enumerate(U[x]) if i in keep]
        out.append(f"### {x}\n" + "\n".join(got))
    return tk, f"\n## {tk} {nm}" + (f" | already have: {', '.join(have)}" if have else "") + "\n" + "\n".join(out)


def five(per, start, extra=()):
    """지표가 없거나 적은 회사 — 최근 다섯 분기 값만 읽어 오게 하고, 그 앞은 long 이 원문에서 잇는다"""
    from concurrent.futures import ProcessPoolExecutor
    od = os.path.join(CA, "_us_todo")
    st = sorted(json.load(open(os.path.join(ROOT, "docs", "data", "us", "all.json"), encoding="utf-8"))["stocks"], key=lambda s: -(s.get("mcap") or 0))
    sf = os.path.join(od, "fived.json")
    done = load(sf, []) or []
    job = []
    for s in st:
        tk = s["tk"]
        v = load(os.path.join(KPI, "pick", tk + ".json"), []) or []
        if tk in extra or not extra and tk not in done and len(v) < 4 and os.path.isdir(os.path.join(REL, tk)) and os.path.exists(os.path.join(KEEP, tk + ".json.gz")):
            job.append((tk, s.get("en") or s["name"], [z["ko"] for z in v]))
    k, buf, n = start, [], 0
    with ProcessPoolExecutor(2) as ex:
        for tk, t in ex.map(_five, job, chunksize=2):
            if len(t) < 600:
                continue
            done.append(tk)
            buf.append(t)
            n += 1
            if n % per == 0:
                open(os.path.join(od, f"five_{k}.txt"), "w", encoding="utf-8").write("\n".join(buf))
                k, buf = k + 1, []
    if buf:
        open(os.path.join(od, f"five_{k}.txt"), "w", encoding="utf-8").write("\n".join(buf))
        k += 1
    json.dump(sorted(set(done)), open(sf, "w", encoding="utf-8"))
    print("회사", n, "· 묶음", start, "~", k - 1)


def say(per, start, top, extra=()):
    """표가 아니라 문장으로 지표를 적는 회사 — 발표문에서 지표가 든 문장·줄만 추려 읽기 묶음을 만든다"""
    from concurrent.futures import ProcessPoolExecutor
    od = os.path.join(CA, "_us_todo")
    st = sorted(json.load(open(os.path.join(ROOT, "docs", "data", "us", "all.json"), encoding="utf-8"))["stocks"], key=lambda s: -(s.get("mcap") or 0))[:top]
    sf = os.path.join(od, "said.json")
    done, asked = load(sf, []) or [], load(os.path.join(od, "asked.json"), {}) or {}
    L = load(LINK, {}) or {}
    job = []
    for s in st:
        tk = s["tk"]
        if (extra and tk not in extra) or (not extra and (tk in done or os.path.exists(os.path.join(KPI, "pick", tk + ".json")))):
            continue
        c = load(os.path.join(KPI, "cand", tk + ".json"), []) or []
        dd = {os.path.basename(p)[:10] for p in glob.glob(os.path.join(REL, tk, "*.gz"))}
        if not os.path.exists(os.path.join(KEEP, tk + ".json.gz")) or len(dd) < min(12, len(L.get(tk, {}))) * 0.8 or len(dd) < 4 or (len(c) > 4 and tk not in asked and not extra):
            continue
        job.append((tk, s.get("en") or s["name"], 13, 3000, "", ()))
    k, buf, n = start, [], 0
    with ProcessPoolExecutor(2) as ex:
        for tk, out, t in ex.map(_say, job, chunksize=2):
            if not out:
                continue
            if tk not in done:
                done.append(tk)
            buf.append(t)
            n += 1
            if n % per == 0:
                open(os.path.join(od, f"say_{k}.txt"), "w", encoding="utf-8").write("\n".join(buf))
                k, buf = k + 1, []
    if buf:
        open(os.path.join(od, f"say_{k}.txt"), "w", encoding="utf-8").write("\n".join(buf))
        k += 1
    json.dump(done, open(sf, "w", encoding="utf-8"))
    print("회사", n, "· 묶음", start, "~", k - 1)


def _back(job):
    tk, done = job
    """옛 분기에서 못 이은 문장 지표 — 지표마다 본보기 문장 둘, 빈 분기마다 가장 닮은 자리 셋을 보여 준다"""
    v = [z for z in load(os.path.join(KPI, "pick", tk + ".json"), []) or [] if z.get("at") == "글"]
    if not v:
        return tk, 0, "", {}
    X = texts(tk)
    T = {x: nums(t) for x, t in X.items()}
    W, out, miss, cut_ = rare(T), [], {}, lambda t, i: re.sub(r"\s+", " ", re.split(r"\n", t[max(0, i - 150):i])[-1] + "[" + re.split(r"\n", t[i:i + 110])[0]).strip()
    for k, z in enumerate(v):
        ctx = {x: [n for n in T.get(x, []) if same(n[0], abs(y), 1e-6)] for x, y in z["s"].items()}
        ctx = {x: c for x, c in ctx.items() if c}
        if len(ctx) < 2:
            continue
        rep = lambda c, x: sum(max((near(c, d, W) for d in ctx[q]), default=0) for q in ctx if q != x) / (len(ctx) - 1)
        best = {x: max(cs, key=lambda c: rep(c, x)) for x, cs in ctx.items()}
        old = sorted(best, key=nq)
        out.append(f"M{k} {z['ko']} ({z['u']}) e.g. " + " // ".join(f"{x}={z['s'][x]:g}: {cut_(X[x], best[x][6])}" for x in {old[0], old[-1]}))
        pct = z.get("u") in ("%", "%p")
        for x in T:
            if x in z["s"] or nq(x) > nq(old[-1]) or z["ko"] in done.get(x, []):
                continue
            y = [abs(q) for q in z["s"].values()]
            r = sorted(((max(near(c, n, W) for c in best.values()), n[6]) for n in T[x] if (pct and n[0] <= max(y) * 3 + 20 or not pct and min(y) * 0.2 <= n[0] <= max(y) * 2)), reverse=True)
            r = [q for q in r if q[0] >= max(0.4, r[0][0] - 0.25)][:3]
            if r:
                miss.setdefault(x, []).append((k, r))
    if not miss:
        return tk, 0, "", {}
    for x in sorted(miss, key=nq, reverse=True):
        ls = []
        for i in sorted({i for _, r in miss[x] for _, i in r}):      # 겹치는 대목은 한 줄로
            a, b = max(0, i - 130), i + 70
            if ls and a <= ls[-1][1] + 30:
                ls[-1][1] = b
            else:
                ls.append([a, b])
        ls = ["- " + re.sub(r"\s+", " ", X[x][a:b].replace("\n", " / ")).strip() for a, b in ls]
        out.append(f"@{x} need " + ",".join(f"M{k}" for k, _ in miss[x]) + "\n" + "\n".join(ls))
    return tk, sum(len(q) for q in miss.values()), "\n".join(out), {"M": {f"M{k}": z["ko"] for k, z in enumerate(v)}, "q": {x: [v[k]["ko"] for k, _ in r] for x, r in miss.items()}}


def older(size, start, codes):
    """옛 분기 문장 읽기 묶음 back_<n>.txt — 한 파일 size 글자쯤"""
    from concurrent.futures import ProcessPoolExecutor
    st = [s["tk"] for s in sorted(json.load(open(os.path.join(ROOT, "docs", "data", "us", "all.json"), encoding="utf-8"))["stocks"], key=lambda s: -(s.get("mcap") or 0))]
    od, k, buf, n, m = os.path.join(CA, "_us_todo"), start, [], 0, 0
    bf = os.path.join(od, "backed.json")      # {티커: {"M": {번호: 이름}, "q": {분기: [물어본 이름]}}} — 한 번 물어본 칸은 다시 묻지 않는다
    B = load(bf, {}) or {}
    with ProcessPoolExecutor(2) as ex:
        for tk, c, t, e in ex.map(_back, [(t, B.get(t, {}).get("q", {})) for t in st if not codes or t in codes], chunksize=2):
            if not c:
                continue
            o = B.setdefault(tk, {"q": {}})
            o["M"] = e["M"]
            for x, y in e["q"].items():
                o["q"][x] = o["q"].get(x, []) + y
            n, m = n + 1, m + c
            buf.append(f"\n## {tk}\n{t}")
            if sum(map(len, buf)) > size:
                open(os.path.join(od, f"back_{k}.txt"), "w", encoding="utf-8").write("\n".join(buf))
                k, buf = k + 1, []
    if buf:
        open(os.path.join(od, f"back_{k}.txt"), "w", encoding="utf-8").write("\n".join(buf))
        k += 1
    json.dump(B, open(bf, "w", encoding="utf-8"), ensure_ascii=False)
    print("회사", n, "· 빈칸", m, "· 묶음", start, "~", k - 1)


def num(w):
    """원문에 적힌 대로의 숫자 → 값"""
    w = re.sub(r"^([-−$( ]*)\.(?=\d)", r"\g<1>0.", str(w).strip())
    r = re.match(r"^([-−(]?)\$? ?([-−(]?)(\d[\d,]*\.?\d*)\)? ?%?\)?(?: ?(thousand|million|billion|trillion))?$", re.sub(r"\s+", " ", str(w)).strip(), re.I)
    return (-1 if r[1] or r[2] else 1) * float(r[3].replace(",", "")) * SC.get((r[4] or "").lower(), 1) if r else None


def backed(files):
    """읽어 온 옛 분기 값(rb_*.json = {티커: {분기: {M번호: "31%"}}}) — 그 분기 원문에 있고 이웃 값과 동떨어지지 않을 때만"""
    B = load(os.path.join(CA, "_us_todo", "backed.json"), {}) or {}
    n, bad = 0, []
    for fn in files:
        for tk, a in (load(fn, {}) or {}).items():
            pf = os.path.join(KPI, "pick", tk + ".json")
            v, M = load(pf, []) or [], B.get(tk, {}).get("M", {})
            by = {z["ko"]: z for z in v if z.get("at") == "글"}
            T = {x: nums(t) for x, t in texts(tk).items()}
            for x, r in a.items():
                for m, w in r.items():
                    z, y = by.get(M.get(m)), num(w)
                    if not z or y is None:
                        continue
                    s = z.setdefault("s0", dict(z["s"]))
                    near4 = [abs(s[q]) for q in sorted(s, key=lambda q: abs(nq(q) - nq(x)))[:4]]
                    pct = z.get("u") in ("%", "%p")
                    here = any(same(c[0], abs(y), 1e-6) or c[0] == y == 0 for c in T.get(x, []))
                    fit = lambda q: pct or not near4 or min(near4) * 0.25 <= abs(q) <= max(near4) * 3 + (5 if max(near4) < 5 else 0)
                    y = next((y * f for f in (1, 1e-6, 1e-3, 1e3, 1e6) if fit(y * f)), None)      # 표(백만 단위)와 문장(million)이 섞인 지표
                    if not here or y is None:
                        bad.append((tk, z["ko"], x, w, near4[:2]))
                        continue
                    if x not in s:
                        s[x] = z["s"][x] = y
                        n += 1
            for z in v:
                if "s0" in z:
                    z["s0"] = dict(sorted(z["s0"].items()))
                z["s"] = dict(sorted(z["s"].items()))
            json.dump(v, open(pf, "w", encoding="utf-8"), ensure_ascii=False)
    print("옛 분기 값", n, "· 뺀 값", len(bad), bad[:25])


def said(files):
    """읽어 온 지표(said_*.json = {티커: [{ko, u, x, w: {분기: "406,000"}}]}) — 그 분기 원문에 그 숫자가 있을 때만 넣는다"""
    bad, n, m = [], 0, 0
    sc = {**SC, "k": 1e3, "m": 1e6, "b": 1e9}
    for fn in files:
        for tk, v in (load(fn, {}) or {}).items():
            f = load(os.path.join(KEEP, tk + ".json.gz"))
            pf = os.path.join(KPI, "pick", tk + ".json")
            old = load(pf, []) or []
            if not f:
                continue
            T = {}
            for p in glob.glob(os.path.join(REL, tk, "*.gz")):
                q = [r for r in full(f) if 5 <= (D(os.path.basename(p)[:10]) - D(r["end"])).days <= 110]
                if q:
                    T[q[-1]["x"]] = T.get(q[-1]["x"], "") + " " + re.sub(r"\s+", " ", rd(p))
            ok = []
            for z in v:
                g = {}
                for q, w in (z.get("w") or {}).items():
                    w = re.sub(r"^([-$(]*)\.(?=\d)", r"\g<1>0.", str(w).strip())
                    w = re.sub(r" ?(GWh|GW|MWh|MW|TWh|x)$", "", re.sub(r"\s+", " ", str(w)).strip())
                    r = re.match(r"^(-?)\$? ?(\d[\d,]*\.?\d*) ?%?(?: ?(thousand|million|billion|trillion|[KMB]))?$", w, re.I)
                    b = w.lstrip("-$ ").rstrip("% ").strip()
                    nq1 = f"{(nq(q)) // 4:02d}.{(nq(q)) % 4 + 1}Q"      # 다음 분기 자료의 「직전 분기」 칸에 적힌 값도 원문이다
                    if not r or q not in T or not re.search(r"(?<![\d.,])" + re.escape(b) + r"(?![\d]|[.,]\d)", T[q] + " " + T.get(nq1, ""), re.I):
                        bad.append((tk, z.get("ko"), q, w))
                        continue
                    g[q] = float(r[2].replace(",", "")) * sc.get((r[3] or "").lower(), 1) * (-1 if r[1] else 1)
                if len(g) >= 4 and max(g) >= max(T) and len(g) >= len(z.get("w") or {}) * 0.7:
                    ok.append({"ko": z.get("ko"), "u": z.get("u"), "x": z.get("x", 1), "l": z.get("ko"), "h": "", "at": "글", "s": dict(sorted(g.items()))})
            add = 0
            for z in ok:
                o = next((y for y in old if y["ko"] == z["ko"]), None)
                if o is None and any(sum(same(z["s"][x] * z["x"], y["s"][x] * (y.get("x") or 1)) for x in z["s"] if x in y["s"]) >= max(3, len(z["s"]) * 0.7) for y in old):
                    continue      # 이미 있는 지표와 같은 숫자
                if o is None and len(old) < 10:
                    old.append(z)
                    add += 1
                elif o and o.get("at") == "글" and len(z["s"]) > len(o["s"]):
                    o.pop("s0", None)
                    o.update(z)
                    add += 1
            if add:
                json.dump(old, open(pf, "w", encoding="utf-8"), ensure_ascii=False)
                n, m = n + 1, m + add
    print("문장에서", n, "곳", m, "개 · 원문에 없어 뺀 값", len(bad), bad[:15])


def clean(s, u, x):
    """한 분기만 이웃보다 8배 넘게 튀거나(다른 단위·다른 표), 개수인데 소수가 섞인 점은 뺀다"""
    if x == 1 and u in ("개", "대", "명", "건", "채", "기") and sum(v % 1 == 0 for v in s.values()) >= len(s) * 0.6:
        s = {q: v for q, v in s.items() if v % 1 == 0}
    if u in ("%", "%p"):
        return s
    k = sorted(s)
    for a, b in zip(k, k[1:]):      # 자료의 단위가 백만 ↔ 천으로 바뀐 자리 — 앞 구간을 최근 단위로 맞춘다
        r = s[b] / s[a] if s[a] else 0
        f = 1000 if 350 < r < 2800 else 0.001 if 1 / 2800 < r < 1 / 350 else 0
        if f and k.index(b) >= 2 and len(k) - k.index(b) >= 2:
            s = {q: v * f if q < b else v for q, v in s.items()}
    out = dict(s)
    for a, b, c in zip(k, k[1:], k[2:]):
        r = [s[b] / s[z] for z in (a, c) if s[z] > 0]
        if s[b] > 0 and len(r) == 2 and (min(r) > 8 or max(r) < 1 / 8) and abs(s[a]) > 0:
            out.pop(b, None)
    return out


def flat(t):
    return re.sub(r"[ \t|\xa0\u200b\u2002-\u200a]+", " ", t)


def texts2(tk):
    """보도자료 뒤에 분기보고서 대목을 붙인 것"""
    T = dict(texts(tk))
    Q = full(load(os.path.join(KEEP, tk + ".json.gz")) or {})
    for p in sorted(glob.glob(os.path.join(TENQ, tk, "*.gz"))):
        d = os.path.basename(p)[:10]
        q = [r for r in Q if 5 <= (D(d) - D(r["end"])).days <= 110]
        if q:
            T[q[-1]["x"]] = T.get(q[-1]["x"], "") + "\n[10-Q]\n" + rd(p).replace("\xa0", " ")
    return T


def dig(tk, rx, most="4", only=""):
    """받아 둔 원문에서 찾기: dig <티커> "<식>" [분기마다 몇 줄] [분기]"""
    T = texts2(tk)
    for q in sorted(T, key=nq):
        if only and q != only:
            continue
        z, last, k = flat(T[q]), -1, 0
        for m in re.finditer(rx, z, re.I | re.M):
            if m.start() < last:
                continue
            last, k = m.end() + 100, k + 1
            print(q, "|", z[max(0, m.start() - 90):m.end() + 130].replace("\n", " / "))
            if k >= int(most):
                break
        if not k:
            print(q, "| -")


WORD = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}


def pull(files):
    """회사마다 적어 둔 찾는 식으로 모든 분기에서 값을 뽑는다. {티커: [{ko, u, x, re}]}
    식의 묶음 이름: v 값 · m 단위 말 · n 있으면 음수 · p 1년 전 값 · b 직전 분기 값. 옛 원문을 더 받으면 다시 돌리면 된다"""
    show = "show" in files
    fs = [f for f in files if f.endswith(".json")] or sorted(glob.glob(os.path.join(CA, "_us_todo", "pull_*.json")))
    only = {f for f in files if not f.endswith(".json") and f != "show"}
    n = c = 0
    for f in fs:
        for tk, v in (load(f, {}) or {}).items():
            if only and tk not in only:
                continue
            T = {q: flat(t) for q, t in texts2(tk).items()}
            p = os.path.join(KPI, "pick", tk + ".json")
            old = load(p, []) or []
            for z in v:
                now, was = {}, {}
                for q in sorted(T, key=nq):
                    m = next((m for r in ([z["re"]] if isinstance(z["re"], str) else z["re"]) for m in [re.search(r, T[q], re.I | re.M)] if m), None)
                    if not m:
                        continue
                    g = m.groupdict()
                    k = SC.get((g.get("m") or "").lower(), 1)
                    num1 = lambda w: float(WORD.get(w.lower(), w.replace(",", ""))) * k
                    now[q] = num1(g["v"]) * (-1 if g.get("n") else 1)
                    if g.get("p"):
                        was.setdefault(back(q), num1(g["p"]))
                    if g.get("b"):
                        was.setdefault(f"{(nq(q) - 2) // 4:02d}.{(nq(q) - 2) % 4 + 1}Q", num1(g["b"]))
                got = dict(sorted({**was, **now}.items(), key=lambda w: nq(w[0])))
                if show:
                    print(tk, z["ko"], z.get("u"), {q: round(y * z.get("x", 1), 4) for q, y in got.items()})
                    continue
                o = next((y for y in old if y["ko"] == z["ko"]), None)
                if len(got) < 4 or o is None and len(old) >= 10:
                    continue
                if o is None:
                    old.append({"ko": z["ko"], "u": z.get("u"), "x": z.get("x", 1), "l": z["ko"], "h": "", "at": "글", "s": got})
                    c += 1
                else:
                    r = z.get("x", 1) / (o.get("x") or 1)      # 이미 있는 지표와 배율이 다르면 그쪽에 맞춘다
                    got = {q: float(f"{y * r:.10g}") for q, y in got.items()}
                    for k in ("s0", "s"):
                        if k in o:
                            o[k] = dict(sorted({**o[k], **got}.items(), key=lambda w: nq(w[0])))
                n += len(got)
            if not show and old:
                json.dump(old, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print("식으로 뽑은 값", n, "· 새 지표", c)


def twin():
    """주식이 두 종류인 회사(GOOG·GOOGL)는 같은 원문을 쓰니 지표도 같이 쓴다"""
    G = {}
    for tk, m in (load(LINK, {}) or {}).items():
        if m and m[max(m)]:
            G.setdefault(m[max(m)][0], []).append(tk)
    for g in G.values():
        if len(g) < 2:
            continue
        ps = [os.path.join(KPI, "pick", t + ".json") for t in g]
        z = [load(p, []) or [] for p in ps]
        best = max(z, key=lambda v: sum(len(k["s"]) for k in v))
        for p, v in zip(ps, z):
            if best and v is not best:
                json.dump(best, open(p, "w", encoding="utf-8"), ensure_ascii=False)


def sec_rows(tk):
    """이미 사이트에 있는 공시 쪽 줄(수주잔고·부문·제품·지역 매출) → {(표, 키): {분기: 억달러}} 와 그 그래프 제목"""
    d = load(os.path.join(ROOT, "docs", "data", "us", "kd", tk + ".json"), {}) or {}
    o, tt = {}, set()
    for c in d.get("charts") or []:
        rows = (d.get("tables") or {}).get(c.get("d")) or []
        if c.get("d") == "kpi" or not rows or "Q" not in rows[-1]["x"]:
            continue
        tt.add(c["t"])
        for b in (c.get("bars") or []) + (c.get("lines") or []):
            if b.get("u") == "억달러" and b["k"] != "sales":
                o[(c["d"], b["k"])] = {r["x"]: r[b["k"]] for r in rows if isinstance(r.get(b["k"]), (int, float))}
    return o, tt


def in_sec(name, u, sr, S):
    """공시 쪽에 같은 줄이 더 길게 있나 — 있으면 보도자료 쪽을 뺀다(짧은 것이 긴 기록을 가리면 안 된다)"""
    m = {"억달러": 1, "만달러": 1e-4, "백만달러": 0.01}.get(u)
    if not m or "평균" in name:
        return False
    rpo = re.search("수주잔고|잔여|RPO|백로그", name)
    for (_, k), w in S.items():
        c = [q for q in sr if q in w]
        e = [q for q in c if abs(sr[q] * m - w[q]) <= max(abs(w[q]) * (0.03 if rpo and k == "rpo" else 0.012), 0.006)]
        if len(e) >= 3 and len(e) >= len(c) * (0.5 if rpo and k == "rpo" else 0.8) and len(w) > len(sr) and nq(max(w, key=nq)) >= nq(max(sr, key=nq)):
            return True
    return False


def rivals(tk):
    """이 회사의 공시·IR 층 계열(분기) 전부"""
    S = {}
    for n, rows in ((load(os.path.join(ROOT, "docs", "data", "us", "kd", tk + ".json"), {}) or {}).get("tables") or {}).items():
        for r in rows if n != "kpi" and isinstance(rows, list) else []:
            for k, v in r.items():
                if k != "x" and isinstance(v, (int, float)) and re.fullmatch(r"\d\d\.\dQ", str(r.get("x"))):
                    S.setdefault((n, k), {})[r["x"]] = v
    return list(S.values())


def agree(z, S):
    """처음 고른 값이 공시·IR 층의 어떤 계열과 같으면, 새로 이은 칸도 그 계열과 맞아야 한다. 다른 칸은 빼고, 넷에 하나 넘게 다르면 견줄 수 없는 새 칸도 뺀다"""
    s, s0 = z["s"], z.get("s0") or {}
    new = [x for x in s if x not in s0]
    if len(s0) < 4 or not new:
        return s
    for w in S:
        k = [x for x in s0 if w.get(x) and s0[x]]
        if len(k) < 4 or len({w[x] for x in k}) < 3:
            continue
        r = sorted(s0[x] / w[x] for x in k)
        m = r[len(r) // 2]
        e = math.log10(abs(m))
        if abs(e - round(e)) > 0.004:
            continue
        m = 10 ** round(e) * (1 if m > 0 else -1)
        if sum(abs(q / m - 1) < 0.01 for q in r) < len(r) * 0.85:
            continue
        g = [x for x in new if x in w]
        bad = {x for x in g if abs(s[x] / m - w[x]) > max(abs(w[x]) * 0.02, 1e-9)}
        if len(bad) >= 2 and len(bad) > len(g) / 4:
            bad |= set(new) - set(g)
        return {x: v for x, v in s.items() if x not in bad}
    return s


def calm(s, s0, u, text):
    """새로 이은 칸 가운데 이웃 여섯 분기와 동떨어진 것, 문장 지표에서 셋 넘는 분기에 똑같이 되풀이되는 금액·개수를 뺀다(처음 고른 값은 그대로)"""
    pc, o = u in ("%", "%p"), dict(s)
    vs = list(s.values())
    for x, v in s.items():
        if x in s0:
            continue
        nb = sorted(w for q, w in s.items() if q != x and abs(nq(q) - nq(x)) <= 4)
        if len(nb) < 3:
            continue
        m = nb[len(nb) // 2]
        d = sorted(abs(w - m) for w in nb)[len(nb) // 2]
        sp = max(d, abs(m) * 0.04, 0.3 if pc else 0)
        if abs(v - m) > 12 * sp or not pc and m > 0 and not 0.2 <= v / m <= 5 or text and not pc and sig(v) >= 3 and vs.count(v) >= 3:
            o.pop(x)
    return o


def build(codes):
    """고른 줄 → _us_kpi/<티커>.json (표 kpi + 그래프). 고른 파일은 _us_todo/picked_*.json = {티커: [{i, l, ko, u, x}]}"""
    pk = os.path.join(KPI, "pick")
    os.makedirs(pk, exist_ok=True)
    df = os.path.join(CA, "_us_todo", "picked_done.json")
    past = load(df, []) or []      # 한 번 넣은 답은 다시 안 읽는다(후보 번호가 바뀌면 엉뚱한 줄이 된다)
    for f in sorted(glob.glob(os.path.join(CA, "_us_todo", "picked_*.json"))):
        if os.path.basename(f) in past or load(f) is None or f == df:
            continue
        for tk, v in (load(f, {}) or {}).items():
            c = load(os.path.join(KPI, "cand", tk + ".json"), []) or []
            old = load(os.path.join(pk, tk + ".json"), []) or []
            nm, sr = {z["ko"] for z in old}, [z["s"] for z in old]
            for z in v:
                if isinstance(z.get("i"), int) and 0 <= z["i"] < len(c) and c[z["i"]]["l"][:20] == str(z.get("l", ""))[:20] and z.get("ko") not in nm:
                    q = c[z["i"]]
                    if any(sum(same(q["s"][x], o[x]) for x in q["s"] if x in o) >= max(3, len(q["s"]) * 0.6) for o in sr):
                        continue      # 이미 있는 지표와 같은 숫자
                    nm.add(z["ko"])
                    old.append({**z, "h": q["h"], "l": q["l"], "at": q["at"], "s": q["s"], "pct": q["pct"]})
            if old:
                json.dump(old[:10], open(os.path.join(pk, tk + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
        past.append(os.path.basename(f))
    json.dump(past, open(df, "w", encoding="utf-8"))
    n = m = 0
    drop = []
    fix = load(os.path.join(CA, "_us_todo", "fix.json"), {}) or {}
    twin()
    for p in sorted(glob.glob(os.path.join(pk, "*.json"))):
        tk = os.path.basename(p)[:-5]
        if codes and tk not in codes:
            continue
        sales = {r["p"]: r.get("s") for r in (load(os.path.join(ROOT, "docs", "data", "us", "q10", tk + ".json"), {}) or {}).get("q", [])}
        rows, ch, seen = {}, [], set()
        v = load(p, []) or []
        S, tt = sec_rows(tk)
        rv = rivals(tk)
        if tk in fix:      # 원문과 대조해 고친 값. 비우면(null) 그 분기를 뺀다
            for z in v:
                for q, y in (fix[tk].get(z["ko"], {}) or {}).items():
                    for k in ("s0", "s"):
                        if k in z:
                            z[k].pop(q, None)
                            if y is not None:
                                z[k][q] = y
            v = [z for z in v if fix[tk].get(z["ko"], 1) is not None]      # 지표째 비우면(null) 그 지표를 뺀다
            json.dump(v, open(p, "w", encoding="utf-8"), ensure_ascii=False)
        for z in sorted(v, key=lambda z: len(z["s"])):      # 같은 숫자를 두 번 고른 것은 짧은 쪽을 뺀다
            if any(o is not z and o["s"] and len(o["s"]) >= len(z["s"]) and sum(same(z["s"][q] * (z.get("x") or 1), o["s"][q] * (o.get("x") or 1)) for q in z["s"] if q in o["s"]) >= max(4, len(z["s"]) * 0.8) for o in v):
                v.remove(z)
        for j, z in enumerate(v[:10]):
            u, x = str(z.get("u") or ""), float(z.get("x") or 1)
            name = str(z.get("ko") or "").strip()
            sr = clean({q: round(v * x, 4) for q, v in calm(agree(z, rv), z.get("s0") or z["s"], u, z.get("at") == "글").items()}, u, x)
            sr.update({q: round(y * x, 4) for q, y in (fix.get(tk, {}).get(name) or {}).items() if y is not None})      # 사람이 원문과 대조한 칸은 튀어도 둔다
            sr = dict(sorted(sr.items(), key=lambda w: nq(w[0])))
            if not name or name in seen or re.search(r"[\u3040-\u30ff\u4e00-\u9fff<>]", name):
                drop.append((tk, name, "이름"))
                continue
            if u == "억달러":      # 배수를 잘못 잡으면 여기서 걸린다
                r = [abs(v) / sales[q] for q, v in sr.items() if sales.get(q)]
                if not r or not 1e-4 < sorted(r)[len(r) // 2] < (30000 if re.search("수탁|운용|관리|AUM|AUC|거래대금|거래액|예금|대출|고객 ?자산|결제|보험금액|보장", name) else 400):
                    drop.append((tk, name, "금액 배수"))
                    continue
            if in_sec(name, u, sr, S):
                drop.append((tk, name, "공시에 더 긴 기록"))
                continue
            if name in tt:
                name += "(회사 발표)"
            if len(sr) >= 4 and len(set(sr.values())) <= max(1, len(sr) // 6) and not (u == "%" and re.search("임대율|점유율|가동률|입주율", name) or re.search("배전 고객 수", name)):      # 회사 소개 문장의 늘 같은 숫자
                drop.append((tk, name, "안 변함"))
                continue
            seen.add(name)
            k = f"k{j}"
            for q, v in sr.items():
                rows.setdefault(q, {"x": q})[k] = v if abs(v) < 1000 else round(v, 1)
            c = {"sec": "사업 지표", "t": name, "d": "kpi", "src": "분기 실적발표 자료(8-K)"}
            if u in ("%", "%p"):
                c["lines"] = [{"k": k, "l": name, "u": u, "c": 0}]
            else:
                c["bars"] = [{"k": k, "l": name, "u": u, "c": 0}]
                for q in list(sr):
                    a, b = sr[q], sr.get(back(q))
                    if b and b > 0 and a > 0 and abs(a / b - 1) < 9.99:
                        rows[q][k + "_yoy"] = round((a / b - 1) * 100, 1)
                if any(k + "_yoy" in r for r in rows.values()):
                    c["lines"] = [{"k": k + "_yoy", "l": "YoY", "u": "%", "c": 0, "yoy": 1, "r": 1}]
            ch.append(c)
        out = os.path.join(KPI, tk + ".json")
        if ch:
            f = load(os.path.join(KEEP, tk + ".json.gz"), {}) or {}
            e = {r["x"]: r["e"] for r in full(f)}
            t = [dict(r, e=e[q]) if q in e else r for q, r in sorted(rows.items())]
            json.dump({"tables": {"kpi": t}, "charts": ch}, open(out, "w", encoding="utf-8"), ensure_ascii=False)
            n += 1
            m += len(ch)
        elif os.path.exists(out):
            os.remove(out)
    import collections
    print("사업 지표", n, "곳", m, "개 · 뺀 것", len(drop), dict(collections.Counter(z[2] for z in drop)))
    if not codes:
        json.dump(drop, open(os.path.join(CA, "_us_todo", "dropped.json"), "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    c, a = sys.argv[1], sys.argv[2:]
    if c == "links":
        links(a)
    elif c == "hist":
        hist(a)
    elif c == "long":
        longer(a)
    elif c == "docs":
        docs(a)
    elif c == "cand":
        cand(a)
    elif c == "plan":
        sk = {u for f in a[2:] for u in re.split(r"[,\s]+", open(f).read())}      # 지금 받는 중인 묶음 파일
        plan(int(a[0]), int(a[1]), sk)
    elif c == "ask":
        ask(int(a[0]), int(a[1]))
    elif c == "late":
        late()
    elif c == "say":
        say(int(a[0]), int(a[1]), int(a[2]), a[3:])
    elif c == "five":
        five(int(a[0]), int(a[1]), a[2:])
    elif c == "back":
        older(int(a[0]), int(a[1]), a[2:])
    elif c == "backed":
        backed(a)
    elif c == "dig":
        dig(*a)
    elif c == "pull":
        pull(a)
    elif c == "said":
        said(a)
    elif c == "build":
        build(a)
    elif c == "look":
        for r in load(os.path.join(KPI, "cand", a[0] + ".json"), []):
            print("  ", r["l"][:60], "|", r["h"][-80:], r["at"], len(r["s"]), "%" if r["pct"] else "$" if r["usd"] else "", list(r["s"].values())[-5:])
