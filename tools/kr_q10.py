# -*- coding: utf-8 -*-
"""한국 10년치 분기 재무의 계산 부분 — build_q10.py kr 이 부른다(2026-12-22 사용자). 규칙 설명은 build_q10.py 맨 위."""
import glob
import gzip
import http.cookiejar
import itertools
import json
import math
import os
import re
import time
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIP = os.path.join(ROOT, "tools", "xbrl_cache", "_dart")            # 받은 원본(깃 제외)
EXT = os.path.join(ROOT, "tools", "xbrl_cache", "_q10", "_dart")    # 손익 줄만 뽑아 둔 것(깃 제외)
SITE = "https://opendart.fss.or.kr"
VER = 2


# ---------- 받기 ----------
def download(log):
    """재무정보 일괄다운로드에서 손익계산서(PL) zip 을 이어받기 — 이름 끝 날짜가 바뀐 분기만 새로 받고 옛 것은 지움"""
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
         "Accept-Language": "ko-KR,ko;q=0.9", "Referer": SITE + "/disclosureinfo/fnltt/dwld/main.do"}
    N = dict(H, **{"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Sec-Fetch-Mode": "navigate",
                   "Sec-Fetch-Site": "same-origin", "Sec-Fetch-Dest": "document", "Upgrade-Insecure-Requests": "1"})
    get = lambda u, h, d=None: op.open(urllib.request.Request(u, headers=h, data=d), timeout=90).read()
    get(SITE + "/disclosureinfo/fnltt/dwld/main.do", N)            # 쿠키
    t = get(SITE + "/disclosureinfo/fnltt/dwld/list.do", dict(H, **{"X-Requested-With": "XMLHttpRequest"}), b"").decode("utf-8", "replace")
    names = sorted(set(re.findall(r"\d{4}_\dQ_PL_\d+\.zip", t)))
    os.makedirs(ZIP, exist_ok=True)

    def one(n):
        p = os.path.join(ZIP, n)
        if os.path.exists(p):
            return True
        for i in range(4):
            try:
                b = get(SITE + "/cmm/downloadFnlttZip.do?fl_nm=" + urllib.parse.quote(n), N)
                if b[:2] == b"PK":                                 # 막히면 오류 페이지가 200 으로 온다
                    with open(p + ".part", "wb") as f:
                        f.write(b)
                    os.replace(p + ".part", p)
                    for o in glob.glob(os.path.join(ZIP, n[:10] + "*.zip")):
                        if os.path.basename(o) != n:
                            os.remove(o)
                    time.sleep(1)
                    return True
            except OSError:
                pass
            time.sleep(4 * (i + 1))
        log("kr 못 받음", n)
        return False
    with ThreadPoolExecutor(2) as ex:
        ok = sum(ex.map(one, names))
    log(f"kr DART 손익계산서 {ok}/{len(names)}개")
    return ok == len(names) and ok > 0


# ---------- 뽑기 ----------
CODE = {"Revenue": "s", "GrossProfit": "g", "TotalSellingGeneralAdministrativeExpenses": "sg", "OperatingIncomeLoss": "o",
        "ProfitLossFromOperatingActivities": "o",
        "ProfitLossAttributableToOwnersOfParent": "no", "ProfitLoss": "np"}
NAME = {"s": {"매출액", "매출", "영업수익", "수익(매출액)", "매출액(영업수익)", "영업수익(매출액)", "매출및지분법손익", "매출액및지분법손익"},
        "g": {"매출총이익", "매출총이익(손실)", "매출총손익"},
        "sg": {"판매비와관리비", "판매비및관리비", "판매관리비", "판매비와일반관리비"},
        "o": {"영업이익", "영업이익(손실)", "영업손익", "영업손실", "영업손실(이익)", "영업이익(손실)합계", "영업순손익"}}
SALES = re.compile(r"(영업수익|매출액?)(\(|$)")
BYNAME = {n: k for k, v in NAME.items() for n in v}
QN = {"1분기": 1, "반기": 2, "3분기": 3, "사업": 4}


