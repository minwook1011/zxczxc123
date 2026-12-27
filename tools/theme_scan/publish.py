"""테마 스캔 3단계 — 사이트 게시 파일 만들기.

python -X utf8 tools/theme_scan/publish.py <work_dir> <YYYY-MM-DD>
  work_dir 안의 screens.json + res_US.json·res_KR.json·res_JP.json 으로
  docs/theme-scan/<날짜>.html 을 만들고 docs/theme-scan/index.json 에 그날을 넣는다(최근 120일 유지).
  원본 JSON 도 docs/theme-scan/data/<날짜>.json 으로 남긴다(나중에 다시 그리거나 비교할 때).
  종목별 3년 주간 종가는 docs/theme-scan/px/<날짜>.json (px.py). 빠진 이유·섹터·업종은 「경고」로 알린다.
"""
import json, re, subprocess, sys
from pathlib import Path

import px

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent  # tools/theme_scan → 저장소 루트
OUT = ROOT / "docs" / "theme-scan"


SECTORS = json.loads((HERE / "sectors.json").read_text(encoding="utf-8"))
JA = re.compile(r"[\u3040-\u30ff]|[\u3400-\u9fff]{2,}")  # 가나, 두 글자 넘는 한자


def check(bundle):
    """화면에 꼭 필요한 칸이 빠졌는지 본다. 경고 문구 목록."""
    w = []
    for m, sc in bundle["screens"].items():
        r = bundle.get(f"res_{m}")
        if not sc.get("rows"):
            continue
        if not r:
            w.append(f"{m} 리서치 파일 없음")
            continue
        codes = [x["code"] for x in sc["rows"]]
        used = [c for t in r.get("themes", []) for c in t.get("stocks", [])] + [s.get("code") for s in r.get("singles", [])]
        for label, bad in (("빠진 종목", [c for c in codes if c not in used]), ("두 번 나온 종목", sorted({c for c in used if used.count(c) > 1})),
                           ("스크리닝에 없는 코드", [c for c in used if c not in codes])):
            if bad:
                w.append(f"{m} {label}: {bad}")
        for t in r.get("themes", []):
            if t.get("parent") not in SECTORS:
                w.append(f"{m} 테마 '{t.get('name')}' parent 가 목록 밖: {t.get('parent')}")
            no = [c for c in t.get("stocks", []) if not (t.get("notes") or {}).get(c)]
            if no:
                w.append(f"{m} 테마 '{t.get('name')}' notes 없음: {no}")
        for s in r.get("singles", []):
            if not s.get("sector"):
                w.append(f"{m} {s.get('code')} sector 없음")
            if s.get("parent") not in SECTORS:
                w.append(f"{m} {s.get('code')} parent 가 목록 밖: {s.get('parent')}")
            if not (s.get("why") or s.get("headline")):
                w.append(f"{m} {s.get('code')} 이유 없음")
        if m == "JP":
            no = [c for c in codes if not (r.get("names") or {}).get(c)]
            if no:
                w.append(f"JP 한국어 이름(names) 없음: {no}")
        if JA.search(json.dumps({k: v for k, v in r.items()}, ensure_ascii=False)):
            w.append(f"{m} 글에 일본어 글자가 남아 있음")
    return w


def main():
    work, day = Path(sys.argv[1]), sys.argv[2]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "data").mkdir(exist_ok=True)
    html = OUT / f"{day}.html"
    r = subprocess.run([sys.executable, str(HERE / "build_movers.py"), str(work / "screens.json"), str(work), str(html),
                        "--title", f"오늘의 테마 스캔 {day}"], capture_output=True, text=True, encoding="utf-8")
    print(r.stdout.strip(), r.stderr.strip())
    if r.returncode != 0:
        sys.exit(r.returncode)
    # robots: 검색엔진에 안 걸리게
    t = html.read_text(encoding="utf-8").replace('<meta charset="utf-8">', '<meta charset="utf-8">\n<meta name="robots" content="noindex, nofollow, noarchive">', 1)
    html.write_text(t, encoding="utf-8", newline="\n")

    screens = json.loads((work / "screens.json").read_text(encoding="utf-8"))
    bundle = {"date": day, "screens": screens}
    for m in ("US", "KR", "JP"):
        p = work / f"res_{m}.json"
        if p.exists():
            bundle[f"res_{m}"] = json.loads(p.read_text(encoding="utf-8"))
    (OUT / "data" / f"{day}.json").write_text(json.dumps(bundle, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")

    for w in check(bundle) + px.build(day):
        print("경고:", w)

    ix_p = OUT / "index.json"
    ix = json.loads(ix_p.read_text(encoding="utf-8")) if ix_p.exists() else {"days": []}
    days = [d for d in ix.get("days", []) if d["date"] != day]
    days.append({"date": day, "counts": {m: len(v.get("rows", [])) for m, v in screens.items()},
                 "asof": {m: v.get("asof") for m, v in screens.items()},
                 "themes": {m: [t["name"] for t in bundle.get(f"res_{m}", {}).get("themes", [])][:6] for m in screens}})
    days.sort(key=lambda d: d["date"], reverse=True)
    ix = {"updated": day, "days": days[:120]}
    ix_p.write_text(json.dumps(ix, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print("published", html.relative_to(ROOT), "· index", len(ix["days"]), "days")


if __name__ == "__main__":
    main()
