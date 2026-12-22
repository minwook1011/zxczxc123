# -*- coding: utf-8 -*-
"""기업 창 그래프를 10년으로 늘리기(2) — 옛 결산설명회·보충자료 PDF 에서 숫자를 모은다(2026-12-22 사용자). 토큰 안 씀.

  kd 의 부문·지역·점포 같은 그래프는 최근 설명회 자료 한두 개에서 손으로 채운 것이라 3년치쯤에서 끊긴다. TDnet 에 낸 옛 설명회 자료는
  거래소 보관소에 약 10년치가 남아 있어, 그 PDF 를 받아 쪽마다 숫자·글자의 자리만 tools/xbrl_cache/_ir10/<코드>.json.gz 에 남긴다(깃 제외).
  PDF 는 메모리에서 읽고 버린다. 드라이브 여유가 1GB 아래면 멈춘다.

  python -X utf8 tools/kd_ir10.py get [코드 …]      설명회·보충자료(이어받기)
  python -X utf8 tools/kd_ir10.py tan [코드 …]      결산단신 PDF(부문 표가 단신에서 온 회사만)
"""
import gzip, json, os, re, shutil, sys, time
from bisect import bisect_left, bisect_right
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_q10 as q10
import kd_fill10 as F

KEEP = os.path.join(q10.ROOT, "tools", "xbrl_cache", "_ir10")
PDFS = ["https://www2.jpx.co.jp/disc/{c}0/{d}.pdf", "https://www.release.tdnet.info/inbs/{d}.pdf"]
IR = re.compile(r"説明|補足|補充|参考資料|プレゼン|データ|ファクト|ハイライト|概況|概要|Fact|FACT|Presentation")
NO = re.compile(r"決算短信|質疑|Q&A|Ｑ＆Ａ|動画|書き起こし|開催|日程|株主総会|公開買付|株式交換|合併|買収|子会社化|譲渡|新株|社債|自己株式|配当予想|業績予想の修正|人事|役員|ガバナンス|成長可能性|説明会の|説明について")
BASE = {"sales", "op", "opm", "ord", "net", "gp", "gpm", "sga", "cogs", "sga_ratio", "cash", "inventory", "debt_total", "st_debt", "lt_debt", "equity", "total_assets", "lease", "debt_ratio"}
MINFREE = float(os.environ.get("MINFREE", 1.0e9))


def series(d):
    """기본 손익·잔액이 아닌 분기 계열 [(표, 항목, 출처)] — 그래프에 쓰이는 것만"""
    T, out = d.get("tables") or {}, {}
    for c in d.get("charts") or []:
        t = T.get(c.get("d"))
        if not isinstance(t, list) or sum(bool(F.yq(r.get("x"))) for r in t) < 4:
            continue
        for b in (c.get("bars") or []) + (c.get("lines") or []):
            k = re.sub(r"_yoy$", "", b["k"])
            if k not in BASE:
                out.setdefault((c["d"], k), c.get("src") or "")
    return [(a, b, s) for (a, b), s in out.items()]


def pages(b):
    import fitz
    fitz.TOOLS.mupdf_display_errors(False)
    out = []
    with fitz.open(stream=b, filetype="pdf") as p:
        for i in range(min(len(p), 80)):
            W, rot, R = [], p[i].rotation, p[i].rotation_matrix      # 옆으로 돌려 놓은 쪽은 바로 세워 읽음
            for bl in p[i].get_text("dict", flags=0)["blocks"]:
                for ln in bl.get("lines", []):
                    dx, dy = ln["dir"]
                    if abs(dx * R.b + dy * R.d if rot else dy) > 0.1:
                        continue
                    for s in ln["spans"]:
                        x0, y0, x1, y1 = fitz.Rect(s["bbox"]) * R if rot else s["bbox"]
                        n = max(1, len(s["text"]))
                        for m in re.finditer(r"\S+", s["text"]):
                            W.append([round(x0 + (x1 - x0) * m.start() / n), round(x0 + (x1 - x0) * m.end() / n), round((y0 + y1) / 2), m[0][:24], round(s["size"]), s["color"]])
            if sum(bool(re.search(r"\d", w[3])) for w in W) >= 6 and len(W) < 2500:
                out.append([i + 1, W])
    return out


