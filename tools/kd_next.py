# -*- coding: utf-8 -*-
"""새 결산이 나오면 기업 창 「데이터」 그래프(부문·지역·점포·수주…)에 그 분기를 붙인다 — 2026-12-24 사용자(실적이 나오면 데이터도 반드시 같이). 토큰 안 씀.

  매출·이익·잔액은 kd_q_sync.py 가 결산단신 XBRL 로 붙인다. 이건 나머지 — 설명회·보충자료·결산단신 PDF 에서 손으로 채워 둔 계열.
  읽는 법은 kd_ir10.py 와 같다(그 회사 자료끼리 견줘 「늘 이번 분기를 가리키던 칸」을 아는 값으로 확인).
    ① 같은 이름·같은 칸 수의 줄에서 옛 자료마다 이번 분기 값이 있던 칸 → 새 자료의 그 칸(누계 줄은 뺀 값)
    ② 분기가 죽 늘어선 줄에서 아는 분기 4개 이상이 맞은 바로 오른쪽 칸
  넣는 조건   그 계열의 지난 분기들을 가리고 맞혀 봐서(최근 3번) 한 번도 안 틀리고 한 번은 맞혔고, 새 자료 안에서 전년·직전 값이 같이 확인될 때만.
             못 읽은 계열은 비워 두고 할 일 목록(kd_due.py)에 남긴다. 추정·보간 없음.

  python -X utf8 tools/kd_next.py [코드 …] [--dry]     밀린 그래프가 있는 회사(코드를 주면 그 회사) — 새 자료를 받아 붙임
  python -X utf8 tools/kd_next.py test [코드 …]        가장 최근 분기를 가리고 맞혀 채점(파일을 안 고침)
"""
import json, os, re, sys, time
from bisect import bisect_left, bisect_right
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_q10 as q10
import kd_fill10 as F
import kd_ir10 as I

if not os.path.isdir(I.KEEP):      # 자료 보관함은 한 벌만 — 옆 저장소에 있으면 그걸 같이 쓴다
    _o = os.path.join(os.path.dirname(q10.ROOT), "zxczxc123", "tools", "xbrl_cache", "_ir10")
    if os.path.isdir(_o):
        I.KEEP = _o
NQ = 14      # 견줄 자료는 최근 14분기 것만


