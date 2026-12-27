# -*- coding: utf-8 -*-
"""전 종목 실적 스크리닝(#jpx) — 2026-11-24 사용자. 일본 전 상장사에 1단계 기준을 돌린다.

  대상  2026-12-24 사용자: 주요 1,760곳(sectors.json) → 전 상장사. 주요 밖 회사의 이름(영문)·시총은 TradingView 스캐너 한 번으로 받는다
        (tools/tv_jp.json, 하루 한 번). 거기 없는 회사 = 상장 폐지·도쿄 프로마켓(개인이 못 삼) → 대상 아님.
  자료  결산단신 XBRL(build_xlsx.collect 와 같은 자료 · tools/xbrl_cache). 회사마다 최근 결산단신 4개면
        이번 분기·직전 2개 분기와 각 전년 같은 분기(비교 칸)까지 나온다.
  기준  발송(하나라도) ① 매출 +20%↑ & 영업이익 전년 이상 ② 영업이익 +30%↑ & 매출 +5%↑
        ③ 영업이익 +10~30% & 증가율이 직전 분기보다 20%p↑ ④ 매출 +10%↑ & 흑자 전환(전년 같은 분기 적자, 또는 직전 2개 분기 연속 적자)
        ⑤ 수주잔고 가속 — 설명회 자료 숫자라 아직 자동 판정 안 함
        제외 ⓐ 매출·영업이익 증가율 둘 다 직전 분기보다 낮아짐 ⓑ 매출 2개 분기 연속 전 분기보다 감소 ⓒ GPM 20% 미만 ⓓ 분기 영업이익 1억 엔 미만
        예외 SW(정보·통신업)는 분기 매출 5억 엔 이상이면 ⓓ 안 봄
        제외 섹터 은행·증권·보험·기타 금융 · 의약품 · 철강 · 펄프·종이 · 목재 · 화학(반도체 소재·생활용품·화장품은 남김)
  겹침  docs/data/jp/px/q3.json(일본 스크리닝 3Q26 판)에 있던 회사는 prev 로 표시.
  결과  docs/data/jp/jx.json

  python tools/build_jx.py                 새 결산단신이 들어온 회사·아직 없는 회사만(매일)
  python tools/build_jx.py --all [--n 4]   전부 다시
  python tools/build_jx.py 7203 6758       몇 곳만
  python tools/build_jx.py --fill          주요 밖에서 아직 판정 안 한 회사만 따로(_jx_fill.json 에 쌓음, 이어 하기 됨 — 오래 걸려 매일 작업과 나눔)
  python tools/build_jx.py --merge         --fill 결과를 jx.json 에 합침
"""
import json
import os
import re
import sys
import threading
import time
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_xlsx as bx  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = os.path.join(ROOT, "docs", "data", "jp")
OUT = os.path.join(J, "jx.json")
KST = timezone(timedelta(hours=9))
NF = 5
EXSEC = {"銀行業": "금융", "証券、商品先物取引業": "금융", "保険業": "금융", "その他金融業": "금융", "医薬品": "의약품",
         "鉄鋼": "철강", "パルプ・紙": "펄프·종이"}
CHEM_KEEP = {"반도체", "화장품·퍼스널케어", "생활·홈"}
LOCK = threading.Lock()
TV, FILL = os.path.join(ROOT, "tools", "tv_jp.json"), os.path.join(ROOT, "tools", "xbrl_cache", "_jx_fill.json")
IND_KO = {"情報・通信業": "정보·통신", "サービス業": "서비스", "小売業": "소매", "卸売業": "도매", "電気機器": "전기기기", "機械": "기계", "化学": "화학", "不動産業": "부동산",
          "建設業": "건설", "食料品": "식품", "その他製品": "기타 제품", "金属製品": "금속제품", "輸送用機器": "수송기기", "医薬品": "의약품", "銀行業": "은행", "陸運業": "육운",
          "精密機器": "정밀기기", "ガラス・土石製品": "유리·토석", "繊維製品": "섬유", "その他金融業": "기타 금융", "証券、商品先物取引業": "증권", "鉄鋼": "철강", "非鉄金属": "비철금속",
          "倉庫・運輸関連業": "창고·운수", "電気・ガス業": "전기·가스", "パルプ・紙": "펄프·종이", "ゴム製品": "고무", "保険業": "보험", "水産・農林業": "수산·농림", "海運業": "해운",
          "石油・石炭製品": "석유·석탄", "空運業": "항공", "鉱業": "광업"}
