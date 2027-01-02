# -*- coding: utf-8 -*-
"""us_kd.py make — 전사 숫자(_us_kd)와 부문·제품·지역 표(_us_wiki)를 묶어 docs/data/us/kd/<티커>.json 을 만든다.
  규칙
  · 분기 단독 = 3개월치 공시값. 4분기 = 연간 − 9개월 누계(같은 표·같은 줄) — 연결 합계도 같이 빼서 맞는 때만.
  · 부문 합이 연결 매출과 맞는 줄 묶음만 「부문별 매출」로 같이 그린다(위아래 단계가 섞인 표를 걸러 냄).
  · 이름만 바뀐 줄은 겹치는 기간 값이 모두 같을 때만 잇는다. 추정·보간 없음.
  · 한국어 이름은 tools/us_kd_ko.json. 없으면 원문 그대로.
"""
import glob
import us_ir
import gzip
import itertools
import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUS = os.path.join(ROOT, "docs", "data", "us")
KEEP = os.path.join(ROOT, "tools", "xbrl_cache", "_us_kd")
WIKI = os.path.join(ROOT, "tools", "xbrl_cache", "_us_wiki")
KPI = os.path.join(ROOT, "tools", "xbrl_cache", "_us_kpi")
OUT = os.path.join(DUS, "kd")
KO = os.path.join(ROOT, "tools", "us_kd_ko.json")
ADD = os.path.join(ROOT, "tools", "us_kd_add.json")      # 공시 태그 표에 없는 분기 — 실적 보도자료·10-Q 본문의 매출 구분 표(tools/us_kd_add.py)
FOREIGN = os.path.join(ROOT, "tools", "us_kd_foreign.json")      # 6-K 만 내는 외국 회사 — 보도자료·분기 보고서에서 옮긴 분기 숫자(백만 단위)·구분 매출·지표
KST = timezone(timedelta(hours=9))
D = date.fromisoformat
AX = [("segment", "부문", "sg"), ("product", "제품·서비스", "pd"), ("geography", "지역", "ge")]
# 부문·제품·지역이 끊긴 회사만 쓰는 다른 구분(공시 태그 축 이름 → 화면 이름)
AX2 = [("RevenueFromContractWithCustomerEndMarketAxis", "최종 시장", "em"), ("ContractWithCustomerSalesChannelAxis", "판매 경로", "ch"),
       ("ContractWithCustomerBasisOfPricingAxis", "계약 방식", "bp"), ("RevenueTypeAxis", "매출 종류", "rt")]
MISS = {}
# 부문·제품·지역 그래프가 옛 분기에 멈췄던 회사 — 아래 이어 붙이기 규칙(FX)은 이 회사들과 us_kd_add.json 에 있는 회사에만 쓴다.
# 다른 회사에 그대로 걸면 멀쩡한 「다른 구분」 그래프나 비중 그래프가 사라지는 곳이 있었다(2026-12-24 전체 비교)
FIX = {"ICHR", "CMCSA", "ELMD", "FRPT", "BBAI", "PED", "FIEE", "VRSK", "MSGM", "NXPI", "VSXY"}
RECAST = {"CMCSA", "PED"}      # 분기만 새 기준으로 다시 낸 회사(버산트 분리·합병 뒤 재작성) — 연간에서 빼서 만든 4분기가 어긋난다
FX = [False]


def load(p, d=None):
    try:
        return json.loads(gzip.open(p, "rb").read()) if p.endswith(".gz") else json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def amt(v):
    return None if v is None else round(v / 1e8, 4 if abs(v) < 1e8 else 2 if abs(v) < 1e9 else 1) + 0.0


def rate(a, b):
    return round((a / b - 1) * 100, 1) if a is not None and b and b > 0 else None


def pc(a, b):
    return round(a / b * 100, 1) if a is not None and b and b > 0 else None


def fits(v, S0, t):
    """구분 합 v 가 전사 매출 S0 와 t 안에서 맞나(억 단위) — S0 가 둘째 자리로 잘린 1억 달러 미만 값이면 잘린 폭까지는 맞는 것으로"""
    return abs(v - S0) <= max(abs(S0) * t, 0.0051 if abs(S0) < 1 and S0 == round(S0, 2) else 0)


def close(a, b, t=0.005):
    return abs(a - b) <= max(abs(b) * t, 1.5e5)


def col(c):
    m = re.match(r"(\d{4}-\d\d-\d\d)~(\d{4}-\d\d-\d\d) \((\d+)M\)", c)
    return (m[1], m[2], int(m[3])) if m else None


CUR = {"USD": "억달러", "EUR": "억유로", "TWD": "억대만달러", "CAD": "억캐나다달러", "DKK": "억덴마크크로네", "CNY": "억위안", "RUB": "억루블"}


def tables(tk, cur="USD"):
    """{축: {"rev": {줄: {(시작, 끝, 개월): 값}}, "op": …, "tot": {…}, "opt": {…}}} — 최신 공시가 먼저, 빈 칸만 옛 응답으로"""
    out = {}
    fs = sorted(glob.glob(os.path.join(WIKI, tk.replace(".", "-") + "__*.json")), key=lambda f: ("annual" not in f, f), reverse=True)
    for f in fs:
        d = load(f, {})
        if d.get("unit") not in (cur, None):
            continue
        for ax, _, _ in AX:
            t = d.get(ax)
            if not t:
                continue
            cols = [col(c) for c in t["columns"]]
            o = out.setdefault(ax, {"rev": {}, "op": {}, "tot": {}, "opt": {}})
            for src, k, tt in (("revenue", "rev", "tot"), ("operating_income", "op", "opt")):
                s = t.get(src)
                if not s:
                    continue
                for r in s.get("rows") or []:
                    m = o[k].setdefault(r[0], {})
                    for c, v in zip(cols, r[1:]):
                        if c and v is not None:
                            m.setdefault(c, v)
                for c, v in zip(cols, s.get("total") or []):
                    if c and v is not None:
                        o[tt].setdefault(c, v)
    for ax, a in ((load(ADD, {}) or {}).get(tk) or {}).items():
        o = out.setdefault(ax, {"rev": {}, "op": {}, "tot": {}, "opt": {}})
        for x, y in (a.get("alias") or {}).items():      # 공시 태그 이름만 다른 같은 줄
            for k in ("rev", "op"):
                for c, v in o[k].pop(x, {}).items():
                    o[k].setdefault(y, {}).setdefault(c, v)
        for k in ("rev", "op"):
            for n, m in (a.get(k) or {}).items():
                w = o[k].setdefault((a.get("alias") or {}).get(n, n), {})
                for c, v in m.items():
                    w.setdefault(col(c), v)
        for c, v in (a.get("tot") or {}).items():
            if not o["tot"].get(col(c)) or abs(v / o["tot"][col(c)] - 1) > 0.01:      # 기준이 다른 회사(리퍼블릭·메사 등)는 그 표의 합계로
                o["tot"][col(c)] = v
        o["src"], o["add"] = a.get("src"), {(a.get("alias") or {}).get(n, n) for n in a.get("rev") or {}}
    crossed(tk, fs, out, cur)
    if FX[0]:
        moved(out)
    return out


def moved(out):
    """같은 줄을 부문 표에서 제품 표로(또는 거꾸로) 옮겨 적기 시작한 회사 — 겹치는 기간의 값이 줄마다 모두 같을 때만 옛 줄에 잇는다"""
    for a, b in (("segment", "product"), ("product", "segment")):
        if a not in out or b not in out:
            continue
        A, B = out[a]["rev"], out[b]["rev"]
        end = lambda o: max((c[1] for m in o.values() for c in m if c[2] == 3), default="")
        if not end(A) or end(B) <= end(A):
            continue
        pair = {}
        for n, m in B.items():
            h = [k for k, w in A.items() if (com := [c for c in m if w.get(c)]) and all(w[c] == m[c] for c in com)]
            if len(h) == 1:
                pair[n] = h[0]
        if len(pair) < 2 or len(set(pair.values())) < len(pair) or len(pair) < len(B):
            continue
        for n, k in pair.items():
            for c, v in B[n].items():
                A[k].setdefault(c, v)
        for c, v in out[b]["tot"].items():
            out[a]["tot"].setdefault(c, v)
        return


def span_sales(qs, x, n):
    """분기 이름 x 까지 n 분기의 전사 매출 합(하나라도 없으면 None)"""
    i = int(x[:2]) * 4 + int(x[3]) - 1
    v = [qs.get(f"{j // 4:02d}.{j % 4 + 1}Q") for j in range(i - n + 1, i + 1)]
    return sum(v) if all(v) else None


