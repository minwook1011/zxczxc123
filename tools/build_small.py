# -*- coding: utf-8 -*-
"""일본 스몰캡 스크리닝(#jpsm) — 2026-12-04 사용자. 일본 상장사 전부(JPX 33업종 3,9xx곳) 중 PER 15배 미만 · 시총 1,000억 엔 미만.

  목적  턴어라운드 기업 찾기 → 나중엔 지표가 튈 때 살 수 있게(선행지표 연결)
  원천  카부탄 결산 페이지(kabutan.jp/stock/finance) 한 장에서 시총·PER(회사 예상 기준)·「3ヵ月決算【実績】」 8개 분기
        (매출·영업이익·순이익, 백만엔) + 「成長性」 표의 옛 분기 매출(무료 칸)을 받는다.
        영업이익 YoY 는 8개 분기 안에서만 계산(그보다 옛 분기 영업이익은 카부탄 유료라 비움).
        주가 = 야후 일봉(조건 통과 종목만, 2년 반 — 120일선 계산 여유).
  캐시  tools/small_cache/kb/<코드>.json(카부탄, 7일 지나면 다시) · tools/small_cache/px/<코드>.json(주가) — 깃 제외
  결과  docs/data/jp/small/index.json  {updated, n_universe, n_read, n_pass, items: {코드: {n, s, mc, per, ytd, py, q: [[분기, 매출, 매출YoY, 영업이익, OPM, 영업이익YoY, 흑전·적전·적지] ×6], tb, ld}}}
        docs/data/jp/small/<코드>.json  {d0, c: [종가…]}  — 카드 차트(사이트가 10·20·60·120일선을 계산)
        docs/data/jp/small/co/<코드>.json — 기업 창 상세(build_small_co.py: 8개 분기·연간·개요·테마·1년 주가)

  python tools/build_small.py            카부탄 7일 지난 것만 다시 + 주가 갱신
  python tools/build_small.py --all      카부탄 전부 다시
  python tools/build_small.py --px       카부탄은 안 받고 주가·시총·PER 만 최신 종가로(매일 돌리기용, 2026-12-22)
  python tools/build_small.py --limit 50 시험용

  시총·PER(2026-12-22)  카부탄 값을 받은 날(b.d)의 시총·PER(b.mc·b.per)은 그대로 적어 두고, 화면 값은 마지막 종가로 다시 셈(tools/jp_val.py)
        mc = 주식 수(sh, 자기주식 뺌) × 종가 · per = b.per × 종가 ÷ b.d 종가. 기준일은 회사마다 pd, 전체는 맨 위 asof. 실적을 받은 때는 fin_updated
        다시 셈한 값이 조건(PER 15배 미만·시총 1,000억 엔 미만)을 벗어나거나 거래가 끊긴 회사는 items 에서 out_items 로 옮기고, 다시 들어오면 되돌린다
"""
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jp_val as jv  # noqa: E402
from build_pxall import KST, ROOT, get, sane, split_mixed, yahoo  # noqa: E402

TOOLS = os.path.join(ROOT, "tools")
KB = os.path.join(TOOLS, "small_cache", "kb")
PX = os.path.join(TOOLS, "small_cache", "px")
OUT = os.path.join(ROOT, "docs", "data", "jp", "small")
JPX = os.path.join(TOOLS, "jpx_ind.json")
SEC = os.path.join(ROOT, "docs", "data", "jp", "sectors.json")
PER_MAX, MC_MAX = 15.0, 1000.0   # 배, 억엔
J33K = {"水産・農林業": "수산·농림", "鉱業": "광업", "建設業": "건설", "食料品": "식품", "繊維製品": "섬유", "パルプ・紙": "펄프·종이",
        "化学": "화학", "医薬品": "의약품", "石油・石炭製品": "석유·석탄", "ゴム製品": "고무", "ガラス・土石製品": "유리·토석",
        "鉄鋼": "철강", "非鉄金属": "비철금속", "金属製品": "금속제품", "機械": "기계", "電気機器": "전기기기", "輸送用機器": "수송기기",
        "精密機器": "정밀기기", "その他製品": "기타 제품", "電気・ガス業": "전기·가스", "陸運業": "육운", "海運業": "해운", "空運業": "항공",
        "倉庫・運輸関連業": "창고·운수", "情報・通信業": "정보·통신", "卸売業": "도매", "小売業": "소매", "銀行業": "은행",
        "証券、商品先物取引業": "증권", "保険業": "보험", "その他金融業": "기타 금융", "不動産業": "부동산", "サービス業": "서비스"}