KEEP_CHEM = re.compile("半導体|化粧品|日用品|トイレタリー|洗剤|スキンケア")

if os.environ.get("XBRL_CACHE"):          # 메인 폴더의 결산단신 보관함을 같이 씀(worktree 에서 돌릴 때)
    bx.CACHE = os.environ["XBRL_CACHE"]
_files = bx.filings


def load(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def cq_of(fy, end_m, q):
    """결산기(fy년 end_m월 끝) q분기 → 그 분기가 끝난 달의 달력 분기 '3Q26'."""
    m, y = end_m - 3 * (4 - q), fy
    while m <= 0:
        m, y = m + 12, y - 1
    return f"{(m - 1) // 3 + 1}Q{y % 100:02d}"


def g(a, b):
    return None if a is None or b is None or b <= 0 else (a / b - 1) * 100


def facts(code):
    bx.filings = lambda c: _files(c)[:NF]
    data, used, fsm = bx.collect(code)
    if not used:
        return None
    if "数値データ" in used[0]["title"]:   # 숫자 파일만 나중에 덧붙인 공시 — 발표일·원문은 먼저 나온 결산단신 것으로(2026-12-27 IBIS)
        per = lambda x: re.findall(r"\d{4}年\s*\d{1,2}月期(?:\s*第\s*\d\s*四半期)?", unicodedata.normalize("NFKC", x["title"]))[:1]
        used = [x for x in _files(code) if "数値データ" not in x["title"] and per(x) == per(used[0])][:1] + used
    PL = data["PL"]
    rev, op = bx.pick(PL, bx.PLMAP["revenue"]), bx.pick(PL, bx.PLMAP["op"])
    if not rev:   # 회사 고유 매출 요소(도요타 co:TotalNetRevenuesIFRS 등) — 이름에 Revenue·Sales 가 든 멤버 없는 줄, Total 먼저
        loc = [bx.local(PL["seen"][k]["name"]) for k in PL["rows"] if not PL["seen"][k]["mem"]]
        cand = [n for n in loc if re.search(r"(Revenue|NetSales|Sales)", n) and not re.search(r"Cost|Expense|Gross|Profit|Loss|Margin", n)]
        cand.sort(key=lambda n: (not n.startswith("Total"), loc.index(n)))
        rev = bx.pick(PL, cand[:1]) if cand else {}
    if not op:    # 영업이익 요소가 회사 고유인 경우(히타치 등) — OperatingProfit/OperatingIncome 이 든 줄
        loc = [bx.local(PL["seen"][k]["name"]) for k in PL["rows"] if not PL["seen"][k]["mem"]]
        cand = [n for n in loc if re.search(r"Operating(Profit|Income)", n) and not re.search(r"NonOperating|Other|Margin|Ratio", n)]
        op = bx.pick(PL, cand[:1]) if cand else {}
    gp = bx.pick(PL, bx.PLMAP["gp"])
    if not rev or not op:
        return {"d": used[0]["date"], "doc": used[0]["doc"], "t": used[0]["title"], "err": "영업이익 줄 없음(IFRS 영업이익 미공시)" if rev else "매출 줄을 못 찾음"}
    end_m = (fsm - 2) % 12 + 1 if fsm else 3
    t = unicodedata.normalize("NFKC", used[0]["title"])
    mt = re.search(r"(\d{4})年\s*(\d{1,2})月期", t)
    last = max(rev)
    if mt:
        end_m = int(mt.group(2))   # 결산월은 제목(「2027年3月期」)이 가장 확실
        mq = re.search(r"第\s*(\d)\s*四半期", t)
        tq = int(mq.group(1)) if mq else 2 if "中間" in t else 4
        # 결산단신의 통기 예상(予想)이 4Q 누계로 잡혀 max() 가 미래 분기를 고르는 일 막기(2026-11-24 시마무라)
        if (int(mt.group(1)), tq) in rev:
            last = (int(mt.group(1)), tq)
    seq = bx.qseq(last, 7)[::-1]          # 이번 분기부터 과거로 7개
    S = [bx.standalone(rev, *k) for k in seq]
    O = [bx.standalone(op, *k) for k in seq]
    G = [bx.standalone(gp, *k) if gp else None for k in seq]
    m = lambda v: None if v is None else round(v / 1e6)   # 백만엔
    cum = 0
    if S[0] is None and rev.get(last) is not None and rev.get((last[0] - 1, last[1])) is not None and op.get(last) is not None and op.get((last[0] - 1, last[1])) is not None:
        # 직전 분기 결산단신이 없어(1Q 단신 안 내는 회사) 단독 분기를 못 만들면 누계끼리 YoY(2026-11-24 도에이애니메이션)
        py = (last[0] - 1, last[1])
        S, O = [rev[last], None, None, None, rev[py], None, None], [op[last], None, None, None, op[py], None, None]
        G = [gp.get(last) if gp else None, None, None, None, None, None, None]
        cum = 1
    return {"cum": cum, "d": used[0]["date"], "doc": used[0]["doc"], "t": used[0]["title"], "fy": last[0], "q": last[1], "em": end_m,
            "S": [m(x) for x in S], "O": [m(x) for x in O], "G": [m(x) for x in G]}


def judge(f, info, ind):
    """f = facts() → 판정. S/O/G[0]=이번 분기, [1]=직전, [2]=그 전, [4]=전년 같은 분기, [5]=직전 분기의 전년."""
    S, O, G = f["S"], f["O"], f["G"]
    r = {}
    if S[0] is None or O[0] is None:
        return {"st": "nodata", "why": "이번 분기 단독 숫자를 못 구함"}
    gs, go = g(S[0], S[4]), g(O[0], O[4])
    gs1, go1 = g(S[1], S[5]), g(O[1], O[5])
    r.update({"gs": rnd(gs), "go": rnd(go), "gs1": rnd(gs1), "go1": rnd(go1),
              "gpm": rnd(G[0] / S[0] * 100) if G[0] is not None and S[0] else None})
    hit = []
    if gs is not None and gs >= 20 and O[4] is not None and O[0] >= O[4]:
        hit.append(1)
    if go is not None and go >= 30 and gs is not None and gs >= 5:
        hit.append(2)
    if go is not None and 10 <= go < 30 and go1 is not None and go - go1 >= 20:
        hit.append(3)
    if gs is not None and gs >= 10 and O[0] > 0 and ((O[4] is not None and O[4] < 0) or (O[1] is not None and O[2] is not None and O[1] < 0 and O[2] < 0)):
        hit.append(4)
    drop = []
    if gs is not None and gs1 is not None and gs < gs1 and (go is None or go1 is None or go < go1) and not (go is None and go1 is None):
        drop.append("a")
    if None not in (S[0], S[1], S[2]) and S[0] < S[1] < S[2]:
        drop.append("b")
    if r["gpm"] is not None and r["gpm"] < 20:
        drop.append("c")
    sw = ind == "情報・通信業"
    if O[0] < 100 and not (sw and S[0] >= 500):
        drop.append("d")
    r["hit"], r["drop"] = hit, drop
    r["st"] = "pass" if hit and not drop else "drop" if hit else "none"
    return r


def rnd(v):
    return None if v is None else round(v, 1)


def tv_ex(sc, d2):
    """거래소 업종표에 없는 회사(새 상장·지방 거래소)의 제외 섹터 — TradingView 분류로"""
    if sc == "Finance" and not d2.startswith("Real Estate"):
        return "금융"
    return next((k for w, k in (("Pharmaceutical", "의약품"), ("Biotechnology", "의약품"), ("Steel", "철강"), ("Pulp", "펄프·종이"), ("Forest", "목재"), ("Chemicals", "화학")) if d2.startswith(w)), None)


def tv():
    """TradingView 스캐너 → {코드: [영문 이름, 시총(억 엔)]}. 하루 한 번만 받고, 못 받으면 저장해 둔 것"""
    d, today = load(TV, {}) or {}, datetime.now(KST).strftime("%Y-%m-%d")
    if d.get("day") == today:
        return d["items"]
    q = {"columns": ["name", "description", "market_cap_basic", "sector", "industry", "typespecs"], "range": [0, 6000], "markets": ["japan"], "options": {"lang": "en"},
         "filter": [{"left": "exchange", "operation": "in_range", "right": ["TSE", "NAG", "SAPSE", "FSE"]}, {"left": "type", "operation": "equal", "right": "stock"}]}
    try:
        rq = urllib.request.Request("https://scanner.tradingview.com/japan/scan", data=json.dumps(q).encode(), headers={"User-Agent": "Mozilla/5.0"})
        rows = [x["d"] for x in json.loads(urllib.request.urlopen(rq, timeout=40).read())["data"]]
        it = {}
        for c, n, m, sc, d2, ts in rows:
            if "reit" in (ts or []) or re.search(r"\bREIT\b|Investment Corp", n, re.I):      # 리츠는 회사가 아니다
                continue
            n = re.sub(r"[,.]? *\b(CO|COMPANY|LTD|LIMITED|INC|INCORPORATED|CORPORATION|CORP|K\.?K)\b\.?", "", n, flags=re.I).strip(" ,.&")
            if re.fullmatch(r"[0-9A-Z]{4}", c) and n:
                it[c] = [n, round(m / 1e8, 1) if m else None, tv_ex(sc or "", d2 or "")]
        if len(it) < 3000:
            raise ValueError(f"{len(it)}곳뿐")
        json.dump({"day": today, "items": it}, open(TV, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        return it
    except Exception as e:
        print("상장사 명단 못 받음 — 저장해 둔 것 사용", type(e).__name__, e)
        return d.get("items", {})


def universe(sec, ind):
    """전 상장사 {코드: {n, s, mc, cat}} — 주요 회사는 sectors.json 그대로, 나머지는 영문 이름 + 거래소 업종"""
    U = dict(sec)
    for c, (n, m, e) in tv().items():
        if c not in U:
            U[c] = {"n": n, "s": IND_KO.get(ind.get(c)), "mc": m, "x": 1, "ex": None if c in ind else e}
    return U


def recent(U, days=8):
    """최근 8일 TDnet 목록에서 결산단신을 낸 회사 {코드: 날짜} — 카부탄 발표일(ann.json)은 전 상장사를 다 담지 않는다"""
    out = {}
    for k in range(days):
        ymd = (datetime.now(KST).date() - timedelta(days=k)).strftime("%Y%m%d")
        for c, f in bx.day_all(ymd, keep=k >= 2):
            if c in U and "決算短信" in f["title"] and "訂正" not in f["title"] and f["xbrl"]:
                out.setdefault(c, f["date"])
    return out


def chem_ok(code):
    """주요 밖 화학 회사 — 사업 설명에 반도체 소재·화장품·생활용품이 있으면 남긴다"""
    o = load(os.path.join(J, "small", "co", code + ".json"), {}) or {}
    t = (o.get("about_ja") or "") + " ".join(o.get("th_ja") or [])
    if not t:
        h = (bx.get(f"https://kabutan.jp/stock/?code={code}") or b"").decode("utf-8", "replace")
        m = re.search(r"概要</th>\s*<td>(.*?)</td>", h, re.S)
        t = m.group(1) if m else ""
    return bool(KEEP_CHEM.search(t))


def excluded(code, info, ind):
    ex = info.get("ex") or exsec(info, ind)
    return None if ex == "화학" and info.get("x") and chem_ok(code) else ex


def exsec(info, ind):
    if ind in EXSEC:
        return EXSEC[ind]
    if ind == "化学" and info.get("s") not in CHEM_KEEP:
        return "화학"
    if "목재" in (info.get("cat") or "") or "목재" in (info.get("n") or ""):
        return "목재"
    return None


def one(code, info, ind):
    try:
        f = facts(code)
    except SystemExit:
        f = None
    except Exception as e:
        return {"st": "nodata", "why": f"읽기 실패 {type(e).__name__}"}
    if not f:
        return {"st": "nodata", "why": "결산단신 XBRL 없음"}
    base = {"d": f["d"], "pdf": bx.PDF.format(code=code, doc=f["doc"]), "t": f["t"]}
    if f.get("err"):
        return dict(base, st="nodata", why=f["err"])
    base.update({"cq": cq_of(f["fy"], f["em"], f["q"]), "fq": f"{f['fy']}/{f['em']} {f['q']}Q",
                 "s0": f["S"][0], "o0": f["O"][0], "S": f["S"][:6], "O": f["O"][:6]})
    base.update(judge(f, info, ind))
    if f.get("cum"):
        base["cum"] = 1
    return base


def main(argv):
    sec = load(os.path.join(J, "sectors.json"), {}).get("items", {})
    ind = load(os.path.join(ROOT, "tools", "jpx_ind.json"), {}).get("items", {})
    q3 = set(load(os.path.join(J, "px", "q3.json"), {}).get("items", {}))
    ann = load(os.path.join(J, "ann.json"), {}).get("items", {})
    U = universe(sec, ind)
    items = (load(OUT, {}) or {}).get("items", {})
    put = lambda: save(items, U, ind, q3)
    codes = [a for a in argv if re.fullmatch(r"[0-9A-Z]{4}", a)]
    if "--merge" in argv:
        f = load(FILL, {}) or {}
        for c, r in f.items():
            if c not in items or (r.get("d") or "") > (items[c].get("d") or ""):
                items[c] = r
        put()
        return print(f"합침 {len(f)}곳 → 전체 {len(items)}곳")
    if "--fill" in argv:
        done_ = items
        items = load(FILL, {}) or {}
        codes = [c for c in U if c not in done_ and c not in items]

        def put():
            json.dump(items, open(FILL + ".part", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            os.replace(FILL + ".part", FILL)
    elif not codes:
        if "--all" in argv:
            codes = list(U)
        else:   # 주요 회사 가운데 아직 없는 곳 + 새 결산단신을 낸 회사(TDnet 8일 목록·카부탄 발표일)
            new = recent(U)
            codes = [c for c in U if (c in sec and (c not in items or items[c].get("st") == "nodata"))
                     or max(new.get(c, ""), ((ann.get(c) or {}).get("ld") or "") if c in items else "") > (items.get(c, {}).get("d") or "") and items.get(c, {}).get("st") != "exsec"]
    print(f"대상 {len(codes)}곳 / 전체 {len(U)}곳", flush=True)
    done, t0 = [0], time.time()

    def work(c):
        info, i = U.get(c, {}), ind.get(c, "")
        ex = excluded(c, info, i)
        r = {"st": "exsec", "why": ex} if ex else one(c, info, i)
        with LOCK:
            items[c] = r
            done[0] += 1
            if done[0] % 50 == 0:
                print(f"  {done[0]}/{len(codes)} · {(time.time() - t0) / 60:.0f}분", flush=True)
                put()
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(work, codes))
    put()


def save(items, U, ind, q3):
    for c, r in items.items():
        info = U.get(c, {})
        r.update({"n": info.get("n") or r.get("n"), "s": info.get("s") or r.get("s"), "ind": ind.get(c), "mc": info.get("mc") or r.get("mc")})
        r["prev"] = 1 if c in q3 else 0
    items = {c: items[c] for c in U if c in items}
    n = {}
    for r in items.values():
        n[r["st"]] = n.get(r["st"], 0) + 1
    tmp = OUT + ".part"
    json.dump({"updated": datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "n_universe": len(items), "count": n,
               "prev_label": "3Q26", "items": items}, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, OUT)


if __name__ == "__main__":
    main(sys.argv[1:])