def others(tk, cur, qs, xq):
    """다른 구분(최종 시장·판매 경로·계약 방식·매출 종류) 표 — 합계가 표에 없으니, 줄을 모두 더한 값이 전사 매출과 1% 안인 분기만 합계로 둔다"""
    out = {}
    for f in sorted(glob.glob(os.path.join(WIKI, tk.replace(".", "-") + "__*.json")), key=lambda f: ("annual" not in f, f), reverse=True):
        d = load(f, {})
        if d.get("unit") not in (cur, None):
            continue
        for ax, _, _ in AX2:
            t = (d.get("other") or {}).get(ax)
            if not t or t.get("row_labels") or not t.get("rows"):
                continue
            o = out.setdefault(ax, {"rev": {}, "op": {}, "tot": {}, "opt": {}})
            for r in t["rows"]:
                m = o["rev"].setdefault(r[0], {})
                for c, v in zip([col(c) for c in t["columns"]], r[1:]):
                    if c and v is not None:
                        m.setdefault(c, v)
    for o in out.values():
        join_renamed(o["rev"])
        for c in {c for m in o["rev"].values() for c in m if c[2] in (3, 9, 12)}:
            S = qs.get(xq(c[1])[0]) if c[2] == 3 else span_sales({q: v for q, v in qs.items() if v}, xq(c[1])[0], c[2] // 3)
            v = sum(m.get(c) or 0 for m in o["rev"].values())
            if S and abs(v / (S * 1e8) - 1) <= 0.01:
                o["tot"][c] = v
    return {k: o for k, o in out.items() if o["tot"]}


def crossed(tk, fs, out, cur):
    """한 축 표에 없는 기간을 두 축 교차표(부문×제품…)의 합으로 메운다 — 줄마다 겹치는 기간 2개 이상이 모두 맞고, 전체 합이 전사 매출과 1% 안일 때만"""
    sal = {}
    for r in (load(os.path.join(DUS, "q10", tk + ".json"), {}) or {}).get("q", []):
        if r.get("s"):
            sal[r["e"]] = r["s"] * 1e8
    for f in fs:
        d = load(f, {})
        if d.get("unit") not in (cur, None):
            continue
        for key, t in (d.get("cross") or {}).items():
            ab = key.split("×")
            if len(ab) != 2 or not t.get("columns") or not (t.get("revenue") or {}).get("rows"):
                continue
            cols = [col(c) for c in t["columns"]]
            for side, ax in enumerate(ab):
                o = out.get(ax)
                if not o or not o["rev"]:
                    continue
                sm = {}
                for r in t["revenue"]["rows"]:
                    m = sm.setdefault(r[side], {})
                    for c, v in zip(cols, r[2:]):
                        if c and v is not None:
                            m[c] = m.get(c, 0) + v
                good = {}
                for k, m in sm.items():
                    old = o["rev"].get(k, {})
                    if FX[0] and len({r[1 - side] for r in t["revenue"]["rows"]}) == 1:      # 다른 쪽 축이 한 줄뿐(단일 부문 회사) — 나눔은 이 축 하나뿐이라 그대로 쓴다
                        good[k] = m
                        continue
                    com = [c for c in m if old.get(c)]
                    if len(com) >= 2 and all(close(m[c], old[c], 0.002) for c in com):
                        good[k] = m
                for c in {c for m in good.values() for c in m}:
                    if c[2] not in ((3, 9, 12) if FX[0] else (3,)) or c in o["tot"]:
                        continue
                    z = [v for e, v in sal.items() if (D(e + "-28") - D(c[0])).days > 45 and (D(e + "-28") - D(c[1])).days <= 9]
                    S0 = sum(z) if len(z) == c[2] // 3 else None
                    al = [m.get(c) for m in good.values()]
                    if S0 and all(v is not None for v in al) and abs(sum(al) / S0 - 1) <= 0.01:
                        o["tot"][c] = sum(al)
                        for k, m in good.items():
                            o["rev"].setdefault(k, {}).setdefault(c, m[c])


def quarters(m, tot):
    """{(시작, 끝, 개월): 값} → {분기 끝: 값}. 4분기 = 12개월 − 9개월"""
    q = {e: v for (s, e, n), v in m.items() if n == 3}
    for (s, e, n), v in m.items():
        if n == 12 and e not in q:
            nine = next((k for k in m if k[2] == 9 and k[0] == s and 75 <= (D(e) - D(k[1])).days <= 105), None)
            if nine and (s, e, n) in tot and nine in tot:
                q[e] = v - m[nine]
        if n == 6 and e not in q:
            three = next((k for k in m if k[2] == 3 and k[0] == s), None)
            if three:
                q[e] = v - m[three]
        if n == 9 and e not in q:
            six = next((k for k in m if k[2] == 6 and k[0] == s), None)
            if six:
                q[e] = v - m[six]
    for (s, e, n), v in m.items() if FX[0] else ():      # 1분기 표에 없고 6개월 누계와 2분기가 있으면 1분기 = 6개월 − 2분기
        two = next((k for k in m if n == 6 and k[2] == 3 and k[1] == e), None)
        if two:
            x = (D(two[0]) - timedelta(days=1)).isoformat()
            if x not in q and 75 <= (D(x) - D(s)).days <= 105:
                q[x] = v - m[two]
    return q


def years(m):
    return {e: v for (s, e, n), v in m.items() if n == 12}


AGG = re.compile(r"Segments? Excluding|^(Total )?(Operating|Reportable|Reporting) Segments?( Total)?$|^Total |Subsegments|Consolidated Entit|Reportable Segment Aggregation|^Operating Segment", re.I)


def drop_sums(rows, last):
    """부문 합계 줄 빼기 — 이름이 합계이거나, 최근 값이 나머지 줄 전부의 합과 같은 줄"""
    ag = [k for k in rows if AGG.search(clean(k))]
    if FX[0] and sum(bool(rows[k].get(last)) for k in rows if k not in ag) < 2:      # 부문 이름이 모두 「Total …」인 회사(컴캐스트) — 진짜 합계만 뺀다
        ag = [k for k in ag if not re.match(r"Total .+ Segment$", clean(k))]
    for k in ag:
        rows.pop(k)
    v = {k: m[last] for k, m in rows.items() if m.get(last)}
    for k, x in v.items():
        o = [y for z, y in v.items() if z != k]
        if len(o) >= 2 and close(sum(o), x, 0.001):
            rows.pop(k)
            break
    return rows


def join_renamed(rows):
    """이름만 바뀐 줄 잇기 — 겹치는 기간이 하나 이상이고 모두 같은 값, 그리고 한쪽에만 있는 기간이 있어야"""
    low = {}
    for k in list(rows):      # 대소문자·괄호만 다른 같은 이름
        c = re.sub(r"[^a-z0-9가-힣]", "", clean(k).lower())
        if c and c in low and all(rows[low[c]].get(z, v) == v for z, v in rows[k].items()):
            for z, v in rows.pop(k).items():
                rows[low[c]].setdefault(z, v)
        else:
            low.setdefault(c, k)
    names = list(rows)
    gone = {}
    for a, b in itertools.permutations(names, 2):
        if a in gone or b in gone or a == b:
            continue
        A, B = rows[a], rows[b]
        com = [k for k in A if k in B]
        if com and len(B) > len(com) and max(k[1] for k in A) > max(k[1] for k in B) and all(A[k] == B[k] and A[k] for k in com):
            for k, v in B.items():
                A.setdefault(k, v)
            gone[b] = a
    for b in gone:
        rows.pop(b)
    return rows


def holds(ms, tot, months, whole=False):
    """그 묶음이 다른 기간에서도 합계와 맞나 — 우연히 한 번 맞은 묶음을 거른다"""
    hit = []
    for k in sorted(tot, key=lambda k: k[1]):
        T = tot[k]
        if k[2] == months and T and all(m.get(k) is not None for m in ms):
            hit.append(abs(sum(m[k] for m in ms) - T) <= max(T * 2e-3, 3e6 if T > 1e9 else 3e5))
    good = lambda h: len(h) >= 1 and (all(h) if len(h) < 5 else sum(h) >= len(h) * 0.8)
    return good(hit) or not whole and good(hit[-10:])      # 최근 기간만 맞아도 된다 — 옛 기록은 기준이 달랐을 수 있고, 안 맞는 옛 분기는 비중에서 따로 뺀다


def parts(rows, tot, per):
    """가장 최근 기간 per 에서 합계가 연결 매출과 맞는 줄 묶음들(많은 줄부터, 최대 2묶음)"""
    T = tot.get(per)
    al = [(k, m[per]) for k, m in rows.items() if m.get(per)]
    if not T or not al:
        return []
    al.sort(key=lambda x: -abs(x[1]))
    al = al[:16]
    out, used = [], set()
    for r in range(len(al), 1, -1):
        for c in itertools.combinations(al, r):
            if abs(sum(v for _, v in c) - T) <= max(T * 5e-4, 2e6 if T > 1e9 else 2e5) and holds([rows[k] for k, _ in c], tot, per[2]):
                ks = [k for k, _ in c]
                zero = [k for k, m in rows.items() if k not in ks and m.get(per) == 0 and sum(bool(v) for z, v in m.items() if z[2] == per[2]) >= 3]
                if FX[0] and zero and not holds([rows[k] for k in ks], tot, per[2], True) and holds([rows[k] for k in ks + zero], tot, per[2], True):      # 이번 분기만 0인 줄(끝난 계약 방식 등)도 같은 묶음
                    ks += zero
                if len(set(ks) - used) >= 2:
                    out.append(ks)
                    used |= set(ks)
                    if len(out) == 2:
                        return out
        if len(al) > 13 and r < len(al) - 5:
            break
    return out


CN = {"US": "미국", "CN": "중국", "TW": "대만", "KR": "한국", "JP": "일본", "SG": "싱가포르", "GB": "영국", "DE": "독일", "FR": "프랑스", "CA": "캐나다", "MX": "멕시코", "BR": "브라질", "IN": "인도", "IL": "이스라엘",
      "IE": "아일랜드", "NL": "네덜란드", "CH": "스위스", "IT": "이탈리아", "ES": "스페인", "AU": "호주", "HK": "홍콩", "MY": "말레이시아", "TH": "태국", "VN": "베트남", "PH": "필리핀", "ID": "인도네시아", "PR": "푸에르토리코",
      "SA": "사우디아라비아", "AE": "아랍에미리트", "TR": "튀르키예", "PL": "폴란드", "SE": "스웨덴", "NO": "노르웨이", "DK": "덴마크", "FI": "핀란드", "BE": "벨기에", "AT": "오스트리아", "AR": "아르헨티나", "CL": "칠레", "CO": "콜롬비아",
      "PE": "페루", "RU": "러시아", "ZA": "남아프리카공화국", "NZ": "뉴질랜드", "BM": "버뮤다", "LU": "룩셈부르크", "CZ": "체코", "HU": "헝가리", "RO": "루마니아", "PT": "포르투갈", "GR": "그리스", "EG": "이집트", "NG": "나이지리아",
      "GH": "가나", "GY": "가이아나", "KZ": "카자흐스탄", "QA": "카타르", "KW": "쿠웨이트", "CR": "코스타리카", "PA": "파나마", "DO": "도미니카공화국", "UA": "우크라이나", "MO": "마카오", "AO": "앙골라", "GQ": "적도기니", "TT": "트리니다드토바고"}


def clean(k):
    k = re.sub(r"\s*\(([a-z\-]+:[A-Za-z0-9]+)\)\s*$", "", k)
    k = re.sub(r"\s*\((\d+|[a-z])\)\s*$", "", k)
    return re.sub(r"\s+(Member|\[Member\])$", "", k).strip()


def ko(k, dic):
    c = clean(k)
    v = CN.get(c) or dic.get(c) or (c if re.search("[가-힣]", c) else None)
    if not v:
        MISS[c] = MISS.get(c, 0) + 1
    return v or c


def thin(R, n, qs, got, add, own, fresh, past):
    """기준이 섞인 분기를 뺀다 — 전사 매출에 견준 줄 합의 비율로 본다
      · 새 구분으로 이은 그래프(add): 줄 일부만 있는 옛 분기(past: 지금 구분과 줄을 나눠 쓰는 옛 구분은 모두)   · 본문 표로 채운 회사(own): 전사 매출의 5분의 1도 안 되는 분기
      · 4분기 = 연간 − 9개월인데 앞뒤 분기와 비율이 크게 다른 때(연간은 옛 기준, 9개월은 새 기준 — 컴캐스트 2025)"""
    rt = {}
    for r in R:
        v, S = [r.get(f"r{i}") for i in range(n) if i not in fresh], qs.get(r["x"])
        if S and any(x is not None for x in v):
            rt[r["x"]] = (sum(r.get(f"r{i}") or 0 for i in range(n)) / S, all(x is not None for x in v))
    mid = lambda z: sorted(z)[len(z) // 2]
    ok = [a for a, b in rt.values() if b][-12:]
    if len(ok) < 4:
        return R
    m, xs, out = mid(ok), [r["x"] for r in R], []
    for i, r in enumerate(R):
        a, b = rt.get(r["x"], (None, True))
        if a is not None:
            have = [r.get(f"r{i}") for i in range(n) if r.get(f"r{i}") is not None]
            if own and n >= 3 and len(have) == 1 or r["x"] not in got and sum(have) < 0:      # 한 줄만 있거나(카니발 24.4Q 「그 외 지역」) 빼서 만든 4분기가 음수(페데브코 24.4Q)
                continue
            if past and not b or add and not b and a < 0.7 * m or own and m > 0.5 and a < 0.2 * m:
                continue
            nb = [rt[x][0] for x in xs[max(0, i - 4):i + 5] if x in got and x in rt and rt[x][1]]
            if b and r["x"] not in got and len(nb) >= 4 and abs(a - mid(nb)) > 0.15 and abs(a - mid(nb)) > 2 * (max(nb) - min(nb)):
                continue
        out.append(r)
    return out


ADDT = load(ADD, {}) or {}


TOTAL = {"APLD", "BH", "CREX", "EQPT", "FDS", "IREN", "IRM", "MSGE", "RITM", "RJET", "SRE", "TLN", "UNP", "VICR", "VNOM", "WULF",
         "AXP", "CPT", "HBAN", "IBKR", "MTB", "NTRS"}      # build_q10.TOTAL·FEE·RENT 와 같게 — 총매출과 고객 계약 매출이 다른 회사


def axis_tables(tk, tb, xq, dic, qs=None, axes=AX):
    """축별 표·그래프"""
    T, C = {}, []
    for ax, name, pre in axes:
        o = tb.get(ax)
        if not o or not o["rev"]:
            continue
        rows, tot = join_renamed(o["rev"]), o["tot"]
        op = join_renamed(o["op"])
        done = set()
        for unit, months in (("q", 3), ("y", 12)):
            per = sorted([k for k in tot if k[2] == months], key=lambda k: k[1])
            if not per:
                continue
            last = per[-1]
            if not parts(rows, tot, last):
                rows = drop_sums(rows, last)
                if sum(bool(m.get(last)) for m in rows.values()) < 2:      # 한 줄뿐(단일 부문) — 전사 매출과 같아 뺀다
                    continue
            grp = parts(rows, tot, last)
            fq = (lambda m: quarters(m, tot)) if unit == "q" else years
            full = lambda g: len(set.intersection(*[set(fq(rows[k])) for k in g]))
            fresh = set()
            for g in grp if unit == "q" and FX[0] else []:      # 큰 줄에서 갓 떼어 낸 줄(ICHR 말레이시아) — 나머지 줄만으로 옛 분기 합계가 맞으면 같은 묶음으로 둔다
                new = {k for k in g if len(fq(rows[k])) < 4}
                core = [k for k in g if k not in new]
                if full(g) < 4 and new and len(core) >= 2 and full(core) >= 4 and holds([{c: v for c, v in rows[k].items() if c != last} for k in core], tot, 3, True):
                    fresh |= new
            grp = [g for g in grp if full([k for k in g if k not in fresh]) >= (4 if unit == "q" else 2)]      # 구분을 막 바꿔 기록이 짧은 묶음은 아직 안 그린다
            now = len(grp)
            use = {k for g in grp for k in g}      # 최근에 나누는 기준을 바꾼 회사 — 옛 구분의 긴 기록도 남긴다
            old = {k: m for k, m in rows.items() if k not in use and sum(z[2] == months for z in m) >= (6 if unit == "q" else 4)}
            if o.get("add") and unit == "q":      # 공시 본문으로 새 구분을 이은 회사 — 줄 이름이 같아도 옛 구분 묶음을 통째로 남긴다
                old = {k: m for k, m in rows.items() if sum(z[2] == months for z in m) >= 6}
            back = [k for k in per[:-1] if (D(last[1]) - D(k[1])).days <= (4000 if o.get("add") else 800)]
            for bk in reversed(back):
                if old and (g := parts(old, tot, bk)) and not (o.get("add") and any(set(g[0]) <= set(z) or set(z) <= set(g[0]) for z in grp)) and full(g[0]) >= (4 if unit == "q" else 2):
                    grp.append(g[0])
                    break
            fall = None
            if not now:      # 합이 안 맞으면(상·하위 단계가 섞였거나 빠진 줄, 부문끼리 거래 포함) 최신 값이 있는 줄을 큰 순으로 먼저, 합계 문구 없이
                g = sorted([k for k in rows if rows[k].get(last)], key=lambda k: -abs(rows[k][last]))[:6]
                if g and not any(set(g) == set(z) for z in grp) and (len(g) > 1 or not grp) and len({e for k in g for e in fq(rows[k])}) >= (4 if unit == "q" else 2):
                    fall = g
                    if o.get("add"):
                        grp = [z for z in grp if not (set(z) <= set(g) or set(g) <= set(z))]
                    grp.insert(0, g)
                    now = 1
            for gi, g in enumerate(grp):
                ok = g is not fall
                g = sorted(g, key=lambda k: -(rows[k].get(last) or 0))
                cut = len(g) > 8
                g = g[:8]
                tn = f"{pre}{unit}{gi or ''}"
                f = (lambda m: quarters(m, tot)) if unit == "q" else years
                vals = {k: f(rows[k]) for k in g}
                es = sorted({e for m in vals.values() for e in m})
                es = [e for e in es if xq(e)][-(40 if unit == "q" else 10):]
                if unit == "q" and len(es) < 4 or unit == "y" and len(es) < 2:
                    continue
                tb_rows, lab = [], {}
                for i, k in enumerate(g):
                    lab[f"r{i}"] = ko(k, dic)
                for i, k in enumerate(g):      # 한국어 이름이 겹치면 지금 안 쓰는 줄은 (옛 이름), 둘 다 쓰면 원문
                    same = [j for j in range(len(g)) if lab[f"r{j}"] == lab[f"r{i}"]]
                    if len(same) > 1:
                        old = [j for j in same if not rows[g[j]].get(last)]
                        if len(same) - len(old) <= 1:
                            for z, j in enumerate(old):
                                lab[f"r{j}"] += " (옛 이름)" if z == 0 else f" (옛 이름 {z + 1})"
                        else:
                            en = [clean(g[j]) for j in same]
                            wd = [re.findall(r"[A-Z]{2,}(?![a-z])|[A-Z][a-z]+", re.sub(r"Member$", "", (re.search(r":([A-Za-z0-9]+)\)\s*$", g[j]) or [0, ""])[1])) for j in same]
                            for z, j in enumerate(same):
                                if en.count(en[z]) == 1:
                                    lab[f"r{j}"] = en[z]
                                else:      # 원문 이름까지 같으면 항목 코드에서 서로 다른 낱말을 붙인다
                                    df = [w for w in wd[z] if any(w not in o for q, o in enumerate(wd) if q != z)][:2]
                                    lab[f"r{j}"] = lab[f"r{j}"] + (f" ({' '.join(df)})" if df else f" {z + 1}" if z else "")
                opv = {k: f(op[k]) for k in g if k in op}
                seen = {}
                for e in es:
                    x = xq(e)[0] if unit == "q" else xq(e)[1]
                    r = seen.setdefault(x, {"x": x, "e": xq(e)[2]})
                    for i, k in enumerate(g):
                        v = vals[k].get(e)
                        if v is not None:
                            r[f"r{i}"] = amt(v)
                        w = opv.get(k, {}).get(e)
                        if w is not None:
                            r[f"o{i}"] = amt(w)
                            if v and v > 0:
                                r[f"m{i}"] = pc(w, v)
                tb_rows = sorted(seen.values(), key=lambda r: r["x"])
                if unit == "q" and qs and (tk in ADDT or tk in RECAST):
                    got = {xq(c[1])[0] for k in g for c in rows[k] if c[2] == 3}
                    tb_rows = thin(tb_rows, len(g), qs, got, bool(o.get("add") and o["add"] & set(g)), tk in ADDT and ok, {i for i, k in enumerate(g) if k in fresh}, gi >= now and bool(o.get("add")) and any(set(g) & set(z) for z in grp[:now]))
                by = {r["x"]: r for r in tb_rows}
                for r in tb_rows:
                    p = by.get(f"{int(r['x'][:2]) - 1:02d}{r['x'][2:]}") if unit == "q" else by.get(str(int(r["x"]) - 1))
                    for i in range(len(g)):
                        if p and r.get(f"r{i}") is not None:
                            y = rate(r[f"r{i}"], p.get(f"r{i}"))
                            if y is not None:
                                r[f"y{i}"] = y
                T[tn] = tb_rows
                end = max((r["x"] for r in tb_rows if r.get("r0") is not None), default="")
                stale = unit == "q" and qs and end and (lambda n: n(max(qs)) - n(end))(lambda x: int(x[:2]) * 4 + int(x[3])) >= 4
                off, chk = set(), 0      # 전사 매출과 합이 2% 넘게 다른 분기
                part = {xq(e)[0]: amt(v) for e, v in quarters(tot, tot).items()} if tk in TOTAL and unit == "q" else {}      # 제품 표가 「고객 계약 매출」까지만 나누는 회사는 그 합과 맞으면 된다
                deal = 0
                if unit == "q" and ok and not cut:
                    for r in tb_rows:
                        vs, S0 = [r.get(f"r{i}") for i in range(len(g))], (qs or {}).get(r["x"])
                        if S0 and all(v is not None for v in vs):
                            chk += 1
                            if not fits(sum(vs), S0, 0.02):
                                if part.get(r["x"]) and fits(sum(vs), part[r["x"]], 0.02):
                                    deal += 1
                                else:
                                    off.add(r["x"])
                tie = not (off and len(off) > chk * 0.3)
                rec = [r["x"] for r in tb_rows if all(r.get(f"r{i}") is not None for i in range(len(g)))][-12:]      # 옛 분기만 안 맞으면 맞는 분기로 비중을 그린다
                tie2 = tie or (len(rec) >= 3 and sum(x in off for x in rec) <= len(rec) * 0.3)
                U = "(분기)" if unit == "q" else "(연간)"
                nm = name if gi == 0 else name + "(다른 구분)" if gi < now or all(rows[k].get(last) for k in g) else name + "(옛 구분)"
                src = (o.get("src") or "분기·연간 보고서의 " + name + " 주석") + (" · 4분기 = 연간 − 9개월" if unit == "q" else " · 회계연도") + (" · 고객 계약 매출 안에서 나눈 것(전사 매출에는 다른 수입이 더 있음)" if deal else "") + ("" if ok and tie else " · 줄끼리 겹치거나 빠진 줄이 있어 전사 매출과 다름") + (" · 일부 분기는 전사 매출과 합이 다름" if off and tie else "") + (" · 큰 순서 8개" if cut else "") + (f" · {end} 뒤 분기는 공시에 이 구분이 없음" if stale else "")
                L = lambda p, u: [{"k": f"{p}{i}", "l": lab[f"r{i}"], "u": u, "c": i} for i in range(len(g)) if sum(r.get(f"{p}{i}") is not None for r in tb_rows) >= (3 if unit == "q" else 2) or p in "rs" and g[i] in fresh and (tb_rows[-1].get(f"r{i}") or 0) >= 0.05 * sum(tb_rows[-1].get(f"r{j}") or 0 for j in range(len(g)))]
                a = L("r", "억달러")
                if not a:
                    continue
                C.append({"sec": name, "t": f"{nm}별 매출{U}", "d": tn, "lines": a, "src": src})
                if unit == "q" and ok and tie2 and len(g) >= 2:
                    sh = []
                    for r in tb_rows:      # 비중은 모든 줄이 다 있는 분기만
                        vs = [r.get(f"r{i}") for i in range(len(g)) if g[i] not in fresh or r.get(f"r{i}") is not None]
                        S0 = FX[0] and (qs or {}).get(r["x"])
                        if S0 and any(v is None for v in vs) and fits(sum(v or 0 for v in vs), S0, 0.01):      # 아주 작은 줄(나이키 본사)만 빠진 옛 분기
                            vs = [v for v in vs if v is not None]
                        if not cut and r["x"] not in off and vs and all(v is not None for v in vs) and sum(vs) > 0 and min(vs) >= (-0.02 * sum(vs) if FX[0] else -min(0.005, 0.01 * sum(vs))):      # 나이키 본사 줄처럼 아주 작은 음수는 그대로 둔다
                            for i in range(len(g)):
                                if r.get(f"r{i}") is not None:
                                    r[f"s{i}"] = round(r[f"r{i}"] / sum(vs) * 100, 1) + 0.0
                    s = L("s", "%")
                    if len(s) >= 2:
                        C.append({"sec": name, "t": f"{nm}별 매출 비중{U}", "d": tn, "lines": s, "src": src})
                yy = L("y", "%")
                if unit == "q" and yy:
                    C.append({"sec": name, "t": f"{nm}별 매출 YoY{U}", "d": tn, "lines": yy, "src": src})
                oo, mm = L("o", "억달러"), L("m", "%")
                if oo:
                    C.append({"sec": name, "t": f"{nm}별 영업이익{U}", "d": tn, "lines": oo, "src": src})
                if mm:
                    C.append({"sec": name, "t": f"{nm} 영업이익률{U}", "d": tn, "lines": mm, "src": src})
                if unit == "q" and gi == 0 and ax not in done and not stale:
                    done.add(ax)
                    C.append({"sec": "key", "t": f"{lab['r0']} 매출", "d": tn, "bars": [{"k": "r0", "l": lab["r0"], "u": "억달러", "c": 0}], "lines": [{"k": "y0", "l": "YoY", "u": "%", "c": 0, "yoy": 1, "r": 1}], "src": src, "_ax": ax})
    # 분기 축이 없으면 연간으로라도 핵심 그래프 하나
    keys = [c for c in C if c["sec"] == "key"]
    if not keys:
        for ax, name, pre in AX:
            y = next((c for c in C if c["d"] == pre + "y" and "별 매출(연간)" in c["t"]), None)
            if y:
                k = y["lines"][0]
                C.append({"sec": "key", "t": f"{k['l']} 매출(연간)", "d": y["d"], "bars": [dict(k, c=0)], "lines": [{"k": k["k"].replace("r", "y"), "l": "YoY", "u": "%", "c": 0, "yoy": 1, "r": 1}], "src": y["src"]})
                break
    for c in keys[2:]:
        C.remove(c)
    ts = {}
    for c in C:
        c.pop("_ax", None)
        if c["sec"] == "key":      # 1년 전 값이 없는 새 회사는 YoY 줄을 뺀다
            c["lines"] = [z for z in c["lines"] if any(r.get(z["k"]) is not None for r in T[c["d"]])]
            continue
        n = ts[c["t"]] = ts.get(c["t"], 0) + 1
        if n > 1:
            c["t"] = c["t"].replace("별 매출", f" {n}별 매출").replace(" 영업이익률", f" {n} 영업이익률")
    return T, C


B = lambda k, l, u="억달러": {"k": k, "l": l, "u": u, "c": 0}
Y = lambda k: {"k": k + "_yoy", "l": "YoY", "u": "%", "c": 0, "yoy": 1, "r": 1}


def debt(r):
    nc, c = r.get("ltd_nc"), r.get("ltd_c")
    if nc is not None:
        s = r.get("debt_c") if r.get("debt_c") is not None else (c or 0) + (r.get("stb") or 0)
        return nc + s
    if r.get("ltd") is not None:
        return r["ltd"] + (r.get("stb") or 0)
    if r.get("conv") is not None:
        return r["conv"] + (r.get("debt_c") or 0)
    return None


FL = ["rnd", "sbc", "da", "ocf", "capex", "bb", "div", "nii", "nonii", "prov", "prem", "ninv"]
ST = ["cash", "inventory", "ar", "total_assets", "rpo", "defr", "defr_c", "loans", "deps", "ltd_nc", "ltd"]


def dips(rows, k):
    if k == "debt_total":      # 한 분기만 8배로 튀었다 돌아온 차입금(항목 섞임)
        for x, y, z in zip(rows, rows[1:], rows[2:]):
            a, b, c = x.get(k), y.get(k), z.get(k)
            if a and b and c and min(a, c) > 1 and 0.5 < a / c < 2 and b > a * 8:
                y.pop(k)
    for x, y, z in zip(rows, rows[1:], rows[2:]):
        a, b, c = x.get(k), y.get(k), z.get(k)
        if a and b is not None and c and min(a, c) > 1 and 0.5 < a / c < 2 and b < a / 8:
            y.pop(k)


def screen(Q, A):
    """확인 안 되는 분기 값 비우기 — ① 네 분기 합이 연간과 10% 넘게 다른 해의 그 항목 ② 한 분기만 1/8 아래로 꺼졌다 돌아온 잔액"""
    Q = [dict(r) for r in Q]
    at = {r["end"]: i for i, r in enumerate(Q)}
    for a in A:
        i = at.get(a["end"])
        if i is None or i < 3:
            continue
        for k in FL:
            v = [r.get(k) for r in Q[i - 3:i + 1]]
            tot = a.get(k + "0", a.get(k))      # rnd0 = 매출 기준에 맞추기 전 연간 연구개발비(us_kd.py)
            if tot and all(x is not None for x in v) and abs(sum(v) - tot) > max(abs(tot) * 0.1, 1e7):
                for r in Q[i - 3:i + 1]:
                    r.pop(k)
    for k in ST:
        for x, y, z in zip(Q, Q[1:], Q[2:]):
            a, b, c = x.get(k), y.get(k), z.get(k)
            if a and b and c and b > 100 * max(a, c) > 0:      # 공시 태그의 단위 오류(카르만 25.4Q 수주잔고가 1,000배) — 비운다
                y.pop(k)
                continue
            if a and b is not None and c and min(a, c) > 1e8 and 0.5 < a / c < 2 and b < a / 8:
                y.pop(k)
                if k in ("ltd_nc", "ltd"):
                    for w in ("ltd_nc", "ltd", "conv"):
                        y.pop(w, None)
    return Q


def cash_all(src):
    """현금·단기투자 {끝날: 값}. 단기투자 항목이 사라진 분기는, 유동자산에 아직 남아 있으면(이름만 바뀐 것) 비우고 정말 팔았으면 현금만"""
    out, last = {}, None
    rest = lambda r: r["ac"] - r["cash"] - (r.get("ar") or 0) - (r.get("inventory") or 0) if r.get("ac") else None
    seq = [r for r in src if r.get("cash") is not None]
    for way in (seq, seq[::-1]):
        last = None
        for r in way:
            c = r["cash"]
            t = max(c + (r.get("sti") or 0), r.get("ctot") or 0)
            if r.get("sti") is not None or r.get("ctot"):
                last = (t - c, t, rest(r))
                out[r["end"]] = t
                continue
            if last and last[0] > last[1] * 0.2:
                a = rest(r)
                if a is None or last[2] is None or a > last[2] - last[0] * 0.5:
                    out[r["end"]] = None
                    continue
            out.setdefault(r["end"], c)
    return out


TICK, CA = [None], os.path.dirname(KEEP)      # 지금 만드는 회사
CLINE = re.compile(r"^\W*(total )?cash(,)?( and)? (cash )?equivalents(?! at| held| beg|.{0,4} ?beg|.{0,4} ?end)", re.I)
SLINE = re.compile(r"(short[- ]term (marketable|investment)|marketable (debt |equity )?securit|short-term.{0,30}(securities|investments)|^\W*(current )?investments|available[- ]for[- ]sale)", re.I)


def rel_cash(t, src, CS):
    """단기투자 항목 이름이 바뀌어 비워 둔 분기 — 실적발표 자료의 대차대조표에서 현금 줄과 바로 아래 단기투자 줄을 더한다.
    현금 줄이 SEC 값과 같고, 현금 항목이 없으면 같은 표의 지난 결산 말 칸이 아는 값과 맞을 때만(2026-12-24)"""
    D, F = os.path.join(CA, "_us_rel", t), {r["end"]: r for r in src}
    bad = [r["end"] for r in src if CS.get(r["end"]) is None]
    if not bad or not os.path.isdir(D):
        return
    num = lambda l: [float(x.replace(",", "")) for x in re.findall(r"(?<![\d.])\d[\d,]*(?:\.\d+)?(?![\d%])", l.split("\t", 1)[1] if "\t" in l else "")]
    for fn in sorted(os.listdir(D), reverse=True):
        d0 = date.fromisoformat(fn[:10])
        e = next((e for e in bad if CS.get(e) is None and 8 <= (d0 - date.fromisoformat(e)).days <= 80), None)
        if not e:
            continue
        L = [l.strip() for l in gzip.open(os.path.join(D, fn), "rt", encoding="utf-8", errors="ignore").read().split("\n") if l.strip()]
        for i, l in enumerate(L):
            c = num(l) if CLINE.search(l) else []
            if len(c) < 2 or not c[0] or not any(re.search("assets", z, re.I) for z in L[max(0, i - 3):i]):
                continue
            k = F[e].get("cash")
            m = next((m for m in (1e3, 1e6, 1) if k and abs(c[0] * m - k) <= max(0.002 * k, m)), None)
            add = [0, 0]
            for l2 in L[i + 1:i + 5]:
                n2 = num(l2)
                if not SLINE.search(l2) or re.search("total|restricted|receivable|equity", l2, re.I) or len(n2) < 2:
                    break
                add = [add[0] + n2[0], add[1] + n2[1]]
            if not m:                                   # 현금 항목까지 이름이 바뀐 회사 — 지난 결산 말 칸이 아는 값과 맞을 때만
                m = next((m for m in (1e3, 1e6, 1) if any(v and x < e and (date.fromisoformat(e) - date.fromisoformat(x)).days < 400 and abs(v - (c[1] + add[1]) * m) <= 0.003 * v for x, v in CS.items())), None)
            if m:
                tot = (c[0] + add[0]) * m
                CS[e] = tot
                break


def fin_rows(src, qx, sales):
    """전사 숫자 → 표 행. 앞뒤 분기 대비 자릿수 이상값은 넣지 않는다"""
    out = []
    CS = cash_all(src)
    if TICK[0]:
        rel_cash(TICK[0], src, CS)
    for r in src:
        o = dict(qx(r))
        o["cash"] = amt(CS.get(r["end"]))
        o["debt_total"] = amt(debt(r))
        for k in ("inventory", "ar", "equity", "total_assets", "rpo", "rnd", "sbc", "da", "ocf", "capex", "bb", "div", "nii", "nonii", "prov", "prem", "ninv", "loans", "deps"):
            o[k] = amt(r.get(k))
        o["defr"] = amt(r.get("defr") if r.get("defr") is not None else r.get("defr_c"))
        if r.get("ocf") is not None and r.get("capex") is not None:
            o["fcf"] = amt(r["ocf"] - r["capex"])
        s = sales(o["x"])
        for k in ("rnd", "sbc", "capex", "fcf"):
            if o.get(k) is not None and s and k not in (r.get("nr") or ()):      # nr = 매출과 보고서 기준이 달라 비율을 낼 수 없는 분기
                o[k + "_r"] = pc(o[k], s)
        out.append({k: v for k, v in o.items() if v is not None})
    dips(out, "debt_total")
    dips(out, "cash")
    by = {r["x"]: r for r in out}
    for r in out:
        x = r["x"]
        p = by.get(f"{int(x[:2]) - 1:02d}{x[2:]}") if "Q" in x else by.get(str(int(x) - 1))
        for k in ("inventory", "rpo", "defr", "rnd", "capex", "nii", "prem", "loans", "deps", "ar", "sbc"):
            if p and r.get(k) is not None:
                v = rate(r[k], p.get(k))
                if v is not None:
                    r[k + "_yoy"] = v
    return out


def cnt(rows, k):
    return sum(r.get(k) not in (None, 0) for r in rows)


def recent(rows, k, n):
    return any(r.get(k) not in (None, 0) for r in rows[-n:])


OTHER = {"ASM"}      # 사이트는 ASM인터내셔널(네덜란드 상장), SEC 의 ASM 은 아비노(광산) — 다른 회사라 넣지 않는다
START = {"NBIS": "2023"}      # 2022년까지는 분할 전 얀덱스 숫자


LATE = load(os.path.join(ROOT, "tools", "xbrl_cache", "_us_kpi", "late.json"), {}) or {}


FRN = load(FOREIGN, {}) or {}


def foreign_q(fr, sec=()):
    """외국 회사 분기 숫자 → SEC 분기 행과 같은 모양(원 단위). 자료에 현금이 아예 없는 회사(로열뱅크)는 SEC 분기 현금을 그대로 쓴다"""
    out = []
    cash = {r["end"][:7]: r["cash"] for r in sec if r.get("cash")} if not any("cash" in r for r in fr["q"]) else {}
    for r in fr["q"]:
        y, m = int(r["end"][:4]), int(r["end"][5:7])
        i = (y * 12 + m - 2) // 12 * 4 + (y * 12 + m - 2) % 12 // 3
        o = {"x": f"{i // 4 % 100:02d}.{i % 4 + 1}Q", "e": r["end"][:7], "end": r["end"]}
        for k, v in r.items():
            if k != "end":
                o["ltd" if k == "debt" else k] = v * 1e6
        if o["e"] in cash:
            o["cash"] = cash[o["e"]]
        out.append(o)
    return out


def foreign_kd(fr, xq, dic, qs, T, C):
    """외국 회사의 분기 구분 매출·지표 그래프. 연간 표는 공시 태그 것을 그대로 둔다"""
    tb = {}
    for ax, o in (fr.get("ax") or {}).items():
        w = lambda m: {((D(e) - timedelta(days=89)).isoformat(), e, 3): v * 1e6 for e, v in m.items()}
        tb[ax] = {"rev": {k: w(m) for k, m in o["rev"].items()}, "op": {k: w(m) for k, m in (o.get("op") or {}).items()}, "tot": w(o["tot"]), "opt": {}, "src": fr["src"], "add": {""}}
    T1, C1 = axis_tables(None, tb, xq, dic, qs)
    for c in C1:
        c["src"] = c["src"].replace(" · 4분기 = 연간 − 9개월", " · 자료에 없는 4분기 = 연간 − 1~3분기")
        if fr.get("opn"):      # 부문 이익이 영업이익이 아닌 회사(스포티파이는 매출총이익)
            c["t"] = c["t"].replace("영업이익", fr["opn"])
        if "YoY" in c["t"]:      # 음수가 섞이는 줄(본사·지원)은 증가율이 뜻이 없고 다른 줄을 눌러 버린다
            c["lines"] = [z for z in c["lines"] if not any((r.get("r" + z["k"][1:]) or 0) < 0 for r in T1[c["d"]])]
    if any(c["sec"] == "key" for c in C1):
        C = [c for c in C if c["sec"] != "key"]
    T.update(T1)
    C = C1 + C
    rows, gr = {}, {}
    for i, (n, o) in enumerate((fr.get("kpi") or {}).items()):
        for e, v in o["v"].items():
            x = xq(e)
            rows.setdefault(x[0], {"x": x[0], "e": x[2]})[f"f{i}"] = v
        g = o.get("g")
        if g or o["u"] == "%":
            if g not in gr:
                gr[g] = {"sec": "사업 지표", "t": g or n, "d": "fk", "src": fr["src"], "lines": []}
                C.append(gr[g])
            gr[g]["lines"].append({"k": f"f{i}", "l": n, "u": o["u"], "c": len(gr[g]["lines"])})
        else:
            C.append({"sec": "사업 지표", "t": n, "d": "fk", "src": fr["src"], "bars": [B(f"f{i}", n, o["u"])], "lines": [Y(f"f{i}")]})
    if rows:
        for x, r in rows.items():
            p = rows.get(f"{int(x[:2]) - 1:02d}{x[2:]}") or {}
            for k in [k for k in r if k[0] == "f"]:
                y = rate(r[k], p.get(k))
                if y is not None:
                    r[k + "_yoy"] = y
        T["fk"] = [rows[x] for x in sorted(rows)][-40:]
    return T, C


def fine(q10, f):
    """10년 분기표(q10)에 둘째 자리로 잘려 있는 1억 달러 미만 값을 SEC 원자료의 같은 값으로 — 잘린 매출로 이익률·구분 합을 재면 작은 회사가 어긋난다"""
    raw = {r["x"]: r for r in (f or {}).get("q", [])}
    for z in q10.get("q", []):
        for a, b in (("s", "sales"), ("g", "gp"), ("sg", "sga"), ("o", "op"), ("n", "net")):
            v = amt(raw.get(z["p"], {}).get(b))
            if v is not None and z.get(a) is not None and abs(v) < 1 and abs(v - z[a]) <= 0.0051:
                z[a] = v
    return q10


def one(tk, meta, dic):
    TICK[0] = tk
    alien = tk in OTHER      # SEC 자료가 다른 회사 것 — 회사가 직접 낸 자료(us_kd_foreign.json·us_ir)만 쓴다
    f = None if alien else load(os.path.join(KEEP, tk + ".json.gz"))
    if f and tk in START:
        f["a"] = [r for r in f["a"] if r["end"] >= START[tk]]
    fr = FRN.get(tk)
    if fr:
        f = dict(f or {"a": []}, cur=fr["cur"], q=foreign_q(fr, (f or {}).get("q") or ()))
    q10 = {} if alien else fine(load(os.path.join(DUS, "q10", tk + ".json"), {}) or {}, f)
    if f and f.get("q") and q10.get("q"):      # SEC 숫자 창구에 늦는 최신 분기 — 실적 발표문 손익표 값(us_kd_kpi.py late, 1년 전 칸으로 확인한 것)
        for x, r in sorted((LATE.get(tk) or {}).items()):
            if x > f["q"][-1]["x"]:
                f["q"].append({"x": x, "e": r["e"], "end": r["end"]})
            if x > q10["q"][-1]["p"]:
                q10["q"].append({"p": x, "e": r["e"], "s": r.get("s"), "o": r.get("o"), "n": r.get("n")})
    cur = (f or {}).get("cur") or "USD"
    cur0 = not q10.get("q")      # 스크리닝 분기 표가 없는 외국 회사
    if not q10.get("q") and any(r.get("sales") for r in (f or {}).get("q", [])):
        q10 = {"q": [{"p": r["x"], "e": r["e"], **{a: amt(r.get(b)) for a, b in (("s", "sales"), ("g", "gp"), ("sg", "sga"), ("o", "op"), ("n", "net"))}} for r in f["q"]]}
    FX[0] = tk in FIX or tk in ADDT
    tb = {} if alien else tables(tk, cur)
    if not f and not tb and not us_ir.load(tk):      # 바탕 자료가 없어도 회사 IR 자료가 있으면 그것만으로 만든다
        return None
    for o in tb.values() if fr else ():      # 분기 표는 아래 foreign_kd 가 만든다. 연간 줄 이름만 바로잡는다
        for k in ("rev", "op"):
            o[k] = {(fr.get("alias") or {}).get(n, n): {c: v for c, v in m.items() if c[2] == 12} for n, m in o[k].items()}
    ends = {r["end"]: r for r in (f or {}).get("q", [])}
    fye = sorted(r["end"] for r in (f or {}).get("a", []))

    def xq(e):   # 분기 끝 날짜 → (분기 이름, 연 이름, 결산 달)
        k = min(ends, key=lambda x: abs((D(x) - D(e)).days)) if ends else None
        if k and abs((D(k) - D(e)).days) <= 10:
            r = ends[k]
            return r["x"], "20" + r["x"][:2], r["e"]
        t = D(e)
        m = t.year * 12 + t.month - 1 - (1 if t.day <= 10 else 0) - 1
        i = m // 12 * 4 + m % 12 // 3
        x = f"{i // 4 % 100:02d}.{i % 4 + 1}Q"
        return x, "20" + x[:2], (t - timedelta(days=8) if t.day <= 7 else t).strftime("%Y-%m")
    qs = {r["p"]: r.get("s") for r in q10.get("q", [])}
    T, C = axis_tables(tk, tb, xq, dic, qs)
    if fr:
        T, C = foreign_kd(fr, xq, dic, qs, T, C)
    lastq = max((x for x, v in qs.items() if v), default="")
    if FX[0] and lastq and not any("별 매출(분기)" in c["t"] and any(r["x"] == lastq and r.get(l["k"]) is not None for r in T[c["d"]] for l in c["lines"]) for c in C):
        t2 = others(tk, cur, qs, xq)
        nz = lambda k: re.sub(r"[^a-z0-9]", "", clean(k).lower().replace(" and ", " ").replace("&", ""))
        for ax2, o2 in list(t2.items()):      # 줄 이름이 이미 있는 부문·제품 줄과 같으면(태그 축만 바뀐 회사) 그 줄에 이어 붙인다
            for ax in ("segment", "product"):
                if ax not in tb:
                    continue
                nm = {nz(k): k for k in tb[ax]["rev"]}
                if sum(nz(k) in nm for k in o2["rev"]) >= 2 and sum(nz(k) not in nm for k in o2["rev"]) <= 1:
                    for k, m in o2["rev"].items():
                        w = tb[ax]["rev"].setdefault(nm.get(nz(k), k), {})
                        for c, v in m.items():
                            w.setdefault(c, v)
                    for c, v in o2["tot"].items():
                        tb[ax]["tot"].setdefault(c, v)
                    del t2[ax2]
                    T, C = axis_tables(tk, tb, xq, dic, qs)
                    break
        T2, C2 = axis_tables(tk, t2, xq, dic, qs, axes=AX2)
        ok2 = {c["d"] for c in C2 if "별 매출(분기)" in c["t"] and "겹치거나" not in c["src"] and sum(r.get(c["lines"][0]["k"]) is not None for r in T2[c["d"]][-6:]) >= 3}
        C2 = [c for c in C2 if c["d"] in ok2]
        for sec in {c["sec"] for c in C2}:      # 남은 구분이 하나면 「옛 구분」 꼬리말을 뗀다
            if len({c["d"] for c in C2 if c["sec"] == sec and "(분기)" in c["t"]}) == 1:
                for c in C2:
                    if c["sec"] == sec:
                        c["t"] = c["t"].replace("(옛 구분)", "").replace("(다른 구분)", "")
        if any(c["sec"] == "key" for c in C2):      # 핵심 그래프는 살아 있는 구분 것으로
            C = [c for c in C if c["sec"] != "key"]
        T.update({k: v for k, v in T2.items() if k in ok2})
        C = C2 + C
    Q = screen((f or {}).get("q", []), (f or {}).get("a", []))[-40:]
    q = fin_rows(Q, lambda r: {"x": r["x"], "e": r["e"]}, lambda x: qs.get(x))
    seen = {}
    for r in q:
        seen[r["x"]] = r
    q = sorted(seen.values(), key=lambda r: r["x"])
    gm = {r["p"]: r for r in q10.get("q", [])}
    for r in q:
        g = gm.get(r["x"])
        if g and g.get("s"):
            for k, n in (("s", "sales"), ("g", "gp"), ("sg", "sga"), ("o", "op"), ("n", "net")):
                if g.get(k) is not None:
                    r[n] = g[k]
            r["gpm"], r["opm"], r["npm"], r["sga_ratio"] = pc(g.get("g"), g["s"]), pc(g.get("o"), g["s"]), pc(g.get("n"), g["s"]), pc(g.get("sg"), g["s"])
            for k in ("gpm", "opm", "npm", "sga_ratio"):
                if r[k] is None:
                    del r[k]
    Ya = (f or {}).get("a", [])[-10:]
    ysales = {xq(r["end"])[1]: amt(r.get("sales")) for r in Ya}
    if tk in TOTAL:      # 연간 매출도 고객 계약 매출만일 수 있다 — 같은 달에 끝나는 분기 넷의 합(총매출)과 다르면 그 합으로
        for r in Ya:
            x = xq(r["end"])
            e4 = [z for z in q10.get("q", []) if z["e"] <= x[2]][-4:]
            if len(e4) == 4 and e4[-1]["e"] == x[2] and all(z.get("s") for z in e4) and ysales[x[1]] and abs(sum(z["s"] for z in e4) / ysales[x[1]] - 1) > 0.04:
                ysales[x[1]] = amt(sum(z["s"] for z in e4) * 1e8)
    y = fin_rows(Ya, lambda r: {"x": xq(r["end"])[1], "e": xq(r["end"])[2]}, lambda x: ysales.get(x))
    # 연간 재무제표 — 분기 넷의 합(q10)과 1% 안에서 맞는 해가 2개 이상이고 어긋난 해가 없을 때만
    a, bad, good = [], 0, 0
    for r in Ya:
        x = xq(r["end"])
        o = {"x": x[1], "e": x[2]}
        for k in ("sales", "gp", "sga", "op", "net"):
            if r.get(k) is not None:
                o[k] = amt(r[k])
        e4 = [z for z in q10.get("q", []) if z["e"] <= x[2]][-4:]
        if len(e4) == 4 and e4[-1]["e"] == x[2] and all(z.get("s") for z in e4) and o.get("sales"):
            if abs(sum(z["s"] for z in e4) - o["sales"]) <= max(0.01 * o["sales"], sum(0.0051 for z in e4 if z["s"] < 1 and z["s"] == round(z["s"], 2))):
                good += 1
            elif not fr:
                bad += 1
                o["sales"] = None
        a.append(o)
    a = [r for r in a if r.get("sales")]
    if q10.get("ob"):
        for r in a:
            r.pop("op", None)
    for i, r in enumerate(a):
        p = next((z for z in a if z["x"] == str(int(r["x"]) - 1)), None)
        r["opm"] = pc(r.get("op"), r["sales"])
        if p:
            r["sales_yoy"], r["op_yoy"], r["net_yoy"] = rate(r["sales"], p["sales"]), rate(r.get("op"), p.get("op")), rate(r.get("net"), p.get("net"))
    if len(q) < 4 and len(a) > 1:      # 분기 숫자가 어쩌다 한둘만 있는 연간 공시 회사
        q = []
    if q:
        T["q"] = q
    if len(y) > 1:
        T["y"] = y
    if len(a) > 1 and (fr or good >= 1 and bad <= 1 or not q or (not good and not bad and cur0)):
        T["a"] = [{k: v for k, v in r.items() if v is not None} for r in a]
    S = fr["src"] if fr else "분기 보고서(SEC)"
    SY = "연간 보고서(SEC) · 회계연도"

    def add(sec, t, k, bars, lines=(), need=4, d="q", df=None):
        rows = q if d == "q" else y
        ks = [b["k"] for b in bars] or [l["k"] for l in lines]
        if not any(cnt(rows, z) >= (need if d == "q" else 2) and recent(rows, z, 6 if d == "q" else 2) for z in ks):
            return
        ls = [l for l in lines if cnt(rows, l["k"]) >= 2]
        bs = [b for b in bars if cnt(rows, b["k"]) >= 1]
        c = {"sec": sec, "t": t, "d": d, "src": S if d == "q" else SY}
        if bs:
            c["bars"] = bs
        if ls:
            c["lines"] = ls
        if df:
            c["def"] = df
        C.append(c)
    if not q and len(a) > 1:      # 1년에 한 번만 숫자를 내는 외국 회사 — 연간 그림을 대신 넣는다
        n0 = len(C)
        for sec, t, k, ls, d in (("실적 추이", "연간 이익률", "opm", [B("opm", "영업이익률", "%")], "a"),):
            if cnt(a, k) >= 2:
                C.append({"sec": sec, "t": t, "d": d, "lines": ls, "src": SY})
        for sec, t, k, lab in (("현금흐름", "연간 영업현금흐름", "ocf", "영업현금흐름"), ("재무", "재고자산(연말)", "inventory", "재고"), ("재무", "자기자본(연말)", "equity", "자기자본"), ("투자", "연간 감가상각비", "da", "감가상각비")):
            add(sec, t, k, [B(k, lab)], d="y")
        add("재무", "현금과 총차입금(연말)", "cash", [B("cash", "현금·단기투자"), B("debt_total", "총차입금")], d="y")
    if fr and q:      # 분기 자료에 재무상태표가 없는 회사(버드와이저는 반기만) — 연말 잔액 그림을 남긴다
        if cnt(q, "inventory") < 4:
            add("재무", "재고자산(연말)", "inventory", [B("inventory", "재고")], d="y")
        if cnt(q, "cash") < 4 or cnt(q, "debt_total") < 4 and cnt(y, "debt_total") >= 2:
            add("재무", "현금과 총차입금(연말)", "cash", [B("cash", "현금·단기투자"), B("debt_total", "총차입금")], d="y")
    fin = cnt(q, "nii") >= 8 and recent(q, "nii", 6) and cnt(q, "deps") >= 8
    if fin:
        add("은행", "순이자이익", "nii", [B("nii", "순이자이익")], [Y("nii")])
        add("은행", "비이자이익", "nonii", [B("nonii", "비이자이익")])
        add("은행", "대손충당금 전입", "prov", [B("prov", "대손충당금 전입")])
        add("은행", "대출(분기 말)", "loans", [B("loans", "대출")], [Y("loans")])
        add("은행", "예금(분기 말)", "deps", [B("deps", "예금")], [Y("deps")])
    if cnt(q, "prem") >= 8:
        add("보험", "보험료 수익", "prem", [B("prem", "보험료 수익")], [Y("prem")])
        add("보험", "투자이익", "ninv", [B("ninv", "투자이익")])
    add("key" if not fin else "수주", "수주잔고", "rpo", [B("rpo", "수주잔고")], [Y("rpo")], df="이미 계약했지만 아직 매출로 잡지 않은 금액(잔여 이행의무)")
    add("수주", "선수금(계약부채)", "defr", [B("defr", "선수금")], [Y("defr")], df="돈은 먼저 받고 아직 제공하지 않은 몫")
    add("실적 추이", "이익률", "opm", [], [B("gpm", "매출총이익률", "%"), *([] if q10.get("ob") else [B("opm", "영업이익률", "%")]), B("npm", "순이익률", "%")])
    add("실적 추이", "판관비율", "sga_ratio", [], [B("sga_ratio", "매출 대비 판관비", "%")])
    add("투자", "연구개발비", "rnd", [B("rnd", "연구개발비")], [dict(B("rnd_r", "매출 대비", "%"), r=1)])
    add("투자", "연간 연구개발비", "rnd", [B("rnd", "연구개발비")], [dict(B("rnd_r", "매출 대비", "%"), r=1)], d="y")
    if not fin:
        add("투자", "설비투자", "capex", [B("capex", "설비투자")], [dict(B("capex_r", "매출 대비", "%"), r=1)])
        add("투자", "연간 설비투자", "capex", [B("capex", "설비투자")], [dict(B("capex_r", "매출 대비", "%"), r=1)], d="y")
        add("투자", "감가상각비", "da", [B("da", "감가상각비")])
    add("투자", "주식보상비용", "sbc", [B("sbc", "주식보상비용")], [dict(B("sbc_r", "매출 대비", "%"), r=1)], df="직원에게 돈 대신 주식으로 준 보수")
    if not fin:
        add("현금흐름", "잉여현금흐름", "fcf", [B("fcf", "잉여현금흐름")], [dict(B("fcf_r", "매출 대비", "%"), r=1)], df="영업으로 번 현금 − 설비투자")
        add("현금흐름", "영업현금흐름", "ocf", [B("ocf", "영업현금흐름")])
        add("현금흐름", "연간 잉여현금흐름", "fcf", [B("fcf", "잉여현금흐름")], [dict(B("fcf_r", "매출 대비", "%"), r=1)], d="y")
        add("재무", "현금과 총차입금", "cash", [B("cash", "현금·단기투자"), B("debt_total", "총차입금")])
        add("재무", "재고자산", "inventory", [B("inventory", "재고")], [Y("inventory")])
        add("재무", "매출채권", "ar", [B("ar", "매출채권")], [Y("ar")])
    add("재무", "자기자본", "equity", [B("equity", "자기자본")])
    add("주주환원", "자사주 매입·배당", "bb", [B("bb", "자사주 매입"), B("div", "배당")])
    add("주주환원", "연간 자사주 매입·배당", "bb", [B("bb", "자사주 매입"), B("div", "배당")], d="y")
    kp = None if alien else load(os.path.join(KPI, tk + ".json"))
    if kp:
        T.update(kp["tables"])
        C = [c for c in kp["charts"] if not same(kp["tables"]["kpi"], c, T, C)] + C
    # 일본 데이터 칸과 같은 구성(사용자 2026-12-24) — 재무는 이익률·현금과 총차입금·재고 + 연구개발비·설비투자·잉여현금흐름만. 회사·업종 고유 지표는 빼지 않는다
    adv = [(r["defr"], r["sales"]) for r in T.get("q", [])[-4:] if r.get("defr") and r.get("sales")]      # 선수금은 매출의 20%가 넘는 회사(구독·수주형)만
    C = [c for c in C if c["sec"] == "사업 지표" or c["sec"] != "주주환원" and c["t"] not in LESS and (c["t"] != "선수금(계약부채)" or adv and adv[-1][0] >= adv[-1][1] * 0.2)]
    one_ = set()
    C = [c for c in C if c["sec"] != "key" or not (c["t"] in one_ or one_.add(c["t"]))]
    for c in C:
        if c["t"] in ("이익률", "연간 이익률") and len(c["lines"]) == 1:
            c["t"] = c["t"].replace("이익률", c["lines"][0]["l"])
    T, C = us_ir.apply(tk, T, C, xq)      # 회사 IR 자료를 직접 읽어 옮긴 데이터(tools/us_ir/<티커>.json)
    use = {z["k"] for c in C if c["d"] in ("q", "y") for z in (c.get("bars") or []) + (c.get("lines") or [])} | {"x", "e", "sales"}
    for z in ("q", "y"):
        if z in T:
            T[z] = [{k: v for k, v in r.items() if k in use} for r in T[z]]
            if z == "y" and not any(c["d"] == "y" for c in C):
                del T[z]
    order = ["key", "사업 지표", "파이프라인", "부문", "제품·서비스", "최종 시장", "고객", "판매 경로", "계약 방식", "매출 종류", "지역", "은행", "보험", "수주", "실적 추이", "비용 구성", "회사 목표", "투자", "현금흐름", "재무", "주주환원"]
    C.sort(key=lambda c: order.index(c["sec"]) if c["sec"] in order else 1)
    if not C:
        return None
    lq = (q or [{}])[-1].get("x") or max((r["x"] for t in T.values() for r in t if "Q" in r["x"]), default="")
    fm = int(fye[-1][5:7]) if fye else None
    doc = {"c": tk, "m": "us", "n": meta.get("name") or tk, "asof": datetime.now(KST).strftime("%Y-%m-%d"), "latest": lq or "연간", "unit": "금액 억달러",
            "annual_src": ("회사 발표 자료" if alien else "연간 보고서(SEC)") + (f" · {int(xq(fye[-1])[2][5:7])}월 결산" if fye else ""), "tables": T, "charts": C}
    if tk in MERGED:                      # 합병 회사 — 그래프마다 어느 회사 숫자인지 출처에 적는다
        fin, biz = MERGED[tk]
        for c in C:
            if c["d"] in ("q", "y"):
                c["src"] = c["src"] + " · " + fin
            elif c["d"] == "kpi":
                c["src"] = biz + " " + c["src"]
    doc = plus0(doc)
    if cur != "USD":
        doc = json.loads(json.dumps(doc, ensure_ascii=False).replace("억달러", CUR.get(cur, "억" + cur)))
    return doc


# 재무 숫자를 이어받은 회사, 사업 지표를 낸 회사(tools/us_gap.py 의 HIST 와 짝). 합병 뒤 회사가 새 지표를 내면 둘째 값을 고친다
MERGED = {"VMRK": ("2026년 8월 합병 전은 아발론베이", "합병 전 에쿼티 레지덴셜")}
LESS = {"판관비율", "매출채권", "자기자본", "자기자본(연말)", "감가상각비", "연간 감가상각비", "주식보상비용", "영업현금흐름", "연간 영업현금흐름"}


def same(K, c, T, C):
    """발표 자료에서 뽑은 금액 줄이 부문·제품 매출이나 손익에 이미 있나 — 겹치는 최근 분기가 전부 1.2% 안이면 같은 줄.
    그 줄이 먼저 끊겨서 최근 두 분기 이상을 발표 자료만 갖고 있으면 지우지 않는다(LSF, 2026-12-28)"""
    b = (c.get("bars") or [{}])[0]
    if b.get("u") != "억달러":
        return False
    v = {r["x"]: r[b["k"]] for r in K if r.get(b["k"]) is not None}
    for o in C:
        if o.get("d") == "y" or o["d"] not in T:
            continue
        for z in (o.get("bars") or []) + (o.get("lines") or []):
            w = {r["x"]: r.get(z["k"]) for r in T[o["d"]] if "Q" in r["x"]}
            q = sorted(x for x in v if w.get(x))[-6:]
            if len(q) >= 4 and sum(x > q[-1] for x in v) < 2 and all(abs(v[x] - w[x]) <= abs(w[x]) * 0.012 + 0.006 for x in q):
                return True
    return False


def plus0(o):
    """-0.0 → 0.0 (아주 작은 음수를 반올림하면 생긴다)"""
    if isinstance(o, dict):
        return {k: plus0(v) for k, v in o.items()}
    if isinstance(o, list):
        return [plus0(v) for v in o]
    return 0.0 if isinstance(o, float) and o == 0 else o


def work(a):
    MISS.clear()
    return one(*a), dict(MISS)


def main(codes):
    dic = load(KO, {}) or {}
    st = {s["tk"]: s for s in load(os.path.join(DUS, "all.json"))["stocks"]}
    os.makedirs(OUT, exist_ok=True)
    ix = load(os.path.join(OUT, "index.json"), {}) or {}
    n, none, ax, nc, new = 0, [], 0, [], {}
    from concurrent.futures import ProcessPoolExecutor
    if codes == ["NEW"]:      # 부문 응답·전사 숫자·지표가 파일보다 새것인 회사만
        mt = lambda f: os.path.getmtime(f) if os.path.exists(f) else 0
        wk = {}
        for f in os.scandir(WIKI):
            t = f.name.split("__")[0]
            wk[t] = max(wk.get(t, 0), f.stat().st_mtime)
        codes = [t for t in st if max(wk.get(t.replace(".", "-"), 0), mt(os.path.join(KEEP, t + ".json.gz")), mt(os.path.join(KPI, t + ".json"))) > mt(os.path.join(OUT, t + ".json"))]
        if not codes:
            return print("새로 받은 회사 없음")
    codes = codes or list(st)
    jobs = [(tk, st.get(tk, {}), dic) for tk in codes]
    if len(jobs) < 300:      # 메모리가 모자란 컴퓨터라 적을 땐 한 줄로
        res = [work(j) for j in jobs]
    else:
        with ProcessPoolExecutor(2) as ex:
            res = list(ex.map(work, jobs, chunksize=8))
    for tk, (d, miss) in zip(codes, res):
        for k, v in miss.items():
            MISS[k] = MISS.get(k, 0) + v
        p = os.path.join(OUT, tk + ".json")
        if not d:
            none.append(tk)
            continue
        old = load(p)
        if old and repr({k: v for k, v in old.items() if k != "asof"}) == repr({k: v for k, v in d.items() if k != "asof"}):      # repr — -0.0 과 0.0 도 다르게 본다
            d = old
        else:
            json.dump(d, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, separators=(",", ":"))
            new[tk] = datetime.now(KST).strftime("%Y%m%d%H%M")
        n += 1
        nc.append(len(d["charts"]))
        ax += any(c["sec"] in ("부문", "제품·서비스", "지역") for c in d["charts"])
    lk = os.path.join(ROOT, "tools", "xbrl_cache", "_us_kd_index.lock")      # 여러 세션이 같이 만들 때 서로의 줄을 지우지 않게 — 다시 읽어 내 줄만 바꾼다
    for _ in range(100):
        try:
            os.close(os.open(lk, os.O_CREAT | os.O_EXCL))
            break
        except FileExistsError:
            if time.time() - os.path.getmtime(lk) > 60:
                os.remove(lk)
            time.sleep(0.2)
    ip = os.path.join(OUT, "index.json")
    ix = load(ip, {}) or ix
    ix.update(new)
    json.dump(ix, open(ip + ".tmp", "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=0, sort_keys=True)
    os.replace(ip + ".tmp", ip)
    os.path.exists(lk) and os.remove(lk)
    json.dump(dict(sorted(MISS.items(), key=lambda x: -x[1])), open(os.path.join(ROOT, "tools", "xbrl_cache", "_us_todo", "ko_missing.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    nc.sort()
    print("만듦", n, "· 부문·제품·지역 있음", ax, "· 그래프 중간값", nc[len(nc) // 2] if nc else 0, "· 한국어 없는 이름", len(MISS), "· 자료 없음", len(none), none[:30])
