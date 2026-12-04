"""트래킹 보드 초기 목록 — 오프라인 스터디(study.json) + 텔레 3·4단계(pipeline.json) 기업을 합쳐
docs/data/track/companies.json 을 만든다.

이 파일은 사이트(track.html)에서 사용자가 직접 고치는 '정본'이다. 그래서 이 스크립트는
이미 있는 기업은 절대 건드리지 않고, 목록에 없는 새 기업만 덧붙인다(--dry 로 미리 보기).
"""
import json, os, re, sys, datetime

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "docs", "data", "jp")
OUT = os.path.join(ROOT, "docs", "data", "track", "companies.json")
NOW = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def sec(card, prefix):
    for s in card.get("sections", []):
        if (s.get("t") or "").startswith(prefix):
            return " ".join(l.strip() for l in s.get("lines", []) if l.strip())
    return ""


def main(dry=False):
    data = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {"updated": NOW, "board": "", "companies": []}
    have = {c["id"] for c in data["companies"]}
    new = {}

    pipe = json.load(open(os.path.join(D, "pipeline.json"), encoding="utf-8"))["companies"]
    for v in pipe.values():
        st = int(v.get("stage") or 0)
        if st < 3:
            continue
        cards = v.get("cards") or {}
        card = cards.get(str(st)) or cards.get("3") or cards.get("2") or {}
        if not card.get("sections"):
            card = next((c for c in cards.values() if c.get("sections")), card)
        new[v["c"]] = {
            "id": v["c"], "market": "JP", "ticker": v["c"], "n": v.get("n") or v["c"],
            "sector": sec(card, "섹터"), "bm": sec(card, "비즈니스 모델"),
            "src": [f"{st}단계"], "status": "트래킹", "tags": card.get("tags") or [],
        }

    study = json.load(open(os.path.join(D, "study.json"), encoding="utf-8"))["items"]
    for x in study:
        c = new.setdefault(x["c"], {"id": x["c"], "market": "JP", "ticker": x["c"], "n": x.get("n") or x["c"],
                                    "sector": "", "bm": "", "src": [], "status": "트래킹", "tags": []})
        c["src"].append("오프라인 스터디")
        if not c["sector"] and x.get("tg"):
            c["sector"] = x["tg"][0]
        if not c["bm"] and x.get("bm"):
            c["bm"] = x["bm"]
        for t in x.get("lb") or []:
            if t not in c["tags"]:
                c["tags"].append(t)
        c["team"] = {"avg": x.get("avg"), "comments": [{"n": m.get("n"), "s": m.get("s"), "t": m.get("t")} for m in x.get("cm") or []]}

    added = 0
    for code in sorted(new):
        if code in have:
            continue
        c = new[code]
        rdir = os.path.join(ROOT, "docs", "research", code)
        c["reports"] = [f"research/{code}/{f}" for f in ("stage2.html", "stage3.html", "stagem.html") if os.path.exists(os.path.join(rdir, f))]
        c.update({"memo": "", "watch": [], "links": [], "added": NOW, "updated": NOW})
        data["companies"].append(c)
        added += 1
    data["updated"] = NOW
    print(f"기존 {len(have)} · 새로 추가 {added} · 합계 {len(data['companies'])}")
    if not dry:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        json.dump(data, open(OUT, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(dry="--dry" in sys.argv)