def lab(q):
    return "%02d.%dQ" % ((q - 1) // 4, (q - 1) % 4 + 1)


def right(xs, K, tq, s, dv):
    """분기가 늘어선 줄에서 아는 분기들 바로 오른쪽 칸 = tq. (값, 맞은 수) 또는 None"""
    n, best = len(xs), None
    for tot in (0, 1):
        for j in range(4, n):
            if len(xs[j][1]) != 1:
                continue
            seq, i, k = {tq: j}, j, tq
            while True:
                i -= 2 if tot and k % 4 == 1 else 1
                k -= 1
                if i < 0:
                    break
                seq[k] = i
            ov = [k for k in seq if k in K]
            ok = [k for k in ov if any(I.hit(t, K[k], s, dv) for t in xs[seq[k]][1])]
            if len(ok) < 4 or len(ok) < len(ov) or tq - 1 not in ok or len({K[k] for k in ok}) < 3 or sum(max(t[2] for t in xs[seq[k]][1]) >= 2 for k in ok) < 3:
                continue
            gs = sorted(xs[seq[k + 1]][0] - xs[seq[k]][0] for k in ok if k + 1 in ok)
            if not gs or not 0.7 * gs[len(gs) // 2] <= xs[j][0] - xs[seq[tq - 1]][0] <= (2.7 if tot and tq % 4 == 1 else 1.35) * gs[len(gs) // 2]:
                continue
            if best is None or len(ok) > best[1]:
                best = (xs[j][1][0], len(ok))
    return best


def predict(D, kn, tq, dv, flow):
    """tq 분기 값 → (값, 근거) 또는 None. D 는 tq 까지의 자료"""
    K = {q: v for q, v in kn.items() if q < tq}
    if len(K) < 4 or len(set(K.values())) < 3:
        return None
    pos, got = min(K.values()) >= 0, []
    TB = I.table(D)
    LN = [xs for xs in I.lines([d for d in D if d[0] == tq])[0]]
    nb = [K[x] for x in (tq - 1, tq - 4, tq - 2) if x in K]
    for s in I.SC:
        for form in ((0, 1) if flow and tq % 4 != 1 else (0,)):
            base = {**{q: v for q, v in K.items() if q % 4 == 1}, **I.ytd(K)} if form else K
            if len(base) < 3:
                continue
            vo = {tq: I.rules(TB, base, s, dv).get(tq) or []}
            if not vo[tq]:
                continue
            c = {}
            for v, m in vo[tq]:
                k = next((x for x in c if abs(x - v) <= max(abs(x) * 0.004, 0.11 if dv else 0.5)), v)
                c[k] = c.get(k, 0) + m
            v, m = max(c.items(), key=lambda a: a[1])
            if m < 0.8 * sum(c.values()) or m < 9:      # 새 자료 안에서 아는 값도 같이 맞은 줄만(가중 3배)
                continue
            if form:
                p = base.get(tq - 1)
                if p is None:
                    continue
                v = round(v - p, max(dv, 1))
            got.append((v, "누계" if form else "줄"))
        for xs in LN:
            r = right(xs, K, tq, s, dv) if len(xs) >= 5 else None
            if r and not (s == 1 and r[0][1] > dv):
                got.append((round(r[0][0] / s, max(dv, 1)), "표"))
    got = [(v, h) for v, h in got if (v >= 0 or not pos) and (not nb or min(abs(x) for x in nb) / 2.5 <= abs(v) <= max(abs(x) for x in nb) * 2.5)]
    if not got:
        return None
    a = got[0][0]
    if any(abs(v - a) > max(abs(a) * 0.006, 1.01 * 10 ** -dv, 0.11 if dv else 1) for v, h in got):      # 읽는 법끼리 다르면 안 씀
        return None
    if not flow and dv == 0 and a != int(a):
        return None
    return (int(a) if dv == 0 and a == int(a) else round(a, dv) if dv else a), "·".join(sorted({h for v, h in got}))


def docs(code, fe, lo, hi):
    raw = dict(I.keep(code) or {}, **(I.keep(code, "_t") or {}))
    out = []
    for x in sorted(raw.values(), key=lambda x: x["d"], reverse=True):
        q = I.docq(x["d"], fe)
        if x.get("P") and lo <= q <= hi:
            out.append((q, I.prep(x["P"])))
    return out


def load(code):
    d = q10.load(os.path.join(F.KD, code + ".json"), {}) or {}
    q = (q10.load(q10.path("jp", code), {}) or {}).get("q") or []
    if not d or not q:
        return None
    fe = next((int(r["e"][5:7]) for r in reversed(q) if r["p"].endswith("4Q")), 3)
    y, n = F.yq(q[-1]["p"])
    old = (q10.load(os.path.join(os.path.dirname(F.KD), "kd10", code + ".json"), {}) or {}).get("t") or {}
    nm = {}
    for c in d.get("charts") or []:
        for b in (c.get("bars") or []) + (c.get("lines") or []):
            nm.setdefault((c.get("d"), re.sub(r"_yoy$", "", b["k"])), (c.get("t") or "") + " " + (b.get("l") or "") + " " + (b.get("u") or ""))
    S = []
    for t, k, src in I.series(d):
        kn = {}
        for r in (old.get(t) or []) + [r for r in d["tables"][t] if not r.get("plan")]:
            z = F.yq(r.get("x"))
            if z and isinstance(r.get(k), (int, float)):
                kn[z[0] % 100 * 4 + z[1]] = float(r[k])
        if len(kn) >= 5:
            S.append((t, k, kn, max(I.dec(v) for v in kn.values()), not I.STOCK.search(nm.get((t, k), "")), nm.get((t, k), "")))
    return d, fe, y % 100 * 4 + n, S


def proven(D, kn, tq, dv, flow, n=3):
    """지난 분기 n 개를 차례로 가리고 맞히기 → (맞음, 틀림)"""
    ok = bad = 0
    for q in range(tq - 1, tq - 1 - n, -1):
        if q in kn:
            r = predict([d for d in D if d[0] <= q], kn, q, dv, flow)
            if r:
                if abs(r[0] - kn[q]) <= max(0.004 * abs(kn[q]), 1.01 * 10 ** -dv):
                    ok += 1
                else:
                    bad += 1
    return ok, bad


def run(a):
    code, test = a
    L = load(code)
    if not L:
        return code, [], 0, 0
    d, fe, lq, S = L
    tgt = [(s, max(s[2]) if test else max(s[2]) + 1) for s in S]
    tgt = [(s, q) for s, q in tgt if (q == lq if test else q == lq or q == lq - 1)]
    if not tgt:
        return code, [], 0, 0
    D = docs(code, fe, lq - NQ, lq)
    out, new = [], sum(1 for x in D if x[0] == lq)
    for (t, k, kn, dv, fl, nm), q in tgt:
        z = [x for x in D if x[0] <= q]
        r = predict(z, kn, q, dv, fl) if any(x[0] == q for x in z) else None
        if r:
            ok, bad = proven(z, kn, q, dv, fl)
            out.append((t, k, q, r[0], r[1], ok, bad, kn.get(q), dv, nm[:40]))
    return code, out, len(tgt), new


# ==================== 밀린 그래프 ====================
OLD = re.compile(r"구 |구\)|옛|종료|폐지|중단|~\d\d\.\dQ|구분 전|이전 기준")


def behind(d, lq):
    """최신 분기까지 안 온 그래프 [(번호, 마지막 분기)] — 옛 구분이라 끝난 것, 2분기 넘게 멈춘 것은 뺀다"""
    out = []
    for i, c in enumerate(d.get("charts") or []):
        ks = [z["k"] for z in (c.get("bars") or []) + (c.get("lines") or []) + (c.get("cols") or [])]
        qs = [y % 100 * 4 + n for r in d["tables"].get(c.get("d")) or [] if isinstance(r, dict) and not r.get("plan") and any(r.get(k) is not None for k in ks)
              for y, n in [F.yq(r.get(c.get("x") or "x")) or (0, 0)] if y]
        if qs and lq - 2 <= max(qs) < lq and not OLD.search((c.get("t") or "") + " " + " ".join(z.get("l") or "" for z in (c.get("bars") or []) + (c.get("lines") or []))):
            out.append((i, max(qs)))
    return out


def latest(code):
    q = (q10.load(q10.path("jp", code), {}) or {}).get("q") or []
    z = F.yq(q[-1]["p"]) if q else None
    return z and z[0] % 100 * 4 + z[1]


def pct(a, b):
    return round((a / b - 1) * 100, 1) if a is not None and b and b > 0 else None


def update(code, dry=False):
    """새 자료를 받아 읽고 붙인다 → (붙인 계열 수, 아직 밀린 그래프 제목들)"""
    p = os.path.join(F.KD, code + ".json")
    d, lq = q10.load(p, {}) or {}, latest(code)
    if not d or not lq or not behind(d, lq):
        return 0, []
    with open(p, encoding="utf-8") as f:
        head = f.read(4)
    I.one((code, False))
    if I.keep(code, "_t") is not None or any("단신" in (c.get("src") or "") for c in d.get("charts") or []):
        I.one((code, True))
    n, made = 0, {}
    for _ in range(2):      # 두 분기까지 밀린 곳은 차례로
        _c, out, _t, _n = run((code, 0))
        got = {(t, k): (q, v, h) for t, k, q, v, h, ok, bad, _k, dv, nm in out if ok and not bad}
        d, add = q10.load(p, {}), 0
        T = d["tables"]
        for i, last in behind(d, lq):
            c = d["charts"][i]
            ks = {re.sub(r"_yoy$", "", z["k"]) for z in (c.get("bars") or []) + (c.get("lines") or [])}
            rows = T[c["d"]]
            if (c.get("x") or "x") != "x":
                continue
            prev = next((r for r in rows if r.get("x") == lab(last)), {})
            need = {k for k in ks if prev.get(k) is not None}
            if not need or any((c["d"], k) not in got or got[(c["d"], k)][0] != last + 1 for k in need):      # 한 그래프의 계열을 전부 읽었을 때만
                continue
            row = next((r for r in rows if r.get("x") == lab(last + 1) and not r.get("plan")), None)
            if row is None:
                row = {"x": lab(last + 1)}
                rows.insert(rows.index(prev) + 1, row)
            ago = next((r for r in rows if r.get("x") == lab(last - 3)), {})
            back = next((r for r in rows if r.get("x") == lab(last - 4)), {})
            for k in need:
                row[k] = got[(c["d"], k)][1]
                y = k + "_yoy"
                if prev.get(y) is not None and pct(prev.get(k), back.get(k)) is not None and abs(prev[y] - pct(prev[k], back[k])) <= 0.6:      # 전년비를 같은 식으로 적어 둔 곳만
                    v = pct(row[k], ago.get(k))
                    if v is not None:
                        row[y] = v
                made[(c["d"], k)] = lab(last + 1)
                add += 1
            if "자동" not in (c.get("src") or ""):
                c["src"] = (c.get("src") or "") + f" · {lab(last + 1)}부터 새 설명회 자료·결산단신에서 자동"
        if not add:
            break
        n += add
        d["asof"] = datetime.now(q10.KST).strftime("%Y-%m-%d")
        if dry:
            break
        with open(p + ".part", "w", encoding="utf-8", newline="\n") as f:
            json.dump(d, f, ensure_ascii=False, **({"indent": 1} if head.startswith("{\n") else {"separators": (",", ":")}))      # 원래 파일 모양 그대로
        os.replace(p + ".part", p)
    return len(made), [d["charts"][i].get("t") for i, _q in behind(d, lq)]


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    test = a[:1] == ["test"]
    cs = a[1:] if test else a
    if not cs:
        cs = [f[:-5] for f in sorted(os.listdir(F.KD)) if re.fullmatch(r"[0-9][0-9A-Z]{3}\.json", f)]
        if not test:
            cs = [c for c in cs if latest(c) and behind(q10.load(os.path.join(F.KD, c + ".json"), {}) or {}, latest(c))]
    t0, n, m, R = time.time(), 0, 0, []
    for c in cs:
        try:
            if test:
                R += run((c, 1))[1]
                continue
            k, left = update(c, "--dry" in sys.argv)
        except Exception as e:
            print(c, "오류", repr(e)[:120], flush=True)
            continue
        n += k
        m += bool(k)
        print(c, f"붙임 {k} · 아직 {len(left)}", left[:3], f"{time.time() - t0:.0f}초", flush=True)
    if test:
        g = [x for x in R if x[5] and not x[6]]
        bad = [x for x in g if abs(x[3] - x[7]) > max(0.004 * abs(x[7]), 1.01 * 10 ** -x[8])]
        return print(f"읽음 {len(R)} · 확인된 계열 {len(g)} · 틀림 {len(bad)}", bad[:9])
    print(f"밀린 회사 {len(cs)} · 붙인 회사 {m} · 계열 {n}")


if __name__ == "__main__":
    main()
