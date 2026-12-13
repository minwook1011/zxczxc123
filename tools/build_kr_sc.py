# -*- coding: utf-8 -*-
"""한국 스크리닝 — 일본 스크리닝 탭(#jps)·미국 전체 종목(#usa)과 같은 틀(2026-12-13 사용자: "그거 한국까지 해줘 일본이랑 똑같은 프레임으로")

  대상  시가총액 상위 500 + 코스피 거래대금 상위 500 + 코스닥 거래대금 상위 500(20일 평균 a20) — 한국 기업 10년 재무와 같은 규칙
        종목 표 docs/data/kr/all/index.json(tools/build_kr_all.py)를 먼저 만들어 둬야 한다
  재무  네이버 재무 요약 분기(최근 5개 분기, build_kr_all.fin_cached 7일 캐시) — 매출액·영업이익·당기순이익
        매출총이익 = 와이즈리포트 분기 손익계산서(cF3002, 7일 캐시 tools/trade_cache/wis/)
        네이버는 5개 분기만 주므로 지난번 결과(docs/data/kr/sc/fs.json)의 분기를 그대로 이어 붙여 분기가 쌓인다
        (처음엔 전년 같은 분기 대비 YoY 가 최근 분기 하나뿐 — 4Q26 부터 직전 분기 YoY 도 나옴)
  발표일 네이버 공시 목록(거래소 공시: 영업(잠정)실적·손익구조 30% 변경, 2일 캐시)과 DART 공시 검색 화면의 정기보고서 접수일 중 분기 끝 뒤 첫 날
  주가  네이버 일봉 캐시 tools/trade_cache/px/<코드>.json(build_kr_all.py 가 매일 갱신) → 신고가·근접·턴 판정은 build_px.judge(일본과 같은 규칙)
  판정  ◎ 실적 스크리닝 = 일본·미국과 같은 1단계 기준(app.js JPX). 금액 기준은 원화로: 1억 엔 ≈ 10억 원, 5억 엔 ≈ 50억 원
        제외 섹터(네이버 업종) 금융(은행·증권·보험·카드·기타금융·창업투자) · 제약·생물공학 · 철강 · 종이와목재·포장재 · 화학
  결과  docs/data/kr/sc/ — 미국 data/us/sc 와 같은 파일·모양(금액 억원, 주가 원)
          q3.json · index.json · qy.json · fs.json · scr.json · ret.json · co/<코드>.json · px/<코드>.json

  python -X utf8 tools/build_kr_sc.py [코드 …]
"""
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_px import judge  # noqa: E402
from build_us_sc import price_stats, yoy, pct, dump  # noqa: E402
import build_kr_all as KA  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KR = os.path.join(ROOT, "docs", "data", "kr")
OUT = os.path.join(KR, "sc")
CACHE = os.path.join(ROOT, "tools", "trade_cache")
KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0"}
OP_MIN = 10          # 억원 — 일본 1억 엔
SW_REV = 50          # 억원 — 일본 5억 엔(SW 업종 예외)
SW = {"소프트웨어", "IT서비스", "게임엔터테인먼트", "양방향미디어와서비스"}
EXSEC = {"은행": "금융", "증권": "금융", "손해보험": "금융", "생명보험": "금융", "카드": "금융", "기타금융": "금융", "창업투자": "금융",
         "제약": "의약품", "생물공학": "의약품", "철강": "철강", "종이와목재": "펄프·종이·목재", "포장재": "펄프·종이·목재", "화학": "화학"}


