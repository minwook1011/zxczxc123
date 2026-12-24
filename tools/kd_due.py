# -*- coding: utf-8 -*-
"""실적이 나왔는데 기업 창 「데이터」 그래프가 아직 옛 분기인 회사의 할 일 목록 — 2026-12-24 사용자.
   (「실적 나오면 데이터도 자동으로 반드시 같이」 「설명회 자료가 아직 없으면 언제 뜨는지 적어 뒀다가 뜨는 날 바로」)

  목록  docs/data/jp/kd_due.json  {"updated":…, "items":{코드:{q 최신 분기, ld 실적 발표일, last 그래프가 멈춘 분기, n 밀린 그래프 수, t 제목들,
                                   st "나옴"|"대기"|"단신", due 자료 예정일, why 예정일 근거, doc 자료 날짜, tries}}, "skip":{코드:{그래프 제목:[분기, 이유]}}}
        기업 창 데이터 머리글에 「설명회 자료 11/20 예정」이 이 파일로 뜬다.
  예정일  ① 설명회 일정(ircall.json) ② 그 회사가 같은 분기에 결산단신 뒤 며칠 만에 자료를 냈는지(지난 3년) ③ 다른 분기의 평균

  python -X utf8 tools/kd_due.py                 자동으로 붙일 수 있는 것(kd_next)을 먼저 붙이고 목록을 다시 만든다. 토큰 안 씀. --scan 이면 목록만
  python -X utf8 tools/kd_due.py todo            지금 읽을 수 있는 회사(자료가 나왔거나 결산단신만으로 되는 곳) — 예약 작업이 이걸 보고 채운다
  python -X utf8 tools/kd_due.py show <코드>     밀린 그래프마다 항목·단위·출처·최근 값
  python -X utf8 tools/kd_due.py read <코드> [찾을 말|…] [--prev]   이번 분기 자료의 글(줄마다). --prev 는 전년 같은 분기 자료, --all 은 쪽 전부
  python -X utf8 tools/kd_due.py img <코드> <문서번호> <쪽> <저장할 폴더>      그 쪽을 그림으로(막대 위 숫자처럼 글만으로 헷갈릴 때)
  python -X utf8 tools/kd_due.py put <코드> <json 파일>    {"v":{"표":{"27.2Q":{"항목":값}}}, "skip":{"그래프 제목":"이유"}, "src":"27.2Q 결산설명회 자료"}
        전년비(_yoy) 항목은 알아서 셈. 이미 있는 값과 다르면 멈춤(회사가 고쳐 낸 값이면 "fix":true). 직전·전년 분기와 3배 넘게 다르면 멈춤(맞으면 "ok":["항목"])
"""
import json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_q10 as q10
import kd_fill10 as F
import kd_ir10 as I
import kd_next as N

JP = os.path.dirname(F.KD)
OUT = os.path.join(JP, "kd_due.json")


def now():
    return datetime.now(q10.KST)


class D(dict):
    fe = 3      # 결산이 끝나는 달


def kd(c):
    d = D(q10.load(os.path.join(F.KD, c + ".json"), {}) or {})
    d.fe = next((int(r["e"][5:7]) for r in reversed((q10.load(q10.path("jp", c), {}) or {}).get("q") or []) if r["p"].endswith("4Q") and r.get("e")), 3)
    return d


def cum(d, ch, lq):
    """누계로 적은 표(「27.상반기」「26.2Q누계」「26년 통기」)에 최신 분기까지의 누계가 이미 있나"""
    ks = [z["k"] for z in (ch.get("bars") or []) + (ch.get("lines") or [])]
    y, n = (lq - 1) // 4, (lq - 1) % 4 + 1
    W = re.compile(r"(20)?%02d(\.|년 ?)(%dQ ?누계%s)" % (y, n, {2: "|상반기|중간", 4: "|연간|통기"}.get(n, "")))
    return any(W.fullmatch(str(r.get("x") or "")) and any(r.get(k) is not None for k in ks) for r in d["tables"].get(ch.get("d")) or [] if isinstance(r, dict) and not r.get("plan"))


