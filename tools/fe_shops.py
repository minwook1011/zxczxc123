# -*- coding: utf-8 -*-
"""핏이지(212A) 점포 목록 — 회사 점포 사이트(shops.fiteasy.jp/list?pref=…)에서 도도부현·시정촌별로 센다.
출력: docs/data/jp/geo/212A_shops.json  {asof, src, shops:[{n, pref, city, addr, id, soon}]}
사용: python -X utf8 tools/fe_shops.py
"""
import html, json, os, re, sys, urllib.parse, urllib.request, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://shops.fiteasy.jp/"
UA = {"User-Agent": "Mozilla/5.0"}

def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
        return r.read().decode("utf-8", "replace")

def main():
    fp = os.path.join(ROOT, "docs", "data", "jp", "geo", "212A_shops.json")
    if os.path.exists(fp) and "--force" not in sys.argv:   # 주 1회면 충분(월차 작업이 하루 세 번 부름)
        a = json.load(open(fp, encoding="utf-8")).get("asof", "")
        if a and (datetime.date.today() - datetime.date.fromisoformat(a)).days < 7:
            print("점포 목록", a, "— 7일 안 지남, 건너뜀"); return
    top = get(BASE)
    prefs = []
    for p in re.findall(r'href="list\?pref=([^"]+)"', top):
        p = urllib.parse.unquote(p)
        if p not in prefs: prefs.append(p)
    shops = []
    for p in prefs:
        h = get(BASE + "list?pref=" + urllib.parse.quote(p))
        city = ""
        for m in re.finditer(r'<span class="head-main">([^<]+)</span>|<li class="grid__list">(.*?)</li>\s*(?=<li class="grid__list">|</ul>)', h, re.S):
            if m.group(1): city = html.unescape(m.group(1).strip()); continue
            b = m.group(2)
            n = re.search(r'store-list__name[^>]*>([^<]+)<', b)
            if not n: continue
            a = re.search(r'store-list__txt">\s*<p>\s*([^<]+?)\s*</p>', b)
            sid = re.search(r'href="/shop(\d+)"', b)
            txt = re.sub(r"<[^>]+>", " ", b)
            soon = bool(re.search(r"OPEN予定|オープン予定|COMING|近日|プレオープン", txt))
            shops.append({"n": html.unescape(n.group(1).strip()), "pref": p, "city": city, "addr": html.unescape(a.group(1).strip()) if a else "", "id": int(sid.group(1)) if sid else None, "soon": soon})
    seen, out = set(), []
    for s in shops:
        k = (s["n"], s["addr"])
        if k in seen: continue
        seen.add(k); out.append(s)
    od = os.path.join(ROOT, "docs", "data", "jp", "geo"); os.makedirs(od, exist_ok=True)
    geocode(out, fp)
    json.dump({"asof": datetime.date.today().isoformat(), "src": "FIT-EASY 점포 사이트 shops.fiteasy.jp/list?pref=(도도부현)", "shops": out}, open(os.path.join(od, "212A_shops.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    to_kd(out)
    from collections import Counter
    c = Counter(s["pref"] for s in out)
    print(len(out), "곳 · 예정", sum(s["soon"] for s in out)); print(c.most_common())



# 도도부현 인구 — 총무성 人口推計 2024년 10월 1일(천 명), e-Stat statsDataId 0003448232
POP = {"北海道": 5043, "青森県": 1165, "岩手県": 1145, "宮城県": 2248, "秋田県": 897, "山形県": 1011, "福島県": 1743, "茨城県": 2806, "栃木県": 1885, "群馬県": 1890, "埼玉県": 7332, "千葉県": 6251, "東京都": 14178, "神奈川県": 9225, "新潟県": 2099, "富山県": 997, "石川県": 1098, "福井県": 739, "山梨県": 791, "長野県": 1987, "岐阜県": 1916, "静岡県": 3527, "愛知県": 7460, "三重県": 1711, "滋賀県": 1402, "京都府": 2520, "大阪府": 8757, "兵庫県": 5337, "奈良県": 1285, "和歌山県": 880, "鳥取県": 531, "島根県": 642, "岡山県": 1831, "広島県": 2714, "山口県": 1281, "徳島県": 685, "香川県": 917, "愛媛県": 1276, "高知県": 656, "福岡県": 5092, "佐賀県": 788, "長崎県": 1252, "熊本県": 1697, "大分県": 1085, "宮崎県": 1033, "鹿児島県": 1532, "沖縄県": 1466}
KO = {"北海道": "홋카이도", "青森県": "아오모리", "岩手県": "이와테", "宮城県": "미야기", "秋田県": "아키타", "山形県": "야마가타", "福島県": "후쿠시마", "茨城県": "이바라키", "栃木県": "도치기", "群馬県": "군마", "埼玉県": "사이타마", "千葉県": "지바", "東京都": "도쿄", "神奈川県": "가나가와", "新潟県": "니가타", "富山県": "도야마", "石川県": "이시카와", "福井県": "후쿠이", "山梨県": "야마나시", "長野県": "나가노", "岐阜県": "기후", "静岡県": "시즈오카", "愛知県": "아이치", "三重県": "미에", "滋賀県": "시가", "京都府": "교토", "大阪府": "오사카", "兵庫県": "효고", "奈良県": "나라", "和歌山県": "와카야마", "鳥取県": "돗토리", "島根県": "시마네", "岡山県": "오카야마", "広島県": "히로시마", "山口県": "야마구치", "徳島県": "도쿠시마", "香川県": "가가와", "愛媛県": "에히메", "高知県": "고치", "福岡県": "후쿠오카", "佐賀県": "사가", "長崎県": "나가사키", "熊本県": "구마모토", "大分県": "오이타", "宮崎県": "미야자키", "鹿児島県": "가고시마", "沖縄県": "오키나와"}


def to_kd(shops, code="212A"):
    from collections import Counter
    fp = os.path.join(ROOT, "docs", "data", "jp", "kd", code + ".json")
    d = json.load(open(fp, encoding="utf-8"))
    c = Counter(s["pref"] for s in shops)
    rows = []
    for p in POP:
        cc = Counter(s["city"] for s in shops if s["pref"] == p).most_common(3)
        rows.append({"x": p, "p": p, "ko": KO[p], "s": c.get(p, 0), "pop": POP[p], "top": " · ".join("%s %d" % (k, v) for k, v in cc if k)})
    d["tables"]["geo"] = rows
    ch = {"sec": "점포·회원", "t": "점포 지도 — 도도부현별 점포 수와 인구", "d": "geo", "map": 1, "big": "map.html#" + code,
          "def": "회사 점포 사이트에 올라온 점포(입회 접수 중인 오픈 예정 점포 포함 %d곳 — 월차 공시 점포 수보다 조금 많다)를 도도부현별로 셌다. 색이 진할수록 인구 대비 점포가 많은 곳(침투가 깊은 곳), 옅거나 빈 곳이 앞으로 들어갈 자리." % len(shops),
          "src": "점포: FIT-EASY 점포 사이트(shops.fiteasy.jp) %s 기준 · 인구: 총무성 人口推計 2024년 10월 1일(e-Stat)" % datetime.date.today().isoformat()}
    cs = [x for x in d["charts"] if x.get("d") != "geo"]
    i = next((k for k, x in enumerate(cs) if x.get("sec") == "점포·회원"), len(cs))
    cs.insert(i, ch)
    d["charts"] = cs
    json.dump(d, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def geocode(shops, old_fp=None):
    """점포 좌표 — 국토지리원 주소 검색(msearch.gsi.go.jp). 지난 파일에 있던 좌표는 다시 묻지 않는다."""
    import time
    prev = {}
    if old_fp and os.path.exists(old_fp):
        for s in json.load(open(old_fp, encoding="utf-8")).get("shops", []):
            if s.get("ll"): prev[(s["n"], s["addr"])] = s["ll"]
    miss = 0
    for s in shops:
        k = (s["n"], s["addr"])
        if k in prev: s["ll"] = prev[k]; continue
        if s.get("ll") or not s["addr"]: continue
        q = re.sub(r"\s+", "", s["addr"])
        for qq in (q, re.sub(r"[0-9０-９\-－−ー丁目番地号の]+$", "", q), s["pref"] + s["city"]):
            try:
                r = json.loads(get("https://msearch.gsi.go.jp/address-search/AddressSearch?q=" + urllib.parse.quote(qq)))
            except Exception:
                r = []
            time.sleep(0.25)
            if r:
                lo, la = r[0]["geometry"]["coordinates"]; s["ll"] = [round(la, 5), round(lo, 5)]; break
        else:
            miss += 1
    print("좌표", sum(1 for s in shops if s.get("ll")), "/", len(shops), "· 못 찾음", miss)

if __name__ == "__main__":
    if "--geo" in sys.argv:   # 목록은 그대로 두고 좌표만 채운다
        fp = os.path.join(ROOT, "docs", "data", "jp", "geo", "212A_shops.json")
        d = json.load(open(fp, encoding="utf-8")); geocode(d["shops"], fp)
        json.dump(d, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    else:
        main()
