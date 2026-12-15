# -*- coding: utf-8 -*-
"""정부 조달포털(調達ポータル) 낙찰 실적 오픈데이터 → 선행지표 원장.

원천: https://www.p-portal.go.jp/pps-web-biz/UAB02/OAB0201 「落札実績情報の一覧」
  연도별 전체 파일 successful_bid_record_info_all_YYYY.zip (前月末 기준, 매월 갱신)
  CSV 열(머리줄 없음): 案件番号, 案件名, 落札決定日, 落札価格(円), 調達方式코드, 府省코드, 落札者名, 法人番号

원장에 넣는 값(추정 없음, 공개 값 합계만):
  bid  : 최근 12개월 낙찰액 합계(백만 엔) — 법인번호 기준
  bsh  : 같은 기간 컨설팅 피어 낙찰액 중 이 회사 비중(%)
사용: python -X utf8 tools/pp_bids_sync.py   (바뀐 게 없으면 exit 3)
"""
import csv, io, json, os, sys, zipfile, datetime, unicodedata, urllib.request, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", "pp_cache")
URL = "https://api.p-portal.go.jp/pps-web-biz/UAB03/OAB0301?fileversion=v001&filename=successful_bid_record_info_all_%d.zip"
PAGE = "https://www.p-portal.go.jp/pps-web-biz/UAB02/OAB0201"

# 대상 회사: 코드 → 법인번호들
TARGETS = {
    "6532": {"corps": ["7010401111553", "2010401180207"], "name": "ベイカレント(지주+컨설팅)", "share": True,
             "note": "공공 컨설팅 수주 흐름. 매출 대비 규모는 아주 작아(연 수억 엔) 매출 예측보다 공공 부문 진입 신호로 본다."},
    "446A": {"corps": ["6010601048200"], "name": "ノースサンド", "share": False,
             "note": "지금까지 낙찰은 디지털청 Notion 라이선스 재판매뿐(24.5 1,068만 엔 → 26.5 3,481만 엔). 정부 쪽 Notion 도입 확대와 공공 수주 시작 신호로 본다. 점이 드물어 매출 예측용은 아님."},
}
# 점유율 분모 — 정부 컨설팅·조사 일을 따는 주요 회사(이름 일부, NFKC 기준)
PEERS = ["ベイカレント", "アクセンチュア", "デロイト", "トーマツ", "PwC", "EY", "KPMG", "野村総合研究所", "三菱総合研究所",
         "三菱UFJリサーチ", "みずほリサーチ", "みずほ情報総研", "日本総合研究所", "アビーム", "シグマクシス", "ボストン",
         "マッキンゼー", "ドリームインキュベータ"]


def nk(s):
    return unicodedata.normalize("NFKC", s or "")


