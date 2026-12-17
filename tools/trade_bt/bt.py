# 200억 트레이딩 탭 신호 백테스트 — 테마 추천 점수·수급·대장주 + 손절/익절/보유기간 격자
import json, os, glob, sys
import numpy as np, pandas as pd

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")   # px/·themes.json·결과 csv
COST = 0.0025   # 왕복 비용(세금+수수료)

# ---------- 지수·국면
def idx(name):
    r = json.load(open(f"{D}/px/{name}.json"))
    s = pd.DataFrame(r, columns="d o h l c v".split()).set_index("d")
    c = s["c"]
    out = pd.DataFrame({"c": c})
    out["ma200"] = c.rolling(200).mean()
    out["hi250"] = c.rolling(250).max()
    out["dd"] = c / out["hi250"] - 1
    out["below"] = c < out["ma200"]
    return out
KP, KQ = idx("KOSPI"), idx("KOSDAQ")
reg = pd.DataFrame(index=KP.index)
reg["kp_dd"], reg["kq_dd"] = KP["dd"], KQ["dd"].reindex(KP.index)
reg["bear"] = ((KP["dd"] <= -0.20) & KP["below"]) | ((KQ["dd"].reindex(KP.index) <= -0.20) & KQ["below"].reindex(KP.index).fillna(False))
reg["bull"] = (KP["c"] > KP["ma200"]) & (KP["dd"] > -0.10)
def regime(d):
    if d not in reg.index or pd.isna(reg.at[d, "kp_dd"]):
        return None
    return "bear" if reg.at[d, "bear"] else ("bull" if reg.at[d, "bull"] else "mid")

# ---------- 종목
th = json.load(open(f"{D}/themes.json", encoding="utf-8"))
codes = sorted({c for t in th.values() for c in t["codes"]})
O, Hh, L, C, V, F = {}, {}, {}, {}, {}, {}
for c in codes:
    p = f"{D}/px/{c}.json"
    if not os.path.exists(p):
        continue
    j = json.load(open(p))
    if len(j["px"]) < 300:
        continue
    df = pd.DataFrame(j["px"], columns="d o h l c v".split()).set_index("d")
    df = df[df["c"] > 0]
    O[c], Hh[c], L[c], C[c], V[c] = df["o"], df["h"], df["l"], df["c"], df["v"]
    fl = pd.DataFrame.from_dict(j["fl"], orient="index", columns=["f", "i"])
    F[c] = fl
dates = sorted(set().union(*[set(s.index) for s in C.values()]))
dates = [d for d in dates if d >= "20080101"]
def M(dct):
    return pd.DataFrame(dct).reindex(dates)
O, Hh, L, C, V = M(O), M(Hh), M(L), M(C), M(V)
O = O.where(O > 0, C)
amt = C * V / 1e8
fq = pd.DataFrame({c: F[c]["f"] + F[c]["i"] for c in F}).reindex(dates)   # 외국인+기관 순매수 주
flow = fq * C / 1e8                                                        # 억
cols = list(C.columns)
print("종목", len(cols), "기간", dates[0], dates[-1], file=sys.stderr)

r1 = C.pct_change(fill_method=None)
w1 = C / C.shift(5) - 1
vr = V / V.shift(1).rolling(20, min_periods=15).mean()
hi250 = Hh.shift(1).rolling(250, min_periods=200).max()
newhi = (Hh >= hi250)
nh20 = newhi.rolling(20, min_periods=1).max().astype(bool)
off = C / Hh.rolling(250, min_periods=200).max() - 1
f5 = flow.rolling(5, min_periods=5).sum()
a5 = amt.rolling(5, min_periods=5).sum()
has_flow = fq.notna()

# ---------- 테마 점수 (사이트 pick_score와 같은 식, 뉴스 5점 빼고)
def clip(x, lo, hi):
    return np.clip(x, lo, hi)
