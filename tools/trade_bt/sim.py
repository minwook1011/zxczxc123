# 계좌 시뮬레이션: 하락장 날 나온 추천(상위 3테마 × 대장 2종목)을 K칸 계좌로 사고, 손절/익절/보유일 1,320개 조합별 누적 수익·최대 낙폭. 사용: python -X utf8 sim.py 6 bear  /  python -X utf8 sim.py 6 rand1,rand2,rand3 (무작위 대조군)
import json, os, sys, heapq
import numpy as np, pandas as pd

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")   # bt.py가 만든 entries.csv·regime.csv 사용
COST = 0.0025
MAXH = 40
K = int(sys.argv[1]) if len(sys.argv) > 1 else 6
SETS = sys.argv[2].split(",") if len(sys.argv) > 2 else ["bear"]

ent = pd.read_csv(f"{D}/entries.csv", dtype={"d": str, "c": str})
th = json.load(open(f"{D}/themes.json", encoding="utf-8"))
allc = sorted({c for t in th.values() for c in t["codes"]} | set(ent.c))
px = {}
for c in allc:
    p = f"{D}/px/{c}.json"
    if not os.path.exists(p):
        continue
    j = json.load(open(p))
    if len(j["px"]) < 300:
        continue
    df = pd.DataFrame(j["px"], columns="d o h l c v".split()).set_index("d")
    px[c] = df[df["c"] > 0]
codes = sorted(px)
reg = pd.read_csv(f"{D}/regime.csv", dtype={"d": str}).set_index("d")
dates = [d for d in reg.index if d >= "20080101"]
didx = {d: i for i, d in enumerate(dates)}
def M(k):
    return pd.DataFrame({c: px[c][k] for c in codes}).reindex(dates)
C = M("c"); O = M("o"); O = O.where(O > 0, C); H = M("h"); L = M("l")
Oa, Ha, La, Ca = O.values, H.values, L.values, C.values
ci = {c: i for i, c in enumerate(codes)}
live60 = (C.notna() & C.shift(60).notna()).values
def rand(E, seed):
    rng = np.random.default_rng(seed); out = []
    for d, n in E.groupby("d", sort=True).size().items():
        pool = np.where(live60[didx[d]])[0]
        for j in rng.choice(pool, size=min(n, len(pool)), replace=False):
            out.append((d, codes[j], "rand"))
    return pd.DataFrame(out, columns=["d", "c", "g"])

def paths(E):
    n = len(E); P = np.full((4, n, MAXH), np.nan); ok = np.zeros(n, bool); i0 = np.zeros(n, int)
    for r, (d, c) in enumerate(zip(E.d, E.c)):
        i, j = didx[d] + 1, ci[c]
        if i + MAXH > len(dates):
            continue
        e = Oa[i, j]
        if not np.isfinite(e) or e <= 0:
            continue
        for q, A in enumerate((Oa, Ha, La, Ca)):
            P[q, r] = A[i:i + MAXH, j] / e
        ok[r] = True; i0[r] = i
    for q in range(4):
        P[q] = pd.DataFrame(P[q].T).ffill().bfill().values.T
    return P, ok, i0

def sim(P, sl, tp, hd):
    o, h, l, c = (P[q][:, :hd] for q in range(4))
    n = o.shape[0]; INF = hd + 1; k = np.arange(hd)[None, :]
    if sl:
        gap = (o <= 1 - sl) & (k > 0); hit = l <= 1 - sl
        fs = np.where(hit.any(1), hit.argmax(1), INF)
    else:
        fs = np.full(n, INF); gap = np.zeros_like(o, bool)
    if tp:
        gapu = (o >= 1 + tp) & (k > 0); hitu = h >= 1 + tp
        ft = np.where(hitu.any(1), hitu.argmax(1), INF)
    else:
        ft = np.full(n, INF); gapu = np.zeros_like(o, bool)
    r = c[:, -1] - 1; rows = np.arange(n)
    s_first = (fs <= ft) & (fs < INF); t_first = (ft < fs) & (ft < INF)
    fsi = np.minimum(fs, hd - 1); fti = np.minimum(ft, hd - 1)
    r = np.where(s_first, np.where(gap[rows, fsi], o[rows, fsi] - 1, -sl if sl else 0), r)
    r = np.where(t_first, np.where(gapu[rows, fti], o[rows, fti] - 1, tp if tp else 0), r)
    xk = np.where(s_first, fsi, np.where(t_first, fti, hd - 1))
    return r - COST, xk

