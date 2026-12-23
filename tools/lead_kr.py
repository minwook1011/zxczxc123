# -*- coding: utf-8 -*-
"""한국 기업 선행지표(2026-12-23 사용자: 딜리셔스 국민연금 가입자 수·유료화 불만 리뷰). 원장에 "kr" 이 있는 회사만.

  ① 국민연금 가입자 수 — 공공데이터포털 15083277 월 파일(열쇠 필요 없음, 약 115MB). 새 파일이 나온 날만 받고, 회사 줄을 찾으면 멈춘다.
     kr.nps = {name: 사업장명, biz: 사업자번호 앞 6자리}. 자료 달 = 파일의 자료생성년월(전월분).
  ② 유료화 불만 리뷰 — 애플 앱스토어 공개 리뷰 피드(최근 500건). kr.app = 앱 번호.
     별점 3개 이하이면서 유료화 낱말(PAID)이 있는 리뷰를 센다. 본문은 저장하지 않는다(날짜·별점·막힌 기능·중복 확인용 지문만).
     피드가 가끔 빈 응답을 주므로 원장(kr/rev_<코드>.json)에 쌓고, 빈 응답이면 그대로 둔다.
  ③ 크롬 방문 순위 — 구글 CrUX 한국 목록(깃허브 zakird/crux-top-lists, 다음 달 둘째 화요일 무렵). 원장 crux.sites 의 주소만 읽어
     crux.pts = [[달, 순위 구간 상한, …]] 에 붙인다. 5000 = 1천~5천 위, 100000 = 5만~10만 위. 목록에 없으면 null.

  python tools/lead_kr.py            lead_update.py 가 매번 부름
  python tools/lead_kr.py --force    같은 달 파일이라도 다시 받음
"""
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
import sys
import time

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAD = os.path.join(ROOT, "docs", "data", "jp", "lead")
UA = {"User-Agent": "Mozilla/5.0"}
PORTAL = "https://www.data.go.kr"
PK = "15083277"
CRUX = "https://raw.githubusercontent.com/zakird/crux-top-lists/main/data/country/kr"
PAID = re.compile(r"유료|유로 ?결제|구독|멤버 ?[십쉽]|월정액|돈독|돈에 ?(?:미친|환장)|돈 ?벌려고|돈 ?(?:안 ?)?(?:내|낼|냄)|(?:pc|피씨).{0,12}(?:돈|\d+만)"
                  r"|뭐만 ?하면.{0,6}(?:돈|결제)|걸제|결제해야|만원.{0,8}(?:내|결제)|횟수 ?제한|한 ?달에 ?\d+번", re.I)
TAGS = [("PC 화면", r"pc|피씨|컴퓨터|웹"), ("비슷한 상품 찾기", r"유사|비슷한|이미지 ?검색|사진 ?검색"), ("재고 문의", r"재고|문의 ?횟수|주문문의|대화기능"),
        ("찜 폴더", r"찜|폴더|카테고리"), ("직원 계정", r"직원 ?(?:등록|추가|한명)"), ("가격이 비쌈", r"비싸|비쌈|비싼|비쌉|구독료|삼만원|3만원|만원|더럽게|배짱|납득")]


def load(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def save(p, d, **k):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, **k)


def nps_meta(s):
    h = s.get(f"{PORTAL}/data/{PK}/fileData.do", timeout=30).text
    uddi = re.search(r"uddi:[0-9a-f_-]+", h).group(0)
    j = s.get(f"{PORTAL}/tcs/dss/selectFileDataDownload.do", timeout=30,
              params={"recommendDataYn": "Y", "publicDataPk": PK, "publicDataDetailPk": uddi}).json()
    i = j["dataSetFileDetailInfo"]
    return {"file": j["atchFileId"], "sn": j.get("fileDetailSn") or 1, "next": i.get("nextRegistPrarnde"), "reg": (i.get("registDt") or "")[:10]}