def load(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def save(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def http(url, ref=None, timeout=20, tries=3):
    h = dict(UA)
    if ref:
        h["Referer"] = ref
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout).read().decode("utf-8", "replace")
        except Exception:
            time.sleep(1.5 * (i + 1))
    return None


# ---------- 매출총이익(와이즈리포트 분기 손익계산서) ----------
ENC = [None]


def encparam():
    if ENC[0] is None:
        t = http("https://navercomp.wisereport.co.kr/v2/company/c1030001.aspx?cmp_cd=005930") or ""
        m = re.search(r"encparam: '([^']+)'", t)
        ENC[0] = m.group(1) if m else ""
    return ENC[0]


def gross(code, need):
    """{'2026.09': 매출총이익(억원)} — need(최근 분기)가 캐시에 없거나 7일 지나면 다시 받음"""
    p = os.path.join(CACHE, "wis", code + ".json")
    o = load(p)
    if o and time.time() - o.get("at", 0) < 7 * 86400 and (not need or need in o.get("g", {})):
        return o["g"]
    e = encparam()
    if not e:
        return (o or {}).get("g", {})
    t = http(f"https://navercomp.wisereport.co.kr/v2/company/cF3002.aspx?cmp_cd={code}&frq=1&rpt=0&finGubun=MAIN&frqTyp=1&cn=&encparam={e}",
             ref=f"https://navercomp.wisereport.co.kr/v2/company/c1030001.aspx?cmp_cd={code}")
    try:
        d = json.loads(t)
    except Exception:
        return (o or {}).get("g", {})
    ks = [re.sub(r"<.*", "", y).replace("/", ".") for y in d.get("YYMM") or []]
    g = {}
    for r in d.get("DATA") or []:
        if r.get("ACC_NM") == "매출총이익":
            for i, k in enumerate(ks[:6], 1):
                v = r.get(f"DATA{i}")
                if "(E)" not in k and re.match(r"\d{4}\.\d{2}$", k) and v is not None:
                    g[k] = round(v, 1)
            break
    save(p, {"g": g, "at": time.time()})
    return g


# ---------- 실적 발표일(네이버 공시 목록) ----------
DISC = re.compile(r"잠정\)?\s*실적|매출액또는손익구조|분기보고서|반기보고서|사업보고서")


def disc(code, refresh):
    p = os.path.join(CACHE, "disc", code + ".json")
    o = load(p)
    if o and (not refresh or time.time() - o.get("at", 0) < 2 * 86400):
        return o["l"]
    l = []
    for pg in (1, 2):
        t = http(f"https://m.stock.naver.com/api/stock/{code}/disclosure?pageSize=50&page={pg}", ref="https://m.stock.naver.com/")
        try:
            rows = json.loads(t) or []
        except Exception:
            break
        l += [[x.get("datetime", "")[:10], x.get("title", "")] for x in rows if DISC.search(x.get("title", "")) and "정정" not in x.get("title", "")]
        if len(rows) < 50:
            break
    save(p, {"l": l, "at": time.time()})
    return l


# ---------- 정기보고서 접수일(DART 공시 검색 화면) ----------
import threading  # noqa: E402
import urllib.parse  # noqa: E402
_DS = threading.Lock()     # DART 는 한 번에 하나씩, 1초 간격(몰아서 물으면 한동안 막힘)
_DOFF = [0]                # 연달아 3번 못 받으면 이번 실행에선 DART 를 건너뜀(다음 실행 때 다시)
_DMAX = 400                # 한 번 실행에 새로 묻는 최대 수 — 나머지는 다음 실행에
_DN = [0]


def dart(code, names, k):
    """분기 k('2026.09')의 분기·반기·사업보고서 접수일·접수번호 — 찾으면 계속 씀, 못 찾으면 3일 뒤 다시(분기 끝 100일까지)"""
    p = os.path.join(CACHE, "dart", code + ".json")
    o = load(p, {}) or {}
    x = o.get(k)
    if x and x.get("d"):
        return x
    late = datetime.now() > datetime(*qk(k), 28) + timedelta(days=100)   # 제출 기한(분기 45일·사업 90일)이 한참 지났으면 이름이 안 맞는 회사 — 다시 묻지 않음
    if x and (late or time.time() - x.get("at", 0) < 3 * 86400):
        return x
    if _DOFF[0] >= 3 or _DN[0] >= _DMAX:
        return x or {}
    out = {"at": time.time()}
    for name in names:
        r = _dart1(name, k)
        if r is None:          # 받지 못함(막힘·끊김) — 캐시에 쓰지 않음
            return x or {}
        if r:
            out.update(r)
            break
    o[k] = out
    save(p, o)
    return out


def _dart1(name, k):
    y, m = qk(k)
    t0 = datetime(y, m, 28)
    body = urllib.parse.urlencode([("currentPage", 1), ("maxResults", 30), ("option", "corp"), ("textCrpNm", name),
                                   ("startDate", t0.strftime("%Y%m%d")), ("endDate", (t0 + timedelta(days=130)).strftime("%Y%m%d")),
                                   ("finalReport", "recent"), ("publicType", "A001"), ("publicType", "A002"), ("publicType", "A003")]).encode()
    out = {}
    with _DS:
        if _DOFF[0] >= 3 or _DN[0] >= _DMAX:
            return None
        _DN[0] += 1
        for i in range(2):
            try:
                req = urllib.request.Request("https://dart.fss.or.kr/dsab007/detailSearch.ax", data=body,
                                             headers=dict(UA, Referer="https://dart.fss.or.kr/dsab007/main.do"))
                t = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
                break
            except Exception:
                time.sleep(3 * (i + 1))
        else:
            _DOFF[0] += 1
            if _DOFF[0] == 3:
                print("  DART 응답 없음 — 이번 실행에선 건너뜀", flush=True)
            return None
        _DOFF[0] = 0
        time.sleep(1.0)
    for row in re.findall(r"<tr>(.*?)</tr>", t, re.S):
        nm = re.search(r"기업개황 새창\"\s*>\s*(.*?)\s*</a>", row, re.S)
        rc = re.search(r"rcpNo=(\d+)", row)
        rp = re.search(r"\((\d{4}\.\d{2})\)", row)
        dd = re.search(r"<td>(\d{4}\.\d{2}\.\d{2})</td>", row)
        if nm and rc and rp and dd and rp.group(1) == k and nm.group(1).strip().replace(" ", "") == name.replace(" ", ""):
            d = dd.group(1).replace(".", "-")
            if not out.get("d") or d < out["d"]:
                out.update(d=d, rcp=rc.group(1))
    return out


# ---------- 분기 ----------
def qk(s):   # "2026.09" → (2026, 9)
    return int(s[:4]), int(s[5:7])


def kshift(s, m):
    y, mm = qk(s)
    i = y * 12 + mm - 1 + m
    return f"{i // 12}.{i % 12 + 1:02d}"


def cal_q(s):
    y, m = qk(s)
    return f"{(m - 1) // 3 + 1}Q{y % 100:02d}"


def fs_p(s):
    y, m = qk(s)
    return f"{y % 100:02d}.{(m - 1) // 3 + 1}Q"


def period(s):
    y, m = qk(s)
    a = kshift(s, -2)
    return f"{int(a[:4]) % 100:02d}.{a[5:7]}-{m:02d}"


def amt(v):
    return None if v is None else (round(v, 1) if abs(v) < 100 else round(v))


def naver_q(f):
    """네이버 분기 요약 → {'2026.09': {s, op, ni}} (실적만, 컨센서스 칸 제외)"""
    q = (f or {}).get("fq") or {}
    cols, R = q.get("cols") or [], q.get("rows") or {}
    out = {}
    for i, c in enumerate(cols):
        if c.get("e") or not re.match(r"\d{4}\.\d{2}$", c.get("t", "")):
            continue
        g = lambda k: (R.get(k) or [None] * len(cols))[i]
        s, op, ni = g("매출액"), g("영업이익"), g("당기순이익")
        if s is None and op is None:
            continue
        out[c["t"]] = {"s": s, "op": op, "ni": ni}
    return out


def annual_g(f):
    """연간 매출 성장률(최근 실적 연도 vs 그 전 해) — TTM YoY 를 못 구할 때"""
    a = (f or {}).get("fa") or {}
    cols, R = a.get("cols") or [], a.get("rows") or {}
    act = [i for i, c in enumerate(cols) if not c.get("e")]
    if len(act) < 2:
        return None
    s = R.get("매출액") or []
    return pct(s[act[-1]], s[act[-2]]) if len(s) > act[-1] else None


def series(code, f, old):
    """옛 fs.json 분기 + 네이버 5개 분기(+ 매출총이익) → [{k, s, op, ni, g, prev, pq}] 오래된 것부터"""
    H = {}
    for x in old or []:
        k = x.get("sub")
        if k and re.match(r"\d{4}\.\d{2}$", k):
            v = x.get("v") or [None, None, None]
            H[k] = {"s": v[0], "op": v[1], "ni": v[2], "g": x.get("g")}
    nq = naver_q(f)
    for k, v in nq.items():
        H[k] = dict(H.get(k) or {}, **v)
    if nq:
        for k, v in gross(code, max(nq)).items():
            if k in H:
                H[k]["g"] = v
    ks = sorted(k for k in H if H[k].get("s") is not None)[-16:]
    q = []
    for k in ks:
        x = dict(H[k], k=k)
        x["prev"] = H.get(kshift(k, -12)) if H.get(kshift(k, -12), {}).get("s") is not None else None
        x["pq"] = H.get(kshift(k, -3))
        q.append(x)
    return q


def screen(q, sec):
    """일본·미국 1단계 기준(app.js JPX · tools/us_screen.py judge)을 한국 분기에"""
    if not q:
        return None
    x = q[-1]
    y0 = x["prev"]
    if not y0 or x["s"] is None or x["op"] is None or y0.get("s") is None or y0.get("op") is None:
        return {"st": "nodata"}
    q1 = next((y for y in q if y["k"] == kshift(x["k"], -3)), None)
    q2 = next((y for y in q if y["k"] == kshift(x["k"], -6)), None)
    y1 = (q1 or {}).get("prev")
    R = {"q0": x["s"], "q1": (q1 or {}).get("s"), "q2": (q2 or {}).get("s"), "y0": y0["s"], "y1": (y1 or {}).get("s")}
    O = {"q0": x["op"], "q1": (q1 or {}).get("op"), "q2": (q2 or {}).get("op"), "y0": y0["op"], "y1": (y1 or {}).get("op")}

    def g(a, b):
        return None if a is None or b is None or b <= 0 else round((a / b - 1) * 100, 1)
    gs, gs1, go, go1 = g(R["q0"], R["y0"]), g(R["q1"], R["y1"]), g(O["q0"], O["y0"]), g(O["q1"], O["y1"])
    gpm = round(x["g"] / x["s"] * 100, 1) if x.get("g") is not None and x["s"] else None
    hit = []
    if gs is not None and gs >= 20 and O["q0"] >= O["y0"]:
        hit.append(1)
    if go is not None and go >= 30 and gs is not None and gs >= 5:
        hit.append(2)
    if go is not None and 10 <= go <= 30 and go1 is not None and go - go1 >= 20:
        hit.append(3)
    if gs is not None and gs >= 10 and O["q0"] > 0 and (O["y0"] < 0 or (O["q1"] is not None and O["q2"] is not None and O["q1"] < 0 and O["q2"] < 0)):
        hit.append(4)
    drop = []
    if None not in (gs, go, gs1, go1) and gs < gs1 and go < go1:
        drop.append("a")
    if R["q1"] is not None and R["q2"] is not None and R["q0"] < R["q1"] < R["q2"]:
        drop.append("b")
    if gpm is not None and gpm < 20:
        drop.append("c")
    if O["q0"] < OP_MIN and not (sec in SW and R["q0"] >= SW_REV):
        drop.append("d")
    o = {"hit": hit, "drop": drop, "gs": gs, "go": go, "gs1": gs1, "go1": go1, "gpm": gpm}
    if O["q0"] > R["q0"] > 0 or (gpm is not None and gpm > 100):
        o["st"] = "nodata"
    elif not hit:
        o["st"] = "none"
    elif sec in EXSEC:
        o["st"], o["why"] = "exsec", EXSEC[sec]
    elif drop:
        o["st"] = "drop"
    else:
        o["st"] = "pass"
    return o


def bars_of(code):
    rows = (load(os.path.join(CACHE, "px", code + ".json"), {}) or {}).get("rows") or []
    if len(rows) < 200:
        rows = KA.px(code) or rows
    out = {"d": [], "o": [], "h": [], "l": [], "c": [], "v": []}
    for r in rows:
        d, o, h, l, c, v = r[:6]
        if not c:
            continue
        out["d"].append(f"{d[:4]}-{d[4:6]}-{d[6:8]}")
        for k, x in (("o", o or c), ("h", h or c), ("l", l or c), ("c", c)):
            out[k].append(x)
        out["v"].append(int(v or 0))
    return out if len(out["c"]) >= 30 else None


def main():
    only = set(sys.argv[1:])
    A = load(os.path.join(KR, "all", "index.json"), {}) or {}
    it = A.get("items") or {}
    if not it:
        sys.exit("docs/data/kr/all/index.json 없음 — tools/build_kr_all.py 먼저")
    mc = sorted(it, key=lambda c: -(it[c].get("mc") or 0))[:500]
    ks = sorted((c for c in it if it[c].get("m") == "KS"), key=lambda c: -(it[c].get("a20") or it[c].get("amt") or 0))[:500]
    kq = sorted((c for c in it if it[c].get("m") == "KQ"), key=lambda c: -(it[c].get("a20") or it[c].get("amt") or 0))[:500]
    U = sorted(set(mc) | set(ks) | set(kq), key=lambda c: -(it[c].get("mc") or 0))
    print(f"대상 {len(U)}곳(시총 500 · 코스피 거래대금 500 · 코스닥 거래대금 500)", flush=True)

    old = lambda n: load(os.path.join(OUT, n), {}) or {}
    Q3, PX, QY, FS, SC, RET = (old("q3.json").get("items", {}), old("index.json").get("items", {}), old("qy.json"),
                               old("fs.json"), old("scr.json").get("items", {}), old("ret.json").get("items", {}))
    OLDFS = dict(FS)
    keep = set(U)
    for D in (Q3, PX, QY, FS, SC, RET):
        for t in list(D):
            if t not in keep:
                del D[t]
    for sub in ("co", "px"):
        dd = os.path.join(OUT, sub)
        if os.path.isdir(dd) and not only:
            for fn in os.listdir(dd):
                if fn[:-5] not in keep:
                    os.remove(os.path.join(dd, fn))
    encparam()
    work = [c for c in U if not only or c in only]
    today = datetime.now(KST).date()

    def one(c):
        try:
            try:
                f = KA.fin_cached(c)
            except Exception:   # 펀드·리츠 등 네이버 재무 요약이 없는 곳
                f = None
            q = series(c, f, OLDFS.get(c))
            refresh = bool(q) and (today - datetime(*qk(q[-1]["k"]), 1).date()).days < 120
            dl = disc(c, refresh) if q else []
            if q:
                # 매달 영업(잠정)실적을 내는 회사(월 판매 실적 — 현대차·기아 등)는 그 공시를 발표일로 쓰지 않음(연결 기준 잠정실적만)
                mon = sum(1 for x in dl if re.match(r".*\)\s*영업\(잠정\)실적", x[1]))
                if mon >= 6:
                    dl = [x for x in dl if not re.match(r".*\)\s*영업\(잠정\)실적", x[1])]
                nm = it[c].get("n") or c
                kn = [re.sub(r"\(주\)|주식회사", "", x[1].split(" ")[0]).strip() for x in dl[:1]]
                dr = dart(c, [nm] + [x for x in kn if x and x != nm], q[-1]["k"])
                if dr.get("d"):
                    dl = dl + [[dr["d"], "정기보고서", dr.get("rcp")]]
            wr = (load(os.path.join(CACHE, "wr", c + ".json"), {}) or {})
            return c, f, q, dl, bars_of(c), wr
        except Exception as e:
            print("  실패", c, e, flush=True)
            return c, None, [], [], None, {}

    R = {}
    with ThreadPoolExecutor(12) as ex:
        for i, r in enumerate(ex.map(one, work), 1):
            R[r[0]] = r
            if i % 200 == 0:
                print(f"  {i}/{len(work)}", flush=True)
    stc = {}
    for c in work:
        _, f, q, dl, b, wr = R[c]
        s = it[c]
        o = {"n": s.get("n") or c, "cat": s.get("s"), "mc": s.get("mc"), "pe": s.get("fper"), "mk": s.get("m")}
        scr = screen(q, s.get("s"))
        if scr:
            stc[scr["st"]] = stc.get(scr["st"], 0) + 1
            if scr["st"] == "pass":
                o["sc"] = {k: scr[k] for k in ("hit", "gs", "go", "gpm")}
        if q:
            x = q[-1]
            r_, _ = yoy(x["s"], x["prev"]["s"] if x["prev"] else None)
            ov, ot = yoy(x["op"], x["prev"]["op"] if x["prev"] else None)
            o.update({"p": fs_p(x["k"]), "cq": cal_q(x["k"]), "per": period(x["k"]), "s": amt(x["s"]), "op": amt(x["op"]), "r": r_, "o": ov, "ot": ot,
                      "opm": round(x["op"] / x["s"] * 100, 1) if x["op"] is not None and x["s"] else None,
                      "opm0": round(x["prev"]["op"] / x["prev"]["s"] * 100, 1) if x["prev"] and x["prev"].get("op") is not None and x["prev"]["s"] else None})
            hh = []
            for y in q[-12:-1]:
                rv, _ = yoy(y["s"], y["prev"]["s"] if y["prev"] else None)
                ovv, ott = yoy(y["op"], y["prev"]["op"] if y["prev"] else None)
                hh.append([cal_q(y["k"]), rv, ovv, ott])
            o["h"] = hh
            end = datetime(*qk(x["k"]), 1).strftime("%Y-%m") + "-28"
            lim = (datetime(*qk(x["k"]), 1) + timedelta(days=130)).strftime("%Y-%m-%d")
            ds = sorted((x for x in dl if end < x[0] <= lim), key=lambda x: x[0])
            o["d"] = ds[0][0] if ds else None
            rc = [x[2] for x in dl if len(x) > 2 and x[2]]
            if rc:
                o["rcp"] = rc[0]   # 그 분기 정기보고서(DART 뷰어 링크)
            QY[c], FS[c] = [], []
            for y in q[-12:]:
                rv, _ = yoy(y["s"], y["prev"]["s"] if y["prev"] else None)
                ovv, ott = yoy(y["op"], y["prev"]["op"] if y["prev"] else None)
                QY[c].append({k: v for k, v in {"p": fs_p(y["k"]), "e": y["k"].replace(".", "-"), "r": rv, "o": ovv, "ot": ott, "s": amt(y["s"]), "op": amt(y["op"])}.items() if v is not None})
                pv, pq = y["prev"] or {}, y["pq"] or {}
                FS[c].append({"p": fs_p(y["k"]), "sub": y["k"], "v": [amt(y["s"]), amt(y["op"]), amt(y.get("ni"))], "g": amt(y.get("g")),
                              "yoy": [pct(y["s"], pv.get("s")), pct(y["op"], pv.get("op")), pct(y.get("ni"), pv.get("ni"))],
                              "qoq": [pct(y["s"], pq.get("s")), pct(y["op"], pq.get("op")), pct(y.get("ni"), pq.get("ni"))]})
        else:
            QY.pop(c, None)
            FS.pop(c, None)
        x4 = q[-4:] if len(q) >= 4 else []
        y4 = [y["prev"] for y in x4]
        ttm = sum(y["s"] for y in x4) if x4 else None
        ttm0 = sum(y["s"] for y in y4) if x4 and all(y4) else None
        op4 = sum(y["op"] for y in x4) if x4 and all(y["op"] is not None for y in x4) else None
        so = {"mc": s.get("mc"), "per": s.get("fper"), "rev": amt(ttm), "revg": pct(ttm, ttm0) if ttm0 else annual_g(f),
              "opm": round(op4 / ttm * 100, 1) if op4 is not None and ttm else None, "roe": s.get("froe")}
        if b:
            ps = price_stats(b)
            o.update({k: ps[k] for k in ("t1", "t3", "tw", "tm", "t3m", "ty", "sp", "c3", "c1", "px", "pd", "p0")})
            so.update({"px": ps["px"], "py": ps["py"], "ytd": ps["ty"]})
            j = judge(b)
            j["mc"] = s.get("mc")
            PX[c] = j
            cc, d = b["c"], b["d"]
            wk = list(range(len(cc) - 1, max(0, len(cc) - 250) - 1, -5))[::-1]
            RET[c] = {"d": d[-1], "px": cc[-1], "sp": [cc[i] for i in wk]}
            yr = [(int(datetime.strptime(d[i], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() // 86400), cc[i]) for i in range(max(0, len(cc) - 250), len(cc))]
            co = {"c": c, "px": yr}
            ab = " ".join(wr.get("about") or [])
            if ab:
                co["note"] = {"about": ab}
            dump(os.path.join(OUT, "co", c + ".json"), co)
            k0 = max(0, len(cc) - 500)
            dump(os.path.join(OUT, "px", c + ".json"), [[d[i], b["o"][i], b["h"][i], b["l"][i], cc[i], b["v"][i]] for i in range(k0, len(cc))])
        Q3[c] = {k: v for k, v in o.items() if v is not None}
        SC[c] = {k: v for k, v in so.items() if v is not None}
    cnt = {}
    for v in Q3.values():
        if v.get("cq"):
            cnt[v["cq"]] = cnt.get(v["cq"], 0) + 1
    target = max(cnt, key=lambda k: (cnt[k], k)) if cnt else "3Q26"
    up = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    asof = max((v.get("pd", "") for v in Q3.values()), default="")
    dump(os.path.join(OUT, "q3.json"), {"updated": up, "as_of": asof, "cq": target, "label": target, "n_universe": len(U), "items": Q3})
    dump(os.path.join(OUT, "index.json"), {"updated": up, "items": PX})
    dump(os.path.join(OUT, "qy.json"), QY)
    dump(os.path.join(OUT, "fs.json"), FS)
    dump(os.path.join(OUT, "scr.json"), {"updated": up, "items": SC})
    dump(os.path.join(OUT, "ret.json"), {"updated": up, "items": RET})
    print(f"한국 스크리닝 판 {len(Q3)}곳 · {target} 분기 {cnt.get(target, 0)} · ◎ 통과 {sum(1 for v in Q3.values() if v.get('sc'))} · 판정 {stc}"
          f" · 발표일 {sum(1 for v in Q3.values() if v.get('d'))} · 주가 없음 {sum(1 for v in Q3.values() if 'sp' not in v)}"
          f" · 신고가 {sum(1 for v in PX.values() if v.get('new'))} · 근접 {sum(1 for v in PX.values() if v.get('near'))} · 턴 {sum(1 for v in PX.values() if v.get('turn'))}")


if __name__ == "__main__":
    main()