def behind(d, lq, skip=None):
    """N.behind + 연간 그래프. 회사가 이번 분기에 안 밝힌 것(skip)은 뺀다"""
    out = [(i, N.lab(q)) for i, q in N.behind(d, lq) if not cum(d, d["charts"][i], lq)]
    nen = getattr(d, "fe", 3) != 12      # 「2025년도」 = 2026년에 끝난 결산(12월 결산 회사만 같은 해)
    fy = 2000 + ((lq - 1) // 4 if lq % 4 == 0 else (lq - 1) // 4 - 1)      # 다 끝난 가장 최근 결산 해
    for i, c in enumerate(d.get("charts") or []):
        ks = [z["k"] for z in (c.get("bars") or []) + (c.get("lines") or [])]
        ys = [int(str(r.get("x"))[:4]) + (nen and str(r.get("x"))[4:6] == "년도") for r in d["tables"].get(c.get("d")) or [] if isinstance(r, dict) and re.match(r"20\d\d(년|\.\d|$|\()?", str(r.get("x") or "")) and not r.get("plan") and any(r.get(k) is not None for k in ks)]
        if ys and all(re.fullmatch(r"20\d\d.*", str(r.get("x"))) for r in d["tables"][c["d"]]) and max(ys) == fy - 1 and not N.OLD.search(c.get("t") or ""):
            out.append((i, str(max(ys))))
    sk = skip or {}
    return [(i, q) for i, q in out if (sk.get(d["charts"][i].get("t")) or [None])[0] not in (N.lab(lq), "끝")]


def files(c):
    """그 회사가 낸 결산단신과 설명회·보충 자료 [(날짜, 종류, 문서번호, 제목)]"""
    out = []
    for it in json.loads(q10.get(q10.LIST.format(code=c)) or b"{}").get("items", []):
        t = it.get("Tdnet", it)
        m, ti = re.search(r"(\d{18})\.pdf", t.get("document_url", "")), t.get("title", "")
        if m and t.get("pubdate", "") >= "2023":
            k = "단신" if "決算短信" in ti and "訂正" not in ti else "자료" if I.IR.search(ti) and not I.NO.search(ti) and re.search("決算|四半期|業績|補足|補充|説明会|データ|ファクト|Fact|FACT", ti) else None
            if k:
                out.append((t["pubdate"][:10], k, m[1], ti))
    return sorted(out)


def when(c, ld, fl, call):
    """→ (상태, 예정일, 근거, 자료 날짜)"""
    D = lambda s: date.fromisoformat(s)
    mats = [f for f in fl if f[1] == "자료" and D(ld) - timedelta(days=3) <= D(f[0]) <= D(ld) + timedelta(days=75)]
    if mats:
        return "나옴", None, None, mats[-1][0]
    lag, same = [], []
    for f in [f for f in fl if f[1] == "단신" and f[0] < ld]:
        g = [(D(m[0]) - D(f[0])).days for m in fl if m[1] == "자료" and -3 <= (D(m[0]) - D(f[0])).days <= 60]
        if g:
            lag.append(min(g))
            if abs((D(ld) - D(f[0])).days % 365 - 0) <= 20 or (D(ld) - D(f[0])).days % 365 >= 345:
                same.append(min(g))
    m = re.search(r"(\d{1,2})/(\d{1,2})", (call or {}).get("t") or "")
    if m:
        y = D(ld).year + (int(m[1]) < D(ld).month)
        due = date(y, int(m[1]), int(m[2]))
        if due >= D(ld):
            return "대기", due.isoformat(), "결산설명회 날짜", None
    for a, w in ((same, "지난해 같은 분기에"), (lag, "지난 분기들에")):
        if a:
            k = sorted(a)[len(a) // 2]
            return "대기", (D(ld) + timedelta(days=max(k, 0))).isoformat(), f"{w} 결산단신 {k}일 뒤 나옴", None
    return "단신", None, "따로 내는 설명회 자료 없음 — 결산단신·회사 누리집", None


def scan(auto=True):
    st = q10.load(OUT, {}) or {}
    skip, old = st.get("skip") or {}, st.get("items") or {}
    ann = (q10.load(os.path.join(JP, "ann.json"), {}) or {}).get("items") or {}
    call = (q10.load(os.path.join(JP, "ircall.json"), {}) or {}).get("items") or {}
    L = []
    for f in sorted(os.listdir(F.KD)):
        c = f[:-5]
        if re.fullmatch(r"[0-9][0-9A-Z]{3}", c):
            d, lq = kd(c), N.latest(c)
            if d and lq and behind(d, lq, {t: v for t, v in (skip.get(c) or {}).items() if v[0] == "끝"}):      # 이번 분기 건너뛴 그래프도 새 자료가 나왔는지는 본다
                L.append(c)
    made = []
    if auto:
        for c in L:
            if not behind(kd(c), N.latest(c), skip.get(c)):
                continue
            k = N.lab(N.latest(c))
            if (old.get(c) or {}).get("auto") == k + "|" + ((old.get(c) or {}).get("doc") or ""):      # 같은 자료로 이미 해 봄
                continue
            try:
                n, _ = N.update(c)
                if n:
                    made.append((c, n))
            except Exception as e:
                print(c, "자동 오류", repr(e)[:100], flush=True)
    with ThreadPoolExecutor(3) as ex:
        FL = dict(zip(L, ex.map(lambda c: safe(files, c), L)))
    items = {}
    for c in L:
        d, lq = kd(c), N.latest(c)
        ld = (ann.get(c) or {}).get("ld")
        late = max((f[0] for f in FL[c] or [] if f[1] == "자료" and ld and f[0] >= ld), default="")
        for t in [t for t, v in (skip.get(c) or {}).items() if v[0] == N.lab(lq) and len(v) > 2 and late > v[2]]:      # 건너뛴 뒤에 새 자료가 나왔으면 다시 본다
            del skip[c][t]
        b = behind(d, lq, skip.get(c))
        if not b:
            continue
        s, due, why, doc = when(c, ld, FL[c], call.get(c)) if ld and FL[c] is not None else ("단신", None, "목록 못 봄", None)
        t = now().date().isoformat()
        if s == "대기" and due < now().date().isoformat():      # 예정일이 지났는데 거래소에 없으면 회사 누리집에만 올렸을 수 있음 — 바로 찾아보게
            s, why = "단신", f"예정일({due[5:]})이 지났는데 거래소에는 없음 — 회사 누리집"
        o = old.get(c) or {}
        same = o.get("q") == N.lab(lq) and (o.get("doc") or "") == (doc or "")      # 새 자료가 나오면 처음부터
        x = {"n_": d.get("n"), "q": N.lab(lq), "ld": ld, "last": max(q for _, q in b), "n": len(b), "t": [d["charts"][i].get("t") for i, _ in b][:6], "st": s, "due": due, "why": why, "doc": doc}
        x["tries"], x["at"] = (o.get("tries", 0), o.get("at")) if same else (0, None)
        x["auto"] = N.lab(lq) + "|" + (doc or "") if auto else o.get("auto")
        items[c] = {k: v for k, v in x.items() if v not in (None, "")}
    st = {"updated": now().strftime("%Y-%m-%d %H:%M"), "items": items, "skip": skip}
    save(st)
    n = {k: sum(x["st"] == k for x in items.values()) for k in ("나옴", "대기", "단신")}
    print(f"자동으로 붙인 회사 {len(made)} · 계열 {sum(n for _, n in made)} | 밀린 회사 {len(items)} · 그래프 {sum(x['n'] for x in items.values())} — 자료 나옴 {n['나옴']} · 자료 기다림 {n['대기']} · 결산단신만 {n['단신']}")


def safe(f, *a):
    try:
        return f(*a)
    except Exception as e:
        print(a[0], repr(e)[:80])
        return None


def save(st):
    with open(OUT + ".part", "w", encoding="utf-8", newline="\n") as f:
        json.dump(st, f, ensure_ascii=False, separators=(",", ":"))
    for i in range(20):      # 다른 프로그램이 잠깐 열어 둔 때(윈도우 액세스 거부)는 다시
        try:
            return os.replace(OUT + ".part", OUT)
        except PermissionError:
            if i == 19:
                raise
            time.sleep(0.3)


def todo():
    I_ = (q10.load(OUT, {}) or {}).get("items") or {}
    t = now().date().isoformat()
    L = [(c, x) for c, x in I_.items() if x["st"] in ("나옴", "단신") and (not x.get("tries") or (x["tries"] < 7 and (x.get("at") or "") <= (now().date() - timedelta(days=7)).isoformat()))]      # 못 찾은 곳은 일주일마다 다시(회사 누리집에만 늦게 올리는 곳이 있음)
    L.sort(key=lambda a: (a[1]["st"] != "나옴", a[1].get("tries", 0), "" if not a[1].get("ld") else -int(a[1]["ld"].replace("-", ""))) if a[1].get("ld") else (True, 9, 0))
    for c, x in L:
        print(c, x.get("n_"), x["q"], "발표", x.get("ld"), "·", x["st"], x.get("doc") or "", f"· 밀린 그래프 {x['n']}", x["t"][:4])
    W = sorted((x["due"], c, x.get("n_")) for c, x in I_.items() if x["st"] == "대기")
    print(f"읽을 회사 {len(L)} · 자료 기다리는 회사 {len(W)}", *[f"{a[5:].replace('-', '/')} {b} {n}" for a, b, n in W[:30]])


def show(c):
    d, lq, sk = kd(c), N.latest(c), ((q10.load(OUT, {}) or {}).get("skip") or {}).get(c)
    print(c, d.get("n"), "최신 분기", N.lab(lq), d.get("unit"))
    for i, last in behind(d, lq, sk):
        ch = d["charts"][i]
        R = [r for r in d["tables"][ch["d"]] if not r.get("plan")]
        print(f"\n[{ch['t']}] 표 {ch['d']} · {last}에서 멈춤 · 출처 {ch.get('src')}" + (" · 주 " + ch["def"] if ch.get("def") else ""))
        for z in (ch.get("bars") or []) + (ch.get("lines") or []):
            v = [(r["x"], r.get(z["k"])) for r in R if r.get(z["k"]) is not None][-6:]
            print("  ", z["k"], "|", z.get("l"), "|", z.get("u"), "|", " ".join(f"{a}={b}" for a, b in v))


def read(c, words, prev, every):
    x = kd(c)
    q = (q10.load(q10.path("jp", c), {}) or {})["q"]
    fe = next((int(r["e"][5:7]) for r in reversed(q) if r["p"].endswith("4Q")), 3)
    lq = N.latest(c) - (4 if prev else 0)
    I.one((c, False)); I.one((c, True))
    raw = dict(I.keep(c) or {}, **(I.keep(c, "_t") or {}))
    W = re.compile(words) if words else None
    for no, z in sorted(raw.items(), key=lambda a: a[1]["d"]):
        if I.docq(z["d"], fe) != lq:
            continue
        print(f"\n##### {z['d']} {z['t']} · 문서번호 {no} — {len(z['P'])}쪽")
        for pn, ws in z["P"]:
            rows = []
            for w in sorted(ws, key=lambda w: (w[2], w[0])):
                if rows and abs(rows[-1][0] - w[2]) <= 3:
                    rows[-1][1].append(w)
                else:
                    rows.append([w[2], [w]])
            tx = []
            for y, r in rows:
                r.sort()
                s, e = "", None
                for w in r:
                    s += ("" if e is None else " " if w[0] - e < 9 else "  ") + w[3]
                    e = w[1]
                tx.append(s)
            if W and not any(W.search(re.sub(r"\s", "", s)) for s in tx):
                continue
            print(f"--- {pn}쪽")
            print("\n".join(tx if every or not W else [s for j, s in enumerate(tx) if any(W.search(re.sub(r"\s", "", tx[k])) for k in range(max(0, j - 3), min(len(tx), j + 4)))])[:6000])


def img(c, no, pn, out):
    import fitz
    b = next((x for x in (q10.get(u.format(c=c, d=no)) for u in I.PDFS) if x), None)
    if not b:
        sys.exit("자료를 못 받음")
    with fitz.open(stream=b, filetype="pdf") as p:
        os.makedirs(out, exist_ok=True)
        f = os.path.join(out, f"{c}_{no[-6:]}_{pn}.png")
        p[int(pn) - 1].get_pixmap(dpi=110).save(f)
        print(f)


class Lock:      # 여러 일꾼이 한꺼번에 put 해도 목록이 안 꼬이게
    def __enter__(self):
        for _ in range(300):
            try:
                self.f = os.open(OUT + ".lock", os.O_CREAT | os.O_EXCL)
                return
            except FileExistsError:
                if time.time() - os.path.getmtime(OUT + ".lock") > 60:
                    os.remove(OUT + ".lock")
                time.sleep(0.2)
        sys.exit("목록이 잠겨 있음")

    def __exit__(self, *a):
        os.close(self.f)
        os.remove(OUT + ".lock")


def put(c, fn):
    J = json.load(open(fn, encoding="utf-8"))
    p = os.path.join(F.KD, c + ".json")
    d, st = kd(c), q10.load(OUT, {}) or {}
    head = open(p, encoding="utf-8").read(4)
    bad, n, src = [], 0, J.get("src") or ""
    for t, Q in (J.get("v") or {}).items():
        rows = d["tables"].get(t)
        if not isinstance(rows, list):
            sys.exit(f"표 {t} 없음")
        keys = {z["k"] for ch in d["charts"] if ch.get("d") == t for z in (ch.get("bars") or []) + (ch.get("lines") or [])}
        order = lambda x: (F.yq(x)[0] * 4 + F.yq(x)[1]) if F.yq(x) else int(x[:4]) if re.match(r"20\d\d", x) else None
        for x in sorted(Q, key=order):
            row = next((r for r in rows if r.get("x") == x and not r.get("plan")), None)
            if row is None:
                row = {"x": x}
                j = next((k for k, r in enumerate(rows) if order(str(r.get("x"))) is not None and order(str(r["x"])) > order(x) or r.get("plan")), len(rows))
                rows.insert(j, row)
            by = {order(str(r.get("x"))): r for r in rows if order(str(r.get("x"))) is not None and not r.get("plan")}
            o, back = order(x), 4 if F.yq(x) else 1
            for k, v in Q[x].items():
                if k not in keys:
                    bad.append(f"{t}.{k} 는 그래프에 없는 항목"); continue
                if v is None:
                    continue
                if not isinstance(v, (int, float)):
                    bad.append(f"{x} {k}={v} 숫자 아님"); continue
                h = row.get(k)
                if h is not None and abs(h - v) > max(0.006 * abs(h), 0.11) and not J.get("fix"):
                    bad.append(f"{x} {k} 이미 {h}, 넣으려는 값 {v}"); continue
                nb = [by[o - s].get(k) for s in (1, back) if o - s in by and isinstance(by[o - s].get(k), (int, float)) and by[o - s].get(k)]
                if nb and k not in (J.get("ok") or []) and "yoy" not in k and not any(abs(a) / 3 <= abs(v) <= abs(a) * 3 for a in nb) and max(map(abs, nb)) >= 3:
                    bad.append(f"{x} {k}={v} 가 이웃 {nb} 와 3배 넘게 다름(맞으면 ok 에)"); continue
                row[k] = v
                n += 1
                y = k + "_yoy"
                a = (by.get(o - back) or {}).get(k)
                if y in keys and y not in Q[x] and N.pct(v, a) is not None:
                    row[y] = N.pct(v, a)
    if bad:
        print("멈춤 — 안 넣음\n" + "\n".join(bad))
        sys.exit(1)
    lq = N.lab(N.latest(c))
    for t, why in (J.get("skip") or {}).items():
        if not any(ch.get("t") == t for ch in d["charts"]):
            sys.exit(f"그래프 「{t}」 없음")
        st.setdefault("skip", {}).setdefault(c, {})[t] = ["끝" if why.startswith("끝") else lq, why, now().date().isoformat()]
    if n:
        for ch in d["charts"]:
            t = (J.get("v") or {}).get(ch.get("d")) or {}
            ks = {z["k"] for z in (ch.get("bars") or []) + (ch.get("lines") or [])}
            if src and any(ks & set(r) for r in t.values()) and src not in (ch.get("src") or ""):
                ch["src"] = ((ch.get("src") or "") + " · " + src).strip(" ·")
        d["asof"] = now().strftime("%Y-%m-%d")
        with open(p + ".part", "w", encoding="utf-8", newline="\n") as f:
            json.dump(d, f, ensure_ascii=False, **({"indent": 1} if head.startswith("{\n") else {"separators": (",", ":")}))
        os.replace(p + ".part", p)
    left = behind(d, N.latest(c), (st.get("skip") or {}).get(c))
    it = (st.get("items") or {}).get(c)
    if it:
        if left:
            it.update(n=len(left), t=[d["charts"][i].get("t") for i, _ in left][:6], tries=it.get("tries", 0) + 1, at=now().date().isoformat())
        else:
            st["items"].pop(c)
    save(st)
    print(f"{c} {n}칸 넣음 · 남은 그래프 {len(left)}", [d["charts"][i].get("t") for i, _ in left][:8])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if a[:1] == ["todo"]:
        todo()
    elif a[:1] == ["show"]:
        show(a[1])
    elif a[:1] == ["read"]:
        read(a[1], a[2] if len(a) > 2 else "", "--prev" in sys.argv, "--all" in sys.argv)
    elif a[:1] == ["img"]:
        img(*a[1:5])
    elif a[:1] == ["put"]:
        with Lock():
            put(a[1], a[2])
    else:
        scan("--scan" not in sys.argv)
