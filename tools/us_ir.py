# -*- coding: utf-8 -*-
"""회사 IR 자료(연차·분기 보고서 본문과 주석, 실적 보도자료, 발표 자료, 설명회·콘퍼런스 원고)를 직접 읽어 옮긴 데이터 → 「데이터」 칸 그래프.
2026-12-24 사용자: "IR자료에 있는 데이터는 거의 올려야 되는데". 자동으로 뽑은 표만으로는 회사 고유 데이터가 빠져서 만든 층이다.

파일 = tools/us_ir/<티커>.json
{"tk": "MRNA", "at": "2026-12-24",
 "docs": [["2025년 10-K", "https://…"], …],                 읽은 문서
 "none": "찾아봤지만 회사가 내지 않는 것(짧게)",
 "drop": ["지울 기존 그래프 제목"],                           같은 데이터를 더 길고 정확하게 넣을 때만
 "c": [{"t": "유전자 출하량", "s": "사업 지표", "f": "q", "g": "bar", "u": "천 개", "src": "분기 실적 보도자료", "df": "뜻 한 줄(필요할 때)",
        "v": {"유전자 출하량": {"2026-09": 401, …}}}, …]}
 t  짧은 명사 제목(문장·숫자 금지)            s  묶음: SEC 가운데 하나(없으면 「사업 지표」)
 f  q 분기(열쇠 = 분기 마지막 달 YYYY-MM) · y 회계연도(YYYY) · c 그 밖의 비교(임상 결과 등, 열쇠 = 이름표, 순서 그대로)
 g  bar 막대(줄 3개까지) · line 꺾은선(줄 6개까지). 비중은 늘 line(사용자 규칙)
  h  c 그래프에서 머리글에 쓸 칸 이름(없으면 첫 칸)
 u  금액은 「백만달러」로 적으면 억달러로 바꿔 그린다(다른 통화 회사는 자기 통화의 백만 단위). 그 밖은 화면에 보일 단위 그대로(%, 개, 명, 달러 …)
쓰기: python -X utf8 tools/us_ir.py check [티커 …]   형식·값 점검(어긋나면 이유를 찍는다)
"""
import calendar, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "tools", "us_ir")
SEC = ["사업 지표", "파이프라인", "제품·서비스", "부문", "최종 시장", "고객", "지역", "수주", "비용 구성", "회사 목표", "투자", "재무"]


