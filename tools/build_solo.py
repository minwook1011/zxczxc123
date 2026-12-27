# -*- coding: utf-8 -*-
"""한국 「개별 종목」 달력 — 테마와 상관없이 혼자 강하게 움직인 종목(2026-12-27 사용자).

  사용자: 「테마로 안 움직이고 개별 종목이 좋게 움직인 것도 포착할 수 있게. 그리고 이유를 볼 수 있게.
          달력처럼 넣어놓고 날마다 확인할 수 있게. 한국 → 트레이딩 바로 옆에 개별 종목 탭」

  고르기  그날 주가 상승(시장 대비)·거래대금·평소 대비 거래대금 배수·신고가로 강한 종목을 뽑고,
          같은 업종(네이버 업종)이나 같은 테마(네이버 테마) 종목들이 그날 같이 올랐으면 「테마로 움직인 것」으로 보고 뺀다.
          왜 개별로 봤는지(같은 업종 평균·같이 뛴 종목 수·가장 가까운 테마)를 숫자로 남긴다. 그날까지의 값만 쓴다(미래 정보 없음).
          문턱·가중치는 tools/private/rules.json 의 "solo" (공개 저장소에 안 올림).
  종가    네이버 일봉의 종가에는 저녁 시간외 거래가 섞인다(2026-10 무렵부터 거래소 정규장 종가와 평균 0.9%, 큰 날 5% 넘게 다름 — 2026-12-27 확인).
          그래서 정규장 종가를 따로 쌓아 쓴다: 마지막 날 = 트레이딩뷰 한국 시세(한 번 요청), 지난 날 = 네이버 일별 시세의 「전일 대비」에서 거꾸로 계산.
          tools/trade_cache/krx/<YYYYMMDD>.json {코드:[종가, 등락률]}. 거래량·거래대금은 거래소 정규장(대체거래소 몫 제외)
  이유    docs/data/kr/solo/why/<YYYYMMDD>.json 에 사람이(예약 작업이) 쓴 글을 날짜 파일에 합친다 — 양식 tools/solo_spec.md
  입력    tools/trade_cache/px/<코드>.json(build_kr_all 의 일봉 캐시) · docs/data/kr/all/index.json · 네이버 테마(build_early.themes)
  출력    docs/data/kr/solo/index.json        달력용(날짜마다 종목 이름·등락·이유 종류·한 줄)
          docs/data/kr/solo/<YYYYMMDD>.json   그날 종목 전부(숫자·3년 주가·이유·그 뒤 수익률)
          docs/data/kr/solo/now.json          잡힌 날부터 지금까지 수익률(날짜 → 코드 → %)
          지난 날 고른 것은 얼려 둔다(최근 freeze 거래일만 다시 고름). 그 뒤 수익률·주가·이유만 새로.
  규칙 파일이 없는 PC  새로 고르지는 못하고, 이미 있는 날의 이유·수익률만 고친 뒤 정상 종료(배치를 멈추지 않음)

  python -X utf8 tools/build_solo.py               날마다(kr_trade.bat, build_kr_all 뒤)
  python -X utf8 tools/build_solo.py --all         얼린 날까지 전부 다시 고름
  python -X utf8 tools/build_solo.py merge         이유 글만 합치기(주가 캐시·규칙 없이도 됨, 몇 초)
  python -X utf8 tools/build_solo.py todo [n]      이유가 덜 쓰인 날 목록(최근 n거래일, 기본 10)
  python -X utf8 tools/build_solo.py brief 날짜 [코드,코드]   그날 종목마다 기사·공시 제목(이유 찾기 재료)
"""
import concurrent.futures as cf
import datetime as dt
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PXD = os.environ.get("TRADE_PX") or os.path.join(ROOT, "tools", "trade_cache", "px")
OUT = os.path.join(ROOT, "docs", "data", "kr", "solo")
WHY = os.path.join(OUT, "why")
KST = dt.timezone(dt.timedelta(hours=9))
KINDS = ["실적", "수주·계약", "신제품·기술", "임상·허가", "정책", "인수합병·지분", "주주환원", "자금조달", "업황·가격", "수급", "기타", "원인 확인 안 됨"]
FRESH = ["새 재료", "전에 나온 재료", "이어지는 재료"]
# 네이버 업종 이름을 읽기 쉽게
SEC = {"반도체와반도체장비": "반도체·장비", "IT서비스": "IT 서비스", "전자장비와기기": "전자장비·기기", "건강관리장비와용품": "의료기기·용품", "섬유,의류,신발,호화품": "섬유·의류·신발",
       "디스플레이장비및부품": "디스플레이 장비·부품", "생물공학": "바이오", "방송과엔터테인먼트": "방송·엔터", "핸드셋": "휴대폰 부품", "생명과학도구및서비스": "생명과학 도구·서비스",
       "우주항공과국방": "우주항공·방산", "게임엔터테인먼트": "게임", "에너지장비및서비스": "에너지 장비", "상업서비스와공급품": "상업 서비스", "건강관리업체및서비스": "의료 서비스",
       "컴퓨터와주변기기": "컴퓨터·주변기기", "가정용기기와용품": "가전·생활기기", "호텔,레스토랑,레저": "호텔·외식·레저", "석유와가스": "석유·가스", "양방향미디어와서비스": "인터넷 플랫폼",
       "건강관리기술": "의료 IT", "백화점과일반상점": "백화점·상점", "종이와목재": "종이·목재", "항공화물운송과물류": "물류", "가스유틸리티": "도시가스", "레저용장비와제품": "레저용품",
       "도로와철도운송": "육상 운송", "무역회사와판매업체": "무역·상사", "식품과기본식료품소매": "식품 유통", "인터넷과카탈로그소매": "온라인·홈쇼핑", "다각화된소비자서비스": "소비자 서비스",
       "다각화된통신서비스": "유선통신", "무선통신서비스": "무선통신", "복합기업": "지주·복합기업", "창업투자": "벤처캐피털", "전기유틸리티": "전력", "복합유틸리티": "유틸리티", "사무용전자제품": "사무기기"}