TS, TFWD = {}, {}
RS = {}   # 테마별 대장 점수
for tid, t in th.items():
    m = [c for c in t["codes"] if c in cols]
    if len(m) < 3:
        continue
    live = C[m].notna() & C[m].shift(60).notna()
    n = live.sum(1)
    def avg(x):
        return x[m].where(live).mean(1)
    st_w1, st_d1 = avg(w1) * 100, avg(r1) * 100
    fi = (f5[m].where(live & has_flow[m]).sum(1, min_count=1) / a5[m].where(live & has_flow[m]).sum(1, min_count=1)) * 100
    vrm = vr[m].where(live).median(1)
    upw = (w1[m].where(live) > 0).sum(1)
    nh = nh20[m].where(live, False).sum(1)
    sc = (clip(st_w1.fillna(0), -15, 15) / 15 * 30 + clip(st_d1.fillna(0), -8, 8) / 8 * 10
          + clip(fi.fillna(0) / 8, -1, 1) * 20 + clip((vrm.fillna(1) - 1) / 1.5, -0.5, 1) * 15
          + (upw / n.clip(lower=1) - 0.5) * 2 * 10 + clip(nh / n.clip(lower=1) * 3, 0, 1) * 10)
    sc[n < 3] = np.nan
    TS[tid] = sc
    # 대장 점수: 최근 60일 테마가 빠진 날 덜 빠짐 / 오른 날 더 오름 / 최고가 근처
    rr = r1[m].where(live)
    tr = rr.mean(1)
    diff = rr.sub(tr, axis=0)
    dn = diff.where(np.broadcast_to((tr < 0).values[:, None], diff.shape))
    upd = diff.where(np.broadcast_to((tr > 0).values[:, None], diff.shape))
    dnm = dn.rolling(60, min_periods=10).mean()
    upm = upd.rolling(60, min_periods=10).mean()
    hs = (100 + off[m] * 100 * 2.5).clip(lower=0) + nh20[m] * 25
    hs = hs.clip(upper=100)
    pd_ = dnm.rank(axis=1, pct=True) * 100
    pu_ = upm.rank(axis=1, pct=True) * 100
    RS[tid] = (0.35 * pd_ + 0.35 * pu_ + 0.30 * hs).where(live)
TS = pd.DataFrame(TS)
print("테마", TS.shape[1], file=sys.stderr)

# ---------- 앞으로 수익률: 다음날 시가 진입 → h일 뒤 종가
HS = [1, 3, 5, 10, 20]
def fwd(h):
    return C.shift(-h) / O.shift(-1) - 1 - COST
FW = {h: fwd(h) for h in HS}
didx = {d: i for i, d in enumerate(dates)}
ci0 = {c: i for i, c in enumerate(cols)}

def summ(xs):
    xs = np.array([x for x in xs if np.isfinite(x)])
    if len(xs) == 0:
        return {"n": 0}
    return {"n": int(len(xs)), "평균%": round(xs.mean() * 100, 2), "중앙%": round(np.median(xs) * 100, 2), "승률%": round((xs > 0).mean() * 100, 1)}

out = {"regime_days": {k: int(sum(1 for d in dates if regime(d) == k)) for k in ("bear", "mid", "bull")}}

# 1) 테마 추천 적중: 매일 점수 상위 3 테마 vs 전체 테마 평균
REG = np.array([regime(d) for d in dates], dtype=object)
TSa = TS.values; tids = list(TS.columns)
mi = {t: [ci0[c] for c in th[t]["codes"] if c in ci0] for t in tids}
res1 = {}
for h in HS:
    Fa = FW[h].values
    TR_ = np.column_stack([np.nanmean(Fa[:, mi[t]], 1) for t in tids])   # 날 × 테마
    rows = {"bear": [], "mid": [], "bull": []}
    for i in range(260, len(dates) - h - 1):
        g = REG[i]
        if g is None:
            continue
        s_ = TSa[i]; ok = np.isfinite(s_) & np.isfinite(TR_[i])
        if ok.sum() < 5:
            continue
        base = TR_[i][ok].mean()
        order = [k for k in np.argsort(-np.where(ok, s_, -1e9)) if ok[k] and s_[k] > 0][:3]
        for k in order:
            rows[g].append((TR_[i, k], TR_[i, k] - base))
    res1[h] = {g: {"추천 테마 수익": summ([a for a, b in v]), "전체 테마 대비 초과": summ([b for a, b in v])} for g, v in rows.items()}
out["1_테마추천"] = res1