def load(tk):
    p = os.path.join(DIR, tk + ".json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def rate(a, b):
    return round((a / b - 1) * 100, 1) if a is not None and b and b > 0 else None


def fill(rows):
    """분기 줄 사이에 빠진 분기를 빈 줄({"x", "e", "gap": 1})로 — 떨어진 분기가 그래프에서 붙어 보이지 않게(2026-12-28).
    빈 곳은 달 수가 아니라 xq 가 준 분기 이름으로 센다(52·53주 결산·결산월 변경으로 달이 한 칸 어긋나도 분기 이름은 이어진다). 앞뒤로는 늘리지 않는다.
    한 해에 한두 번만 내는 자료는 채우면 거의 빈 그래프가 되므로 그대로: 이웃한 값의 절반 이상이 바로 다음 분기이고, 값이 있는 칸이 30% 이상일 때만 채운다"""
    ix = [int(r["x"][:2]) * 4 + int(r["x"][3]) - 1 for r in rows]
    st = [b - a for a, b in zip(ix, ix[1:])]
    if not st or min(st) < 1 or max(st) == 1:      # 겹치거나 순서가 어긋나면 손대지 않는다
        return rows
    if sum(s == 1 for s in st) * 2 < len(st) or len(ix) < (ix[-1] - ix[0] + 1) * 0.3:
        return rows
    out = rows[:1]
    for r, i, s in zip(rows[1:], ix, st):
        y, m = int(out[-1]["e"][:4]), int(out[-1]["e"][5:7])
        for k in range(1, s):
            n = y * 12 + m - 1 + 3 * k
            out.append({"x": f"{(i + k) // 4:02d}.{(i + k) % 4 + 1}Q", "e": f"{n // 12}-{n % 12 + 1:02d}", "gap": 1})
        out.append(r)
    return out


def cut(rows, n=40):
    """마지막 n 분기 — 잘린 자리가 빈 줄이면 값이 있는 줄부터"""
    rows = rows[-n:]
    while rows and rows[0].get("gap"):
        rows = rows[1:]
    return rows


def apply(tk, T, C, xq):
    """표 T·그래프 C 에 IR 데이터를 더한다. 앞에 놓는다(회사 고유 데이터가 먼저)"""
    d = load(tk)
    if not d:
        return T, C
    drop, new = set(d.get("drop") or []), []
    for i, c in enumerate(d["c"]):
        money = re.match(r"백만 ?(\S*(달러|유로|위안|크로네|엔|파운드|프랑|루블|원))$", c["u"])   # 어느 통화든 억 단위로
        u, names, f = "억" + money[1] if money else c["u"], list(c["v"]), c["f"]
        keys = []
        for m in c["v"].values():
            keys += [k for k in m if k not in keys]
        if f != "c":
            keys.sort()
        rows = []
        for k in keys:
            if f == "q":
                y, mo = int(k[:4]), int(k[5:7])
                a = xq(f"{y}-{mo:02d}-{calendar.monthrange(y, mo)[1]}")
                r = {"x": a[0], "e": a[2]}
            else:
                r = {"x": k}
            for j, n in enumerate(names):
                v = c["v"][n].get(k)
                if v is not None:
                    v = v / 100 if money else v
                    r[f"r{j}"] = round(v, 4 if abs(v) < 1 else 2) if money else v
            rows.append(r)
        bar, one = c["g"] == "bar", len(names) == 1
        o = {"sec": c.get("s") or "사업 지표", "t": c["t"], "d": f"ir{i}", "src": c["src"]}
        if f == "c":
            o["hi"] = keys.index(c["h"]) if c.get("h") in keys else 0
        if c.get("df"):
            o["def"] = c["df"]
        o["bars" if bar else "lines"] = [{"k": f"r{j}", "l": n, "u": u, "c": j} for j, n in enumerate(names)]
        if bar and one and f != "c" and u != "%":
            by = {r["x"]: r for r in rows}
            for r in rows:
                p = by.get(f"{int(r['x'][:2]) - 1:02d}{r['x'][2:]}" if f == "q" else str(int(r["x"]) - 1)) or {}
                g = rate(r.get("r0"), p.get("r0"))
                if g is not None:
                    r["y0"] = g
            if any("y0" in r for r in rows):
                o["lines"] = [{"k": "y0", "l": "YoY", "u": "%", "c": 0, "yoy": 1, "r": 1}]
        T[o["d"]] = cut(fill(rows)) if f == "q" else rows
        new.append(o)
    t = {c["t"] for c in new}
    return T, new + [c for c in C if c["t"] not in drop and not (c["sec"] == "사업 지표" and c["t"] in t)]


def check(tk):
    d, bad = load(tk), []
    if not d:
        return ["파일 없음"]
    if not d.get("docs") or not all(len(x) == 2 and x[1].startswith("http") for x in d["docs"]):
        bad.append("docs: 읽은 문서 이름과 주소가 있어야 함")
    seen = set()
    for c in d.get("c") or []:
        t = c.get("t") or "?"
        miss = [k for k in ("t", "f", "g", "u", "src", "v") if not c.get(k)]
        if miss:
            bad.append(f"{t}: 빠진 칸 {miss}"); continue
        if (c.get("s") or "사업 지표", t, c["f"]) in seen:
            bad.append(f"{t}: 제목이 겹침")
        seen.add((c.get("s") or "사업 지표", t, c["f"]))
        if (c.get("s") or "사업 지표") not in SEC:
            bad.append(f"{t}: 묶음 {c['s']} 없음")
        if len(t) > 26 or re.search(r"[.!?]$|(다|요)$", t):
            bad.append(f"{t}: 제목은 짧은 명사로")
        if len(c["v"]) > (3 if c["g"] == "bar" else 6):
            bad.append(f"{t}: 줄이 너무 많음")
        if ("비중" in t) and c["g"] != "line":
            bad.append(f"{t}: 비중은 꺾은선")
        if re.search("(억|천만|십억).*(달러|엔|위안|유로|원)$", c["u"]):
            bad.append(f"{t}: 금액 단위는 백만달러로")
        for n, m in c["v"].items():
            if c["u"] != "%" and re.search(r"YoY|비중|증가율|이익률|성장률|÷", n):
                bad.append(f"{t}/{n}: 비율이 {c['u']} 그래프에 섞임 — 따로 % 그래프로")
            if not re.search("[가-힣]", n + t):
                bad.append(f"{t}/{n}: 한국어 이름 필요")
            pat = {"q": r"\d{4}-(0[1-9]|1[0-2])$", "y": r"\d{4}$"}.get(c["f"])
            ks = list(m) if c["f"] == "c" else sorted(m)
            if pat and any(not re.match(pat, k) for k in ks):
                bad.append(f"{t}/{n}: 열쇠 형식 {ks[:2]}")
            if c["f"] == "q" and len({int(k[5:7]) % 3 for k in ks if re.match(pat, k)}) > 1:
                bad.append(f"{t}/{n}: 분기 마지막 달이 섞임")
            if any(not isinstance(v, (int, float)) or isinstance(v, bool) for v in m.values()):
                bad.append(f"{t}/{n}: 숫자가 아닌 값")
                continue
            vs = [(k, m[k]) for k in ks]
            for (a, x), (b, y) in zip(vs, vs[1:]):
                if c["f"] != "c" and c["u"] != "%" and x and y and not 0.04 < abs(y / x) < 25:
                    bad.append(f"확인 {t}/{n}: {a} {x} → {b} {y}")
    return bad


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["check"]:
        L = a[1:] or sorted(f[:-5] for f in os.listdir(DIR) if f.endswith(".json"))
        n = 0
        for t in L:
            b = check(t); n += bool(b)
            for x in b:
                print(t, x)
        print(f"점검 {len(L)}곳 · 볼 것이 있는 곳 {n}")
    else:
        print(__doc__)