NUM = r"(－|-?[\d,]+(?:\.\d+)?)"
ROW8 = re.compile(r"(\d\d\.\d\d-\d\d)\s+" + r"\s+".join([NUM] * 6) + r"\s+(\d\d/\d\d/\d\d)")
LOCK = threading.Lock()


def num(x):
    return None if x in ("－", "-", "") else float(x.replace(",", ""))


def parse(code, h):
    """카부탄 결산 페이지 → {n, mc, per, q8: [[분기, 매출, 영업이익, 순이익, 발표일]], rev: {분기: 매출}}  (백만엔)"""
    if not h or "3ヵ月決算" not in h:
        return None
    m = re.search(r"<title>([^（【<]*)", h)
    name = re.split(r"[【〔\[（(｜|]", m.group(1))[0].strip() if m else ""   # 제목 꼬리(【코드】の業績…)가 붙는 경우 잘라냄
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h.replace("&nbsp;", " ")))
    m = re.search(r"PER PBR 利回り 信用倍率 (\S+)", t)
    per = None
    if m:
        try:
            per = float(m.group(1).replace(",", "").replace("倍", ""))
        except ValueError:
            per = None
    mc = None
    m = re.search(r"時価総額 (?:([\d,.]+) 兆 )?([\d,]+)? ?億円", t)
    if m and (m.group(1) or m.group(2)):
        mc = (float(m.group(1).replace(",", "")) * 10000 if m.group(1) else 0) + (float(m.group(2).replace(",", "")) if m.group(2) else 0)
    i = t.find("3ヵ月決算【実績】")
    j = t.find("前年同期比", i)
    q8 = []
    for g in ROW8.finditer(t[i:j if j > 0 else i + 6000]):
        g = g.groups()
        q8.append([g[0], num(g[1]), num(g[2]), num(g[4]), "20" + g[7].replace("/", "-")])
    rev = {}
    k = t.find("決算期 売上高 前年 同期比", j if j > 0 else i)
    e = t.find("3ヵ月決算過去最高", k)
    if k > 0:
        for g in re.finditer(r"(\d\d\.\d\d-\d\d) " + NUM + r" ", t[k:e if e > 0 else k + 8000]):
            v = num(g.group(2))
            if v is not None:
                rev[g.group(1)] = v
    for r in q8:
        if r[1] is not None:
            rev[r[0]] = r[1]
    return {"n": name, "mc": mc, "per": per, "q8": q8[-8:], "rev": rev, "at": datetime.now(KST).strftime("%Y-%m-%d")}