def load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return d


def save(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    s = json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    try:
        with open(p, encoding="utf-8") as f:
            if f.read() == s:
                return False
    except OSError:
        pass
    t = p + ".tmp"                                   # 쓰는 도중에 다른 작업이 읽어도 깨지지 않게
    with open(t, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
    os.replace(t, p)
    return True


def rule():
    r = load(os.path.join(ROOT, "tools", "private", "rules.json"), {}) or {}
    return r.get("solo")


def day_files():
    return sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(OUT, "2*.json")))


def rr(v, n=1):
    return None if v is None or v != v or v in (float("inf"), float("-inf")) else round(float(v), n)


# ---------------------------------------------------------------- 이유 글
def clean_why(w, where=""):
    """쓴 글을 화면에 올려도 되는 모양으로. 이상한 것은 알리고 뺀다."""
    if not isinstance(w, dict):
        return None
    k = w.get("kind")
    if k not in KINDS:
        print(f"  ! {where} 이유 종류가 목록에 없음: {k} → 기타")
        k = "기타"
    src = []
    for s in w.get("src") or []:
        if re.match(r"https?://", str(s.get("u") or "")):
            src.append({"t": str(s.get("t") or ""), "o": str(s.get("o") or ""), "d": re.sub(r"\D", "", str(s.get("d") or ""))[:8], "u": s["u"]})
        else:
            print(f"  ! {where} 링크가 http(s) 가 아님: {s}")
    if k != "원인 확인 안 됨" and not src:
        print(f"  ! {where} 출처 없는 이유 — 「원인 확인 안 됨」이거나 출처가 있어야 함")
    txt = w.get("text")
    f = w.get("fresh")
    return {"sub": str(w.get("sub") or ""), "kind": k, "line": str(w.get("line") or ""), "text": str(txt or ""),
            "fresh": f if f in FRESH else None, "first": re.sub(r"\D", "", str(w.get("first") or ""))[:8] or None, "src": src}


