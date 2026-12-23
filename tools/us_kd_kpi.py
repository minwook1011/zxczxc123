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
import json
import os
import re
import sys
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CA = os.path.join(ROOT, "tools", "xbrl_cache")
REL, KPI, KEEP = os.path.join(CA, "_us_rel"), os.path.join(CA, "_us_kpi"), os.path.join(CA, "_us_kd")
LINK = os.path.join(CA, "_us_todo", "links.json")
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


def docs(args):
    os.makedirs(REL, exist_ok=True)
    L = load(LINK, {}) or {}
    U = {u: (tk, d, i) for tk, m in L.items() for d, us in m.items() for i, u in enumerate(us)}
    n = 0
    sf = os.path.join(CA, "_us_todo", "docs_done.json")
    done = load(sf, {}) or {}
    for b in payloads(args, "sec.gov/Archives", done):
        u = b.get("url")
        if u in U and len(b.get("text") or "") > 1500:
            tk, d, i = U[u]
            os.makedirs(os.path.join(REL, tk), exist_ok=True)
            p = os.path.join(REL, tk, f"{d}_{i}.txt.gz")
            if not os.path.exists(p):
                gzip.open(p, "wt", encoding="utf-8").write(b["text"])
                n += 1
    json.dump(done, open(sf, "w", encoding="utf-8"))
    print("새 원문", n, "· 회사", len(os.listdir(REL)))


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
                for x in NUM.findall(re.sub(r"\((\d)\)", " ", rest) if not re.fullmatch(r"[\s\d()%\t.,$—–-]*", rest) else rest):
                    y = x.replace(",", "").replace("$", "").replace(" ", "")
                    neg = y.startswith("(") or y.startswith("-")
                    try:
                        v.append(-float(y.strip("()-")) if neg else float(y.strip("()-")))
                    except ValueError:
                        pass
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
            if not cum:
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
            out.setdefault(q[-1]["x"], []).extend(lines(gzip.open(p, "rt", encoding="utf-8").read()))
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
                if v != 0 and abs(p - v) <= abs(v) * 0.002:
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
            if len(s) < 5 or n < 3 or len(s) < n * 0.6:
                continue
            s = dict(sorted(s.items()))
            z = tuple(s.values())
            if len(set(z)) < 3 or ytd(s) or z[-6:] in seen:
                continue
            seen.add(z[-6:])
            out.append({"l": lab, "h": c[3], "s": s, "n": n, "at": ab, "pct": c[1], "usd": c[2]})
    return out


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
        if not c or os.path.exists(os.path.join(KPI, "pick", tk + ".json")) or len(c) < asked.get(tk, -5) * 1.3 + 5:
            continue      # 이미 골랐거나, 물어봤는데 쓸 것이 없던 회사(후보가 크게 늘면 다시 묻는다)
        asked[tk] = len(c)
        q = (load(os.path.join(ROOT, "docs", "data", "us", "q10", tk + ".json"), {}) or {}).get("q") or [{}]
        buf.append(f"\n## {tk} {s.get('en') or s['name']} | latest quarter sales = {q[-1].get('s')} (x100 million USD)")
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


KW = re.compile(r"""subscri|\busers?\b|active (people|users|accounts|customers|clients)|\bDAP\b|\bMAU|\bDAU|net add|net (new|account)|churn|\bAR[PM]U|\bARPA|\bARR\b|recurring|retention|remaining performance|\bRPO\b|backlog|book-to-bill|bookings|billings|\borders\b|
    payments? volume|cross-border|processed trans|transactions|\bGMV|gross (merchandise|booking|transaction)|nights|rooms?\b|RevPAR|occupan|ADR\b|comparable|same[- ](store|property|center|restaurant|facility)|like-for-like|traffic|ticket|stores?\b|warehouses?\b|restaurants|members|membership|renewal rate|
    production|MBOE|\bBOE|per barrel|per day|realized price|per pound|per ounce|\bounces|\bpounds|\btons?\b|tonnes|throughput|utiliz|GWh|gigawatt|\bGW\b|\bMW\b|deliver(ed|ies)|shipments?|\bunits\b|volumes?\b|price/mix|organic|constant currency|average (price|revenue|selling)|capacity|
    leas(ed|es|ing)|square feet|rent (growth|change)|spreads?\b|net effective|NOI\b|FFO|procedures|installed base|placements|net interest margin|\bNIM\b|efficiency ratio|combined ratio|\bAUM|assets under|net (in)?flows|deposits|loans|CET1|charge-off|premiums written|policies|customers|clients|merchants|drivers|trips|miles|load factor|passengers|cruise|headcount|employees""", re.I | re.X)


