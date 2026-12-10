# -*- coding: utf-8 -*-
"""기업 데이터(kd) 월차 표·차트 이어 받기(2026-12-10 사용자: 「월차가 들어가는 곳을 다 인지하고 있다가 월차 나오자마자 바로 다 적용해야 돼」).

  일본 스크리닝 종목 창의 「월차 최근 24개월」 표와 월차 차트(회원 수·점포 수·지역별 등)는
  docs/data/jp/kd/<코드>.json 의 tables.mm(달별 m0, m1 … 열)에서 그린다. 처음 만들 때(2026-11-16) 한 번 받아 넣고
  다시 채우는 곳이 없어 10월에 멈춰 있었다.
  여기서 docs/data/jp/monthly/<코드>.json(build_monthly.py — 월차 원장, 열 이름 한국어)의 같은 이름 열을 찾아
  빠진 달을 붙이고 최근 2개월은 고쳐 쓴다(회사 정정 반영).
    · 열 이름 = kd 표(table 차트)의 cols[].l 과 월차 파일 cols 가 같을 때만(공백 무시). 단위가 다르면(만 명 ↔ 명) 건너뜀.
    · 겹치는 최근 3개월이 하나라도 다르면(허용 0.15 또는 1%) 그 열은 손대지 않는다 — 정의가 다른 열, 값을 지어내지 않는다.
    · 월차 파일에 없는 열(원장 6칸 밖 계열)은 새 달에 빈칸 — 선행지표 갱신 예약 작업이 jp_monthly(series=)로 채운다.
    · 출처 문구의 「jp_monthly 원장 YYYY-MM-DD 기준」을 최신 공시일로 바꾼다.

  python tools/kd_monthly_sync.py [코드 …]     바뀐 파일 수 출력, 없으면 종료 코드 3
"""
import glob
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KD = os.path.join(ROOT, "docs", "data", "jp", "kd")
MO = os.path.join(ROOT, "docs", "data", "jp", "monthly")


def nm(s):   # 비교용 이름 — 공백 무시, 中国(지방) 번역이 「중국」/「주고쿠」로 갈림
    return re.sub(r"\s+", "", s or "").replace("주고쿠", "중국")


def ym2x(m):
    return m[2:4] + "." + m[5:7]


def xnorm(x):   # kd 달 표기가 「26.9」처럼 0 없이 섞인 파일이 있다 → 「26.09」
    m = re.match(r"^(\d{2})\.(\d{1,2})$", str(x))
    return f"{m.group(1)}.{int(m.group(2)):02d}" if m else x


SCALE = {("억엔", "엔"): 1e-8, ("백만 엔", "엔"): 1e-6, ("만 명", "万人"): 1, ("만 명", "人"): 1e-4, ("명", "人"): 1, ("천 명", "千人"): 1,
         ("곳", "店"): 1, ("점", "店"): 1, ("개", "店"): 1}


