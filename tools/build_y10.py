# -*- coding: utf-8 -*-
"""연간 매출·영업이익 그래프의 10년째를 채우는 작은 표 — 2026-12-22 사용자(10년치). 토큰 안 씀, 받지 않음.

  결과  docs/data/jp/y10.json  {"u":"억엔","c":{코드:[[결산 연도, 매출, 영업이익], …]}}
        q10(분기 40개)은 3월 결산 회사면 첫 해가 반쪽이라 온전한 해가 9개뿐이다. 그 앞 두 해를
        남겨 둔 결산단신 숫자(tools/xbrl_cache/_q10/, build_q10.py 가 만든 것)의 연간 누계·전년 칸에서 읽는다.
        지난 해 값이라 한 번 만들면 바뀌지 않는다. 새 회사가 늘었을 때만 다시 돌린다.
  python -X utf8 tools/build_y10.py
"""
import glob, gzip, json, os
from datetime import date

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
S = ("NetSales", "OperatingRevenues", "Revenue", "Revenues", "NetSalesIFRS", "RevenueIFRS", "SalesIFRS", "OrdinaryRevenuesBK", "OrdinaryRevenuesIN", "OperatingRevenuesSE", "GrossOperatingRevenues", "TotalRevenuesUS", "NetSalesUS", "TotalRevenuesIFRS", "OperatingRevenuesIFRS")
O = ("OperatingIncome", "OperatingIncomeIFRS", "OperatingIncomeUS")


def main():
    out, chk, bad = {}, 0, 0
    for p in glob.glob(os.path.join(R, "tools", "xbrl_cache", "_q10", "*.json.gz")):
        c = os.path.basename(p).split(".")[0]
        q = os.path.join(R, "docs", "data", "jp", "q10", c + ".json")
        if not os.path.exists(q):
            continue
        Q = json.load(open(q, encoding="utf-8"))["q"]
        by = {}
        for r in Q:
            by.setdefault(r["p"][:2], []).append(r)
        full = {2000 + int(y): v for y, v in by.items() if len(v) == 4 and all(x["s"] is not None for x in v)}
        if not full:
            continue
        first, got = min(full), {}
        K = json.loads(gzip.open(p).read())
        ends = {}                                   # 끝난 날 → 그 결산의 길이(날). 결산기를 바꿔 9개월뿐인 해를 가려낸다
        for d in K.values():
            if d.get("cur"):
                a, b = (date.fromisoformat(x) for x in d["cur"])
                ends[b.toordinal()] = max(ends.get(b.toordinal(), 0), (b - a).days)
        for k in sorted(K):
            d = K[k]
            if not d.get("cur"):
                continue
            a, b = (date.fromisoformat(x) for x in d["cur"])
            if not 350 <= (b - a).days <= 380:      # 열두 달짜리 결산만
                continue
            s = next((d["S"][t] for t in S if d["S"].get(t)), None)
            o = next((d["S"][t] for t in O if d["S"].get(t)), None)
            if not s:
                continue
            for i, y in ((0, b.year), (1, b.year - 1)):
                own = [v for e, v in ends.items() if abs(e - (b.toordinal() - 365)) <= 20]
                if i and own and max(own) < 350:     # 전년 칸이 열두 달이 아님
                    continue
                if len(s) > i and s[i] is not None:
                    got[y] = [s[i] / 1e8, o[i] / 1e8 if o and len(o) > i and o[i] is not None else None]   # 뒤에 나온 결산단신의 전년 칸(소급 반영)이 이긴다
        # 겹치는 해가 분기 합과 맞는 회사만(결산기·회계 기준이 바뀐 회사는 뺀다)
        t = sum(x["s"] for x in full[first])
        if first in got:
            chk += 1
            if not t or abs(got[first][0] / t - 1) > 0.02:
                bad += 1
                continue
        else:
            continue
        rows = [[y, round(got[y][0], 2), None if got[y][1] is None else round(got[y][1], 2)] for y in (first - 2, first - 1) if y in got]
        rows = [r for i, r in enumerate(rows) if r[0] == first - 1 or (len(rows) > i + 1)]
        g = t / rows[-1][1] - 1 if rows and rows[-1][1] > 0 else 9
        if rows and g > -0.4 and (g < 0.6 or t < 300):      # 매출을 세는 기준이 바뀐 회사(상사 총액 → 순액 등)는 뺀다
            out[c] = rows
    f = os.path.join(R, "docs", "data", "jp", "y10.json")
    json.dump({"u": "억엔", "c": out}, open(f, "w", encoding="utf-8", newline=""), ensure_ascii=False, separators=(",", ":"))
    print("회사", len(out), "대조", chk, "안 맞아 뺌", bad, os.path.getsize(f) // 1024, "KB", {k: out.get(k) for k in ("6861", "7203", "7832", "4202")})


if __name__ == "__main__":
    main()