def load(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def kabutan(code, force):
    p = os.path.join(KB, f"{code}.json")
    old = load(p)
    if old and not force and old.get("at") and (datetime.now() - datetime.strptime(old["at"], "%Y-%m-%d")).days < 7:
        return old
    r = parse(code, get(f"https://kabutan.jp/stock/finance?code={code}", timeout=20))
    time.sleep(0.25)
    if r is None:
        return old
    json.dump(r, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return r


def prev_year(p):   # "26.07-09" → "25.07-09"
    return f"{int(p[:2]) - 1:02d}{p[2:]}"


def yoy(a, b):
    if a is None or b is None or b == 0:
        return None
    if b < 0:   # 적자였던 분기 대비는 비율 대신 흑자 전환·적자 축소로 사이트가 표시
        return None
    return round((a / b - 1) * 100, 1)


def quarters(k):
    q8 = k.get("q8") or []
    ops = {r[0]: r[2] for r in q8}
    rev = k.get("rev") or {}
    out = []
    for r in q8[-6:]:
        p, s, o = r[0], r[1], r[2]
        py = prev_year(p)
        po = ops.get(py)
        st = ""
        if o is not None and po is not None:
            st = "흑전" if po <= 0 < o else "적전" if o <= 0 < po else "적지" if o <= 0 and po <= 0 else ""
        out.append([p, s, yoy(s, rev.get(py)), o, round(o / s * 100, 1) if s and o is not None else None, yoy(o, po), st])
    return out


def px(code):
    p = os.path.join(PX, f"{code}.json")
    old = load(p, [])
    new = yahoo(code, "1mo" if len(old) > 300 else "5y")
    if new and old and split_mixed(old, new):   # 분할 — 옛 값과 섞이지 않게 통째로 다시
        old, new = [], yahoo(code, "5y") or old
    if new:
        keep = {r[0]: r for r in old}
        keep.update({r[0]: r for r in new})
        cut = (datetime.now(KST).date() - timedelta(days=int(2.6 * 366))).isoformat()
        old = [r for r in sorted(keep.values()) if r[0] >= cut]
        json.dump(old, open(p, "w", encoding="utf-8"), separators=(",", ":"))
    return old


def rnd(v):
    return int(round(v)) if v >= 100 else round(v, 1)


def enrich(items):
    """일본 스크리닝(3Q26) 표와 같은 칸(2026-12-11 사용자: 스몰캡을 일본 스크리닝과 완전히 똑같이) —
    1D·3D·1W·1M·3M 수익률(거래일 1·3·5·21·63), YTD, 주가 미니 차트(sp 0~100, 10거래일 간격)·기간 수익률(c3)."""
    for c, o in items.items():
        try:
            ch = json.load(open(os.path.join(OUT, f"{c}.json"), encoding="utf-8"))
        except Exception:
            continue
        cl = [x for x in ch.get("c") or [] if x]
        if len(cl) < 2:
            continue
        def r(n):
            return round((cl[-1] / cl[-1 - n] - 1) * 100, 1) if len(cl) > n and cl[-1 - n] else None
        o.update({"t1": r(1), "t3": r(3), "tw": r(5), "tm": r(21), "t3m": r(63), "ty": o.get("ytd"), "px": cl[-1], "p0": ch.get("d0"), "pd": ch.get("d1")})
        smp = cl[::-10][::-1] if (len(cl) - 1) % 10 else cl[::10]
        if smp[-1] != cl[-1]:
            smp.append(cl[-1])
        lo, hi = min(smp), max(smp)
        o["sp"] = [round((v - lo) / (hi - lo) * 100) if hi > lo else 50 for v in smp]
        o["c3"] = round((cl[-1] / cl[0] - 1) * 100, 1) if cl[0] else None


def reprice(c, o, rows, tv):
    """마지막 종가 기준 시총·PER·수익률 + 카드 차트 + 기업 창(co) 주가. 일봉이 없으면 그대로 둠(False)"""
    rows = jv.closed(sane(rows))
    b = o.get("b") or {}
    p0 = jv.close_at(rows, b.get("d") or "")
    if len(rows) < 2 or not p0:
        return False
    v = jv.rets(rows)
    t = tv.get(c)
    if not (o.get("sh") and (not t or t in (o["sh"], o.get("shv")))):   # 트레이딩뷰 값이 그대로면 확인해 둔 주식 수를 씀
        o["sh"] = jv.pick_shares(c, tv, b["mc"] * 1e8 / p0 if b.get("mc") else None, o.get("sh"))
    o.pop("shv", None)
    if t and o["sh"] != t:
        o["shv"] = t
    o["mc"], o["per"] = jv.mcap(o["sh"], v["px"]), round(b["per"] * v["px"] / p0, 1) if b.get("per") else None
    o["ytd"], o["py"], o["d"] = v["ytd"], v["py"], v["pd"]
    json.dump({"d0": rows[0][0], "d1": rows[-1][0], "c": [rnd(r[4]) for r in rows]}, open(os.path.join(OUT, f"{c}.json"), "w", encoding="utf-8"), separators=(",", ":"))
    p = os.path.join(OUT, "co", f"{c}.json")
    d = load(p)
    if d:
        d.update({"mc": o["mc"], "per": o["per"], "px": jv.co_px(rows)})
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return True


def split(res, every):
    """조건을 지키는 회사 = items, 벗어난 회사 = out_items. 기준일(asof)·통과 수도 적음"""
    ds = [o.get("d") for o in every.values() if o.get("d")]
    asof = max(set(ds), key=ds.count) if ds else None
    old = (datetime.strptime(asof, "%Y-%m-%d") - timedelta(days=7)).strftime("%Y-%m-%d") if asof else ""
    ok = lambda o: (o.get("per") is not None and 0 < o["per"] < PER_MAX and o.get("mc") is not None and o["mc"] < MC_MAX
                    and (o.get("d") or "") >= old)   # 일주일 넘게 거래가 없으면(상장폐지·정지) 뺌
    order = sorted(every.items(), key=lambda x: -(x[1].get("mc") or 0))
    res["items"], res["out_items"] = {c: o for c, o in order if ok(o)}, {c: o for c, o in order if not ok(o)}
    res["asof"], res["n_pass"] = asof, len(res["items"])


def px_only():
    """--px: 지금 목록의 회사만 주가를 다시 받아 셈"""
    os.makedirs(PX, exist_ok=True)
    ip = os.path.join(OUT, "index.json")
    res = load(ip)
    every = {**res["items"], **(res.get("out_items") or {})}
    for o in every.values():   # 처음 한 번 — 지금 적힌 값이 카부탄 값
        o.setdefault("b", {"d": o.get("d"), "mc": o.get("mc"), "per": o.get("per")})
    tv = jv.tv_shares()
    bad, n = [], [0]

    def one(c):
        try:
            ok = reprice(c, every[c], px(c), tv)
        except Exception as e:
            print("  [주가]", c, e, flush=True)
            ok = False
        with LOCK:
            n[0] += 1
            if not ok:
                bad.append(c)
            if n[0] % 200 == 0:
                print(f"  주가 {n[0]}/{len(every)}", flush=True)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, list(every)))
    enrich(every)
    res.setdefault("fin_updated", res["updated"])
    res["updated"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    split(res, every)
    json.dump(res, open(ip, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"스몰캡 주가 {len(every) - len(bad)}/{len(every)} · 기준일 {res['asof']} · 조건 통과 {res['n_pass']} · 벗어남 {len(res['out_items'])} · 못 고침 {bad}")


def main(a):
    os.makedirs(KB, exist_ok=True)
    os.makedirs(PX, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    U = load(JPX, {}).get("items", {})
    codes = sorted(U)
    if "--limit" in a:
        codes = codes[: int(a[a.index("--limit") + 1])]
    force = "--all" in a
    ko = load(SEC, {}) or {}
    kon = {c: v.get("n") for c, v in (ko.get("items") or {}).items()}
    K = {}
    done = [0]

    def one(c):
        r = kabutan(c, force)
        with LOCK:
            done[0] += 1
            if r:
                K[c] = r
            if done[0] % 250 == 0:
                print(f"  카부탄 {done[0]}/{len(codes)}", flush=True)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, codes))
    pas = [c for c, k in K.items() if k.get("per") is not None and 0 < k["per"] < PER_MAX and k.get("mc") is not None and k["mc"] < MC_MAX]
    print(f"카부탄 읽음 {len(K)}/{len(codes)} · 조건 통과 {len(pas)}", flush=True)
    items = {}
    tv = jv.tv_shares()

    def two(c):
        k = K[c]
        rows = px(c)
        o = {"n": kon.get(c) or k.get("n") or c, "jn": k.get("n") or "", "s": J33K.get(U.get(c), U.get(c) or ""), "mc": round(k["mc"]),
             "per": k["per"], "q": quarters(k)}
        q = quarters(k)
        o["tb"] = 1 if q and q[-1][6] == "흑전" else 0                       # 최근 분기 흑자 전환(전년 같은 분기 적자 → 흑자)
        if q and len(q) >= 3 and (q[-1][3] or 0) > 0 and (q[-2][3] or 0) <= 0 and (q[-3][3] or 0) <= 0:
            o["tb"] = 1                                           # 직전 2개 분기 연속 적자 → 흑자
        o["ld"] = (k.get("q8") or [[None] * 5])[-1][4]
        o["b"] = {"d": k["at"], "mc": round(k["mc"]), "per": k["per"]}
        if rows:
            reprice(c, o, rows, tv)
        with LOCK:
            items[c] = o
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(two, pas))
    for f in os.listdir(OUT):   # 조건에서 빠진 종목 차트는 지운다
        c = f[:-5]
        if f.endswith(".json") and f != "index.json" and c not in items:
            os.remove(os.path.join(OUT, f))
    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    res = {"updated": now, "fin_updated": now, "rule": {"per_max": PER_MAX, "mc_max": MC_MAX},
           "n_universe": len(U), "n_read": len(K), "items": {}}
    enrich(items)
    try:   # 한국어 이름(2026-12-11 사용자: 일본어를 못 읽음) — tools/small_names_ko.json 캐시 + 번역
        import small_names_ko
        ko = small_names_ko.fill({c: v.get("jn") or v.get("n") for c, v in items.items()})
        for c, v in items.items():
            if ko.get(c):
                v["n"] = ko[c]
    except Exception as e:
        print("  [이름 한국어] 실패", e)
    split(res, items)
    json.dump(res, open(os.path.join(OUT, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"스몰캡 {len(items)}곳 → docs/data/jp/small/index.json")
    try:   # 기업 창 상세(2026-12-11 사용자: 스몰캡 기업을 눌러도 일본 스크리닝처럼) — docs/data/jp/small/co/
        import build_small_co
        build_small_co.run(items)
    except Exception as e:
        print("  [스몰캡 상세] 실패", e)


if __name__ == "__main__" and "--enrich" in sys.argv:   # 받지 않고 지금 파일로 칸만 다시
    _p = os.path.join(OUT, "index.json")
    _d = json.load(open(_p, encoding="utf-8"))
    enrich(_d["items"])
    json.dump(_d, open(_p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("칸 채움", sum(1 for v in _d["items"].values() if v.get("sp")), "/", len(_d["items"]))
elif __name__ == "__main__" and "--px" in sys.argv:
    px_only()
elif __name__ == "__main__":
    main(sys.argv[1:])
