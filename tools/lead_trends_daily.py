# -*- coding: utf-8 -*-
"""구글트렌드 지표 매일 갱신(2026-12-07 사용자: 「구글트렌드같이 하루 한 번도 볼 수 있는 건 다 매일 업데이트해」).

  원장의 kind=trends 지표 전부를 구글 트렌드에서 직접 다시 받는다(Claude 토큰 안 씀 — 윈도 작업 스케줄러가 매일 부름).
    · 5년 주별 값 전체를 새로 받아 wk(주별 원값)와 pts(월평균)를 바꾼다. 구글은 받을 때마다 같은 기간 최고 = 100으로 다시 맞추므로
      일부만 이어 붙이지 않고 통째로 바꾼다(5년 창보다 오래된 달의 옛 값은 그대로 둔다).
    · 아직 안 끝난 이번 주(진행분)는 wk 에만 [날짜, 값, 1]로 넣고 월평균(pts)에는 넣지 않는다 — 차트의 주 점으로 매일 움직임이 보인다.
    · 「0인 주 제외」로 만든 지표는 그 규칙 그대로 월평균을 낸다.
  안전장치(값을 지어내지 않는다)
    · 검색어는 원장에 적힌 것만 쓴다(term → 출처의 「…」 → nm → 제목). 못 찾으면 건너뛴다.
    · 새로 받은 월값이 지금 원장 월값과 겹치는 구간에서 상관 0.6 미만이면 다른 것을 받은 것으로 보고 바꾸지 않는다(기록만).
    · 받기 실패·빈 응답은 건너뛴다. 구글이 막으면(429) 그 회차는 바로 끝내고, 다음 회차가 오래 안 받은 것부터 이어서 받는다
      (작업 스케줄러가 하루 여러 번 부른다 — 그날 이미 받은 지표는 다시 받지 않는다).

  python tools/lead_trends_daily.py            전부(오래 안 받은 것부터)
  python tools/lead_trends_daily.py --only 3563 0325   그 회사만
  --limit N  최대 N개 · --gap 초  요청 간격(기본 45) · --dry  저장 안 함 · --rq  「지금 뜨는 검색어」만 채우기
  지표를 받을 때 3일에 한 번 「지금 뜨는 검색어」(최근 1개월 관련 검색어 급상승·인기)도 받아 it.rq 에 넣는다.
"""
import collections
import datetime as dt
import glob
import json
import os
import re
import statistics
import sys
import time

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAD = os.path.join(ROOT, "docs", "data", "jp", "lead")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
API = "https://trends.google.com/trends/api/"
TODAY = dt.date.today().isoformat()


class Blocked(Exception):
    pass


def session():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    s.get("https://trends.google.com/trends/?geo=US", timeout=25)
    return s


def fetch(s, term, geo, gprop):
    """→ [[주 시작일 YYYY-MM-DD, 값, 진행 중이면 1]] (5년 주별)"""
    req = {"comparisonItem": [{"keyword": term, "geo": geo, "time": "today 5-y"}], "category": 0, "property": gprop}
    r = s.get(API + "explore", params={"hl": "en-US", "tz": "-540", "req": json.dumps(req)}, timeout=25)
    if r.status_code == 429:
        raise Blocked("429")
    r.raise_for_status()
    w = [x for x in json.loads(r.text[5:])["widgets"] if x["id"] == "TIMESERIES"][0]
    r = s.get(API + "widgetdata/multiline", params={"hl": "en-US", "tz": "-540", "req": json.dumps(w["request"]), "token": w["token"]}, timeout=25)
    if r.status_code == 429:
        raise Blocked("429")
    r.raise_for_status()
    out = []
    for x in json.loads(r.text[6:])["default"]["timelineData"]:
        if not x.get("hasData", [True])[0] and not x["value"][0]:
            v = 0
        else:
            v = x["value"][0]
        d = dt.datetime.fromtimestamp(int(x["time"]), dt.timezone.utc).date().isoformat()
        out.append([d, v, 1] if x.get("isPartial") else [d, v])
    return out