def account(E, i0, r, xk, cpath):
    """슬롯 K개. 진입은 신호 다음날 시가, 청산일 다음날부터 슬롯 재사용. 계좌는 매일 종가로 평가."""
    nD = len(dates)
    val = np.zeros(nD)          # 열린 포지션 평가액 합(날짜별)
    cash_delta = np.zeros(nD)   # 실현 손익이 현금에 들어오는 날
    eq = 1.0                    # 실현 기준 계좌(사이즈 계산용)
    free_at = []                # heap: (슬롯이 비는 날 index)
    open_n = 0; held = {}       # 종목 → 청산일
    pending = []                # heap: (청산일, 손익)
    taken = []
    for t in range(len(E)):
        i = i0[t]
        while pending and pending[0][0] < i:
            _, pnl = heapq.heappop(pending); eq += pnl; open_n -= 1
        c = E.c.iat[t]
        if open_n >= K or held.get(c, -1) >= i:
            continue
        size = eq / K; x = i + xk[t]
        val[i:x] += size * (cpath[t, :xk[t]] - 1)   # 청산 전날까지는 종가 평가
        cash_delta[x] += size * r[t]                # 청산일에 실현
        heapq.heappush(pending, (x, size * r[t])); open_n += 1; held[c] = x
        taken.append(t)
    curve = 1 + np.cumsum(cash_delta) + val
    return curve, np.array(taken)

def mdd(curve):
    pk = np.maximum.accumulate(curve); return (curve / pk - 1).min()

SLS = [0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.10, 0.12, 0.15, 0.20, None]
TPS = [0.03, 0.05, 0.07, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30, 0.40, None]
HOLDS = [1, 2, 3, 5, 7, 10, 15, 20, 30, 40]
SPLIT = max(i for d, i in didx.items() if d <= "20161231")
cur0 = didx[min(d for d in dates if d >= "20260601" and reg.at[d, "bear"])]

rows = []
for g in SETS:
    if g.startswith("rand"):
        E = rand(ent[ent.g == "bear"], int(g[4:]))
    else:
        E = ent if g == "all" else ent[ent.g == g]
    P, ok, i0 = paths(E)
    E = E[ok].reset_index(drop=True); P = P[:, ok]; i0 = i0[ok]
    yrs = len(set(d[:4] for d in E.d))
    for sl in SLS:
        for tp in TPS:
            for hd in HOLDS:
                r, xk = sim(P, sl, tp, hd)
                curve, tk = account(E, i0, r, xk, P[3])
                rr = r[tk]
                # 지금 구간(2026.06~)만 따로: 그 날 계좌를 1로 놓고
                cur = curve[cur0:] / curve[cur0 - 1]
                rows.append({"g": g, "sl": sl, "tp": tp, "hold": hd, "trades": len(tk),
                             "total%": (curve[-1] - 1) * 100, "mdd%": mdd(curve) * 100,
                             "win%": (rr > 0).mean() * 100, "avg%": rr.mean() * 100,
                             "pl": rr[rr > 0].mean() / -rr[rr <= 0].mean() if (rr <= 0).any() and (rr > 0).any() else np.nan,
                             "now%": (cur[-1] - 1) * 100, "now_mdd%": mdd(cur) * 100,
                             "pre17%": (curve[SPLIT] - 1) * 100,
                             "post17%": (curve[-1] / curve[SPLIT] - 1) * 100})
    print(g, "끝", file=sys.stderr)
R = pd.DataFrame(rows)
R.to_csv(f"{D}/sim_K{K}_{'_'.join(SETS)}.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
for g in SETS:
    x = R[R.g == g].sort_values("total%", ascending=False)
    print(f"\n== {g} K={K} 누적 수익 상위 15")
    print(x.head(15).round(2).to_string(index=False))
    print(f"\n== {g} 하위 5")
    print(x.tail(5).round(2).to_string(index=False))