def ko_pairs():
    """build_monthly.py 와 같은 일본어 → 한국어 낱말표(100억 MO_DICT + 추가)."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import build_monthly as bm
    v = r"C:\devantage-0910"
    js = open(os.path.join(v, "docs", "jp-screener.js"), encoding="utf-8").read() if os.path.exists(os.path.join(v, "docs", "jp-screener.js")) else bm._get(bm.GH + "docs/jp-screener.js")
    m = re.search(r"const MO_DICT=(\[.*?\]);", js, re.S)
    more = [["店舗数", "점포 수"], ["会員数", "회원 수"], ["数", " 수"], ["東海", "도카이"], ["関東", "간토"], ["関西", "간사이"], ["甲信越", "고신에쓰"],
            ["東北", "도호쿠"], ["四国", "시코쿠"], ["北陸", "호쿠리쿠"], ["北海道", "홋카이도"], ["九州沖縄", "규슈·오키나와"], ["九州", "규슈"], ["沖縄", "오키나와"], ["近畿", "긴키"]]
    pairs = sorted((json.loads(m.group(1)) if m else []) + more, key=lambda p: -len(p[0]))
    return lambda name: bm.ko(name, pairs)


EXTRA = os.path.join(ROOT, "tools", "kd_extra")


def extra_rows(c, ko):
    """tools/kd_extra/<코드>.json — 월차 파일(원장 6칸) 밖 계열. 선행지표 갱신 예약 작업이 jp_monthly(code=코드) latest 의
    그 달 전 계열을 원문 이름 그대로 넣는다: {"months": {"2026-11": {"東海 店舗数": 181, …}}, "units": {…}, "src": 원문 주소}"""
    p = os.path.join(EXTRA, c + ".json")
    if not os.path.exists(p):
        return {}, {}
    d = json.load(open(p, encoding="utf-8"))
    ser, un = {}, {}
    for m, vals in (d.get("months") or {}).items():
        for jp, v in vals.items():
            if v is None:
                continue
            k = ko(jp)
            ser.setdefault(nm(k), {})[ym2x(m)] = v
            un[nm(k)] = ko((d.get("units") or {}).get(jp, ""))
    real = set(ser)
    for k in list(real):   # 「… 전년 대비」 계열은 접미어 뺀 이름으로도 — 같은 이름의 진짜 계열(수준 값)이 있으면 안 덮음
        kk = k.replace("전년대비", "")
        if kk and kk != k and kk not in real:
            ser.setdefault(kk, {}).update(ser[k])
            un[kk] = un[k]
    return ser, un


def main():
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    changed, skipped = [], []
    for f in sorted(glob.glob(os.path.join(KD, "*.json"))):
        c = os.path.basename(f)[:-5]
        if only and c not in only:
            continue
        mp = os.path.join(MO, c + ".json")
        hasx = os.path.exists(os.path.join(EXTRA, c + ".json"))
        if not os.path.exists(mp) and not hasx:   # 월차 탭(build_monthly)에 없는 회사도 kd_extra 가 있으면 그걸로(2026-12-10)
            continue
        kd = json.load(open(f, encoding="utf-8"))
        mm = (kd.get("tables") or {}).get("mm")
        if not mm:
            continue
        mo = json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else {}
        cols, units, rows = mo.get("cols") or [], mo.get("units") or [], mo.get("rows") or []
        if not rows and not hasx:
            continue
        # kd 열 이름: table 차트 cols, 없으면 차트 lines/bars 의 l
        lab, kun = {}, {}
        for ch in kd.get("charts") or []:
            if ch.get("d") != "mm":
                continue
            for s in (ch.get("cols") or []) + (ch.get("lines") or []) + (ch.get("bars") or []):
                if ch.get("table") or s["k"] not in lab:
                    lab[s["k"]] = s.get("l") or ""
                    kun[s["k"]] = s.get("u") or ""
        idx = {nm(cn): i for i, cn in enumerate(cols)}
        for i, cn in enumerate(cols):   # kd 표 이름은 「전점 매출」, 월차 파일은 「전점 매출 전년 대비」 — 접미어 빼고도 맞춰 봄(겹치는 달 값 대조는 그대로, 2026-12-10)
            idx.setdefault(nm(cn).replace("전년대비", ""), i)
        src = {}
        for k, l in lab.items():
            i = idx.get(nm(l))
            if i is None:
                continue
            u = units[i] if i < len(units) else ""
            ku = kun.get(k, "")
            sc = 1
            if ku and u and ku not in ("%", "전년=100") and nm(ku) != nm(u):
                if (ku, u) in SCALE:
                    sc = SCALE[(ku, u)]
                else:
                    skipped.append(f"{c} {l} 단위 {ku}≠{u}")
                    continue
            src[k] = {ym2x(r[0]): (round(r[1 + i] * sc, 2) if sc != 1 else r[1 + i]) for r in rows if 1 + i < len(r) and r[1 + i] is not None}
        if not src and not hasx:
            continue
        exk = set()
        if os.path.exists(os.path.join(EXTRA, c + ".json")):
            KO = globals().get("_KO") or ko_pairs()
            globals()["_KO"] = KO
            ex, exu = extra_rows(c, KO)
            for k, l in lab.items():
                if nm(l) in ex:
                    sc = SCALE.get((kun.get(k, ""), exu.get(nm(l), "")), 1)
                    cur = src.setdefault(k, {})
                    if not cur:
                        exk.add(k)
                    for x, v in ex[nm(l)].items():
                        cur.setdefault(x, round(v * sc, 2) if sc != 1 else v)
            # kd_extra "map": {kd 열 키: 원문 계열 이름} — kd 표 이름과 원문 번역이 안 맞는 회사(2026-12-10).
            # exk 에 안 넣으므로 겹치는 달 값 대조(아래)를 그대로 거친다 — 겹치는 달이 없거나 다르면 안 붙음.
            xd = json.load(open(os.path.join(EXTRA, c + ".json"), encoding="utf-8"))
            # 값은 원문 이름 또는 {"from": 원문 이름, "scale": 엔→억엔 1e-8, "add": 전년比 지수→YoY % 는 -100}
            for k, jp in (xd.get("map") or {}).items():
                if k not in lab:
                    continue
                sc, ad = 1, 0
                if isinstance(jp, dict):
                    sc, ad, jp = jp.get("scale", 1), jp.get("add", 0), jp["from"]
                cur = src.setdefault(k, {})
                for m, vals in (xd.get("months") or {}).items():
                    if vals.get(jp) is not None:
                        cur[ym2x(m)] = round(vals[jp] * sc + ad, 2) if (sc != 1 or ad) else vals[jp]
                exk.discard(k)
        for r in mm:
            r["x"] = xnorm(r["x"])
        byx = {r["x"]: r for r in mm}
        keys = [k for k in mm[-1].keys() if k != "x"]
        ok = {}
        for k, ser in src.items():
            common = sorted(x for x in ser if x in byx and byx[x].get(k) is not None)[-3:]
            if not common and k in exk:   # 원장 6칸 밖 계열(jp_monthly 원문 그대로) — 겹치는 달 없이 빈 달만 채움
                ok[k] = ser
                continue
            if not common:
                skipped.append(f"{c} {lab[k]} 겹치는 달 없음")
                continue
            if any(abs(float(byx[x][k]) - float(ser[x])) > max(0.15, abs(float(ser[x])) * 0.01) for x in common):
                skipped.append(f"{c} {lab[k]} 값 다름")
                continue
            ok[k] = ser
        if not ok:
            continue
        last = mm[-1]["x"]
        recent = set(sorted(byx)[-2:])
        ch = False
        newx = sorted({x for ser in ok.values() for x in ser if x > last})
        for x in newx:
            r = {"x": x}
            r.update({k: None for k in keys})
            mm.append(r)
            byx[x] = r
            ch = True
        for k, ser in ok.items():
            for x, v in ser.items():
                if x in byx and (x in recent or x in newx or byx[x].get(k) is None) and byx[x].get(k) != v:
                    byx[x][k] = v
                    ch = True
        if not ch:
            continue
        mm.sort(key=lambda r: r["x"])
        pub = mo.get("pub") or ""
        if pub:
            for chh in kd.get("charts") or []:
                if chh.get("src"):
                    chh["src"] = re.sub(r"jp_monthly 원장 \d{4}-\d{2}-\d{2} 기준", f"jp_monthly 원장 {pub} 기준", chh["src"])
        json.dump(kd, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        changed.append(f"{c} {last}→{mm[-1]['x']} ({len(ok)}/{len(lab)}열)")
    print("kd 월차 이어 받음", len(changed))
    for x in changed:
        print("  ", x)
    if skipped:
        print("건너뜀", len(skipped), skipped[:15])
    if not changed:
        sys.exit(3)


if __name__ == "__main__":
    main()
