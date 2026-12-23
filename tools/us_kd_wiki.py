# -*- coding: utf-8 -*-
"""위키 도구(InvestingWiki us_financials breakdown) 응답을 클로드 작업 기록에서 그대로 꺼내 tools/xbrl_cache/_us_wiki/ 에 둔다(깃 제외).
  숫자를 옮겨 적지 않으려고 기록 파일의 응답 원문(JSON)을 그대로 쓴다.
  python -X utf8 tools/us_kd_wiki.py <작업 기록 폴더 또는 파일 …>      끝에 받은 회사 수 · 빠진 회사 수
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIKI = os.path.join(ROOT, "tools", "xbrl_cache", "_us_wiki")


PRED = {"CIK0000034088": "XOM"}


def results(p):
    for ln in open(p, encoding="utf-8", errors="replace"):
        if "tool_result" not in ln or "breakdown" not in ln:
            continue
        try:
            c = json.loads(ln).get("message", {}).get("content")
        except Exception:
            continue
        for x in c if isinstance(c, list) else []:
            if x.get("type") != "tool_result":
                continue
            y = x.get("content")
            for t in ([y] if isinstance(y, str) else [z.get("text", "") for z in y or [] if z.get("type") == "text"]):
                if t.startswith("{") and '"breakdown"' in t[:4000]:
                    try:
                        d = json.loads(t)
                    except Exception:
                        continue
                    yield from (d["batch"] if "batch" in d else [d])


def main(args):
    os.makedirs(WIKI, exist_ok=True)
    fs = []
    for a in args:
        fs += glob.glob(os.path.join(a, "**", "*.jsonl"), recursive=True) if os.path.isdir(a) else [a]
    n = 0
    sp = os.path.join(ROOT, "tools", "xbrl_cache", "_us_todo", "wiki_seen.json")      # 크기가 그대로인 기록은 다시 안 읽는다
    seen = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    for p in fs:
        z = os.path.getsize(p)
        if seen.get(os.path.basename(p)) == z:
            continue
        seen[os.path.basename(p)] = z
        for d in results(p):
            if not d.get("filings") or not d.get("ticker"):
                continue
            tk = d["ticker"].replace("/", "-").replace(".", "-")
            tk = PRED.get(tk, tk)      # 옛 법인 번호로 받은 응답 → 지금 티커
            f = os.path.join(WIKI, f"{tk}__{d.get('mode')}__{d.get('before') or 'now'}.json")
            old = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else None
            if old and len(old["filings"]) >= len(d["filings"]):
                continue
            json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False)
            n += 1
    json.dump(seen, open(sp, "w", encoding="utf-8"))
    have = {}
    for f in os.listdir(WIKI):
        t, m, _ = f[:-5].split("__")
        have.setdefault(t, set()).add(m)
    al = [s["tk"] for s in json.load(open(os.path.join(ROOT, "docs", "data", "us", "all.json"), encoding="utf-8"))["stocks"]]
    print("새로", n, "· 연간", sum("annual" in v for v in have.values()), "· 분기", sum("quarterly" in v for v in have.values()), "· 없음", sum(t.replace(".", "-") not in have for t in al))


if __name__ == "__main__":
    main(sys.argv[1:])