def say(per, start, top, extra=()):
    """표가 아니라 문장으로 지표를 적는 회사 — 발표문에서 지표가 든 문장·줄만 추려 읽기 묶음을 만든다"""
    od = os.path.join(CA, "_us_todo")
    st = sorted(json.load(open(os.path.join(ROOT, "docs", "data", "us", "all.json"), encoding="utf-8"))["stocks"], key=lambda s: -(s.get("mcap") or 0))[:top]
    sf = os.path.join(od, "said.json")
    done, asked = load(sf, []) or [], load(os.path.join(od, "asked.json"), {}) or {}
    L = load(LINK, {}) or {}
    k, buf, n = start, [], 0
    for s in st:
        tk = s["tk"]
        if (extra and tk not in extra) or tk in done or os.path.exists(os.path.join(KPI, "pick", tk + ".json")):
            continue
        c = load(os.path.join(KPI, "cand", tk + ".json"), []) or []
        f = load(os.path.join(KEEP, tk + ".json.gz"))
        ps = sorted(glob.glob(os.path.join(REL, tk, "*.gz")))
        dd = {os.path.basename(p)[:10] for p in ps}
        if not f or len(dd) < min(12, len(L.get(tk, {}))) * 0.8 or len(dd) < 4 or (len(c) > 4 and tk not in asked and not extra):
            continue
        Q = {}
        for p in ps:
            q = [r for r in full(f) if 5 <= (D(os.path.basename(p)[:10]) - D(r["end"])).days <= 110]
            if q:
                Q.setdefault(q[-1]["x"], []).append(gzip.open(p, "rt", encoding="utf-8").read())
        out = []
        for x in sorted(Q)[-13:]:
            got, seen, z = [], set(), 0
            for t in Q[x]:
                for ln in t.replace("\xa0", " ").split("\n"):
                    tab = "\t" in ln
                    for w in [ln] if tab else re.split(r"(?<=[a-z)%\"”][.;]) +(?=[A-Z•])", ln):
                        w = re.sub(r"[ \t]+", " ", w).strip()
                        if not 12 < len(w) < 700 or not KW.search(w) or not re.search(r"\d", re.sub(r"\b20\d\d\b", "", w)):
                            continue
                        if re.search(r"\bexpects?\b|guidance|outlook|forward-looking|anticipat|conference call|webcast|weighted|per diluted|GAAP|dividend|repurchase|founded|headquarter|is a leading", w, re.I):
                            continue
                        key = re.sub(r"\W+", "", w)[:60]
                        if key in seen or z + len(w) > 3000:
                            continue
                        seen.add(key)
                        got.append(("| " if tab else "") + w[:420])
                        z += len(got[-1])
            if got:
                out.append(f"### {x}\n" + "\n".join(got))
        if len(out) < 4:
            continue
        done.append(tk)
        buf.append(f"\n## {tk} {s.get('en') or s['name']}\n" + "\n".join(out))
        n += 1
        if n % per == 0:
            open(os.path.join(od, f"say_{k}.txt"), "w", encoding="utf-8").write("\n".join(buf))
            k, buf = k + 1, []
    if buf:
        open(os.path.join(od, f"say_{k}.txt"), "w", encoding="utf-8").write("\n".join(buf))
        k += 1
    json.dump(done, open(sf, "w", encoding="utf-8"))
    print("회사", n, "· 묶음", start, "~", k - 1)


