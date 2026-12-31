# -*- coding: utf-8 -*-
"""SEC companyfacts 에 최근 보고서가 빠진 회사 — 10-Q·10-K 원본(XBRL)에서 직접 읽어 끼워 넣는다 (2026-12-31)

  왜  모회사·자회사가 보고서 한 부를 같이 내는 곳(전력·리츠: 엔터지·서던·듀크·프로로지스 …)은 2026년 2분기부터 SEC 집계가
      모회사 숫자를 자회사 번호 밑에 달아 두어, 모회사 쪽은 26.1Q 에서 멈춰 있었다. 씨티그룹은 혼자 내는데도 2026년치가 통째로 빠짐.
      반대로 자회사 채권 티커(EAI)에는 모회사 숫자가 들어와 있었다 → us_alias.BOND 로 SEC 자료를 안 받음.
  어떻게  build_us_sc.sec_get 이 부른다(apply). 마지막 보고서가 100일 넘게 지난 회사만 SEC 제출 목록을 보고, 집계에 없는 보고서만 받는다.
      원본에서 「구분(자회사·부문) 없는 값 + 그 회사 번호」만 쓴다 — 연결 재무제표 숫자. 추정·보간 없음.
      받은 것은 tools/xbrl_cache/_us_gap/<접수번호>.json(깃 제외)에 두고 다시 받지 않는다.
  HIST  합병 뒤 회계상 주체가 바뀐 회사(비브마크 = 에쿼티레지덴셜 + 아발론베이, 주체는 아발론베이) — 지난 숫자를 주체 회사 것으로 잇는다.
        보고서의 지난해 비교 칸이 집계의 지난해 값과 다르면(순이익·자산) 그 보고서는 끼우지 않고 알린다 — 두 회사 숫자를 섞지 않게.
  OWN   총매출을 자체 항목 이름으로만 적는 회사(APA) — 원본에서 읽어 tools/us_own.json 에 모아 두고 Revenues 로 넣는다. 새 보고서는 저절로 더함.

  확인  python -X utf8 tools/us_gap.py <CIK> …     무엇을 채웠고, 지난 값과 겹치는 칸이 같은지
"""
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = os.path.join(ROOT, "tools", "xbrl_cache", "_us_gap")
UA = {"User-Agent": "VantageResearch earnings-screen (research@vantage-archive.local)"}
FORMS = ("10-Q", "10-K", "10-QT", "10-KT")
HIST = {906107: 915912}         # 회사 번호 → 지난 숫자를 가져올 회사 번호
OWN = {1841666: "RevenuesAndOther"}
OWNP = os.path.join(ROOT, "tools", "us_own.json")
XI = "{http://www.xbrl.org/2003/instance}"


def get(url, tries=3):
    for i in range(tries):
        try:
            time.sleep(0.15)
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def save(p, o):
    """다 쓴 뒤에 바꿔 치움 — 공간이 모자라 잘려도 전 파일은 남는다"""
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(o, f, separators=(",", ":"))
    os.replace(p + ".tmp", p)


def filings(cik):
    r = json.loads(get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"))["filings"]["recent"]
    return sorted((fd, a, f) for a, f, fd in zip(r["accessionNumber"], r["form"], r["filingDate"]) if f in FORMS)


def instance(cik, accn):
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accn.replace('-', '')}/"
    n = next((f["name"] for f in json.loads(get(base + "index.json"))["directory"]["item"] if f["name"].endswith("_htm.xml")), None)
    return ET.fromstring(get(base + n)) if n else None


def owner(c):
    return int(re.sub(r"\D", "", c.find(XI + "entity").find(XI + "identifier").text) or 0)


def read(root, cik, own=None):
    """XBRL 원본 → [이름공간, 태그, 단위, 시작, 끝, 값] — 구분 없는 문맥, 이 회사 번호만"""
    ctx, unit = {}, {}
    for c in root.iter(XI + "context"):
        p = c.find(XI + "period")
        if c.find(XI + "entity").find(XI + "segment") is not None or c.find(XI + "scenario") is not None or owner(c) != int(cik):
            continue
        t = lambda k: (p.find(XI + k).text or "").strip()[:10] if p.find(XI + k) is not None else None
        ctx[c.get("id")] = (t("startDate"), t("endDate") or t("instant"))
    for u in root.iter(XI + "unit"):
        unit[u.get("id")] = "/".join(x.text.strip().split(":")[-1] for x in u.iter(XI + "measure"))
    out = {}
    for x in root:
        c = ctx.get(x.get("contextRef"))
        if not c or not x.get("unitRef") or not (x.text or "").strip():
            continue
        tag = x.tag.split("}")[-1]
        m = re.match(r"\{https?://(?:fasb\.org|xbrl\.sec\.gov)/(us-gaap|dei)/", x.tag)
        ns = "own" if own and tag == own else m and m[1]
        if not ns:
            continue
        try:
            v = float(x.text)
        except ValueError:
            continue
        out[(ns, tag, unit.get(x.get("unitRef")), c[0], c[1])] = int(v) if v == int(v) else v
    return [[*k, v] for k, v in out.items()]


def report(cik, accn):
    p = os.path.join(KEEP, accn + ".json")
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding="utf-8"))
        except ValueError:
            pass                       # 공간이 없던 날 잘린 파일 — 다시 받음
    root = instance(cik, accn)
    if root is None:
        return []
    r = read(root, cik)
    os.makedirs(KEEP, exist_ok=True)
    save(p, r)
    return r