def related(s, term, geo, gprop):
    """지금 뜨는 검색어(2026-12-09 사용자) — 최근 1개월 「관련 검색어」 급상승(rise)·인기(top). 「A + B」 합산 검색어는 맨 앞 표기로(구글이 합산엔 관련어를 안 줌)."""
    kw = term.split(" + ")[0].strip()
    req = {"comparisonItem": [{"keyword": kw, "geo": geo, "time": "today 1-m"}], "category": 0, "property": gprop}
    r = s.get(API + "explore", params={"hl": "ja", "tz": "-540", "req": json.dumps(req)}, timeout=25)
    if r.status_code == 429:
        raise Blocked("429")
    r.raise_for_status()
    w = [x for x in json.loads(r.text[5:])["widgets"] if x["id"] == "RELATED_QUERIES"]
    if not w:
        return None
    r = s.get(API + "widgetdata/relatedsearches", params={"hl": "ja", "tz": "-540", "req": json.dumps(w[0]["request"]), "token": w[0]["token"]}, timeout=25)
    if r.status_code == 429:
        raise Blocked("429")
    r.raise_for_status()
    rl = json.loads(r.text[5:])["default"]["rankedList"]
    top = [[k["query"], k.get("value")] for k in (rl[0]["rankedKeyword"] if rl else [])[:8]]
    rise = [[k["query"], k.get("formattedValue")] for k in (rl[1]["rankedKeyword"] if len(rl) > 1 else [])[:8]]
    return {"asof": TODAY, "kw": kw, "top": top, "rise": rise}


def rq_stale(it, days=3):
    a = (it.get("rq") or {}).get("asof")
    return not a or (dt.date.fromisoformat(TODAY) - dt.date.fromisoformat(a)).days >= days


def term_of(it):
    if it.get("term"):
        return it["term"]
    for s_ in it.get("src") or []:
        for k in ("where", "doc"):
            m = re.search(r"「([^」]+)」", str(s_.get(k) or ""))
            if m:
                return m.group(1)
    nm = str(it.get("nm") or "")
    if nm and not nm.startswith("구글트렌드") and "검색" not in nm:
        return nm
    m = re.match(r"^구글트렌드(?:\([^)]*\))?:\s*(.+?)\s*(?:[(（].*)?$", str(it.get("t") or ""))
    return m.group(1) if m else None


def geo_of(it):
    r = it.get("region")
    if r:
        return "" if r == "world" else r
    e = str(it.get("entity") or "") + str(it.get("t") or "")
    return "US" if "미국" in e else ""


def monthly(wk, nozero):
    m = collections.defaultdict(list)
    for r in wk:
        if len(r) > 2:          # 진행 중인 주는 월평균에 넣지 않는다
            continue
        if nozero and not r[1]:
            continue
        m[r[0][:7]].append(r[1])
    return {k: round(sum(v) / len(v), 1) for k, v in m.items()}


def corr(a, b):
    try:
        return statistics.correlation(a, b)
    except Exception:
        return None


