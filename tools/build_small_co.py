# -*- coding: utf-8 -*-
"""스몰캡 기업 상세(2026-12-11 사용자: 스몰캡 스크리닝에서 기업을 눌러도 일본 스크리닝처럼 기업 창이 떠야 함 → 데이터 저장).

  원천  카부탄 결산 페이지(kabutan.jp/stock/finance) — 3개월 실적 8개 분기(매출·영업이익·경상이익·순이익·발표일),
        성장성 표의 옛 분기 매출(매출 YoY 계산용), 통기 실적·회사 예상(予)
        카부탄 기본 페이지(kabutan.jp/stock/?code=) — 회사 개요 한 줄·업종·테마 → 한국어(구글 번역 gtx, 캐시)
        주가 = 야후 일봉 1년(tools/small_cache/px 캐시가 있으면 그대로)
  캐시  tools/small_cache/kbf/<코드>.json(결산, 7일) · tools/small_cache/kbm/<코드>.json(개요, 30일) — 깃 제외
        tools/small_about_ko.json(개요·테마 한국어 — 깃에 둠, 한 번 옮긴 문장은 다시 번역 안 함)
  결과  docs/data/jp/small/co/<코드>.json — 사이트 기업 창(app.js openSmall)이 읽음
        {c, n, jn, s, mc, per, unit:"백만엔", about, th:[테마], qs:[{label, cq, rev, op, od, ni, opm, d, yoy:{}, qoq:{}}],
         ann:[{p, f(예상), rev, op, od, ni, eps, dps, d}], px:[[1970-01-01부터 날수, 종가]]}

  python tools/build_small_co.py          지금 스몰캡 목록(index.json) 전부 — 캐시가 오래된 것만 다시 받음
  python tools/build_small_co.py 6183     한 곳만
build_small.py 가 끝날 때 run() 을 부른다(회사 컴퓨터 일정).
"""
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_pxall import KST, ROOT, get, yahoo  # noqa: E402

TOOLS = os.path.join(ROOT, "tools")
KBF = os.path.join(TOOLS, "small_cache", "kbf")
KBM = os.path.join(TOOLS, "small_cache", "kbm")
PXC = os.path.join(TOOLS, "small_cache", "px")
KO = os.path.join(TOOLS, "small_about_ko.json")
SM = os.path.join(ROOT, "docs", "data", "jp", "small")
OUT = os.path.join(SM, "co")
LOCK = threading.Lock()
NUM = r"(－|-?[\d,]+(?:\.\d+)?)"
Q8 = re.compile(r"(\d\d\.\d\d-\d\d)\s+" + r"\s+".join([NUM] * 6) + r"\s+(\d\d/\d\d/\d\d)")   # 분기 매출 영업 경상 순이익 EPS 이익률 발표일
ANN = re.compile(r"(?:[I連単個]\s+)?(予\s+)?(\d{4}\.\d\d)\s+" + r"\s+".join([NUM] * 6) + r"\s+(\d\d/\d\d/\d\d)")


def num(x):
    return None if x in ("－", "-", "") else float(x.replace(",", ""))


def load(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def text(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (h or "").replace("&nbsp;", " ")))


def fresh(p, days):
    o = load(p)
    if o and o.get("at") and (datetime.now() - datetime.strptime(o["at"], "%Y-%m-%d")).days < days:
        return o
    return None


def fin(code):
    p = os.path.join(KBF, f"{code}.json")
    o = fresh(p, 7)
    if o:
        return o
    t = text(get(f"https://kabutan.jp/stock/finance?code={code}", timeout=20))
    time.sleep(0.25)
    if "3ヵ月決算【実績】" not in t:
        return load(p)
    i = t.find("3ヵ月決算【実績】")
    j = t.find("前年同期比", i)
    q8 = [[g[0], num(g[1]), num(g[2]), num(g[3]), num(g[4]), "20" + g[7].replace("/", "-")] for g in Q8.findall(t[i:j if j > 0 else i + 6000])]
    rev = {}
    k = t.find("決算期 売上高 前年 同期比", j if j > 0 else i)
    e = t.find("3ヵ月決算過去最高", k)
    if k > 0:
        for g in re.finditer(r"(\d\d\.\d\d-\d\d) " + NUM + r" ", t[k:e if e > 0 else k + 8000]):
            v = num(g.group(2))
            if v is not None:
                rev[g.group(1)] = v
    a = t.find("決算期 売上高 営業益 経常益 最終益 修正 1株益 修正 1株配 発表日")
    b = t.find("前期比", a)
    ann = []
    if a > 0:
        for g in ANN.findall(t[a:b if b > 0 else a + 3000]):
            ann.append({"p": g[1], "f": 1 if g[0] else 0, "rev": num(g[2]), "op": num(g[3]), "od": num(g[4]), "ni": num(g[5]), "eps": num(g[6]), "dps": num(g[7]), "d": "20" + g[8].replace("/", "-")})
    o = {"q8": q8, "rev": rev, "ann": ann, "at": datetime.now(KST).strftime("%Y-%m-%d")}
    json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return o