def cover(cik, days=200):
    """마지막 10-Q·10-K 표지의 발행주식 수 — 주식 종류가 여럿이면 종류별 값을 더함(SEC 집계에는 종류별 값이 안 들어감). (합, 종류 수)"""
    L = filings(cik)
    if not L or (date.today() - date.fromisoformat(L[-1][0])).days > days:
        return None, 0
    root = instance(cik, L[-1][1])
    if root is None:
        return None, 0
    ctx = {}
    for c in root.iter(XI + "context"):
        if owner(c) == int(cik):
            ctx[c.get("id")] = tuple(sorted((x.get("dimension").split(":")[-1], (x.text or "").strip()) for x in c.iter() if x.get("dimension")))
    v = {}
    for x in root:
        if x.tag.endswith("}EntityCommonStockSharesOutstanding") and x.get("contextRef") in ctx and (x.text or "").strip():
            v[ctx[x.get("contextRef")]] = float(x.text)
    if () in v:
        return v[()], 1
    v = {k: n for k, n in v.items() if len(k) == 1 and k[0][0] == "StatementClassOfStockAxis"}
    return (sum(v.values()), len(v)) if v else (None, 0)


def own_rev(d, cik):
    """자체 이름으로만 적는 총매출 → Revenues"""
    cik = int(cik)
    try:
        o = json.load(open(OWNP, encoding="utf-8"))
    except (OSError, ValueError):
        o = {}
    me = o.setdefault(str(cik), {"done": [], "last": "2000-01-01", "v": []})
    if (date.today() - date.fromisoformat(me["last"])).days > 80:
        try:
            for fd, a, form in filings(cik):
                if a in me["done"]:
                    continue
                root = instance(cik, a)
                for ns, tag, un, s, e, v in read(root, cik, OWN[cik]) if root is not None else []:
                    if ns == "own" and un == "USD" and s and [s, e, v] not in [x[:3] for x in me["v"]]:
                        me["v"].append([s, e, v, fd, form])
                me["done"].append(a)
                me["last"] = fd
            save(OWNP, o)
        except Exception as e:
            print("  자체 매출 항목 못 읽음", cik, repr(e)[:120], flush=True)
    if me["v"]:
        d["facts"]["us-gaap"]["Revenues"] = {"units": {"USD": [{"start": s, "end": e, "val": v, "filed": fd, "form": form, "own": 1} for s, e, v, fd, form in me["v"]]}}
    return d


def mixed(g, rows):
    """보고서의 지난 비교 칸이 집계의 지난 값과 다른가 — 순이익·자산이 절반 넘게 어긋나면 다른 회사의 과거"""
    n = bad = 0
    for ns, tag, un, s, e, v in rows:
        if tag in ("NetIncomeLoss", "ProfitLoss", "Assets") and un == "USD":
            h = [f["val"] for f in (g.get(tag) or {}).get("units", {}).get("USD", []) if f.get("start") == s and f["end"] == e]
            if h:
                n += 1
                bad += all(abs(x - v) > abs(x) * 0.005 for x in h)
    return n and bad * 2 > n


def apply(d, cik, log=None):
    if d and int(cik) in OWN:
        d = own_rev(d, cik)
    if d and int(cik) in HIST:
        try:
            d = json.loads(get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{HIST[int(cik)]:010d}.json"))
        except Exception as e:
            print("  지난 숫자 못 받음", cik, repr(e)[:120], flush=True)
    g = ((d or {}).get("facts") or {}).get("us-gaap")
    if not g:
        return d
    seen, last = set(), ""
    for tag in ("Assets", "NetIncomeLoss", "ProfitLoss", "StockholdersEquity"):
        for l in (g.get(tag) or {}).get("units", {}).values():
            for f in l:
                seen.add(f.get("accn"))
                if f.get("form") in FORMS:
                    last = max(last, f.get("filed") or "")
    hist = int(cik) in HIST
    if not last or (not hist and (date.today() - date.fromisoformat(last)).days <= 100):      # 20-F·6-K 회사, 제때 들어온 회사
        return d
    try:
        for fd, a, form in filings(cik):
            if fd <= last or a in seen:
                continue
            rows = report(cik, a)
            if mixed(g, rows):
                print("  과거 숫자가 달라 안 이음", cik, d.get("entityName"), a, form, fd, flush=True)
                continue
            for ns, tag, un, s, e, v in rows:
                x = {"end": e, "val": v, "accn": a, "form": form, "filed": fd, "gap": 1}
                if s:
                    x["start"] = s
                d["facts"].setdefault(ns, {}).setdefault(tag, {"units": {}})["units"].setdefault(un, []).append(x)
            if log is not None:
                log.append((form, fd, len(rows)))
    except Exception as e:             # 못 받으면 지금까지 있던 것만
        print("  SEC 원본 못 읽음", cik, repr(e)[:120], flush=True)
    return d


if __name__ == "__main__":
    for cik in sys.argv[1:]:
        d = json.loads(get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json"))
        log = []
        d = apply(d, cik, log)
        same = diff = 0
        bad = []
        for tag, x in d["facts"]["us-gaap"].items():
            for l in x["units"].values():
                had = {(f.get("start"), f["end"]): f["val"] for f in l if not f.get("gap")}
                for f in l:
                    k = (f.get("start"), f["end"])
                    if f.get("gap") and k in had:
                        if abs(had[k] - f["val"]) <= abs(had[k]) * 0.005:
                            same += 1
                        else:
                            diff += 1
                            if tag in ("Revenues", "NetIncomeLoss", "ProfitLoss", "OperatingIncomeLoss", "Assets", "StockholdersEquity"):
                                bad.append((tag, k, had[k], f["val"]))
        print(cik, d["entityName"], log, "겹치는 칸 같음", same, "다름", diff, bad[:4])
