"""new 진단(#jp/n) 1차 거르기 — AI 없이. 2026-12-13 사용자
결산단신 XBRL(tools/xbrl_cache/<코드>/*.zip)의 qualitative.htm(경영성적 개황 글)을 분기별로 뽑고,
「그 회사 앞 분기들 글에 없던 말(가타카나·한자·영숫자 덩어리)」이 들어간 문장 중 시작·출시·진출 같은 신호어가 있는 문장만 남긴다.
그 말이 뒤 분기에 다시 나온 문장도 같이 남겨 단계(본격화·기여 등)를 매길 수 있게 한다.
출력: tools/newdx_cache/cand.json  {코드: {"q":[분기...], "c":[[분기, 문장, [새 말...]], ...], "f":[[분기, 문장], ...]}}
  c = 처음 나온 문장, f = 그 새 말이 뒤 분기에 다시 나온 문장(따라가기)
"""
import os, re, zipfile, html, json, sys, collections
ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "xbrl_cache"); OUT = os.path.join(ROOT, "newdx_cache"); os.makedirs(OUT, exist_ok=True)
NQ = 5
CUE = re.compile(r"新た|新規|開始|参入|進出|立ち上げ|立上げ|発売|出店|開業|オープン|本格|初の|初めて|新業態|新ブランド|新商品|新製品|新サービス|新事業|着手|試験|テスト|実証|トライアル|導入|提携|協業|買収|子会社化|設立|稼働|量産|受注を獲得|採用され|ローンチ|リリース|展開を開始|拡販|販路")
FOLLOW = re.compile(r"本格|拡大|伸長|寄与|貢献|増加|好調|順調|拡充|増産|増設|出店|追加|強化|計画|見込|進捗|縮小|撤退|終了|中止|低調|苦戦|減少")
TERM = re.compile(r"[ァ-ヶー・]{3,}|[一-龥々ァ-ヶーＡ-Ｚａ-ｚA-Za-z０-９0-9]{4,}")
STOP = set("当中間連結会計期間 当第３四半期 前年同期 前年同期比 連結会計年度 営業利益 経常利益 売上高 親会社株主 セグメント 中期経営計画 インバウンド".split())
def qlab(end):   # 2026-09-30 → 3Q26
    y, m = int(end[:4]), int(end[5:7]); return "%dQ%02d" % ((m - 1) // 3 + 1, y % 100)
def text_of(zf):
    try:
        z = zipfile.ZipFile(zf); names = z.namelist()
        q = [n for n in names if n.endswith("qualitative.htm")]
        if not q: return None, None
        ends = [re.search(r"-(\d{4}-\d{2}-\d{2})-\d{2}-\d{4}-\d{2}-\d{2}", n) for n in names]
        ends = [e.group(1) for e in ends if e]
        if not ends: return None, None
        t = z.read(q[0]).decode("utf-8", "ignore")
    except Exception:
        return None, None
    t = re.sub(r"<style.*?</style>", "", t, flags=re.S); t = re.sub(r"<br\s*/?>|</p>|</div>|</tr>|</td>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t); t = html.unescape(t); t = re.sub(r"[ 　\t]+", " ", t)
    i = t.find("経営成績", t.find("目次") + 200 if "目次" in t else 0)
    body = t[i:] if i >= 0 else t
    m = re.search(r"\n\s*[２2][\.．]\s*(会計基準|中間|四半期|連結|財務|個別)", body)
    if m: body = body[:m.start()]
    return min(ends, key=lambda e: abs(int(e[5:7]) - 6) * 0) if False else max(set(ends), key=ends.count), body[:40000]
def sents(body):
    out = []
    for s in re.split(r"(?<=。)|\n", body):
        s = s.strip()
        if 12 <= len(s) <= 400 and "百万円" not in s[:0]: out.append(s)
    return out
def terms(s): return set(x for x in TERM.findall(s) if x not in STOP)
def main(codes=None):
    res = {}
    dirs = sorted(d for d in os.listdir(SRC) if os.path.isdir(os.path.join(SRC, d)))
    if codes == {"jp"}:   # 일본 실적(#jp) 2단계 리포트가 있는 회사
        it = json.load(open(os.path.join(ROOT, "..", "docs", "data", "jp", "research", "index.json"), encoding="utf-8"))["items"]
        codes = set(c for c, v in it.items() if (v.get("2") or {}).get("status") == "완료")
        print("jp codes", len(codes), file=sys.stderr)
    if codes: dirs = [d for d in dirs if d in codes]
    for k, d in enumerate(dirs):
        per = {}
        for f in sorted(os.listdir(os.path.join(SRC, d)), reverse=True):   # 최신 제출 먼저
            if not f.endswith(".zip"): continue
            end, body = text_of(os.path.join(SRC, d, f))
            if not end or not body: continue
            lab = qlab(end)
            if lab not in per: per[lab] = (end, body)
            if len(per) >= NQ + 2: break
        qs = sorted(per, key=lambda l: per[l][0])[-NQ:]
        if len(qs) < 2: continue
        seen = set(); cand = []; newterms = {}; dup = set()
        for qi, lab in enumerate(qs):
            ss = sents(per[lab][1])
            qt = set()
            for s in ss:
                ts = terms(s); qt |= ts
                if qi == 0: continue
                nw = sorted(t for t in ts if t not in seen and not any(t in u for u in seen if len(u) > len(t)) and not re.search(r"[0-9０-９]", t))
                if nw and CUE.search(s) and s not in dup:
                    dup.add(s)
                    cand.append([lab, s, nw[:6]])
                    for t in nw: newterms.setdefault(t, lab)
            seen |= qt
        fol = []
        for lab in qs:
            for s in sents(per[lab][1]):
                hit = [t for t, q0 in newterms.items() if t in s and q0 < lab and per[q0][0] < per[lab][0]]
                if hit and FOLLOW.search(s) and not any(c[1] == s for c in cand): fol.append([lab, s])
        if cand: res[d] = {"q": qs, "c": cand, "f": fol[:40]}
        if k % 200 == 0: print(k, len(dirs), d, len(res), file=sys.stderr)
    json.dump(res, open(os.path.join(OUT, "cand.json"), "w", encoding="utf-8"), ensure_ascii=False)
    n = sum(len(v["c"]) for v in res.values()); ch = sum(len(s[1]) for v in res.values() for s in v["c"] + v["f"])
    print("companies", len(res), "cand", n, "chars", ch)
if __name__ == "__main__":
    main(set(sys.argv[1:]) or None)