def num(s):
    s = s.strip().replace(",", "")
    if not s:
        return None
    try:
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            return None


def label(s):
    return re.sub(r"^[\s\W]*(?:[IVXⅠ-Ⅻivx]+|\d+)?[\s.·)]*(?=[가-힣])", "", re.sub(r"\s+", "", s))


def cols(h):
    """머리글 → [당기 3개월, 당기 누적, 전기 3개월, 전기 누적, 전기, 전전기] 열 번호. 금융 양식은 「당기 3분기말」 한 칸(누적)"""
    o = [None] * 6
    for i, x in enumerate(h):
        x = x.strip()
        if i < 12 or not x:
            continue
        w = "전전기" if x.startswith("전전기") else x[:2]
        if "3개월" in x:
            o[0 if w == "당기" else 2] = i
        elif "누적" in x:
            o[1 if w == "당기" else 3] = i
        elif w == "당기":
            o[1] = i
        elif w == "전기":
            o[4] = i
        elif w == "전전기":
            o[5] = i
    return o


def extract(p):
    """zip 하나 → {"코드|연결": {"e":결산월, "k":분기, "n":회사명, "u":통화, "f":금융 양식, 항목:[우선순위, 값 6개, 줄 이름]}}"""
    out_p = os.path.join(EXT, os.path.basename(p)[:-4] + f".v{VER}.json.gz")
    if os.path.exists(out_p):
        return out_p
    D = {}
    with zipfile.ZipFile(p) as z:
        for inf in z.infolist():
            try:
                fn = inf.filename.encode("cp437").decode("cp949")
            except UnicodeError:
                fn = inf.filename
            con, sec = int("연결" in fn), 1 if "_02_" in fn else 2
            fin = int(any(w in fn for w in ("금융기타", "보험", "은행", "증권")))
            with z.open(inf) as f:
                H = cols(f.readline().decode("cp949", "replace").rstrip("\r\n").split("\t"))
                for ln in f:
                    r = ln.decode("cp949", "replace").rstrip("\r\n").split("\t")
                    if len(r) < 13 or not re.fullmatch(r"\[[0-9A-Z]{6}\]", r[1]):
                        continue
                    pre, _, tag = r[10].partition("_")
                    own = pre.startswith("entity")
                    k = None if own else CODE.get(tag)
                    rank = sec
                    lab = label(r[11])
                    if tag == "ProfitLossFromOperatingActivities":
                        rank = sec + 5
                    if k in ("g", "o") and SALES.match(lab):       # 매출총이익 항목에 「영업수익」을 담는 회사(원가를 따로 안 적음)
                        k, rank = ("s", sec + 3) if k == "g" else ("-", 0)
                    if k == "sg" and not ("판매" in lab and "관리" in lab):    # 「영업비용」 전체·판매비만 따위
                        k = "-"
                    if k == "-":
                        continue
                    if k is None:
                        k = BYNAME.get(lab)
                        rank = sec + (10 if own else 20)
                        if k is None or "Abstract" in tag and not own:
                            continue
                    v = [num(r[i]) if i is not None and i < len(r) else None for i in H]
                    if all(x is None for x in v):
                        continue
                    kk = next((n for w, n in QN.items() if r[8].startswith(w)), None)
                    if kk is None:
                        continue
                    c = D.setdefault(f"{r[1][1:-1]}|{con}", {"e": r[7][:7], "k": kk, "n": r[2], "u": r[9], "m": r[6]})
                    if fin:
                        c["f"] = 1
                    old = c.get(k)
                    if old is None or rank < old[0]:
                        c[k] = [rank, v, lab]
    os.makedirs(EXT, exist_ok=True)
    with gzip.open(out_p + ".part", "wb") as g:
        g.write(json.dumps(D, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    os.replace(out_p + ".part", out_p)
    return out_p


def extract_all():
    with ProcessPoolExecutor(3) as ex:
        out = list(ex.map(extract, sorted(glob.glob(os.path.join(ZIP, "*_PL_*.zip")))))
    for f in glob.glob(os.path.join(EXT, "*.json.gz")):        # 새 zip 으로 바뀐 분기의 옛 것
        if f not in out:
            os.remove(f)
    return out


# ---------- 계산 ----------
ITEMS = ("s", "g", "sg", "o", "no", "np")
SPAC = re.compile(r"스팩|기업인수목적")


def mi(e):
    return int(e[:4]) * 12 + int(e[5:7]) - 1


def em(i):
    return f"{i // 12}-{i % 12 + 1:02d}"


def fp(i):
    """분기 이름 — build_kr_sc.fs_p 와 같음(분기 끝 달의 달력 분기)"""
    return f"{i // 12 % 100:02d}.{i % 12 // 3 + 1}Q"


def load_all(codes=None):
    """{코드: [(결산월 번호, 분기, 회사명, 통화, 금융 양식, {항목: 값 6개}, {항목: 줄 이름})]} — 가장 최근 보고서가 연결이면 연결만, 아니면 별도만"""
    fs = [os.path.join(EXT, f) for f in sorted(os.listdir(EXT)) if f.endswith(f".v{VER}.json.gz")]
    have = {os.path.basename(p)[:-4] for p in glob.glob(os.path.join(ZIP, "*.zip"))}
    fs = [f for f in fs if os.path.basename(f).split(".v")[0] in have]
    last, out = {}, {}
    for f in reversed(fs):
        D = json.loads(gzip.open(f, "rb").read())
        for key, x in D.items():
            c, con = key.split("|")
            if codes and c not in codes:
                continue
            e = mi(x["e"])
            if e > last.get(c, (-1, 0))[0] or (e == last[c][0] and int(con) > last[c][1]):
                last[c] = (e, int(con))
        for key, x in D.items():
            c, con = key.split("|")
            # 결산월이 다른 회사도 있어 한 파일 안에서 최근 기준이 정해진 뒤 담는다
            if c in last and int(con) == last[c][1]:
                it = {k: x[k][1] for k in ITEMS if k in x}
                out.setdefault(c, []).append((mi(x["e"]), x["k"], x["n"], x["u"], x.get("f", 0), it, {k: x[k][2] for k in ("o",) if k in x}))
    return {c: (last[c][1], sorted((r for r in L), key=lambda r: (r[0], r[1]))) for c, L in out.items()}


def fix_sign(it, lab, info, when):
    """영업손실을 양수로 적은 보고서 — 매출총이익 − 판관비와 크기가 같고 부호만 반대일 때만 뒤집음. 확인할 수 없는데 줄 이름이 「영업손실」이고 양수면 비움"""
    if "sg" in it:
        it["sg"] = [abs(x) if x is not None else None for x in it["sg"]]
    if "o" not in it:
        return
    loss = re.search(r"손실", lab.get("o", "")) and not re.search(r"이익", lab.get("o", ""))
    o = list(it["o"])
    for i, v in enumerate(o):
        if not v:
            continue
        g, sg = (it.get("g") or [None] * 6)[i], (it.get("sg") or [None] * 6)[i]
        if g is not None and sg is not None and g != sg:
            d, tol = g - sg, max(2e6, abs(v) * 0.001)
            if abs(d + v) <= tol and abs(d - v) > tol:
                o[i] = -v
                info.setdefault("sign", []).append(when)
        elif loss and v > 0:
            np = (it.get("np") or [None] * 6)[i]
            if np is not None and np < 0:                 # 순손실도 났으면 손실을 양수로 적은 것인지 알 수 없음
                o[i] = None
                info.setdefault("signq", []).append(when)
    it["o"] = o


def rows(F, info):
    """보고서 목록 → 분기 행. V[(결산월, 분기)] = {"O": 그 보고서 값, "R": 이듬해 보고서의 전기 칸}, 값 = {항목: [3개월, 누적]}"""
    V, now, at = {}, F[-1], {}
    for f in F:
        at[f[0]] = f[1]
    for e, k, nm, cur, fin, it, lab in F:
        if cur != "KRW" or (SPAC.search(nm) and not SPAC.search(now[2])):
            continue
        it = dict(it)
        fix_sign(it, lab, info, em(e))
        A = lambda i, j: {n: [v[i] if i is not None else None, v[j]] for n, v in it.items() if (i is not None and v[i] is not None) or v[j] is not None}
        o, r = (A(None, 1), A(None, 4)) if k == 4 else (A(0, 1), A(2, 3))
        if o:
            V.setdefault((e, k), {})["O"] = o
        if r and at.get(e - 12, k) == k:                  # 결산월이 바뀐 해의 전기 칸은 기간이 달라 안 씀
            V.setdefault((e - 12, k), {})["R"] = r
    # 3개월·누적 칸을 바꿔 적거나 한쪽 뜻으로만 채운 보고서 바로잡기(매출로 판정해 전 항목에 적용)
    for (e, k) in sorted(V, key=lambda x: (x[1], x[0])):
        if k == 4:
            continue
        for b, x in V[(e, k)].items():
            if k == 1:
                for v in x.values():
                    v[0] = v[1] = v[1] if v[1] is not None else v[0]
                continue
            y = (V.get((e - 3, k - 1)) or {}).get(b) or {}
            key = next((i for i in ("s", "g", "sg") if i in x and i in y and y[i][1] and y[i][1] > 0), None)
            mode = ""
            if key:
                m, t, p = x[key][0], x[key][1], y[key][1]
                near = lambda a, z: a is not None and abs(a - z) <= abs(z) * 0.01
                if m is not None and t is not None and t > 0 and m > t * 1.01 and near(t + p, m):
                    mode = "swap"
                elif m is not None and t is not None and abs(m - t) <= abs(t) * 0.001 and t > 0:
                    q = p / (k - 1)                       # 앞 분기 평균과 가까운 쪽
                    a, z = t, t - p                       # 3개월치로 볼 때 / 누적으로 볼 때
                    mode = "ytd" if z > 0 and abs(z / q - 1) < abs(a / q - 1) else "m3"
            for i, v in x.items():
                p = (y.get(i) or [None, None])[1]
                if mode == "swap":
                    v[0], v[1] = v[1], v[0]
                elif mode == "ytd":
                    v[0] = v[1] - p if v[1] is not None and p is not None else None
                elif mode == "m3":
                    v[1] = v[0] + p if v[0] is not None and p is not None else None
                if v[0] is None and v[1] is not None and p is not None:
                    v[0] = v[1] - p
                if v[1] is None and v[0] is not None and p is not None:
                    v[1] = v[0] + p
            if mode:
                info.setdefault("cols", []).append(f"{em(e)}{b}:{mode}")

    # 그해 안에서 앞 분기를 고친 회사(이듬해 값이 아직 없을 때) — 1분기는 반기 보고서의 「누적 − 3개월」이 고친 값.
    # 3분기 보고서가 상반기를 고쳤으면 1·2분기로 나눌 수 없으니 그대로 두고 표시만
    was, mark = {}, set()
    for (e, k), c in V.items():
        y = (V.get((e + 3, k + 1)) or {}).get("O")
        if k > 2 or "R" in c or "O" not in c or not y:
            continue
        for i, v in c["O"].items():
            z = y.get(i)
            if not z or None in z or None in v:
                continue
            new = z[1] - z[0]
            if abs(new - v[1]) <= max(1e8, abs(v[1]) * 0.01):
                continue
            if k == 1:
                was.setdefault(e, {})[i] = v[0]
                v[0] = new
            elif i in ("s", "o") and abs(new - v[1]) > 0.05 * abs(v[1]):
                mark |= {e, e - 3}

    def chg(e, k):
        """누적 값이 이듬해 보고서에서 다시 쓰인 크기 (매출, 영업이익×10) ÷ 매출 — 모르면 None"""
        c = V.get((e, k)) or {}
        O, r = c.get("O") or {}, c.get("R") or {}
        g = lambda d, i: (d.get(i) or [None, None])[1]
        base = g(O, "s") or g(O, "o")
        if not base:
            return None
        d = [None if None in (g(O, i), g(r, i)) else (g(r, i) - g(O, i)) / abs(base) * w for i, w in (("s", 1), ("o", 10 if g(O, "s") else 1))]
        return None if d == [None, None] else d

    big = lambda *v: max((abs(sum(p)) for p in zip(*v) if None not in p), default=0.0)     # 두 항목 가운데 크게 어긋난 쪽

    def gap(a, b):
        """두 바뀐 비율의 차 — 크기의 15% 안이면 같은 변경으로 봄(분기마다 비중이 조금씩 달라서)"""
        return big([0.0 if None in (x, y) or abs(x - y) <= max(0.003, 0.15 * max(abs(x), abs(y))) else x - y for x, y in zip(a, b)])

    def pairs(e):
        """4분기 = 사업보고서 누적 − 3분기 누적의 짝 후보 [(이름, 어긋남, 값)].
        그해 3분기와 사업보고서 사이에 기준이 바뀐 크기 d 는 두 보고서의 전년 칸이 한쪽만 다시 쓰였는지로 안다"""
        c, prv = V.get((e, 4)) or {}, V.get((e - 3, 3)) or {}
        c4, c3, p4, p3 = chg(e, 4), chg(e - 3, 3), chg(e - 12, 4), chg(e - 15, 3)
        Z = [0.0, 0.0]
        if p4 and p3:
            d = [0.0 if None in (x, y) or abs(x - y) <= 0.003 else x - y for x, y in zip(p4, p3)]
        elif c3 and c4:
            d = [0.0 if None in (x, y) or abs(x) > 0.003 or abs(y) <= 0.003 else y for x, y in zip(c4, c3)]
            # 3분기 누적만 다시 쓰였고 전년 칸으로는 알 수 없음 — 사업보고서가 새 기준이면 4분기가 고친 1~3분기 평균과, 옛 기준이면 그해 1~3분기 평균과 비슷하다
            if big(d) > 0.05:
                g = lambda b, z: ((z.get(b) or {}).get("s") or [None, None])[1]
                y4, o3, r3 = g("O", c), g("O", prv), g("R", prv)
                far = lambda a: abs((y4 - a) / (a / 3) - 1) if a and a > 0 else 9e9
                if None not in (y4, o3, r3) and far(o3) < far(r3):
                    d = Z
        else:
            d = Z
        out = []
        for b4, b3, err in (("R", "R", gap([None if None in t else sum(t) for t in zip(d, c4)], c3) if c4 and c3 else 0.0), ("O", "O", big(d)),
                            ("O", "R", gap(d, c3) if c3 else 1.0), ("R", "O", big(d, c4) if c4 else 1.0)):
            x, y = c.get(b4), prv.get(b3)
            if not x or not y:
                continue
            v = {i: x[i][1] - y[i][1] for i in x if i in y and x[i][1] is not None and y[i][1] is not None}
            if not v:
                continue
            if v.get("s") and (y.get("s") or [None, None])[1]:
                err *= abs(((prv.get("O") or y).get("s") or y["s"])[1] or y["s"][1]) / abs(v["s"])   # 누적의 어긋남이 3개월 값에서 차지하는 비율
            if v.get("s") is not None and v["s"] < 0 <= y["s"][1]:
                err += 9                                  # 누적 매출이 줄어듦 = 기준이 다른 두 누적
            out.append([b4 + b3, err, v, y])
        # 고친 짝끼리 값이 크게 다르면 1~3분기 평균과 동떨어진 짝은 뒤로(기준이 섞인 것)
        far = lambda z: abs(math.log(z[2]["s"] / (z[3]["s"][1] / 3))) if (z[2].get("s") or 0) > 0 and (z[3]["s"][1] or 0) > 0 else 9.0
        if out and not now[4] and all("s" in z[2] for z in out):
            n = min(far(z) for z in out)
            for z in out:
                if n < 0.5 and far(z) > max(1.1, n + 0.7):
                    z[1] += 5
        return [tuple(z[:3]) for z in out]

    out = {}
    for (e, k), c in V.items():
        if k == 4:
            cand = pairs(e)
        else:
            cand = [(b, 0.0, {i: v[0] for i, v in c[b].items()}) for b in ("R", "O") if c.get(b)]
        cand = [x for x in cand if any(x[2].get(i) is not None for i in ("s", "o", "no", "np"))]
        plus = [x for x in cand if now[4] or x[2].get("s") is None or x[2]["s"] >= 0]
        cand = plus or cand                               # 매출이 음수인 분기 = 기준이 다른 두 누적의 차
        if not cand:
            continue
        info.setdefault("alt", {})[e] = [(v.get("s"), v.get("o")) for _, _, v in cand] + [(w.get("s"), w.get("o")) for w in (was.get(e),) if w]
        first = next((x for x in cand if x[1] <= 0.01), None) or min(cand, key=lambda x: x[1])
        cand = [first] + [x for x in cand if x is not first]
        good = [first] + [x for x in cand[1:] if x[1] <= 0.05]
        r = {i: next((v[i] for _, _, v in good if v.get(i) is not None), None) for i in ITEMS}
        r["_k"], r["_b"] = k, good[0][0]
        if good[0][1] > 0.05:
            r["x"] = 1
        elif k == 4 and first[0] == "OO" and (big(chg(e - 3, 3) or [0, 0]) > 0.05) and "R" in (V.get((e - 3, 3)) or {}):
            r["x"] = 1                                    # 1~3분기는 이듬해 고친 값, 4분기만 그해 값
        if k < 3 and e in mark:
            r["x"] = 1
        if r["s"] is not None and r["s"] < 0 and not now[4]:
            info.setdefault("neg", []).append(em(e))
            r.update({i: None for i in ITEMS}, x=1)
        hasno = any("no" in x for x in c.values())
        r["n"] = r["no"] if r["no"] is not None or hasno else r["np"]
        if all(r[i] is None for i in ("s", "o", "n")):
            continue
        if e not in out or k > 0 and (e, k) in {(f[0], f[1]) for f in F}:
            out[e] = r
    # 네 분기 합 = 연간 — 안 맞으면 같은 분기의 다른 공시값(그해 값·이듬해 고친 값·다음 보고서 누적에서 되짚은 값)으로 맞는 짝을 찾고, 없으면 "x":1
    val = lambda e, k, b, i: ((V.get((e, k)) or {}).get(b) or {}).get(i) or [None, None]
    sub = lambda *v: None if None in v else v[0] - sum(v[1:])

    def others(e, k):
        """그 분기의 다른 값들 (순위, 값) — 1 = 그대로 공시된 값, 2 = 다음 보고서의 누적 − 3개월, 3 = 누적 차"""
        for b in ("R", "O"):
            c = (V.get((e, k)) or {}).get(b)
            if not c:
                continue
            nx = lambda i, d: val(e + 3 * d, k + d, b, i)
            z = {} if k > 2 else {i: sub(nx(i, 1)[1], nx(i, 1)[0]) if k == 1 else sub(nx(i, 1)[1], nx(i, 1)[0], sub(nx(i, 0)[1], nx(i, 0)[0])) for i in c}
            y = {i: sub(c[i][1], val(e - 3, k - 1, b, i)[1]) for i in c} if k > 1 else {}
            for n, w in ((1, {i: v[0] for i, v in c.items()}), (2, z), (3, y)):
                if (w.get("s") is not None or w.get("o") is not None) and (now[4] or (w.get("s") or 0) >= 0):
                    yield n, w

    def fits(q, e):
        """네 분기 합이 연간(그해 또는 이듬해 공시) 하나와 매출·영업이익 모두 맞나"""
        res = False
        for b in ("O", "R"):
            ok = []
            for i in ("s", "o"):
                y, v = val(e, 4, b, i)[1], [r.get(i) for r in q]
                if y is None or None in v:
                    continue
                ok.append(abs(sum(v) - y) <= max(1e8, abs(y) * 0.01, abs(val(e, 4, b, "s")[1] or 0) * 0.001 if i == "o" else 0))
            if not ok:
                continue
            if all(ok):
                return True
            res = None
        return True if res is False else False                # 견줄 연간 값이 없으면 통과

    for e in sorted(e for e, r in out.items() if r["_k"] == 4):
        q = [out.get(e - d) for d in (9, 6, 3, 0)]
        if not all(q) or [r["_k"] for r in q] != [1, 2, 3, 4] or fits(q, e):
            continue
        fresh = "R" not in (V.get((e, 4)) or {}) and "R" in (V.get((e - 3, 3)) or {})     # 이듬해 사업보고서가 아직 없는 해 — 1~3분기는 고친 값 그대로
        hit = None
        if not fresh:
            L = [[(0, {i: r[i] for i in ITEMS})] + list(others(e - 9 + 3 * n, n + 1)) for n, r in enumerate(q[:3])]
            L.append([(0, {i: q[3][i] for i in ITEMS})] + [(1, v) for _, er, v in pairs(e) if er <= 0.05])
            cb = sorted(itertools.product(*[range(len(x)) for x in L]), key=lambda t: (max(L[n][j][0] for n, j in enumerate(t)), sum(n > 0 for n in t), t[3] > 0, t))
            hit = next((t for t in cb if fits([L[n][j][1] for n, j in enumerate(t)], e)), None)
        if hit:
            for n, j in enumerate(hit):
                if j:
                    (lv, v), r = L[n][j], q[n]
                    hasno = any("no" in x for x in V[(e - 9 + 3 * n, n + 1)].values())
                    r.update({i: v.get(i) for i in ITEMS})
                    r["n"] = r["no"] if r["no"] is not None or hasno else r["np"]
                    if n == 3:
                        r.pop("x", None)
                    else:
                        w = val(e - 9 + 3 * n, n + 1, "R", "s")[0]
                        if lv == 3 or (w and v.get("s") is not None and abs(w - v["s"]) > abs(w) * 0.05):
                            r["x"] = 1                    # 이듬해 고친 값과 5% 넘게 다른 옛 기준
            info.setdefault("refit", []).append(em(e))
        else:
            q[3]["x"] = 1
            info.setdefault("sum", []).append(em(e))
            if not fresh:
                for n, r in enumerate(q[:3]):
                    w = [v["s"] for m, v in L[n] if v.get("s") is not None and m < 2]
                    if w and max(w) - min(w) > max(1e8, abs(max(w)) * 0.01):
                        r["x"] = 1
    return out


def amt(v):
    v = None if v is None else v / 1e8
    return None if v is None else (round(v, 1) + 0.0 if abs(v) < 100 else round(v))


def company(F, info, nq=40):
    """→ [{"p","e","s","g","sg","o","n"[,"x"]}] 오래된 것부터. 통화가 원이 아니면 None"""
    if F[-1][3] != "KRW":
        return None
    K = {(f[0], f[1]) for f in F}
    if sum((e, k) in K and ((e - 3, 4) in K if k == 2 else (e - 6, 4) in K) for e, k in K if k in (2, 4)) >= 2:
        info["half"] = 1                                  # 6개월마다 결산하는 리츠 — 분기를 만들 수 없음
        return []
    O = rows(F, info)
    out, seen = [], set()
    for e in sorted(O, reverse=True):
        r = O[e]
        if fp(e) in seen:                                 # 결산월이 바뀌어 같은 달력 분기에 둘이 걸리면 최근 것
            continue
        seen.add(fp(e))
        if r["g"] is not None and r["s"] is not None and r["g"] > r["s"] * 1.001:
            r["g"] = None
        if r["sg"] is not None and r["sg"] < 0:
            r["sg"] = None
        out.append({"p": fp(e), "e": em(e), **{i: amt(r[i]) for i in ("s", "g", "sg", "o", "n")}, **({"x": 1} if r.get("x") else {})})
    out = out[:nq][::-1]
    while out and not out[0]["s"] and not out[0]["o"]:    # 앞쪽 빈 행(상장 전 껍데기 회사 등)
        out.pop(0)
    return out
