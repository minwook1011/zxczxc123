# 이평선 눌림 매수 백테스트: 추천(상위 3테마 × 대장 2종목)이 뜬 뒤 10거래일 안에 5·10·20일선까지 내려오면 그 가격에 산다.
# 보유 기간별 수익, 최대로 낼 수 있던 수익(MFE)·최대 역행(MAE), 손절·익절·보유 격자(건당 + 계좌 6칸)
import os, sys, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0], "6", "bear"]
exec(open(os.path.join(HERE, "sim.py"), encoding="utf-8").read().split("\nSLS = ")[0])   # 데이터·sim()·account() 재사용

WAIT = 10                       # 추천 뒤 며칠 안에 이평선 닿기를 기다리나
MAS = [0, 5, 10, 20]            # 0 = 기다리지 않고 다음날 시가(비교용)
HOLDS = [1, 3, 5, 10, 20, 40]
GREG = reg["bear"].reindex(dates).fillna(False).values
MAv = {k: C.rolling(k).mean().shift(1).values for k in (5, 10, 20)}   # 어제까지 종가로 낸 이평(오늘 아침에 아는 값)
nD = len(dates)
ent2 = ent.sort_values("d", kind="stable")

def fills(k):
    """추천 신호 → 체결 목록. 같은 종목은 앞 거래가 끝날(대기+40일) 때까지 새 신호 무시."""
    out = []; busy = {}
    for d, c, g in zip(ent2.d, ent2.c, ent2.g):
        if c not in ci:
            continue
        s, j = didx[d], ci[c]
        if busy.get(c, -1) >= s or s + 1 + WAIT + MAXH >= nD:
            continue
        if k == 0:
            t, e = s + 1, Oa[s + 1, j]
        else:
            m = MAv[k]
            if not (Ca[s, j] > m[s + 1, j]):          # 추천 날 이미 이평 아래면 제외(눌림이 아님)
                busy[c] = s; continue
            t = e = None
            for u in range(s + 1, s + 1 + WAIT):
                mu = m[u, j]
                if not np.isfinite(mu) or not np.isfinite(La[u, j]):
                    continue
                if Oa[u, j] <= mu:
                    t, e = u, Oa[u, j]; break
                if La[u, j] <= mu:
                    t, e = u, mu; break
            if t is None:
                busy[c] = s + WAIT; out.append((d, c, g, None, None)); continue
        if not np.isfinite(e) or e <= 0:
            continue
        busy[c] = t + MAXH
        out.append((d, c, g, t, e))
    return pd.DataFrame(out, columns=["d", "c", "g", "t", "e"])

def mkpaths(F):
    n = len(F); P = np.full((4, n, MAXH), np.nan)
    for r, (c, t, e) in enumerate(zip(F.c, F.t.astype(int), F.e)):
        j = ci[c]
        for q, A in enumerate((Oa, Ha, La, Ca)):
            P[q, r] = A[t:t + MAXH, j] / e
    for q in range(4):
        P[q] = pd.DataFrame(P[q].T).ffill().bfill().values.T
    # 체결일: 시가는 체결가, 고가는 체결 뒤 확인 가능한 종가까지만(장중 앞쪽 고가는 못 먹음)
    P[0][:, 0] = 1.0
    P[1][:, 0] = np.maximum(P[3][:, 0], 1.0)
    return P

def pct(x, q):
    return float(np.nanpercentile(x, q)) * 100

