"""트래킹 보드 주가 — docs/data/track/companies.json 의 모든 기업 3년 주봉 종가를
docs/data/track/px.json 으로 쓴다(야후 파이낸스). 사이트에서 새로 추가한 기업도 다음 실행 때 들어온다.
"""
import json, os, sys, datetime
import yfinance as yf

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(ROOT, "docs", "data", "track")


def ysym(c):
    m, t = (c.get("market") or "JP").upper(), (c.get("ticker") or c["id"]).strip().upper()
    if m == "JP":
        return t if t.endswith(".T") else t + ".T"
    if m == "KR":
        return t if "." in t else t + ".KS"
    return t


MONTHLY_IDX = "https://raw.githubusercontent.com/minwook1011/vantage-0910/main/docs/data/jp/monthly/index.json"


def monthly_codes():
    """100억 사이트 일본 월차 원장 기업(월차 스크리닝 화면용)."""
    try:
        import urllib.request
        with urllib.request.urlopen(MONTHLY_IDX, timeout=30) as r:
            return [x["c"] for x in json.loads(r.read().decode("utf-8")).get("items", [])]
    except Exception as e:
        print("월차 목록 못 받음:", e)
        return []


def main():
    comp = json.load(open(os.path.join(T, "companies.json"), encoding="utf-8"))["companies"]
    syms = {ysym(c): c["id"] for c in comp}
    for code in monthly_codes():
        syms.setdefault(ysym({"id": code, "market": "JP", "ticker": code}), code)
    df = yf.download(list(syms), period="3y", interval="1wk", auto_adjust=True, progress=False, group_by="ticker", threads=True)
    out, miss = {}, []
    for s, cid in syms.items():
        try:
            col = df[s]["Close"] if len(syms) > 1 else df["Close"]
            col = col.dropna()
        except Exception:
            col = []
        if len(col) < 5:
            miss.append(cid)
            continue
        out[cid] = [[d.strftime("%Y-%m-%d"), round(float(v), 2)] for d, v in col.items()]
    res = {"updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "px": out}
    json.dump(res, open(os.path.join(T, "px.json"), "w", encoding="utf-8", newline="\n"), ensure_ascii=False, separators=(",", ":"))
    print(f"주가 {len(out)}개 받음 · 실패 {len(miss)}" + (f" ({', '.join(miss[:10])})" if miss else ""))


if __name__ == "__main__":
    main()