def said(files):
    """읽어 온 지표(said_*.json = {티커: [{ko, u, x, w: {분기: "406,000"}}]}) — 그 분기 원문에 그 숫자가 있을 때만 넣는다"""
    bad, n, m = [], 0, 0
    sc = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
    for fn in files:
        for tk, v in (load(fn, {}) or {}).items():
            f = load(os.path.join(KEEP, tk + ".json.gz"))
            pf = os.path.join(KPI, "pick", tk + ".json")
            if not f or any(z.get("at") != "글" for z in load(pf, []) or []):
                continue
            T = {}
            for p in glob.glob(os.path.join(REL, tk, "*.gz")):
                q = [r for r in full(f) if 5 <= (D(os.path.basename(p)[:10]) - D(r["end"])).days <= 110]
                if q:
                    T[q[-1]["x"]] = T.get(q[-1]["x"], "") + " " + re.sub(r"\s+", " ", gzip.open(p, "rt", encoding="utf-8").read())
            ok = []
            for z in v:
                g = {}
                for q, w in (z.get("w") or {}).items():
                    w = re.sub(r" ?(GWh|GW|MWh|MW|TWh|x)$", "", re.sub(r"\s+", " ", str(w)).strip())
                    r = re.match(r"^(-?)\$?(\d[\d,]*\.?\d*) ?%?(?: ?(thousand|million|billion|trillion))?$", w, re.I)
                    b = w.lstrip("-$ ").rstrip("% ").strip()
                    if not r or q not in T or not re.search(r"(?<![\d.,])" + re.escape(b) + r"(?![\d]|[.,]\d)", T[q], re.I):
                        bad.append((tk, z.get("ko"), q, w))
                        continue
                    g[q] = float(r[2].replace(",", "")) * sc.get((r[3] or "").lower(), 1) * (-1 if r[1] else 1)
                if len(g) >= 4 and max(g) >= max(T) and len(g) >= len(z.get("w") or {}) * 0.7:
                    ok.append({"ko": z.get("ko"), "u": z.get("u"), "x": z.get("x", 1), "l": z.get("ko"), "h": "", "at": "글", "s": dict(sorted(g.items()))})
            if ok:
                json.dump(ok, open(pf, "w", encoding="utf-8"), ensure_ascii=False)
                n, m = n + 1, m + len(ok)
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


def build(codes):
    """고른 줄 → _us_kpi/<티커>.json (표 kpi + 그래프). 고른 파일은 _us_todo/picked_*.json = {티커: [{i, l, ko, u, x}]}"""
    pk = os.path.join(KPI, "pick")
    os.makedirs(pk, exist_ok=True)
    for f in glob.glob(os.path.join(CA, "_us_todo", "picked_*.json")):
        for tk, v in (load(f, {}) or {}).items():
            if os.path.exists(os.path.join(pk, tk + ".json")):      # 한 번 넣은 답은 다시 안 읽는다(후보 번호가 바뀌면 엉뚱한 줄이 된다)
                continue
            c = load(os.path.join(KPI, "cand", tk + ".json"), []) or []
            ok = []
            for z in v:
                if isinstance(z.get("i"), int) and 0 <= z["i"] < len(c) and c[z["i"]]["l"][:20] == str(z.get("l", ""))[:20]:
                    ok.append({**z, "h": c[z["i"]]["h"], "l": c[z["i"]]["l"], "at": c[z["i"]]["at"], "s": c[z["i"]]["s"]})
            if ok:
                json.dump(ok, open(os.path.join(pk, tk + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    n = m = 0
    drop = []
    for p in sorted(glob.glob(os.path.join(pk, "*.json"))):
        tk = os.path.basename(p)[:-5]
        if codes and tk not in codes:
            continue
        sales = {r["p"]: r.get("s") for r in (load(os.path.join(ROOT, "docs", "data", "us", "q10", tk + ".json"), {}) or {}).get("q", [])}
        rows, ch, seen = {}, [], set()
        for j, z in enumerate(load(p, [])[:10]):
            u, x = str(z.get("u") or ""), float(z.get("x") or 1)
            name = str(z.get("ko") or "").strip()
            sr = clean({q: round(v * x, 4) for q, v in z["s"].items()}, u, x)
            if not name or name in seen or re.search(r"[\u3040-\u30ff\u4e00-\u9fff<>]", name):
                drop.append((tk, name, "이름"))
                continue
            if u == "억달러":      # 배수를 잘못 잡으면 여기서 걸린다
                r = [abs(v) / sales[q] for q, v in sr.items() if sales.get(q)]
                if not r or not 1e-4 < sorted(r)[len(r) // 2] < (30000 if re.search("수탁|운용|관리|AUM|AUC|거래대금|거래액", name) else 400):
                    drop.append((tk, name, "금액 배수"))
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
    print("사업 지표", n, "곳", m, "개 · 뺀 것", len(drop), drop[:12])


if __name__ == "__main__":
    c, a = sys.argv[1], sys.argv[2:]
    if c == "links":
        links(a)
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
    elif c == "said":
        said(a)
    elif c == "build":
        build(a)
    elif c == "look":
        for r in load(os.path.join(KPI, "cand", a[0] + ".json"), []):
            print("  ", r["l"][:60], "|", r["h"][-80:], r["at"], len(r["s"]), "%" if r["pct"] else "$" if r["usd"] else "", list(r["s"].values())[-5:])