def merge_why(o):
    """날짜 자료 o 에 이유를 합친다. why 의 out(테마로 움직인 것으로 확인됨)은 종목 목록에서 빼서 out 으로."""
    w = load(os.path.join(WHY, o["d"] + ".json"), {}) or {}
    st, out = w.get("stocks") or {}, w.get("out") or {}
    keep, gone = [], []
    for it in o["items"] + [x["it"] for x in o.get("out") or []]:
        if it["c"] in out:
            gone.append({"why": str(out[it["c"]]), "it": it})
            continue
        it["why"] = clean_why(st[it["c"]], f"{o['d']} {it['n']}") if it["c"] in st else None
        keep.append(it)
    keep.sort(key=lambda x: x["r"])
    o["items"], o["out"] = keep, gone
    o["written"] = w.get("written") if st else None
    return o


def write_index(asof, extra=None):
    days, runs = {}, {}
    fs = day_files()
    D = {d: load(os.path.join(OUT, d + ".json")) for d in fs}
    D = {d: o for d, o in D.items() if o}
    order = sorted(D)
    pos = {d: i for i, d in enumerate(order)}
    for d in order:                                  # 며칠째 — 앞선 며칠 안에 또 잡혔으면 이어지는 흐름으로 센다
        o = D[d]
        for it in o["items"]:
            p = runs.get(it["c"])
            nth, first = (p[1] + 1, p[2]) if p and pos[d] - pos[p[0]] <= 3 else (1, d)
            it["nth"], it["first"], it["prev"] = nth, first, (p[0] if p else None)
            runs[it["c"]] = (d, nth, first)
        save(os.path.join(OUT, d + ".json"), o)
        days[d] = {"w": sum(1 for x in o["items"] if x.get("why")), "live": o.get("live") or 0,
                   "it": [[x["c"], x["n"], x["d1"], x["s"], (x["why"] or {}).get("kind"), x["nth"], (x["why"] or {}).get("line") or "", (x["why"] or {}).get("sub") or ""] for x in o["items"]]}
    now = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    save(os.path.join(OUT, "index.json"), {"v": 1, "updated": now, "asof": asof or (order[-1] if order else ""), "kinds": KINDS, "days": days})
    return days


# ---------------------------------------------------------------- 정규장 종가
KX = os.path.join(ROOT, "tools", "trade_cache", "krx")


def tv_close():
    """트레이딩뷰 한국 전 종목 — (날짜, {코드:[종가, 등락률]})"""
    import urllib.request
    q = {"symbols": {"query": {"types": []}}, "columns": ["name", "close", "change", "time"], "range": [0, 4000],
         "filter": [{"left": "type", "operation": "in_range", "right": ["stock", "dr"]}]}
    r = json.loads(urllib.request.urlopen(urllib.request.Request("https://scanner.tradingview.com/korea/scan", data=json.dumps(q).encode(),
                   headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}), timeout=30).read())
    by = {}
    for x in r.get("data") or []:
        c, cl, ch, t = x["d"]
        if cl and ch is not None and t:
            by.setdefault(dt.datetime.fromtimestamp(t, KST).strftime("%Y%m%d"), {})[c] = [cl, round(ch, 3)]
    d = max(by, key=lambda k: len(by[k]))
    return d, by[d]


