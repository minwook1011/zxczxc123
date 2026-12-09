# -*- coding: utf-8 -*-
"""IP·브랜드·제품 검색어 전수조사 결과 → 선행지표 원장(2026-12-09 사용자: 「주요 소비재 기업 전수조사해서 IP 다 넣어」).

  입력  조사 결과 JSON 들 {"companies":[{"c", "entries":[{name_ko, what, why, terms[], region, priority}],
                                            "keep_existing":[id], "drop_or_fix":[{id, reason, terms[], region}], "note"}]}
  · entries → kind=trends 지표(grp="ip", id ip1…), 검색어 = 일본인이 실제로 치는 표기들을 「A + B」로 합산(구글 트렌드가 더해서 셈).
    같은 검색어·지역 지표가 이미 있으면 새로 만들지 않는다. 값(pts)은 비워 두고 lead_trends_daily.py(매시간 20개)가 받는다.
  · drop_or_fix 에 고친 검색어가 있으면 그 지표의 검색어·지역을 바꾸고 옛 값을 비운다(다시 받음 — 정의가 바뀌었으므로).
    고친 검색어 없이 「빼라」만 있으면 지우지 않고 ip_note 에 이유만 남긴다(사용자 판단).
  python tools/lead_ip_apply.py out0.json out1.json … [--dry]
"""
import datetime as dt
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAD = os.path.join(ROOT, "docs", "data", "jp", "lead")
TODAY = dt.date.today().isoformat()
RNAME = {"JP": "일본", "US": "미국", "world": "전 세계", "": "전 세계"}


def norm_region(r):
    r = (r or "JP").strip()
    return "world" if r.lower() in ("world", "global", "ww") else r.upper()


def src_of(term, region, how="매일 구글 트렌드에서 직접 다시 받음(lead_trends_daily.py)"):
    return [{"doc": f"Google Trends (region={region}, 5년)", "where": f"검색어 「{term}」" + (" (표기 합산)" if " + " in term else "") + " 주별 → 월평균",
             "freq": "주 단위(월로 묶음)", "auto": "자동", "how": how}]


def main():
    a = sys.argv[1:]
    dry = "--dry" in a
    files = [x for x in a if not x.startswith("--")]
    add = fix = note = 0
    for f in files:
        for co_r in json.load(open(f, encoding="utf-8")).get("companies") or []:
            c = co_r["c"]
            p = os.path.join(LEAD, c + ".json")
            if not os.path.exists(p):
                print("원장 없음", c)
                continue
            co = json.load(open(p, encoding="utf-8"))
            items = co["lead"]["items"]
            byid = {x["id"]: x for x in items}
            have = {((x.get("term") or "").strip(), norm_region(x.get("region") or ("world" if "world" in json.dumps(x.get("src"), ensure_ascii=False) else "JP")))
                    for x in items if x.get("kind") == "trends"}
            ch = False
            for d in co_r.get("drop_or_fix") or []:
                it = byid.get(d.get("id"))
                if not it or it.get("kind") != "trends":
                    continue
                terms = [t.strip() for t in d.get("terms") or [] if t and t.strip()]
                if terms:
                    term, reg = " + ".join(terms[:4]), norm_region(d.get("region"))
                    if (term, reg) in have and term != it.get("term"):
                        it["ip_note"] = f"고친 검색어 「{term}」는 다른 지표에 이미 있음 — {d.get('reason', '')}"
                        note += 1
                    else:
                        old = it.get("term")
                        it.update({"term": term, "term_nm": "·".join(terms[:4]), "region": reg, "pts": [], "src": src_of(term, reg)})
                        for k in ("wk", "gt_at", "gt_try", "gt_note", "rq", "_m"):
                            it.pop(k, None)
                        nm = (it.get("term_ko") or it.get("nm") or terms[0])
                        it["t"] = f"구글트렌드({RNAME.get(reg, reg)}): {term}"
                        it["ip_note"] = f"{TODAY} 검색어 교체: 「{old}」 → 「{term}」 — {d.get('reason', '')}"
                        have.add((term, reg))
                        fix += 1
                else:
                    it["ip_note"] = f"{TODAY} 전수조사 의견: {d.get('reason', '')} (지우지 않음 — 사용자 판단)"
                    note += 1
                ch = True
            n0 = max([int(x["id"][2:]) for x in items if x["id"].startswith("ip") and x["id"][2:].isdigit()] or [0])
            for e in sorted(co_r.get("entries") or [], key=lambda e: e.get("priority") or 9):
                terms = [t.strip() for t in e.get("terms") or [] if t and t.strip()]
                if not terms:
                    continue
                term, reg = " + ".join(terms[:4]), norm_region(e.get("region"))
                if (term, reg) in have or any((t, reg) in have for t in terms):
                    continue
                n0 += 1
                nm = (e.get("name_ko") or terms[0]).strip()
                items.append({"id": f"ip{n0}", "kind": "trends", "grp": "ip", "rank": round(1.0 + (e.get("priority") or 5) * 0.05 + n0 * 0.001, 3),
                              "term": term, "term_nm": "·".join(terms[:4]), "term_ko": nm, "region": reg, "ipk": e.get("what") or "",
                              "t": f"구글트렌드({RNAME.get(reg, reg)}): {term}", "short": f"검색: {nm}", "nm": nm[:18], "unit": "지수",
                              "entity": f"구글 트렌드({RNAME.get(reg, reg)})", "corp": nm, "volatile": e.get("what", "").startswith("IP"),
                              "pts": [], "why": (e.get("why") or "").strip(),
                              "note": "0~100(5년 중 최고 = 100). 일본인이 실제로 치는 표기를 더한 값(" + "·".join(terms[:4]) + "). 전수조사(" + TODAY + ")로 추가",
                              "src": src_of(term, reg)})
                have.add((term, reg))
                add += 1
                ch = True
            if co_r.get("note"):
                co["ip_note"] = co_r["note"]
            if ch and not dry:
                co["log"] = [{"d": TODAY, "by": "사용자 요청", "t": "IP·브랜드·제품 검색어 전수조사 반영(구글트렌드 일본어 표기)"}] + co.get("log", [])
                json.dump(co, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"새 지표 {add} · 검색어 교체 {fix} · 의견만 {note}" + (" (저장 안 함)" if dry else ""))


if __name__ == "__main__":
    main()