def fetch(year, cur_fy):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, "%d.zip" % year)
    fresh = os.path.exists(p) and (datetime.datetime.now().timestamp() - os.path.getmtime(p) < 20 * 3600)
    if not os.path.exists(p) or (year >= cur_fy - 1 and not fresh):   # 지난 두 해는 매번(늦게 공표되는 건이 붙음)
        req = urllib.request.Request(URL % year, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as r:
            b = r.read()
        if b[:2] != b"PK":
            raise SystemExit("zip 아님: %d" % year)
        open(p, "wb").write(b)
    with zipfile.ZipFile(p) as z:
        for n in z.namelist():
            yield from csv.reader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig"))


def main():
    today = datetime.date.today()
    cur_fy = today.year if today.month >= 4 else today.year - 1
    peer_n = [nk(x) for x in PEERS]
    tgt = collections.defaultdict(lambda: collections.defaultdict(float))
    cnt = collections.defaultdict(lambda: collections.defaultdict(int))
    peer = collections.defaultdict(float)
    for y in range(2016, cur_fy + 1):
        for r in fetch(y, cur_fy):
            if len(r) < 8 or len(r[2]) < 7:
                continue
            ym, amt = r[2][:7], float(r[3] or 0)
            n = nk(r[6])
            if any(p in n for p in peer_n):
                peer[ym] += amt
            for c, t in TARGETS.items():
                if r[7].strip() in t["corps"]:
                    tgt[c][ym] += amt
                    cnt[c][ym] += 1
    # 전체 파일은 前月末 기준 → 지난달까지만
    last = (today.replace(day=1) - datetime.timedelta(days=1)).strftime("%Y-%m")
    months = []
    d = datetime.date(2016, 4, 1)
    while d.strftime("%Y-%m") <= last:
        months.append(d.strftime("%Y-%m"))
        d = (d + datetime.timedelta(days=32)).replace(day=1)
    any_ch = False
    for c, t in TARGETS.items():
        changed = False
        fp = os.path.join(ROOT, "docs", "data", "jp", "lead", c + ".json")
        co = json.load(open(fp, encoding="utf-8"))
        bid, bsh = [], []
        for i in range(11, len(months)):
            w = months[i - 11:i + 1]
            s = sum(tgt[c][m] for m in w)
            ps = sum(peer[m] for m in w)
            bid.append([months[i], round(s / 1e6, 1), "pp"])
            if ps:
                bsh.append([months[i], round(100 * s / ps, 2), "pp"])
        src = [{"doc": "정부 조달포털(調達ポータル) 落札実績 오픈데이터", "where": "successful_bid_record_info_all_YYYY.zip — 落札者 법인번호 " + " · ".join(t["corps"]),
                "freq": "월 1회(전월말 기준 전체 파일) · 일별 추가분", "auto": "자동", "how": "tools/pp_bids_sync.py 가 연도별 zip 을 받아 법인번호로 합산(jp_monthly.bat)", "url": PAGE}]
        cover = "중앙 부처·기관 조달만(지자체·민간 아님). 落札決定日 기준 월에 넣고 최근 12개월을 합산"
        items = [
            {"id": "bid", "kind": "ext", "rank": 3, "t": "정부 낙찰액(최근 12개월 합)", "short": "정부 낙찰액 12개월", "nm": "정부 낙찰액 12개월 합", "unit": "백만 엔",
             "entity": t["name"], "corp": " · ".join(t["corps"]),
             "note": t["note"] + " " + cover,
             "why": "정부가 공개하는 낙찰 결과 — 공공 부문 수주가 늘면 신규 고객층 확대를 먼저 보여 준다", "src": src, "pts": bid},
            {"id": "bsh", "kind": "ext", "rank": 4, "t": "정부 컨설팅 낙찰 점유율(12개월)", "short": "정부 낙찰 점유율", "nm": "피어 내 정부 낙찰 점유율", "unit": "%",
             "entity": t["name"], "corp": " · ".join(t["corps"]),
             "note": "분모 = 같은 12개월 동안 주요 컨설팅·싱크탱크 18곳(" + "·".join(PEERS[1:]) + ") 낙찰액 합. 액센추어의 시스템 구축 대형 건이 섞여 분모가 출렁인다. " + cover,
             "why": "경쟁사 대비 공공 수주 비중 — 점유율이 오르면 공공 부문에서 자리를 넓히는 중", "src": src, "pts": bsh},
        ]
        if not t.get("share"):
            items = items[:1]
        its = co["lead"]["items"]
        for it in items:
            old = next((x for x in its if x.get("id") == it["id"]), None)
            if old == it:
                continue
            changed = True
            if old:
                its[its.index(old)] = it
            else:
                its.append(it)
        if changed:
            co["updated"] = today.isoformat()
            json.dump(co, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            any_ch = True
            print(c, "갱신", bid[-1], bsh[-1] if bsh else None, "건수(최근12개월)", sum(cnt[c][m] for m in months[-12:]))
    sys.exit(0 if any_ch else 3)


if __name__ == "__main__":
    main()