def nps_find(s, m, want):
    """want = {코드: {name, biz}} → {코드: [자료 달, 가입자, 신규, 상실, 고지액]}. 줄 단위로 읽다가 다 찾으면 끊는다."""
    out, left = {}, dict(want)
    with s.get(f"{PORTAL}/cmm/cmm/fileDownload.do", params={"atchFileId": m["file"], "fileDetailSn": m["sn"]}, stream=True, timeout=60) as r:
        r.raise_for_status()
        for ln in r.iter_lines(chunk_size=1 << 18):
            for c, w in list(left.items()):
                if w["biz"].encode() in ln and w["name"].encode("cp949") in ln:
                    x = next(csv.reader(io.StringIO(ln.decode("cp949", "replace"))))
                    if x[2].startswith(w["biz"]) and x[3].strip() == "1":
                        out[c] = [x[0], int(x[-4]), int(x[-2]), int(x[-1]), int(x[-3])]
                        del left[c]
            if not left:
                break
    return out


def pension(s, cos, force):
    m = nps_meta(s)
    todo = {}
    for c, d in cos.items():
        it = next(i for i in d["lead"]["items"] if i["id"] == "nps")
        if force or it.get("file") != m["file"]:
            todo[c] = d["kr"]["nps"]
        nx = m["next"] or ""
        it["nx"] = {"date": nx, "note": "공공데이터포털에 적힌 다음 등록 예정일 — 그 전달 가입자 수가 나옴"}
        d["lead"]["next"] = {"date": nx, "note": it["nx"]["note"]}
        d["refs"]["nps"]["date"] = m["reg"]
    got = nps_find(s, m, todo) if todo else {}
    for c in todo:
        if c not in got:
            print("  국민연금: 못 찾음", c)
            continue
        ym, n, a, b, won = got[c]
        it = next(i for i in cos[c]["lead"]["items"] if i["id"] == "nps")
        it["pts"] = sorted([p for p in it["pts"] if p[0] != ym] + [[ym, n, "nps"]])
        it["flow"] = sorted([p for p in it.get("flow", []) if p[0] != ym] + [[ym, a, b, won]])
        it["file"] = m["file"]
        print(f"  국민연금 {c} {ym} {n}명(신규 {a} · 상실 {b})")
    if not todo:
        print("  국민연금: 새 파일 없음 · 다음 등록", m["next"])


def judge(stars, text):
    if stars > 3 or not PAID.search(text):
        return 0, []
    return 1, [n for n, p in TAGS if re.search(p, text, re.I)]


def feed(s, app):
    rows = []
    for p in range(1, 11):
        try:
            es = s.get(f"https://itunes.apple.com/kr/rss/customerreviews/page={p}/id={app}/sortby=mostrecent/json", timeout=25).json()["feed"].get("entry", [])
        except (requests.RequestException, ValueError, KeyError):
            es = []
        es = es if isinstance(es, list) else [es]
        es = [e for e in es if "im:rating" in e]
        if not es:
            break
        rows += [(e["updated"]["label"][:10], int(e["im:rating"]["label"]), e["title"]["label"] + " | " + e["content"]["label"].replace("\n", " ")) for e in es]
        time.sleep(0.7)
    return rows


def add_rows(led, rows):
    have, n = {r[4] for r in led["rows"]}, 0
    for d, st, t in rows:
        h = hashlib.sha1(t.encode("utf-8")).hexdigest()[:10]
        if h not in have:
            have.add(h)
            led["rows"].append([d, st, *judge(st, t), h])
            n += 1
    led["rows"].sort(key=lambda r: r[0], reverse=True)
    return n


def ym_range(a, b):
    y, m = int(a[:4]), int(a[5:7])
    while f"{y}-{m:02d}" <= b:
        yield f"{y}-{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def q_of(d):
    return f"{d[2:4]}.{(int(d[5:7]) - 1) // 3 + 1}Q"