def meta(code):
    p = os.path.join(KBM, f"{code}.json")
    o = fresh(p, 30)
    if o:
        return o
    t = text(get(f"https://kabutan.jp/stock/?code={code}", timeout=20))
    time.sleep(0.25)
    m = re.search(r"概要 (.+?) 業種 (\S+) テーマ (.+?) googletag", t)
    if not m:
        m2 = re.search(r"概要 (.+?) 業種 (\S+)", t)
        if not m2:
            return load(p)
        o = {"about": m2.group(1).strip(), "ind": m2.group(2), "th": []}
    else:
        th = m.group(3).split(" ")
        if th and th[-1] == m.group(2):   # 끝에 업종 이름이 한 번 더 붙음
            th = th[:-1]
        o = {"about": m.group(1).strip(), "ind": m.group(2), "th": [x for x in th if x][:12]}
    o["at"] = datetime.now(KST).strftime("%Y-%m-%d")
    json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return o


def gtx(lines):
    url = "https://translate.googleapis.com/translate_a/single?" + urllib.parse.urlencode({"client": "gtx", "sl": "ja", "tl": "ko", "dt": "t", "q": "\n".join(lines)})
    r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
    out = [x.strip() for x in "".join(seg[0] for seg in r[0] if seg and seg[0]).split("\n")]
    return out if len(out) == len(lines) else None


# 구글 번역이 회사 이름을 한자 뜻으로 옮기는 것(伊藤忠 → 이토 타다시, 凸版 → 볼록판) — 번역 전에 이름으로 바꿔 둠
NAMES = {"伊藤忠": "이토추", "凸版": "TOPPAN", "三菱": "미쓰비시", "三井": "미쓰이", "住友": "스미토모", "丸紅": "마루베니", "日立": "히타치", "東芝": "도시바",
         "双日": "소지츠", "豊田通商": "도요타통상", "電通": "덴츠", "博報堂": "하쿠호도", "大日本印刷": "DNP", "日本郵政": "일본우정", "東急": "도큐", "阪急": "한큐",
         "近鉄": "긴테쓰", "京セラ": "교세라", "富士通": "후지쯔", "日清": "닛신", "味の素": "아지노모토", "セブン": "세븐", "イオン": "이온", "楽天": "라쿠텐",
         "ソフトバンク": "소프트뱅크", "東電": "도쿄전력", "関電": "간사이전력", "中部電": "주부전력", "ＮＴＴ": "NTT", "野村": "노무라", "大和": "다이와", "みずほ": "미즈호"}


def pre(t):
    for a, b in NAMES.items():
        t = t.replace(a, b)
    return t