def main():
    a = sys.argv[1:]
    dry = "--dry" in a
    limit = int(a[a.index("--limit") + 1]) if "--limit" in a else 10 ** 9
    gap = float(a[a.index("--gap") + 1]) if "--gap" in a else 45.0     # 요청 사이 쉬는 초 — 4초로는 25개쯤에서 구글이 막았다(2026-12-07)
    only = set(a[a.index("--only") + 1:]) - {"--dry"} if "--only" in a else None
    if only:
        only = {x for x in only if not x.startswith("--") and not x.isdigit() or len(x) == 4}
    rqmode = "--rq" in a     # 관련 검색어만 채우기(이미 오늘 받은 지표 포함)
    jobs = []
    for f in sorted(glob.glob(os.path.join(LEAD, "*.json"))):
        c = os.path.basename(f)[:-5]
        if len(c) != 4 or (only and c not in only):
            continue
        try:
            co = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for it in (co.get("lead") or {}).get("items") or []:
            if it.get("kind") == "trends" and ((rqmode and rq_stale(it)) or (not rqmode and it.get("gt_at") != TODAY and it.get("gt_try") != TODAY)):
                jobs.append((it.get("gt_at") or "", c, it["id"]))
    jobs.sort()
    jobs = jobs[:limit]
    by = collections.defaultdict(list)
    for _, c, iid in jobs:
        by[c].append(iid)
    print(dt.datetime.now().strftime("%m-%d %H:%M"), "받을 지표", len(jobs), "· 회사", len(by), flush=True)
    s = session()
    ok = skip = fail = 0
    blocked = False
    notes = []
    for c, ids in by.items():
        p = os.path.join(LEAD, c + ".json")
        co = json.load(open(p, encoding="utf-8"))
        ch = False
        for it in co["lead"]["items"]:
            if it["id"] not in ids:
                continue
            term = term_of(it)
            if not term:
                skip += 1
                notes.append(f"{c} {it['id']} 검색어 못 찾음")
                continue
            gprop = "youtube" if "유튜브" in str(it.get("entity") or "") + str(it.get("t") or "") else ""
            if rqmode:
                try:
                    q = related(s, term, geo_of(it), gprop)
                    if q:
                        it["rq"] = q
                        ok += 1
                        ch = True
                except Blocked:
                    blocked = True
                    notes.append("구글이 요청을 막음(429)")
                    break
                except Exception as e:
                    fail += 1
                    notes.append(f"{c} {it['id']} 관련 검색어 실패 {str(e)[:50]}")
                time.sleep(gap)
                continue
            wk = None
            for k in range(2):
                try:
                    wk = fetch(s, term, geo_of(it), gprop)
                    break
                except Blocked:
                    if k:                      # 한 번 쉬고도 막히면 이번 회차는 끝 — 다음 회차가 오래된 것부터 이어 받는다
                        blocked = True
                        break
                    time.sleep(120)
                    try:
                        s = session()
                    except Exception:
                        pass
                except Exception as e:
                    notes.append(f"{c} {it['id']} 「{term}」 실패 {str(e)[:60]}")
                    break
            if blocked:
                notes.append(f"구글이 요청을 막음(429) — {ok}개 받고 이번 회차 끝")
                break
            time.sleep(gap)
            if not wk or len(wk) < 100 or max(r[1] for r in wk) <= 0:
                fail += 1
                it["gt_try"] = TODAY           # 오늘은 다시 묻지 않는다(값은 그대로)
                ch = True
                continue
            nozero = "0인 주 제외" in json.dumps(it.get("src"), ensure_ascii=False) + str(it.get("entity") or "")
            new = monthly(wk, nozero)
            old = {x[0]: x[1] for x in it.get("pts") or [] if x[1] is not None}
            common = sorted(k for k in new if k in old)[-36:]
            r = corr([new[k] for k in common], [old[k] for k in common]) if len(common) >= 12 else None
            if len(common) >= 12 and (r is None or r < 0.6):
                skip += 1
                notes.append(f"{c} {it['id']} 「{term}」 기존 값과 안 맞음(상관 {r if r is None else round(r, 2)}) — 그대로 둠")
                it["gt_at"] = TODAY          # 내일 또 묻지 않게 날짜만 — 값은 안 바꿈
                it["gt_note"] = "매일 갱신 보류: 직접 받은 값이 기존 값과 다름(검색어·지역 확인 필요)"
                ch = True
                continue
            first = min(new)
            ref = next((x[2] for x in reversed(it.get("pts") or []) if len(x) > 2 and x[2]), "gt")   # 꼬리표 없는 [달, 값] 지표(CELH)에서 멈춰 그 뒤가 전부 막혔다(2026-12-26~28)
            it["pts"] = [x for x in it.get("pts") or [] if x[0] < first] + [[k, v, ref or "gt"] for k, v in sorted(new.items())]
            it["wk"] = wk
            it["term"] = term
            if rq_stale(it):
                try:
                    q = related(s, term, geo_of(it), gprop)
                    if q:
                        it["rq"] = q
                    time.sleep(gap)
                except Blocked:
                    blocked = True
                except Exception as e:
                    notes.append(f"{c} {it['id']} 관련 검색어 실패 {str(e)[:50]}")
            it["gt_at"] = TODAY
            it.pop("gt_note", None)
            for s_ in it.get("src") or []:
                s_["auto"], s_["how"] = "자동", "매일 구글 트렌드에서 직접 다시 받음(lead_trends_daily.py)"
            ok += 1
            ch = True
        if ch and not dry:
            co["updated"] = TODAY
            json.dump(co, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if blocked:
            break
    print(dt.datetime.now().strftime("%m-%d %H:%M"), f"갱신 {ok} · 보류 {skip} · 실패 {fail}", flush=True)
    for n in notes[:60]:
        print("  ", n)
    if not ok and not skip and not fail:
        sys.exit(3)          # 바뀐 것 없음 — 배치 파일이 올리기를 건너뛴다


if __name__ == "__main__":
    main()