def keep(code, tag=""):
    try:
        with gzip.open(os.path.join(KEEP, code + tag + ".json.gz"), "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, EOFError):
        return None


def one(a):
    code, tan = a
    if shutil.disk_usage(q10.ROOT).free < MINFREE:
        return code, 0, 0, "디스크 부족"
    tag = "_t" if tan else ""
    K, new, err = keep(code, tag) or {}, 0, ""
    try:
        for it in json.loads(q10.get(q10.LIST.format(code=code)) or b"{}").get("items", []):
            t = it.get("Tdnet", it)
            m, ti = re.search(r"(\d{18})\.pdf", t.get("document_url", "")), t.get("title", "")
            if not m or m[1] in K or t.get("pubdate", "") < "2016-11":
                continue
            if ("決算短信" in ti and "訂正" not in ti) if tan else (IR.search(ti) and not NO.search(ti)):
                b = next((x for x in (q10.get(u.format(c=code, d=m[1])) for u in PDFS) if x), None)
                try:
                    P = pages(b) if b and len(b) < 40e6 else []
                except Exception:
                    P = []
                K[m[1]] = {"d": t["pubdate"][:10], "t": ti[:70], "P": P, **({} if b else {"no": 1})}
                new += 1
    except q10.Down as e:
        err = "못 받음 " + str(e)[:60]
    except Exception as e:
        err = "오류 " + repr(e)[:100]
    if new or not err:
        os.makedirs(KEEP, exist_ok=True)
        p = os.path.join(KEEP, code + tag + ".json.gz")
        with gzip.open(p + ".part", "wt", encoding="utf-8") as f:
            json.dump(K, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(p + ".part", p)
    return code, len(K), new, err


# ==================== 찾은 숫자 잇기 ====================
#   ① 한 줄(표) 또는 같은 색·크기 글자(막대 위 숫자)에 아는 분기 값이 4개 이상, 하나도 어긋나지 않고 같은 간격으로 늘어서 있으면 그 왼쪽(앞 분기)을 읽는다.
#      해마다 같은 분기만 늘어놓은 줄은 3개 이상
#   ② 줄 이름 · 숫자 칸 수 · 몇 번째 칸이 같은 줄을 자료끼리 견줘, 그 칸이 「이번 분기」 「전년 같은 분기」처럼 늘 같은 분기를 가리키는 것이
#      아는 값으로 확인되면(3번 이상, 어긋남 없음) 옛 자료의 같은 칸을 읽는다. 누계 줄도 같은 방법으로 읽은 뒤 뺀다
#   자료끼리 다르게 말하거나 이웃 분기와 2.2배 넘게 차이 나면 버린다. 추정·보간 없음
#   정확도는 check 로 잰다 — 답을 아는 매출·영업이익(q10)을 최근 12분기만 주고 앞을 읽게 해 채점
NUM = re.compile(r"^[(（]?([▲△−\-‐－+＋]?)[¥￥$]?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?[)）]?(%|％|億円?|百万円?|千円|円|店舗?|人|名|件|社|倍|pt)?$")
SC = (1, 100, 0.01, 10, 0.1, 1000, 1e5)


def num(s):
    m = NUM.match(s.translate(str.maketrans("０１２３４５６７８９．，", "0123456789.,")))
    if not m:
        return None
    v = float(m[2].replace(",", "") + (m[3] or ""))
    neg = m[1] in tuple("▲△−-‐－") and m[1] or (s[0] in "(（" and s[-1] in ")）")
    return (-v if neg else v), len(m[3] or ".") - 1, len((m[2].replace(",", "") + (m[3] or "").replace(".", "")).lstrip("0"))


def dec(v):
    s = repr(round(float(v), 4))
    return 0 if s.endswith(".0") else len(s.split(".")[1])


def hit(tok, v, s, dv):
    """자료의 숫자 tok 이 아는 값 v(소수 dv 자리)와 같은가 — 서로의 반올림 안에서"""
    return abs(tok[0] - v * s) <= 0.501 * 10 ** -tok[1] + 0.501 * 10 ** -dv * s


DASH = {"-", "－", "―", "—", "–", "‐", "ー"}


def prep(P):
    """쪽 → (줄들, 색·크기 묶음들). 줄 = (이름, [(x, 숫자|None)])"""
    out = []
    for pn, W in P:
        rows, grp, txt = [], {}, [w for w in W if not num(w[3]) and w[3] not in DASH]
        for w in sorted(W, key=lambda w: (w[2], w[0])):
            if rows and abs(rows[-1][0] - w[2]) <= 3:
                rows[-1][1].append(w)
            else:
                rows.append([w[2], [w]])
        L = []
        for y, ws in rows:
            ws.sort()
            ns = [((w[0] + w[1]) / 2, num(w[3]), w) for w in ws]
            nums = [(w[1], v) for x, v, w in ns if v or w[3] in DASH]
            while nums and nums[0][1] is None:
                nums.pop(0)
            if nums:
                cl = lambda s: re.sub(r"[\s\d,.%％()（）※*＊:：･・、。▲△+＋]", "", s)[:40]
                lab = cl("".join(w[3] for x, v, w in ns if v is None and w[3] not in DASH))
                if len(lab) < 2:                     # 이름이 다른 높이에 적힌 표 — 왼쪽에서 가장 가까운 글자
                    c = sorted((abs(w[2] - y), w[0], w[3]) for w in txt if abs(w[2] - y) <= 14 and w[1] <= nums[0][0])
                    lab = cl("".join(w[2] for w in sorted(c, key=lambda c: c[1]) if w[0] <= (c[0][0] + 2 if c else 0))) + "~"
                L.append((lab, nums))
            for x, v, w in ns:
                if v:
                    grp.setdefault((w[4], w[5]), []).append((x, v))
        out.append((pn, L, [sorted(g) for g in grp.values() if 5 <= len(g) <= 160]))
    return out


def runs(xs, known, s, dv, yr, pairs):
    """x 순서로 늘어선 숫자(칸마다 후보 목록)에서 분기 배열 찾기 → {분기: 값}. yr=4 면 해마다 같은 분기만 늘어놓은 줄"""
    n, best, seen = len(xs), None, set()
    for i, q in pairs:                                   # 아는 값과 닿은 (칸, 분기)만
        if True:
            if (q - i * yr, 0) in seen and (yr == 4 or (i, q) in seen):
                continue
            seen.add((q - i * yr, 0))                    # 같은 배열을 두 번 보지 않음
            for tot in ((0, 1) if yr == 1 else (0,)):    # 1 = 해마다 4분기 뒤에 합계 칸
                seq = {}
                for step in (1, -1):
                    j, k = i, q
                    while 0 <= j < n:
                        seq[k] = j
                        j += step + (step if tot and ((step == 1 and k % 4 == 0) or (step == -1 and k % 4 == 1)) else 0)
                        k += step * yr
                seen.update((j, k) for k, j in seq.items() if tot)
                ov = [k for k in seq if k in known]
                ok = [k for k in ov if any(hit(t, known[k], s, dv) for t in xs[seq[k]][1])]
                need = 4 if yr == 1 else 3
                if len(ok) < need or len(ok) < len(ov) or len({known[k] for k in ok}) < 3 or sum(max(t[2] for t in xs[seq[k]][1]) >= 3 for k in ok) < 3:
                    continue
                m = [(xs[seq[k + yr]][0] - xs[seq[k]][0]) for k in ok if k + yr in ok]
                if not m:
                    continue
                gap, got, k = sorted(m)[len(m) // 2], {}, min(ok) - yr
                while k in seq:                          # 간격이 고른 동안만 앞으로
                    d, w = xs[seq[k + yr]][0] - xs[seq[k]][0], 2 if tot and k % 4 == 0 else 1
                    if not 0.7 * gap * (1 if w == 1 else 0.8) <= d <= 1.35 * gap * w or len(xs[seq[k]][1]) != 1:
                        break
                    got[k] = xs[seq[k]][1][0]
                    k -= yr
                if best is None or len(ok) > best[0]:
                    best = (len(ok), got, ok)
    return best


def cols(g):
    out = []
    for x, v in g:
        if out and x - out[-1][0] <= 5:
            out[-1][1].append(v)
        else:
            out.append((x, [v]))
    return out


def ytd(known):
    o = {}
    for q in known:
        b = [q - i for i in range((q - 1) % 4 + 1)]
        if len(b) > 1 and all(x in known for x in b):
            o[q] = round(sum(known[x] for x in b), 4)
    return o


def docq(d, fe):
    """자료 날짜 → 가장 최근에 끝난 분기(fe = 결산월)"""
    y, m = int(d[:4]), int(d[5:7])
    i = y * 12 + m - 1 - (1 if int(d[8:10]) >= 8 else 2)   # 분기가 끝나고 한 달 넘게 지난 뒤 발표
    while (i % 12 + 1 - fe) % 3:
        i -= 1
    fy = (i - fe) // 12 + 1                              # 결산 해
    end = i % 12 + 1
    qn = ((end - fe - 1) % 12) // 3 + 1
    y1 = i // 12 + (1 if end > fe else 0)
    return (y1 % 100) * 4 + qn


OFF = (0, -4, -1, -2, -3, -5, -8, -12, -16)


def table(D):
    """모든 줄의 숫자를 크기순으로 → 값으로 바로 찾기. R[열쇠] = [(자료 분기, 숫자들)]"""
    R, V = {}, []
    for dq, P in D:
        occ = {}
        for pn, L, G in P:
            for lab, ns in L:
                if len(lab) < 2 or len(ns) > 24:
                    continue
                k0 = (lab, len(ns))
                occ[k0] = occ.get(k0, 0) + 1
                key = (lab, len(ns), occ[k0])
                vs = [v for _, v in ns]
                R.setdefault(key, []).append((dq, vs))
                V += [(v[0], v, key, dq, i) for i, v in enumerate(vs) if v and v[2] >= 2]
    V.sort(key=lambda a: a[0])
    return R, V, [a[0] for a in V]


def rules(TB, known, s, dv):
    """② 줄 이름·칸 견주기 → {분기: [값…]}"""
    R, V, X = TB
    M = {}
    for q, v in known.items():
        w = 0.501 * 10 ** -dv * s + 0.51
        for a in V[bisect_left(X, v * s - w):bisect_right(X, v * s + w)]:
            if q - a[3] in OFF and hit(a[1], v, s, dv):
                for ph in (None, a[3] % 4):
                    M.setdefault((a[2], ph), {}).setdefault((a[4], q - a[3]), {})[q] = a[1][2]
    votes = {}
    for (key, ph), pr in M.items():
        if sum(len(x) for x in pr.values()) < 3:
            continue
        docs = [r for r in R[key] if ph is None or r[0] % 4 == ph]
        good, ev = [], {}
        for (i, o), qs in pr.items():
            bad = sum(1 for dq, vs in docs if dq + o in known and not (vs[i] and hit(vs[i], known[dq + o], s, dv)))
            if len(qs) >= 2 and sum(z >= 3 for z in qs.values()) >= 2 and len({known[q] for q in qs}) >= 2 and bad * 7 <= len(qs):
                good.append((i, o, len(qs), frozenset((q - o) % 4 for q in qs)))
                ev.update({(q, i): 1 for q in qs})
        if not good or (max(g[2] for g in good) < 3 and len(ev) < 5):
            continue
        best = [max((g for g in good if g[0] == i), key=lambda g: g[2]) for i in {g[0] for g in good}]   # 한 칸이 두 분기를 가리킬 수는 없음 — 많이 맞은 쪽
        for dq, vs in docs:
            fix = [hit(vs[i], known[dq + o], s, dv) if vs[i] else False for i, o, m, _p in best if dq + o in known]
            if fix and not all(fix):
                continue
            twin = [x[1] for z in range(1, 9) if z != key[2] for x in R.get((key[0], key[1], z), ()) if x[0] == dq]
            for i, o, m, phs in best:
                if dq + o in known or not vs[i] or vs[i][2] < 2 or (s == 1 and vs[i][1] > dv) or dq % 4 not in phs:      # 1분기 자료에서만 확인된 칸은 2분기 자료에선 누계일 수 있음
                    continue
                if not fix and any(not w[i] or w[i][0] != vs[i][0] for w in twin):     # 같은 이름의 줄이 둘(연결·단체) — 아는 값이 같이 있는 줄만
                    continue
                votes.setdefault(dq + o, []).append((round(vs[i][0] / s, max(dv, 1)), m * (3 if fix else 1)))
    return votes


SUP = {}                                                 # 분기 → (표 수, 그 값을 말한 자료 줄 수)


def settle(votes, K, lim=2.2):
    """여러 줄이 말한 값 → 하나로 모이고 이웃과 어울리는 것만"""
    out = {}
    for q, vs in votes.items():
        c = {}
        for v, m in vs:
            k = next((x for x in c if abs(x - v) <= max(abs(x) * 0.004, 0.11)), v)
            c[k] = c.get(k, 0) + m
        v, m = max(c.items(), key=lambda a: a[1])
        if m < 0.75 * sum(c.values()):
            continue
        SUP[q] = (m, sum(1 for x, _ in vs if abs(x - v) <= max(abs(v) * 0.004, 0.11)))
        nb = [K[q + 4]] if q + 4 in K else [K[x] for x in (q + 1, q + 2, q + 3, q - 1, q - 4) if x in K]
        if v and nb and min(abs(x) for x in nb[:2]) / lim <= abs(v) <= max(abs(x) for x in nb[:2]) * lim:
            out[q] = v
    return out


def lines(D):
    """① 에서 볼 숫자 줄 — 숫자 줄과 같은 색·크기 묶음"""
    out = []
    for dq, P in D:
        for pn, L, G in P:
            out += [xs for xs in ([(x, [v]) for x, v in ns if v] for _, ns in L if len(ns) >= 4) if len(xs) >= 4] + [c for c in map(cols, G) if len(c) >= 5]
    out = [xs for xs in out if len(xs) <= 60]
    ix = sorted((n[0], (i, j)) for i, xs in enumerate(out) for j, (x, c) in enumerate(xs) for n in c if n[2] >= 3)     # 숫자 → 줄 번호
    return out, [a[0] for a in ix], [a[1] for a in ix]


def chain(LINES, TB, known, dv, flow):
    """known 을 앞으로 늘린다 → (새 값들, 방법)"""
    K, Y, got, how, tried = dict(known), {}, {}, {}, {}
    lo = min(known)
    pos = min(known.values()) >= 0
    def put(q, v, h):
        if q not in K and q < max(known) and (v >= 0 or not pos):
            K[q] = got[q] = v
            how[q] = h
            how[(q, 's')] = SUP.get(q, (0, 0))
    for s in SC:
        for _ in range(12):
            n0 = len(got) + len(Y)
            for form in ((0, 1) if flow else (0,)):
                base = {**Y, **ytd(K)} if form else K
                if len(base) < 3:
                    continue
                for q, v in settle(rules(TB, base, s, dv), base).items():
                    if not form:
                        put(q, v, "줄")
                    elif q % 4 != 1:
                        Y[q] = v
            if _ == 0 or len(got) + len(Y) > n0:
                vo, cnt, w = {}, {}, 0.501 * 10 ** -dv * s + 0.51
                AL, AX, AI = LINES
                for q, v in K.items():                   # 아는 분기 셋 이상이 들어 있는 줄만
                    for z, j in AI[bisect_left(AX, v * s - w):bisect_right(AX, v * s + w)]:
                        cnt.setdefault(z, {})[(j, q)] = 1
                for z, m in cnt.items():
                    if len({q for j, q in m}) < 3 or len({j for j, q in m}) < 3 or tried.get((z, s)) == len(m):
                        continue
                    tried[(z, s)] = len(m)
                    xs = AL[z]
                    for yr in (1, 4):
                        if len(xs) >= (5 if yr == 1 else 4):
                            r = runs(xs, K, s, dv, yr, m)
                            for k, t in (r[1] if r else {}).items():
                                if s == 1 and t[1] > dv:
                                    continue
                                vo.setdefault(k, []).append((round(t[0] / s, max(dv, 1)), r[0]))
                for q, v in settle(vo, K).items():
                    put(q, v, "표")
            if flow:                                     # 누계를 이어 붙였으면 빼서 분기로
                B = {**Y, **ytd(K)}
                for q in sorted(B):
                    p = K.get(q - 1) if q % 4 == 2 else B.get(q - 1)
                    if q not in K and p is not None:
                        z = settle({q: [(round(B[q] - p, max(dv, 1)), 1)]}, K, 2.5)
                        if q in z:
                            put(q, z[q], "누계")
            if len(got) + len(Y) == n0:
                break
    return {q: v for q, v in got.items()}, how


def seg(D, KN):
    """③ 결산단신 부문 표 — 자료마다 「작년 같은 기간 누계」 줄과 「올해 누계」 줄이 같은 이름으로 나란히 있다.
    올해 자료의 작년 줄 = 작년 자료의 올해 줄. 이걸 이어 해마다 거슬러 올라간다. KN {열쇠: {분기: 값}} → {열쇠: {분기: 값}}"""
    Y = {}
    for k, kn in KN.items():
        dv = max(dec(v) for v in kn.values())
        Y[k] = ({**{q: v for q, v in kn.items() if q % 4 == 1}, **ytd(kn)}, dv)
    def tol(q, dv, s):
        return (0.5 * ((q - 1) % 4 + 1) + 0.1) * 10 ** -dv * s + 0.6
    ROW = {}                                             # 자료 분기 → [(줄들, 값 색인)]
    for dq, P in D:
        rows = [(lab, [v for _, v in ns]) for pn, L, G in P for lab, ns in L if len(lab) >= 2 and 2 <= len(ns) <= 16]
        ix = sorted((z[0], j, i) for j, (lab, vs) in enumerate(rows) for i, z in enumerate(vs) if z and z[2] >= 3)
        ROW.setdefault(dq, []).append((rows, [a[0] for a in ix], ix))
    way, OLD = {-1: 0, 1: 0}, min(ROW) if ROW else 0      # 작년 줄이 올해 줄의 앞(-1)에 있나 뒤(1)에 있나
    for dq in sorted(ROW, reverse=True):                 # 새 자료부터
        for rows, X, ix in ROW[dq]:
            for s in (100, 100000):
                H = {}
                for k, (y, dv) in Y.items():
                    if y.get(dq):
                        w = tol(dq, dv, s)
                        for _, j, i in ix[bisect_left(X, y[dq] * s - w):bisect_right(X, y[dq] * s + w)]:
                            H.setdefault(j, {})[k] = i
                done = set()
                for j in sorted(H, key=lambda j: -len(H[j])):
                    ks = {k: i for k, i in H[j].items() if k not in done}
                    if len(set(ks.values())) < 2:      # 부문 둘 이상이 한 줄에서 같이 맞아야
                        continue
                    lab, vs = rows[j]
                    sib = [x for x in range(len(rows)) if x != j and rows[x][0] == lab and abs(len(rows[x][1]) - len(vs)) <= 2 and len(rows[x][1]) > max(ks.values())]
                    sib.sort(key=lambda x: (abs(len(rows[x][1]) - len(vs)), abs(x - j)))      # 칸 수가 같은 줄부터(부문이 늘고 줄면 한두 칸 다를 수 있음)
                    kw = [(k, i) for k, i in ks.items() if Y[k][0].get(dq - 4)]
                    ok = lambda x: all(rows[x][1][i] and abs(rows[x][1][i][0] - Y[k][0][dq - 4] * s) <= tol(dq, Y[k][1], s) for k, i in kw)
                    if kw:                               # 작년 값을 하나라도 알면 그 값이 있는 줄
                        pick = next((x for x in sib if ok(x)), None)
                        if pick is not None:
                            way[1 if pick > j else -1] += 1
                    else:
                        o = -1 if way[-1] >= way[1] else 1
                        c = [x for x in sib if (x - j) * o > 0 and abs(x - j) <= 60]
                        pick = c[0] if c and way[-1] + way[1] else None
                    if pick is None:
                        continue
                    new = {k: rows[pick][1][i] for k, i in ks.items() if dq - 4 not in Y[k][0]}
                    if new and dq - 4 >= OLD:            # 작년 자료에도 같은 값들이 한 줄에 있어야(소급해 고친 값은 여기서 멈춤)
                        if not any({z[0] for z in new.values() if z} <= {z[0] for z in v2 if z} for r2, _, _ in ROW.get(dq - 4, ()) for l2, v2 in r2):
                            continue
                    for k, i in ks.items():
                        z = new.get(k)
                        if z and z[0] and 0.25 <= abs(z[0] / s / Y[k][0][dq]) <= 4:
                            Y[k][0][dq - 4] = z[0] / s
                        done.add(k)
    out = {}
    for k, (y, dv) in Y.items():
        kn, o = KN[k], {}
        for q, v in y.items():
            if q in kn or q >= max(kn):
                continue
            b = 0 if q % 4 == 1 else y.get(q - 1)
            if b is not None:
                o[q] = round(v - b, max(dv, 1))
        out[k] = o
    return out


STOCK = re.compile(r"점포|매장|인원|종업원|직원|계정|회원|잔고|가동|비중|비율|률|단가|재고|수$|ARR|MRR")


def make_one(code):
    d = q10.load(os.path.join(F.KD, code + ".json"), {}) or {}
    raw = dict(keep(code) or {}, **(keep(code, "_t") or {}))
    q = (q10.load(q10.path("jp", code), {}) or {}).get("q") or []
    if not raw or not q:
        return code, {}, {}
    fe = next((int(r["e"][5:7]) for r in reversed(q) if r["p"].endswith("4Q")), 3)
    D = [(docq(x["d"], fe), prep(x["P"])) for x in sorted(raw.values(), key=lambda x: x["d"], reverse=True) if x.get("P")]
    TB, LN = table(D), lines(D)
    lab = {}
    for c in d.get("charts") or []:
        for b in (c.get("bars") or []) + (c.get("lines") or []):
            lab.setdefault((c.get("d"), re.sub(r"_yoy$", "", b["k"])), (c.get("t") or "") + " " + (b.get("l") or "") + " " + (b.get("u") or ""))
    res, rep = {}, {}
    for t, k, src in series(d):
        rows = [r for r in d["tables"][t] if F.yq(r.get("x"))]
        kn = {F.yq(r["x"])[0] * 4 + F.yq(r["x"])[1]: float(r[k]) for r in rows if isinstance(r.get(k), (int, float))}
        if len(kn) < 4 or len(set(kn.values())) < 3 or sorted(len(re.sub(r"\D", "", "%g" % abs(v)).strip("0")) for v in kn.values())[len(kn) // 2] < 2:
            continue                                     # 한 자리 숫자뿐인 계열은 우연히 맞는 일이 많아 하지 않음
        dv, fl = max(dec(v) for v in kn.values()), not STOCK.search(lab.get((t, k), ""))
        g, how = chain(LN, TB, kn, dv, fl)
        if "all" in sys.argv[1:2] or __name__ != "__main__":
            h = HOLD.setdefault(code, [0, 0, []])
            hs = [0, 0]
            if len(kn) >= 6:
                hid = sorted(kn)[:min(4, len(kn) - 4)]
                sub = {x: v for x, v in kn.items() if x not in hid}
                if len(set(sub.values())) >= 3:
                    g2, how2 = chain(LN, TB, sub, dv, fl)
                    for x in hid:
                        if x in g2:
                            h[0] += 1
                            hs[0] += 1
                            WAY.setdefault(how2[x], [0, 0])[0] += 1
                            if abs(g2[x] - kn[x]) <= max(0.02 * abs(kn[x]), 1.01 * 10 ** -dv, 0.11 if dv else 1):
                                h[1] += 1
                                hs[1] += 1
                                WAY[how2[x]][1] += 1
                            else:
                                h[2].append((t, k, x, g2[x], kn[x], how2[x]))
            HS[(code, t, k)] = hs
            if hs[0] > hs[1] or hs[0] < 2:               # 가려 놓은 분기를 하나라도 틀리게 읽었거나 둘도 못 읽은(확인 못 한) 계열은 통째로 뺀다
                g = {}
            for x in sorted(g, reverse=True):            # 자료 두 줄 넘게 같은 값을 말하고, 바로 뒤 분기와 크게 튀지 않는 값만
                nx = g.get(x + 1, kn.get(x + 1))
                if how[(x, "s")][1] < 2 or (nx and not 0.4 <= abs(g[x] / nx) <= 2.5) or (fl and nx == g[x]):
                    del g[x]
            if not fl and dv == 0:                       # 점포·인원처럼 세는 숫자에 소수는 없다
                g = {x: v for x, v in g.items() if v == int(v)}
            nx = min(kn)                                 # 1년 넘게 비고 홀로 떨어진 값은 뺀다
            for x in sorted((x for x in g if x < min(kn)), reverse=True):
                if nx - x > 4:
                    g = {y: v for y, v in g.items() if y > x}
                    break
                nx = x
        old = {x: v for x, v in g.items() if x < min(kn)}
        rep[(t, k)] = (len(kn), len(old), lab.get((t, k), "")[:26], "".join(sorted({how[x][0] for x in old})), *HS.pop((code, t, k), [0, 0]))
        for x, v in g.items():
            res.setdefault(t, {}).setdefault("%02d.%dQ" % ((x - 1) // 4, (x - 1) % 4 + 1), {})[k] = v
    return code, res, rep


def tidy(g, kn, lab):
    """부문 매출에서 음수이거나, 앞뒤·전년 분기 모두와 2.2배 넘게 다른 값(과 그 앞뒤)을 뺀다. 코로나 때(20년 4월~21년 3월 무렵)는 실제로 급감해 그대로 둔다"""
    if "이익" in lab or min(kn.values()) < 0:
        return g
    a, cut = {**g, **kn}, set()
    for x, v in g.items():
        p = [a[y] for y in (x - 1, x + 1, x - 4, x + 4) if y in a and a[y] > 0]
        if v < 0 or (len(p) >= 3 and not 84 <= x <= 88 and (v > 2.2 * max(p) or v < min(p) / 2.2)):
            cut |= {x - 1, x, x + 1}
    return {x: v for x, v in g.items() if x not in cut}


def seg_one(code):
    """한 회사 — seg 로 부문 매출·이익을 늘린다. 아는 분기 4개를 가리고 맞혀 하나라도 틀리거나 둘도 못 읽은 계열은 뺀다"""
    try:
        d = q10.load(os.path.join(F.KD, code + ".json"), {}) or {}
        raw = dict(keep(code) or {}, **(keep(code, "_t") or {}))
        q = (q10.load(q10.path("jp", code), {}) or {}).get("q") or []
        lab, KN, res, rep, h, bad = {}, {}, {}, [], [0, 0], []
        for c in d.get("charts") or []:
            for b in (c.get("bars") or []) + (c.get("lines") or []):
                lab.setdefault((c.get("d"), b["k"]), (c.get("t") or "") + " " + (b.get("l") or "") + " " + (b.get("u") or ""))
        for t, k, _src in series(d):
            kn = {F.yq(r["x"])[0] * 4 + F.yq(r["x"])[1]: float(r[k]) for r in d["tables"][t] if F.yq(r.get("x")) and isinstance(r.get(k), (int, float))}
            if len(kn) >= 8 and "억엔" in lab.get((t, k), "") and not STOCK.search(lab[(t, k)]):
                KN[(t, k)] = kn
        if not raw or not q or len(KN) < 2:
            return {"c": code, "res": {}, "rep": [], "hold": h}
        fe = next((int(r["e"][5:7]) for r in reversed(q) if r["p"].endswith("4Q")), 3)
        D = [(docq(x["d"], fe), prep(x["P"])) for x in sorted(raw.values(), key=lambda x: x["d"], reverse=True) if x.get("P")]
        A, B = seg(D, KN), seg(D, {k: {x: v for x, v in kn.items() if x not in sorted(kn)[:4]} for k, kn in KN.items()})
        for (t, k), kn in KN.items():
            z = [(x, B[(t, k)][x], kn[x]) for x in sorted(kn)[:4] if x in B[(t, k)]]
            no = [a for a in z if abs(a[1] - a[2]) > max(0.02 * abs(a[2]), 0.06)]
            h[0] += len(z)
            h[1] += len(z) - len(no)
            bad += [(t, k, *a) for a in no]
            g, nx = {}, min(kn)
            if len(z) >= 2 and not no:
                for x in sorted((x for x in A[(t, k)] if x < min(kn)), reverse=True):
                    if nx - x > 4:
                        break
                    g[x], nx = A[(t, k)][x], x
            g = tidy(g, kn, lab[(t, k)])
            rep.append((t, k, len(kn), len(g), lab[(t, k)][:26], "부문", len(z), len(z) - len(no)))
            for x, v in g.items():
                res.setdefault(t, {}).setdefault("%02d.%dQ" % ((x - 1) // 4, (x - 1) % 4 + 1), {})[k] = v
        return {"c": code, "res": res, "rep": rep, "hold": h, "bad": bad}
    except Exception as e:
        return {"c": code, "err": repr(e)[:200]}


def check(code):
    """답을 아는 매출·영업이익으로 채점 → (읽은 수, 맞은 수, 틀린 것)"""
    raw = dict(keep(code) or {}, **(keep(code, "_t") or {}))
    q = (q10.load(q10.path("jp", code), {}) or {}).get("q") or []
    if not raw or len(q) < 20:
        return 0, 0, []
    fe = next((int(r["e"][5:7]) for r in reversed(q) if r["p"].endswith("4Q")), 3)
    D = [(docq(x["d"], fe), prep(x["P"])) for x in sorted(raw.values(), key=lambda x: x["d"], reverse=True) if x.get("P")]
    TB, LN, n, ok, bad = table(D), lines(D), 0, 0, []
    for k in "so":
        A = {F.yq(r["p"])[0] * 4 + F.yq(r["p"])[1]: r[k] for r in q if r.get(k) is not None}
        kn = {x: A[x] for x in sorted(A)[-12:]}
        if len(kn) < 12:
            continue
        dv = max(dec(v) for v in kn.values())
        hid = sorted(kn)[:4]                             # 실제로 쓰는 규칙과 똑같이 — 아는 분기 4개를 가려 보고 틀리거나 못 읽으면 쓰지 않음
        g2, _ = chain(LN, TB, {x: v for x, v in kn.items() if x not in hid}, dv, True)
        z = [abs(g2[x] - kn[x]) <= max(0.02 * abs(kn[x]), 0.11) for x in hid if x in g2]
        if not z or not all(z):
            continue
        g, how = chain(LN, TB, kn, dv, True)
        for x, v in g.items():
            if x in A:
                n += 1
                w = WAY.setdefault("매출" + how[x], [0, 0])
                w[0] += 1
                if abs(v - A[x]) <= max(0.02 * abs(A[x]), 0.11):
                    ok += 1
                    w[1] += 1
                else:
                    bad.append((code, k, "%02d.%dQ" % ((x - 1) // 4, (x - 1) % 4 + 1), v, A[x], how[x]))
    return n, ok, bad


def full(code):
    """한 회사 — 채우기 + 매출 채점 + 가려 놓고 맞히기(아는 분기 중 앞 4개를 숨김)"""
    try:
        t0 = time.time()
        _, res, rep = make_one(code)
        n, ok, bad = check(code) if keep(code) and "--chk" in sys.argv else (0, 0, [])
        return {"c": code, "res": res, "rep": [[*k, *v] for k, v in rep.items()], "chk": [n, ok, bad], "hold": HOLD.pop(code, [0, 0, []]), "way": {k: WAY.pop(k) for k in list(WAY)}, "sec": round(time.time() - t0, 1)}
    except Exception as e:
        return {"c": code, "err": repr(e)[:200]}


HOLD, HS, WAY = {}, {}, {}


def main():
    if sys.argv[1] == "seg":                             # 결산단신 부문 표 이어 읽기 → _ir10_seg.jsonl
        out, done = os.path.join(q10.ROOT, "tools", "xbrl_cache", "_ir10_seg.jsonl"), set()
        if os.path.exists(out) and "--new" not in sys.argv:
            done = {json.loads(l)["c"] for l in open(out, encoding="utf-8")}
        cs, t0 = [c for c in F.codes(sys.argv[2:]) if c not in done and (keep(c) or keep(c, "_t"))], time.time()
        print("할 회사", len(cs), flush=True)
        with open(out, "w" if "--new" in sys.argv else "a", encoding="utf-8") as f, Pool(3, maxtasksperchild=8) as ex:
            for i, r in enumerate(ex.imap_unordered(seg_one, cs), 1):
                f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
                if i % 20 == 0:
                    print(i, len(cs), "%.0f초" % (time.time() - t0), flush=True)
        return
    if sys.argv[1] == "all":
        out, done = os.path.join(q10.ROOT, "tools", "xbrl_cache", "_ir10_res.jsonl"), set()
        if os.path.exists(out) and "--new" not in sys.argv:
            done = {json.loads(l)["c"] for l in open(out, encoding="utf-8")}
        cs = [c for c in F.codes(sys.argv[2:]) if c not in done and (keep(c) or keep(c, "_t"))]
        cs.sort(key=lambda c: -os.path.getsize(os.path.join(KEEP, c + ".json.gz")) if os.path.exists(os.path.join(KEEP, c + ".json.gz")) else 0)
        t0 = time.time()
        with open(out, "w" if "--new" in sys.argv else "a", encoding="utf-8") as f, Pool(2, maxtasksperchild=6) as ex:
            for i, r in enumerate(ex.imap_unordered(full, cs), 1):
                f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
                if i % 10 == 0:
                    print(i, len(cs), "%.0f초" % (time.time() - t0), flush=True)
        return
    if sys.argv[1] == "put":                             # all 이 남긴 결과를 kd10 에 쓰기
        M, up = {}, {}
        for fn in ("_ir10_res.jsonl", "_ir10_seg.jsonl"):   # 같은 분기를 둘 다 읽었으면 부문 표 쪽(뒤)
            fp = os.path.join(q10.ROOT, "tools", "xbrl_cache", fn)
            for l in open(fp, encoding="utf-8") if os.path.exists(fp) else ():
                r = json.loads(l)
                for t, rows in (r.get("res") or {}).items():
                    for x, v in rows.items():
                        M.setdefault(r["c"], {}).setdefault(t, {}).setdefault(x, {}).update(v)
        for c, T in M.items():
            for t, rows in T.items():
                for k in {k for v in rows.values() for k in v}:
                    s = sorted((x for x in rows if k in rows[x]), key=F.yq)
                    al = [abs(rows[x][k]) for x in s]
                    md = sorted(al)[len(al) // 2]
                    for x in s:                          # 자릿수가 다른 값은 버림
                        if md and abs(rows[x][k]) > 8 * md and len(al) >= 5:
                            print("뺌", c, t, k, x, rows[x].pop(k), md)
                F.write(c, t, rows, {k: "옛 결산설명회·보충자료·결산단신" for x in rows.values() for k in x})
                up[c] = up.get(c, 0) + len({k for v in rows.values() for k in v})
        F.index()
        print("회사 %d · 계열 %d · 분기 %d" % (len(up), sum(up.values()), sum(len(v) for T in M.values() for r in T.values() for v in r.values())))
        return
    if sys.argv[1] == "check":
        N = OK = 0
        for c in F.codes(sys.argv[2:]):
            n, ok, bad = check(c)
            N, OK = N + n, OK + ok
            print(c, n, ok, bad[:6], flush=True)
        print("읽음 %d · 맞음 %d · %.1f%%" % (N, OK, 100 * OK / max(N, 1)))
        return
    if sys.argv[1] == "make":
        n = [0, 0, 0]
        for c in F.codes(sys.argv[2:]):
            _, res, rep = make_one(c)
            for t, r in res.items():
                if "--dry" not in sys.argv:
                    F.write(c, t, r, {k: "옛 결산설명회·보충자료·결산단신" for x in r.values() for k in x})
            n[0] += len(rep); n[1] += sum(v[1] > 0 for v in rep.values()); n[2] += sum(v[1] for v in rep.values())
            if "-v" in sys.argv:
                for k, v in rep.items():
                    print(c, k, v)
        print("계열 %d · 늘어남 %d · 새 분기 %d" % tuple(n))
        if "--dry" not in sys.argv:
            F.index()
        return
    tan, av = sys.argv[1] == "tan", sys.argv[2:]
    cs = []
    for c in F.codes(av):
        s = series(q10.load(os.path.join(F.KD, c + ".json"), {}) or {})
        if s and (av or not os.path.exists(os.path.join(KEEP, c + ("_t" if tan else "") + ".json.gz"))) and (not tan or av or any("단신" in x[2] for x in s)):
            cs.append(c)
    print("받을 회사", len(cs), flush=True)
    t0 = time.time()
    with Pool(2, maxtasksperchild=8) as ex:      # 일꾼을 자주 새로 띄워 메모리를 비움
        for i, (c, n, new, err) in enumerate(ex.imap(one, [(c, tan) for c in cs]), 1):
            if err or i % 10 == 0 or len(cs) < 9:
                print(f"{i}/{len(cs)} {c} 자료 {n} 새로 {new} {err} · {time.time() - t0:.0f}초", flush=True)
            if err == "디스크 부족":
                break


if __name__ == "__main__":
    main()
