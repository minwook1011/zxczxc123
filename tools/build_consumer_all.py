# -*- coding: utf-8 -*-
"""일본 소비재 전 종목(시총 기준 없음) — 2026-10-29 사용자: '소비재'를 넓게 보고 일본 상장사 전부를 훑어 소비하는 업종은 다 넣는다
   → docs/data/jp/consumer_all.json  ({"updated", "cats", "items": {코드: {n, jp, cat, s, mc, note}}})

  판정·분류  tools/consumer_all_class.json — 2026-10-30 JPX 상장종목 일람(프라임·스탠다드·그로스 내국·외국주, 3,707곳)을
             한 곳씩 카부탄 회사 개요·테마로 보고 판정한 결과 {코드: {g, n, jp, s, amb, mc}}.
             g = 아래 CATS 중 하나, amb = 애매해서 넣은 이유(분명한 소비재면 ""), mc = 판정 때 카부탄 시총(억엔).
  소비재란   사람(개인)이 돈 써서 사거나 이용하는 것 전부. 업종 분류와 상관없이 본다. 애매하면 넣는다(note 에 이유).
             넣음 — 먹는 것(식품·외식·음료·주류·담배), 입는 것(의류·신발·가방), 장난감·캐릭터·가챠, 게임·애니·만화·음악·아이돌,
                    건강식품·보충제·OTC·콘택트렌즈, 화장품·향수·위생용품, 시계·주얼리·안경, 백화점·슈퍼·편의점·드럭·전문점·EC,
                    가구·문구·생활용품·가전·반려동물, 호텔·여행·테마파크·골프·피트니스·스포츠용품·파친코, 개인용 주택·자동차·이륜·타이어,
                    미용·클리닉·결혼·장례·학원·소비자용 인터넷 서비스, 소비재 도매·식품 원료(애매 표시).
             뺌   — 은행·증권·보험·리스·소비자금융, 전력·가스·통신사·철도·물류, B2B 부품·소재·기계·화학 소재·반도체,
                    기업용 소프트웨어·SI·인재·광고대행, 건설·부동산 개발·임대, 처방약·의료기기·바이오.
  이름·시총  100억(vantage-0910) 스크리너 RAW·RAW_EXT·RAW_MAJ 에 있는 종목은 거기 시총(억엔)으로 바꾼다(build_pxall 과 같은 경로).
             거기 없는 소형주는 판정 때 카부탄 시총을 그대로 둔다.
  주가 기준(2026-12-22)  시총 = 주식 수(sh, 자기주식 뺌) × 마지막 종가(px, 날짜 pd), ytd = 작년 마지막 종가 대비 % (tools/jp_val.py).
             일봉은 tools/pxall_cache(build_pxall.py 가 매일 받음 — 다른 곳에 있으면 환경변수 PXALL_CACHE) · docs/data/jp/px 가운데 최신, 7일 넘게 묵었으면 야후로 새로.
             일봉이나 주식 수가 없으면(상장폐지 등) 예전 시총을 그대로 두고 old:1 을 붙임. 전체 기준일은 맨 위 asof.
             build_pxall.py 다음에 돌려야 그날 종가가 들어간다.
  새 상장·재판정  consumer_all_class.json 에 한 줄 넣고(또는 고치고) 이 스크립트를 다시 돌린다.

  python tools/build_consumer_all.py
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jp_val as jv  # noqa: E402
from build_pxall import CACHE, arr, sane, split_mixed, vfile, yahoo  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "consumer_all_class.json")
OUT = os.path.join(ROOT, "docs", "data", "jp", "consumer_all.json")
KST = timezone(timedelta(hours=9))
CATS = ["식품", "음료·주류·담배", "외식", "의류·신발·가방", "시계·주얼리·명품", "화장품·향수·퍼스널케어", "건강식품·보충제·OTC",
        "장난감·캐릭터·가챠", "게임·콘텐츠", "레저·여행·스포츠", "백화점·쇼핑몰", "슈퍼·편의점·할인점", "드럭스토어", "전문점·EC",
        "생활잡화·인테리어·가전", "주택·자동차", "생활서비스", "도매·원료"]


TV_OK = {"2814"}   # 발행주식의 절반이 자기주식이라 카부탄 발행주식수보다 트레이딩뷰 값이 맞음(순이익 ÷ EPS 로 확인)


def vantage_mcap():
    """100억 스크리너 종목의 최신 시총(억엔) — 못 읽으면 {}"""
    out = {}
    for rel, name in (("docs/data/jp/screener-data.js", "RAW"), ("docs/data/jp/consumer-extra.js", "RAW_EXT"),
                      ("docs/data/jp/major-data.js", "RAW_MAJ")):
        try:
            for r in arr(vfile(rel), name):
                if r and r[0] and r[5] is not None:
                    out.setdefault(r[0], r[5])
        except Exception as e:
            print(f"  {rel} 못 읽음: {e}")
    return out


def daily(code, today):
    """마감된 일봉(최신 쪽). 7일 넘게 묵었으면 야후 1년치"""
    rows = sane(jv.closed(jv.rows_of(code, CACHE, os.environ.get("PXALL_CACHE") or CACHE)))
    mixed = split_mixed(rows, [])   # 분할 전후 값이 섞인 캐시
    if not rows or mixed or rows[-1][0] < (today - timedelta(days=7)).isoformat():
        try:
            new = sane(jv.closed(yahoo(code, "2y")))
        except Exception as e:  # noqa: BLE001
            print("  [주가]", code, e)
            new = []
        if new and (not rows or mixed or new[-1][0] > rows[-1][0]):
            rows = new
    return rows


def reprice(items, src):
    """시총·YTD 를 마지막 종가로. 주식 수가 판정 때(10-30) 시총에서 구한 값과 크게 다르면 카부탄 발행주식수로 확인(jp_val.pick_shares) —
    한 번 확인한 회사는 트레이딩뷰 값(shv)이 바뀔 때까지 다시 묻지 않음"""
    prev = (jv.load(OUT, {}) or {}).get("items", {})
    tv, today, ds = jv.tv_shares(), datetime.now(KST).date(), []
    for c, o in items.items():
        rows = daily(c, today)
        if len(rows) < 2:
            o["old"] = 1
            continue
        v = jv.rets(rows)
        w, t = prev.get(c) or {}, tv.get(c)
        if w.get("sh") and (not t or t in (w["sh"], w.get("shv"))):
            sh = w["sh"]
        elif t and (len(c) == 5 or c in TV_OK):   # 우선주(5자리)는 예전 시총이 보통주 값이라 비교하지 않음
            sh = t
        else:
            p0 = jv.close_at(rows, "2026-10-30")
            m0 = (src.get(c) or {}).get("mc")
            sh = jv.pick_shares(c, tv, m0 * 1e8 / p0 if m0 and p0 else None)
        if t and sh != t:
            o["shv"] = t
        o.update({"px": v["px"], "pd": v["pd"], "ytd": v["ytd"], "py": v["py"]})
        ds.append(v["pd"])
        if sh and v["pd"] >= (today - timedelta(days=14)).isoformat():
            o["sh"], o["mc"] = sh, jv.mcap(sh, v["px"])
        else:
            o["old"] = 1
    return max(set(ds), key=ds.count) if ds else None


def main():
    src = json.load(open(SRC, encoding="utf-8"))
    mc = vantage_mcap()
    items, bad = {}, []
    for code in sorted(src, key=lambda c: -((mc.get(c) if c in mc else src[c].get("mc")) or 0)):
        x = src[code]
        if x.get("g") not in CATS:
            bad.append(code)
            continue
        it = {"n": x.get("n") or x.get("jp") or code, "jp": x.get("jp") or "", "cat": x["g"], "s": x.get("s") or "",
              "mc": mc.get(code, x.get("mc"))}
        if x.get("amb"):
            it["note"] = x["amb"]
        items[code] = it
    asof = reprice(items, src)
    items = dict(sorted(items.items(), key=lambda x: -(x[1].get("mc") or 0)))
    out = {"updated": datetime.now(KST).strftime("%Y-%m-%d"), "asof": asof, "cats": CATS, "items": items}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"기준일 {asof} · YTD {sum(1 for v in items.values() if v.get('ytd') is not None)}곳 · 예전 시총 그대로 {[c for c, v in items.items() if v.get('old')]}")
    print(f"완료 {len(items)}곳 · 애매 {sum(1 for v in items.values() if v.get('note'))} · "
          f"100억 시총 반영 {sum(1 for c in items if c in mc)} · {os.path.getsize(OUT) / 1e3:.0f}KB")
    print(" / ".join(f"{c}({sum(1 for v in items.values() if v['cat'] == c)})" for c in CATS))
    if bad:
        print("분류 이름이 CATS 에 없어 뺌:", " ".join(bad))
    return 0


if __name__ == "__main__":
    sys.exit(main())