def official(ds, days, codes):
    """days 의 정규장 종가를 캐시에 채운다. ds = 거래일 전체(마지막 날은 트레이딩뷰, 나머지는 네이버 일별 시세)"""
    import build_trade as BT
    last = ds[-1]
    try:
        d, m = tv_close()
        if d == last:
            save(os.path.join(KX, d + ".json"), m)
        else:
            print(f"트레이딩뷰 시세 날짜 {d} ≠ 일봉 마지막 날 {last} — 마지막 날은 네이버 종가로")
    except Exception as e:
        print("트레이딩뷰 시세 못 받음:", e)
    miss = sorted(d for d in days if d != last and not os.path.exists(os.path.join(KX, d + ".json")))
    if not miss:
        return
    back = len(ds) - ds.index(miss[0]) + 1            # 몇 거래일 앞까지
    size, pages = (10, 1) if back <= 10 else (60, -(-back // 60))
    n = lambda v: float(str(v).replace(",", ""))

    def one(c):
        rows = []
        try:
            for p in range(1, pages + 1):
                g = BT.get(f"https://m.stock.naver.com/api/stock/{c}/price?pageSize={size}&page={p}") or []
                rows += g
                if len(g) < size:
                    break
        except Exception:
            pass
        out, rows = {}, rows[::-1]
        for i in range(len(rows) - 1):
            try:
                a, b = rows[i], rows[i + 1]
                ca, base = n(a["closePrice"]), n(a["closePrice"]) - n(a["compareToPreviousClosePrice"])
                off = n(b["closePrice"]) - n(b["compareToPreviousClosePrice"])
                lo, hi = n(a["lowPrice"]), n(a["highPrice"])
                if not lo * 0.998 <= off <= hi * 1.002:   # 정규장 종가는 그날 저가~고가 안에 있다. 벗어나면 다음 날이 액면분할·권리락이다
                    off = ca
                if base > 0:
                    out[a["localTradedAt"].replace("-", "")] = [off, round((off / base - 1) * 100, 3)]
            except Exception:
                continue
        return out
    D = {d: {} for d in miss}
    with cf.ThreadPoolExecutor(4) as ex:
        for c, o in zip(codes, ex.map(one, codes)):
            for d, v in o.items():
                if d in D:
                    D[d][c] = v
    for d, m in D.items():
        if len(m) > 0.5 * len(codes):
            save(os.path.join(KX, d + ".json"), m)
    print(f"정규장 종가 {len(miss)}일 채움")


# ---------------------------------------------------------------- 고르기
def panel(codes, n):
    """→ 거래일, 코드, (고가, 저가, 종가, 거래량) — float32 표에 바로 채워 메모리를 아낀다"""
    import numpy as np
    base = [r[0] for r in (load(os.path.join(PXD, "005930.json"), {}) or {}).get("rows") or []][-n:]   # 거래일 = 삼성전자 일봉
    ix = {d: i for i, d in enumerate(base)}
    cs, col = [], []
    for c in codes:
        o = load(os.path.join(PXD, c + ".json"), None)
        rows = (o.get("rows") if isinstance(o, dict) else o) or []
        a = np.full((4, len(base)), np.nan, dtype="float32")
        k = 0
        for r in rows[-n:]:
            t = ix.get(r[0])
            if t is not None:
                a[:, t] = r[2:6]
                k += 1
        if k >= 2:
            cs.append(c)
            col.append(a)
    P = np.stack(col, axis=2)
    return base, cs, P


def pick(Q, only=None):
    """→ (날짜 목록, 코드 목록, 종가, 자료{날짜: [종목…]}). only = 다시 고를 날짜들"""
    import warnings
    import numpy as np
    import build_early as BE
    warnings.simplefilter("ignore")
    AL = (load(os.path.join(ROOT, "docs", "data", "kr", "all", "index.json"), {}) or {}).get("items") or {}
    ds, cs, P = panel(sorted(AL), 800)
    Hh, L, C, V = P
    ci = {c: i for i, c in enumerate(cs)}
    T, N = C.shape
    official(ds, set(only or ds[-Q["days"]:]) | set(ds[-Q["back"]:]), cs)
    F = np.full((T, N), np.nan)                      # 정규장 등락률
    for t in range(max(0, T - Q["days"]), T):
        for c, (cl, ch) in (load(os.path.join(KX, ds[t] + ".json"), {}) or {}).items():
            j = ci.get(c)
            if j is not None and np.isfinite(C[t, j]) and abs(cl / C[t, j] - 1) < 0.3:   # 뒤에 액면분할이 있었으면 단위가 달라 종가는 안 바꾸고 등락률만
                C[t, j] = cl
            if j is not None:
                F[t, j] = ch / 100
    halt = ~(V > 0)
    A = np.where(halt, np.nan, C * V / 1e8)
    pc = np.vstack([np.full((1, N), np.nan), C[:-1]])
    R = np.where(halt, np.nan, np.where(np.isfinite(F), F, C / pc - 1))
    mc_now = np.array([AL[c].get("mc") or np.nan for c in cs], dtype="float64")
    lastc = np.array([C[:, j][np.isfinite(C[:, j])][-1] if np.isfinite(C[:, j]).any() else np.nan for j in range(N)])
    MC = C / lastc * mc_now
    sec = np.array([AL[c].get("s") or "" for c in cs])

    groups = []                                      # (종류, 이름, 칸 번호들)
    for s in sorted(set(sec) - {"", "기타"}):
        m = np.where(sec == s)[0]
        if len(m) >= Q["g_min"]:
            groups.append(("s", s, m))
    for v in BE.themes().values():
        if any(x in v["n"] for x in Q["skip"]):
            continue
        m = np.array(sorted({ci[c] for c in v["c"] if c in ci}), dtype=int)
        if len(m) >= Q["g_min"]:
            groups.append(("t", v["n"], m))
    of = {}
    for g in groups:
        for j in g[2]:
            of.setdefault(int(j), []).append(g)

    res = {}
    days = ds[-Q["days"]:]
    for t in range(T - len(days), T):
        d = ds[t]
        if only is not None and d not in only:
            continue
        r, a, h = R[t], A[t], halt[t]
        mkt = float(np.nanmedian(r))
        base = np.nanmean(A[max(0, t - 60):t], axis=0)
        x = a / base
        hist = np.isfinite(C[:t]).sum(axis=0)
        recent_halt = halt[max(0, t - 5):t].any(axis=0)
        hi = np.nanmax(Hh[max(0, t - 250):t], axis=0)
        rng = np.where(Hh[t] > L[t], np.clip((C[t] - L[t]) / (Hh[t] - L[t]), 0, 1), 1.0)
        ex = r - mkt
        off = C[t] / hi - 1
        ok = (~h) & (~recent_halt) & (hist >= Q["hist_min"]) & (a >= Q["amt_min"]) & (MC[t] >= Q["mc_min"]) & (C[t] >= Q["px_min"]) & \
             (((r >= Q["ret_min"]) & (ex >= Q["ex_min"]) & (x >= Q["x_min"])) |
              ((MC[t] >= Q["big_mc"]) & (r >= Q["big_ret"]) & (ex >= Q["big_ret"]) & (x >= Q["big_x"]) & (a >= Q["big_amt"]))) & (rng >= Q["rng_min"])   # 큰 회사는 조금 덜 올라도 드문 일이라 따로 본다
        strong = (r >= Q["p_ret"]) & (ex >= Q["p_ret"] * 0.7) & (x >= Q["p_x"]) & (a >= Q["p_amt"])   # 같이 뛴 종목
        mshare = max(float(strong.sum()) / max(1, int(np.isfinite(r).sum())), 0.005)       # 시장 전체에서 뛴 종목 비율
        got, thrown = [], 0
        for j in np.where(ok)[0]:
            j = int(j)
            ev, together = [], None
            for kind, name, m in of.get(j, []):
                o = m[(m != j) & np.isfinite(r[m])]
                if len(o) < Q["g_min"] - 1:
                    continue
                ns, mean = int(strong[o].sum()), float(np.mean(r[o])) - mkt
                share = ns / len(o)
                e = (kind, name, len(o), ns, mean + mkt, mean)
                ev.append(e)
                if (ns >= Q["t_n"] and share >= Q["t_share"]) or (ns >= Q["t_n2"] and share >= Q["t_share2"]) or (mean >= Q["t_mean"] and ns >= 1) or \
                        (ns >= Q["t_n3"] and share >= Q["t_share3"] and share >= Q["t_lift"] * mshare):   # 넓은 묶음은 시장 전체보다 유독 많이 뛰었나로
                    together = e
                    break
            if together:
                thrown += 1
                continue
            se = next((e for e in ev if e[0] == "s"), None)
            te = max((e for e in ev if e[0] == "t"), key=lambda e: e[5], default=None)       # 그날 가장 많이 오른 관련 테마
            w = Q["w"]
            sc = w["ex"] * min(ex[j] / Q["ex_full"], 1) + w["x"] * min(np.log(x[j]) / np.log(Q["x_full"]), 1) + \
                w["amt"] * min(max(np.log10(a[j] / Q["amt_min"]), 0) / 1.5, 1) + w["hi"] * (1 if off[j] >= 0 else max(0, 1 + off[j] / Q["hi_near"])) + w["rng"] * rng[j]
            k = lambda e: None if e is None else {"n": SEC.get(e[1], e[1]), "k": e[2], "up": e[3], "avg": rr(e[4] * 100)}
            c = cs[j]
            got.append((float(sc), j, {"c": c, "n": AL[c]["n"], "m": AL[c].get("m"), "s": SEC.get(sec[j], sec[j]) or "업종 없음", "px": rr(C[t, j], 0), "d1": rr(r[j] * 100, 2),
                                    "amt": rr(a[j], 0), "x": rr(x[j]), "mc": rr(MC[t, j], 0), "off": rr(off[j] * 100), "nh": 1 if C[t, j] >= hi[j] and hist[j] >= 200 else 0,
                                    "ps": k(se), "pt": k(te)}))
        cnt = {}                                     # 뽑힌 종목끼리 한 업종·테마에 몰렸으면 그것도 테마로 움직인 것
        for _, j, _it in got:
            for g in of.get(j, []):
                cnt[g[:2]] = cnt.get(g[:2], 0) + 1
        full = [z for z in got if not any(cnt[g[:2]] >= Q["t_pick"] for g in of.get(z[1], []))]
        thrown += len(got) - len(full)
        got = sorted(full, key=lambda z: -z[0])
        res[d] = {"mkt": rr(mkt * 100, 2), "thrown": thrown, "items": [dict(it, r=i + 1) for i, (_, _j, it) in enumerate(got[:Q["max"]])], "n_all": len(got)}
    return ds, cs, C, R, res


def after(o, ds, ci, C, R):
    """그 뒤 수익률(1일·5일·20일·지금)과 3년 주간 종가. 고르는 데는 쓰지 않는다"""
    import numpy as np
    if o["d"] not in ds:
        return {}
    now = {}
    t, T = ds.index(o["d"]), len(ds)
    if o.get("fin"):                                 # 한 달이 지난 날은 주가까지 다 굳어 있다(파일이 더 안 바뀜)
        wk = None
    else:
        end = min(T - 1, t + 20)
        wk = [i for i in range(max(0, t - 740), end + 1) if i in (t, end) or i == T - 1 or dt.datetime.strptime(ds[i], "%Y%m%d").isocalendar()[1] != dt.datetime.strptime(ds[i + 1], "%Y%m%d").isocalendar()[1]]
        o["wk"], o["wi"] = [int(ds[i]) for i in wk], wk.index(t)
    for it in o["items"] + [x["it"] for x in o.get("out") or []]:
        j = ci.get(it["c"])
        if j is None:
            continue
        f = lambda n: rr((np.nanprod(1 + R[t + 1:t + n + 1, j]) - 1) * 100) if t + n < T else None   # 날마다의 등락률을 곱한다
        it["aft"] = [f(1), f(5), f(20)]
        if t < T - 1:
            now[it["c"]] = f(T - 1 - t)
        if wk is not None:
            it["p"] = [rr(C[i, j], 0) for i in wk]
    if t + 20 < T:
        o["fin"] = 1
    return now


def build(all_=False):
    t0, Q = time.time(), rule()
    if not Q:
        print("solo 규칙(tools/private/rules.json 의 solo 칸)이 없는 PC — 새로 고르지 않고 이유 글만 합칩니다")
        return merge()
    have = {} if all_ else {d: load(os.path.join(OUT, d + ".json")) for d in day_files()}
    have = {d: o for d, o in have.items() if o}
    probe = load(os.path.join(PXD, "005930.json"), {}) or {}
    ds0 = [r[0] for r in probe.get("rows") or []][-Q["days"]:]
    if not ds0:
        print("일봉 캐시가 없습니다(build_kr_all 먼저) — 이유 글만 합칩니다")
        return merge()
    redo = {d for d in ds0 if d not in have} | set(ds0[-Q["freeze"]:])
    ds, cs, C, R, res = pick(Q, redo)
    ci = {c: i for i, c in enumerate(cs)}
    now = dt.datetime.now(KST)
    for d, x in res.items():
        live = 1 if d == now.strftime("%Y%m%d") and now.strftime("%H%M") < "1535" else 0
        have[d] = {"d": d, "live": live, **x}
    NOW = {}                                         # 「지금까지」 수익률은 날마다 바뀌므로 파일 하나에만(지난 날 파일이 매일 다시 쓰이지 않게)
    for d in sorted(have):
        o = have[d]
        NOW[d] = after(o, ds, ci, C, R)
        save(os.path.join(OUT, d + ".json"), merge_why(o))
    save(os.path.join(OUT, "now.json"), {"asof": ds[-1], "r": NOW})
    days = write_index(ds[-1])
    n = [len(v["it"]) for v in days.values()]
    print(f"개별 종목: {len(days)}일 · 하루 평균 {sum(n) / max(1, len(n)):.1f}개(최소 {min(n)} 최대 {max(n)}) · 새로 고른 날 {len(res)} · {ds[-1]} {[x[1] for x in days[ds[-1]]['it']]} · {time.time() - t0:.0f}초")


def merge():
    for d in day_files():
        o = load(os.path.join(OUT, d + ".json"))
        if o:
            save(os.path.join(OUT, d + ".json"), merge_why(o))
    old = load(os.path.join(OUT, "index.json"), {}) or {}
    days = write_index(old.get("asof"))
    print(f"이유 합침: {len(days)}일 · 이유 있는 종목 {sum(v['w'] for v in days.values())}")


# ---------------------------------------------------------------- 이유 찾기 재료
def todo(n=10):
    for d in day_files()[::-1][:n]:
        o = load(os.path.join(OUT, d + ".json"))
        left = [f"{x['n']}({x['c']})" for x in o["items"] if not x.get("why")]
        print(d, "장중 집계" if o.get("live") else "", f"{len(o['items'])}개 중 이유 없음 {len(left)}:", ", ".join(left) or "없음")


def brief(day, codes=None):
    import html
    import build_trade as BT
    o = load(os.path.join(OUT, day + ".json"))
    if not o:
        print("그날 자료가 없습니다"); return
    d0 = dt.datetime.strptime(day, "%Y%m%d")
    lo, hi = (d0 - dt.timedelta(days=4)).strftime("%Y%m%d"), (d0 + dt.timedelta(days=2)).strftime("%Y%m%d")

    def one(it):
        c, L = it["c"], []
        for pg in range(1, 13):
            try:
                g = BT.get(f"https://m.stock.naver.com/api/news/stock/{c}?pageSize=50&page={pg}")
            except Exception:
                break
            its = [y for z in g or [] for y in z.get("items", [])]
            if not its:
                break
            L += [y for y in its if lo <= y["datetime"][:8] <= hi]
            if min(y["datetime"] for y in its)[:8] < lo:
                break
        try:
            dis = [y for y in BT.get(f"https://m.stock.naver.com/api/stock/{c}/disclosure?pageSize=60&page=1") or [] if (d0 - dt.timedelta(days=12)).strftime("%Y-%m-%d") <= y["datetime"][:10] <= (d0 + dt.timedelta(days=1)).strftime("%Y-%m-%d")]
        except Exception:
            dis = []
        return L, dis
    its = [it for it in o["items"] if (not codes and not it.get("why")) or (codes and it["c"] in codes)]
    with cf.ThreadPoolExecutor(3) as ex:
        R = list(ex.map(one, its))
    un = lambda s: re.sub(r"\s+", " ", html.unescape(s or ""))

    def body(y, name):                               # 기사 본문에서 회사 이름이 나오는 대목
        try:
            h = BT.get(f"https://n.news.naver.com/mnews/article/{y['officeId']}/{y['articleId']}", raw=True).decode("utf-8", "replace")
        except Exception:
            return ""
        m = re.search(r'<article[^>]*id="dic_area"[^>]*>(.*?)</article>', h, re.S)
        t = un(re.sub(r"<[^>]+>", " ", re.sub(r"<(em|script|style)[^>]*>.*?</\1>", " ", m.group(1), flags=re.S))) if m else ""
        i = t.lower().find(name)
        return t[max(0, i - 60):max(0, i - 60) + 420] if i >= 0 else ""
    for it, (nw, dis) in zip(its, R):
        print(f"\n## {it['n']} {it['c']} · {it['s']} · {it['d1']:+}% · {it['amt']:.0f}억({it['x']}배) · 시총 {it['mc']:.0f}억 · {it['nth']}번째" + (" · 신고가" if it["nh"] else "") +
              f" · 업종 {it['ps'] and it['ps']['avg']}% 같이 뛴 {it['ps'] and it['ps']['up']} · 테마 {it['pt'] and (it['pt']['n'], it['pt']['up'])}")
        for y in dis[:8]:
            print(f"  공시 {y['datetime'][5:16]} {y['title']}")
        name = it["n"].lower()                       # 제목·앞글에 회사 이름이 있는 기사를 위로, 그날에 가까운 것부터
        nw.sort(key=lambda y: (name not in un(y.get("titleFull") or y["title"]).lower(), y["datetime"][:8] != day, name not in un(y.get("body")).lower(), y["datetime"]))
        seen, k, full = set(), 0, 0
        for y in nw:
            t = un(y.get("titleFull") or y["title"])
            key = re.sub(r"\W", "", t)[:14]
            if key in seen or (name not in t.lower() and name not in un(y.get("body")).lower() and y["officeId"] == "081"):   # 이름 없는 자동 시황 기사는 뺀다
                continue
            seen.add(key)
            k += 1
            if k > (6 if name in t.lower() else 4):
                break
            b = body(y, name) if full < 2 and name in t.lower() else ""
            full += 1 if b else 0
            print(f"  {y['datetime'][4:8]} {y['datetime'][8:12]} [{y['officeName']}] {t} — {b or un(y.get('body'))[:90]} <{y['officeId']}/{y['articleId']}>")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if a and a[0] == "merge":
        merge()
    elif a and a[0] == "todo":
        todo(int(a[1]) if len(a) > 1 else 10)
    elif a and a[0] == "brief":
        brief(a[1], a[2].split(",") if len(a) > 2 else None)
    else:
        build("--all" in sys.argv)
