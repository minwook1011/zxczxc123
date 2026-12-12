# -*- coding: utf-8 -*-
"""한국 기업 10년 연간 재무(DART, InvestingWiki kr_financials) — 2026-12-12 사용자.

  대상  시가총액 상위 500 (반드시) + 코스피 거래대금 상위 500 + 코스닥 거래대금 상위 500
        거래대금 = 최근 20거래일 평균(data/kr/all/index.json 의 a20, tools/build_kr_all.py)
  받기  Claude 가 kr_financials(company='코드,코드,…' 10곳, mode='annual', periods=10)를 부르고,
        응답의 periods·rows 를 그대로(원 단위 숫자 그대로) 아래 모양으로 tools/kr_fin10_inbox/<아무이름>.json 에 쓴다:
          {"005930": {"basis": "CFS", "p": ["2025FY", …], "rows": {"매출액": [...], "영업이익": [...], …}}, …}
        그 다음 python -X utf8 tools/kr_fin10.py ingest  → docs/data/kr/fin10/<코드>.json(억원) + 진행표
  화면  기업 창(app.js drawKr)이 data/kr/fin10/<코드>.json 이 있으면 「연간 실적 10년」 표·차트를 그림

  python -X utf8 tools/kr_fin10.py targets        대상 목록 다시 만들기(docs/data/kr/fin10/_index.json)
  python -X utf8 tools/kr_fin10.py next [N]       아직 안 받은 코드 N곳(기본 100)을 10곳씩 콤마로 한 줄씩
  python -X utf8 tools/kr_fin10.py ingest         inbox 파일을 저장하고 지움
  python -X utf8 tools/kr_fin10.py status
"""
import datetime as dt
import glob
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "data", "kr", "fin10")
IDX = os.path.join(OUT, "_index.json")
INBOX = os.path.join(ROOT, "tools", "kr_fin10_inbox")
KEYS = {"매출액": "rev", "영업이익": "op", "당기순이익": "ni", "지배주주순이익": "cni", "자산총계": "ta", "부채총계": "tl",
        "자본총계": "te", "지배주주지분": "ce", "영업활동현금흐름": "ocf", "capex(유형자산취득)": "capex"}


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def save(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def targets():
    it = load(os.path.join(ROOT, "docs", "data", "kr", "all", "index.json"), {}).get("items") or {}
    if not it:
        sys.exit("data/kr/all/index.json 이 없음 — tools/build_kr_all.py 먼저")
    mc = sorted(it, key=lambda c: -(it[c].get("mc") or 0))[:500]
    ks = sorted((c for c in it if it[c].get("m") == "KS"), key=lambda c: -(it[c].get("a20") or it[c].get("amt") or 0))[:500]
    kq = sorted((c for c in it if it[c].get("m") == "KQ"), key=lambda c: -(it[c].get("a20") or it[c].get("amt") or 0))[:500]
    order, seen = [], set()
    for c in mc + ks + kq:   # 시총 큰 순 먼저 받고, 그다음 거래대금 순
        if c not in seen:
            seen.add(c)
            order.append(c)
    o = load(IDX, {})
    o.update({"made": dt.date.today().isoformat(), "rule": "시총 상위 500 + 코스피 거래대금(20일 평균) 상위 500 + 코스닥 상위 500",
              "targets": order, "names": {c: it[c]["n"] for c in order}})
    o.setdefault("done", {})
    save(IDX, o)
    print(f"대상 {len(order)}곳 (시총 500 · 코스피 {len(ks)} · 코스닥 {len(kq)} 합집합) · 받음 {len(o['done'])}")


def pending():
    o = load(IDX, {})
    return [c for c in o.get("targets", []) if c not in o.get("done", {})]


def nxt(n):
    p = pending()[:n]
    for i in range(0, len(p), 10):
        print(",".join(p[i:i + 10]))


def ingest():
    o = load(IDX, {})
    o.setdefault("done", {})
    n = 0
    for f in sorted(glob.glob(os.path.join(INBOX, "*.json"))):
        try:
            b = json.load(open(f, encoding="utf-8"))
        except Exception as e:
            print("못 읽음", os.path.basename(f), e)
            continue
        for c, x in b.items():
            rows = x.get("rows") or {}
            per = x.get("p") or []
            if x.get("unit") and "KRW" not in str(x.get("unit")) and "원" not in str(x.get("unit")):
                o["done"][c] = "통화 다름(" + str(x.get("unit")) + ")"   # 원화 아닌 보고(두산밥캣 USD 등) — 억원으로 못 바꿈
                continue
            out = {"c": c, "n": (o.get("names") or {}).get(c, ""), "basis": x.get("basis"), "u": "억원",
                   "p": [s.replace("FY", "") for s in per], "at": dt.date.today().isoformat()}
            for k, v in rows.items():
                kk = KEYS.get(k)
                if kk:
                    out[kk] = [None if a is None else round(a / 1e8, 1) for a in v]
            if per and ("rev" in out or "op" in out or "ni" in out):
                save(os.path.join(OUT, c + ".json"), out)
                o["done"][c] = out["at"]
                n += 1
            else:
                o["done"][c] = "없음"   # 재무 없음(신규 상장·리츠 등) — 다시 묻지 않음
        os.remove(f)
    save(IDX, o)
    print(f"저장 {n}곳 · 받음 {len(o['done'])} / {len(o.get('targets', []))} · 남음 {len(pending())}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "targets":
        targets()
    elif cmd == "next":
        nxt(int(sys.argv[2]) if len(sys.argv) > 2 else 100)
    elif cmd == "ingest":
        ingest()
    else:
        o = load(IDX, {})
        print(f"대상 {len(o.get('targets', []))} · 받음 {len(o.get('done', {}))} · 남음 {len(pending())}")