SL = [0.03, 0.05, 0.07, 0.10, 0.15, 0.20, None]
TP = [0.05, 0.10, 0.15, 0.20, 0.30, None]
GH = [3, 5, 10, 20, 40]
REP = {}
gridrows = []
for k in MAS:
    A = fills(k)
    for gname in ("bear", "all"):
        S = A if gname == "all" else A[A.g == "bear"]
        F = S.dropna(subset=["t"]).copy()
        F["t"] = F.t.astype(int)
        F = F.sort_values("t", kind="stable").reset_index(drop=True)
        P = mkpaths(F)
        o, h, l, c = P
        rep = {"신호": int(len(S)), "체결": int(len(F)), "체결률%": round(len(F) / max(len(S), 1) * 100, 1),
               "체결까지 평균일": round(float((F.t - F.d.map(didx)).mean()), 1)}
        hold = {}
        for hd in HOLDS:
            x = c[:, hd - 1] - 1 - COST
            hold[hd] = {"평균%": round(x.mean() * 100, 2), "중앙%": round(np.median(x) * 100, 2), "승률%": round((x > 0).mean() * 100, 1)}
        rep["보유"] = hold
        for W in (20, 40):
            mfe = h[:, :W].max(1) - 1
            pk = h[:, :W].argmax(1)
            mae_pre = np.array([l[r, :pk[r] + 1].min() - 1 for r in range(len(F))])   # 고점 찍기 전 최대로 빠진 폭
            mae = l[:, :W].min(1) - 1
            b = [-1, 0.05, 0.10, 0.20, 0.30, 0.50, 99]
            lab = ["5% 미만", "5~10%", "10~20%", "20~30%", "30~50%", "50% 이상"]
            dist = pd.Series(pd.cut(mfe, b, labels=lab, right=False)).value_counts(normalize=True).reindex(lab) * 100
            rep[f"MFE{W}"] = {"분포%": dist.round(1).to_dict(), "중앙%": round(np.median(mfe) * 100, 1),
                              "평균%": round(mfe.mean() * 100, 1), "고점까지 중앙일": int(np.median(pk) + 1),
                              "MAE 중앙%": round(np.median(mae) * 100, 1)}
            stops = {}
            for th_ in (0.10, 0.20):
                win = mfe >= th_
                if win.sum() >= 10:
                    stops[f"{int(th_*100)}%+ 간 건 비율%"] = round(win.mean() * 100, 1)
                    stops[f"{int(th_*100)}%+ 간 건 고점 전 낙폭 p50/p75/p80/p90"] = [round(pct(mae_pre[win], q), 1) for q in (50, 25, 20, 10)]
            rep[f"STOP{W}"] = stops
        # 최종 수익 구간(20일, 40일 보유 종가)
        for hd in (20, 40):
            x = c[:, hd - 1] - 1 - COST
            b = [-9, -0.20, -0.10, -0.05, 0, 0.05, 0.10, 0.20, 0.30, 99]
            lab = ["-20% 이하", "-20~-10%", "-10~-5%", "-5~0%", "0~5%", "5~10%", "10~20%", "20~30%", "30% 이상"]
            rep[f"수익구간{hd}"] = (pd.Series(pd.cut(x, b, labels=lab, right=False)).value_counts(normalize=True).reindex(lab) * 100).round(1).to_dict()
        # 손절·익절·보유 격자: 건당 평균 + 계좌 6칸 누적
        i0 = F.t.values
        for sl in SL:
            for tp in TP:
                for hd in GH:
                    r, xk = sim(P, sl, tp, hd)
                    curve, tk = account(F, i0, r, xk, P[3])
                    rr = r[tk]
                    gridrows.append({"ma": k, "g": gname, "sl": sl, "tp": tp, "hold": hd, "n": len(r),
                                     "exp%": r.mean() * 100, "win%": (r > 0).mean() * 100,
                                     "pl": r[r > 0].mean() / -r[r <= 0].mean() if (r <= 0).any() and (r > 0).any() else np.nan,
                                     "acct_trades": len(tk), "acct%": (curve[-1] - 1) * 100, "mdd%": mdd(curve) * 100})
        REP[f"MA{k}_{gname}"] = rep
        print(k, gname, rep["체결"], file=sys.stderr)
G = pd.DataFrame(gridrows)
G.to_csv(os.path.join(D, "ma_grid.csv"), index=False, encoding="utf-8-sig")
json.dump(REP, open(os.path.join(D, "ma_res.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("끝", file=sys.stderr)
