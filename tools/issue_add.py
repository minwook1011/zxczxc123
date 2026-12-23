"""「이슈체크」 자료(docs/data/issues.json)에 회사 한 곳을 넣는다 — 회사마다 하나만(2026-12-23 사용자).
조건: 발표 뒤 첫 거래일 종가 +10% 이상, 거래대금 20일 평균의 3배 이상(상한가로 묶인 날은 이튿날), 그리고 **그날 기사가 그 이유로 올랐다고 쓴 것만**.
가격 조건은 여기서 주가 파일로 검사한다. 이유는 사람이(Claude 가) 기사를 읽고 확인한 뒤에만 부른다.
  python tools/issue_add.py jp 5121 2026-11-10 2026-11-11 "이익·배당 예상 상향" "설명 한두 문장." "https://기사"
                            시장 코드 발표일   오른 날    그래프에 뜰 단어        줄글                    그날 기사 링크"""
import json, os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "data")
OUT = os.path.join(ROOT, "issues.json")


def add(m, c, d, rd, t, x, u):
    r = json.load(open(os.path.join(ROOT, m, "px", c + ".json"), encoding="utf-8"))
    i = [z[0] for z in r].index(rd)
    amt = lambda k: r[k][4] * (r[k][5] or 0)
    up = (r[i][4] / r[i - 1][4] - 1) * 100
    base = sum(amt(k) for k in range(i - 20, i)) / 20
    a, b = amt(i) / base, amt(i + 1) / base if i + 1 < len(r) else 0
    if not (up >= 9.95 and (a >= 3 or (up >= 14 and b >= 3))):
        raise SystemExit(f"{c} {rd}: 조건 미달 — 주가 {up:+.1f}%, 거래대금 {a:.1f}배(이튿날 {b:.1f}배)")
    if len(t) > 18 or not u.startswith("https://"):
        raise SystemExit("단어는 18자 이내, 링크는 https 기사")
    S = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    how = ("그날" if d == rd else "다음 거래일") + f" 주가 +{up:.1f}%, " + (f"거래대금 {a:.1f}배." if a >= 3 else f"이튿날 거래대금 {b:.1f}배.")
    S[f"{m}:{c}"] = {"d": d, "t": t, "x": x + " " + how, "u": u}
    json.dump(dict(sorted(S.items())), open(OUT, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    print(c, t, how)


if __name__ == "__main__":
    if len(sys.argv) != 8:
        raise SystemExit(__doc__)
    add(*sys.argv[1:])