# 2) 수급 적중: 종목별 5일 외국인+기관 순매수 ÷ 5일 거래대금 5분위 → 앞으로 수익(같은 날 전체 평균 대비)
fi_s = (f5 / a5) * 100
res2 = {}
for h in (5, 10, 20):
    acc = {g: {q: [] for q in range(5)} for g in ("bear", "mid", "bull")}
    X = fi_s.values; Y = FW[h].values
    for i in range(260, len(dates) - h - 1):
        g = REG[i]
        if g is None:
            continue
        x, y = X[i], Y[i]; ok = np.isfinite(x) & np.isfinite(y)
        if ok.sum() < 30:
            continue
        x, y = x[ok], y[ok]
        q = (np.argsort(np.argsort(x)) * 5 // len(x))
        ex = y - y.mean()
        for k in range(5):
            acc[g][k].append(ex[q == k].mean())
    res2[h] = {g: {f"Q{k+1}": summ(v[k]) for k in range(5)} for g, v in acc.items()}
out["2_수급5분위_초과수익"] = res2

# 3) 진입 후보: 추천 테마(상위3, 점수>0)의 대장 2종목
RSa = {t: RS[t].reindex(columns=[c for c in th[t]["codes"] if c in ci0]) for t in RS}
live60 = (C.notna() & C.shift(60).notna()).values
ent = []
for i in range(260, len(dates) - 2):
    g = REG[i]
    if g is None:
        continue
    s_ = TSa[i]; ok = np.isfinite(s_)
    order = [k for k in np.argsort(-np.where(ok, s_, -1e9)) if ok[k] and s_[k] > 0][:3]
    for k in order:
        t = tids[k]; r = RSa[t].iloc[i].dropna().sort_values(ascending=False)
        for c in r.index[:2]:
            ent.append((dates[i], c, g, t))
ent = pd.DataFrame(ent, columns=["d", "c", "g", "t"]).drop_duplicates(["d", "c"])
rng = np.random.default_rng(7)
ctl = []
cnt = ent.groupby("d").size()
for d, n in cnt.items():
    i = didx[d]; pool = np.where(live60[i])[0]
    for j in rng.choice(pool, size=min(n, len(pool)), replace=False):
        ctl.append((d, cols[j], REG[i], "rand"))
ctl = pd.DataFrame(ctl, columns=["d", "c", "g", "t"])
fi_s = (f5 / a5) * 100
ent["fi"] = [fi_s.values[didx[d], ci0[c]] for d, c in zip(ent.d, ent.c)]

Oa, Ha, La, Ca = O.values, Hh.values, L.values, C.values
ci = {c: i for i, c in enumerate(cols)}
MAXH = 40
def paths(E):
    n = len(E); P = np.full((4, n, MAXH), np.nan); ok = np.zeros(n, bool)
    for r, (d, c) in enumerate(zip(E.d, E.c)):
        i, j = didx[d] + 1, ci[c]
        if i + MAXH > len(dates):
            continue
        e = Oa[i, j]
        if not np.isfinite(e) or e <= 0:
            continue
        sl_ = slice(i, i + MAXH)
        for q, A in enumerate((Oa, Ha, La, Ca)):
            P[q, r] = A[sl_, j] / e
        ok[r] = True
    P = P[:, ok]
    # 거래 정지·빈칸은 앞 종가로 채움
    for q in range(4):
        df = pd.DataFrame(P[q].T).ffill().bfill()
        P[q] = df.values.T
    return P
def sim(P, sl, tp, hd):
    o, h, l, c = (P[q][:, :hd] for q in range(4))
    n = o.shape[0]
    INF = hd + 1
    k = np.arange(hd)[None, :]
    if sl:
        gap = (o <= 1 - sl) & (k > 0)
        hit = l <= 1 - sl
        fs = np.where(hit.any(1), hit.argmax(1), INF)
    else:
        fs = np.full(n, INF); gap = np.zeros_like(o, bool)
    if tp:
        gapu = (o >= 1 + tp) & (k > 0)
        hitu = h >= 1 + tp
        ft = np.where(hitu.any(1), hitu.argmax(1), INF)
    else:
        ft = np.full(n, INF); gapu = np.zeros_like(o, bool)
    r = c[:, -1] - 1
    rows = np.arange(n)
    # 손절 먼저(같은 날 둘 다면 손절로 봄 — 보수적)
    s_first = (fs <= ft) & (fs < INF)
    t_first = (ft < fs) & (ft < INF)
    fsi = np.minimum(fs, hd - 1); fti = np.minimum(ft, hd - 1)
    r = np.where(s_first, np.where(gap[rows, fsi], o[rows, fsi] - 1, -sl if sl else 0), r)
    r = np.where(t_first, np.where(gapu[rows, fti], o[rows, fti] - 1, tp if tp else 0), r)
    return r - COST

SLS = [0.03, 0.05, 0.07, 0.10, 0.15, None]
TPS = [0.05, 0.08, 0.10, 0.15, 0.20, 0.30, None]
HOLDS = [3, 5, 10, 20, 40]
def grid(E, label):
    res = []
    for g in ("bear", "mid", "bull"):
        e = E[E.g == g]
        if len(e) < 30:
            continue
        P = paths(e)
        for sl in SLS:
            for tp in TPS:
                for hd in HOLDS:
                    xs = sim(P, sl, tp, hd)
                    w, lo = xs[xs > 0], xs[xs <= 0]
                    res.append({"set": label, "g": g, "sl": sl, "tp": tp, "hold": hd, "n": len(xs),
                                "exp%": xs.mean() * 100, "win%": (xs > 0).mean() * 100,
                                "avgW%": w.mean() * 100 if len(w) else 0, "avgL%": lo.mean() * 100 if len(lo) else 0,
                                "pl": (w.mean() / -lo.mean()) if len(w) and len(lo) and lo.mean() < 0 else np.nan,
                                "exp_per_day%": xs.mean() * 100 / hd})
    return res
G = grid(ent, "대장") + grid(ent[ent.fi > 0], "대장+수급+") + grid(ctl, "무작위")
G = pd.DataFrame(G)
G.to_csv(f"{D}/grid.csv", index=False, encoding="utf-8-sig")
ent.to_csv(f"{D}/entries.csv", index=False)
# 하락장 에피소드별 안정성 확인용
reg.to_csv(f"{D}/regime.csv")
json.dump(out, open(f"{D}/res.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("끝", len(ent), len(G), file=sys.stderr)