def ko_all(texts):
    """일본어 문장 → 한국어(캐시 tools/small_about_ko.json {일본어: 한국어})."""
    cache = load(KO, {}) or {}
    need = sorted({t for t in texts if t and t not in cache})
    for i in range(0, len(need), 40):
        part = need[i:i + 40]
        try:
            tr = gtx([pre(x) for x in part])
        except Exception:
            tr = None
        if tr is None:
            tr = []
            for x in part:
                try:
                    tr.append((gtx([pre(x)]) or [""])[0])
                except Exception:
                    tr.append("")
                time.sleep(0.3)
        for a, b in zip(part, tr):
            if b:
                cache[a] = b
        time.sleep(0.5)
    if need:
        json.dump(dict(sorted(cache.items())), open(KO, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return cache


def cq(label):   # "26.06-08" → 3Q26(끝나는 달 기준 달력 분기, app.js smCq 와 같음)
    yy, m0, m = int(label[:2]), int(label[3:5]), int(label[6:8])
    return f"{(m - 1) // 3 + 1}Q{(yy + (m0 > m)) % 100:02d}"   # 해를 넘기는 분기(25.11-01)는 끝나는 해로


def pct(a, b):
    if a is None or b is None or b <= 0:
        return None
    return round((a / b - 1) * 100, 1)


def prices(code):
    rows = load(os.path.join(PXC, f"{code}.json"), []) or []
    cut = (datetime.now(KST).date() - timedelta(days=372)).isoformat()
    if not rows or rows[-1][0] < (datetime.now(KST).date() - timedelta(days=6)).isoformat():
        new = yahoo(code, "1y") or []
        keep = {r[0]: r for r in rows}
        keep.update({r[0]: r for r in new})
        rows = sorted(keep.values())
    ep = date(1970, 1, 1)
    return [[(date.fromisoformat(r[0]) - ep).days, r[4]] for r in rows if r[0] >= cut and r[4]]


def build(code, it, f, m):
    q8 = (f or {}).get("q8") or []
    rv = dict((f or {}).get("rev") or {})
    by = {r[0]: r for r in q8}
    qs = []
    for i, r in enumerate(q8):
        lab, s, o, od, ni, d = r
        py = f"{int(lab[:2]) - 1:02d}{lab[2:]}"
        p0 = by.get(py)
        pq = q8[i - 1] if i else None
        qs.append({"label": lab, "cq": cq(lab), "rev": s, "op": o, "od": od, "ni": ni, "opm": round(o / s * 100, 1) if s and o is not None else None, "d": d,
                   "yoy": {"rev": pct(s, rv.get(py)), "op": pct(o, p0[2]) if p0 else None, "ni": pct(ni, p0[4]) if p0 else None},
                   "qoq": {"rev": pct(s, pq[1]) if pq else None, "op": pct(o, pq[2]) if pq else None, "ni": pct(ni, pq[4]) if pq else None}})
    hist = [[k, v] for k, v in sorted(rv.items(), key=lambda x: (x[0][:2], x[0][3:5]))]
    return {"c": code, "n": it.get("n"), "jn": it.get("jn"), "s": it.get("s"), "mc": it.get("mc"), "per": it.get("per"), "unit": "백만엔",
            "about_ja": (m or {}).get("about"), "th_ja": (m or {}).get("th") or [], "qs": qs, "rh": hist[-20:], "ann": (f or {}).get("ann") or [],
            "upd": datetime.now(KST).strftime("%Y-%m-%d")}


def run(items, codes=None):
    for d in (KBF, KBM, PXC, OUT):
        os.makedirs(d, exist_ok=True)
    codes = codes or sorted(items)
    res, done = {}, [0]

    def one(c):
        try:
            f = fin(c)
            m = meta(c)
            o = build(c, items.get(c) or {}, f, m)
            o["px"] = prices(c)
        except Exception as e:
            print("  [실패]", c, e, flush=True)
            return
        with LOCK:
            res[c] = o
            done[0] += 1
            if done[0] % 100 == 0:
                print(f"  스몰캡 상세 {done[0]}/{len(codes)}", flush=True)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, codes))
    ko = ko_all([o["about_ja"] for o in res.values()] + [t for o in res.values() for t in o["th_ja"]])
    for c, o in res.items():
        o["about"] = ko.get(o.get("about_ja") or "", "") or ""
        o["th"] = [ko.get(t, t) for t in o["th_ja"]]
        json.dump(o, open(os.path.join(OUT, f"{c}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if codes == sorted(items):   # 목록에서 빠진 회사 상세는 지움
        for fn in os.listdir(OUT):
            if fn.endswith(".json") and fn[:-5] not in items:
                os.remove(os.path.join(OUT, fn))
    print(f"스몰캡 기업 상세 {len(res)}/{len(codes)}곳 → docs/data/jp/small/co/", flush=True)


if __name__ == "__main__":
    ix = json.load(open(os.path.join(SM, "index.json"), encoding="utf-8"))["items"]
    a = [x for x in sys.argv[1:] if not x.startswith("-")]
    run(ix, a or None)