def reviews(c, d, led):
    today, start = dt.date.today().isoformat(), "2018-01"
    rows = [r for r in led["rows"] if r[0][:7] >= start]
    it = next(i for i in d["lead"]["items"] if i["id"] == "rev")
    cnt = {}
    for r in rows:
        cnt[r[0][:7]] = cnt.get(r[0][:7], 0) + r[2]
    it["pts"] = [[m, cnt.get(m, 0), "rev"] for m in ym_range(start, today[:7])]   # 리뷰가 없는 달은 0
    qs = {}
    for r in rows:
        q = qs.setdefault(q_of(r[0]), {"all": 0, "paid": 0, "tags": {}})
        q["all"] += 1
        q["paid"] += r[2]
        for t in r[3]:
            q["tags"][t] = q["tags"].get(t, 0) + 1
    rv = d["rev"]
    rv.update({"q": [[k, qs[k]["paid"], qs[k]["all"], qs[k]["tags"]] for k in sorted(qs) if k >= "24.1Q"], "tags": [t[0] for t in TAGS],
               "last": [[r[0], r[1], r[3]] for r in rows if r[2]][:12], "checked": led.get("checked")})
    d["refs"]["rev"]["date"] = led.get("checked")


def crux_due(ym):
    """ym(자료 달) 목록이 나오는 날 = 다음 달 둘째 화요일."""
    y, m = int(ym[:4]), int(ym[5:7])
    d = dt.date(y + m // 12, m % 12 + 1, 1)
    return d + dt.timedelta(days=(1 - d.weekday()) % 7 + 7)


def crux(s, cos):
    cos = {c: d for c, d in cos.items() if d.get("crux")}
    today, got = dt.date.today(), {}
    last = (today.replace(day=1) - dt.timedelta(days=1)).isoformat()[:7]
    for c, d in cos.items():
        x = d["crux"]
        for ym in ym_range(x["pts"][-1][0] if x["pts"] else "2025-01", last):
            if any(p[0] == ym for p in x["pts"]) or crux_due(ym) > today:
                continue
            if ym not in got:
                r = s.get(f"{CRUX}/{ym.replace('-', '')}.csv.gz", timeout=60)
                rows = gzip.decompress(r.content).decode("utf-8", "replace").splitlines() if r.status_code == 200 else []
                got[ym] = dict(ln.rsplit(",", 1) for ln in rows if "," in ln) if len(rows) > 100000 else None   # 덜 받은 목록은 쓰지 않음
            if not got[ym]:
                print("  방문 순위: 아직 없음", ym)
                break
            x["pts"].append([ym] + [int(v) if (v := got[ym].get("https://" + t["o"])) else None for t in x["sites"]])
            print("  방문 순위", c, x["pts"][-1])
        ld = x["pts"][-1][0]
        nx = list(ym_range(ld, f"{int(ld[:4]) + 1}-12"))[1]
        x["next"] = [nx, crux_due(nx).isoformat()]
        x["checked"] = today.isoformat()


def main():
    idx = load(os.path.join(LEAD, "index.json"))
    cos = {c: d for c in idx["cos"] if (d := load(os.path.join(LEAD, f"{c}.json"))) and d.get("kr")}
    if not cos:
        return
    s = requests.Session()
    s.headers.update(UA)
    try:
        pension(s, cos, "--force" in sys.argv)
    except Exception as e:   # 원천이 막혀도 나머지는 그대로
        print("  국민연금 실패", repr(e)[:160])
    try:
        crux(s, cos)
    except Exception as e:
        print("  방문 순위 실패", repr(e)[:160])
    for c, d in cos.items():
        p = os.path.join(LEAD, "kr", f"rev_{c}.json")
        led = load(p, {"rows": []})
        rows = feed(s, d["kr"]["app"])
        if rows:
            n = add_rows(led, rows)
            led["checked"] = dt.date.today().isoformat()
            print(f"  리뷰 {c} 피드 {len(rows)}건 · 새 리뷰 {n}건")
        else:
            print(f"  리뷰 {c} 빈 응답 — 쌓아 둔 {len(led['rows'])}건 그대로")
        save(p, led, separators=(",", ":"))
        reviews(c, d, led)
        d["updated"] = dt.date.today().isoformat()
        save(os.path.join(LEAD, f"{c}.json"), d, indent=1)


if __name__ == "__main__":
    main()
