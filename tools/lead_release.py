# -*- coding: utf-8 -*-
"""선행지표 출처별 공표일·공표 시각 표(2026-12-02 사용자: 「뜨는 시간 다 정해져 있을 거야, 전수조사해」).

  표  tools/lead_release_times.json — 간행물(기관·통계)마다
      {id, name, match: [출처 문구 단서…], time: "HH:MM"(KST=JST), day: 공표일 규칙 또는 null, url, conf, note}
      위에서부터 처음 맞는 것을 쓴다(구체적인 것을 위에).
  공표일 규칙(day) — 자료 달 E 기준
      {"t": "nth_bday", "off": 1, "n": 2}            E+off 달의 n번째 영업일
      {"t": "last_bday", "off": 1}                   E+off 달의 마지막 영업일
      {"t": "day", "off": 1, "d": 25, "adj": "next"} E+off 달 d일(휴일이면 adj: next=다음 영업일, prev=앞 영업일)
      {"t": "nth_wd", "off": 1, "wd": 4, "n": 3}     E+off 달의 n번째 wd요일(월=0)
      {"t": "wd_from", "off": 1, "wd": 4, "d": 18}   E+off 달 d일부터 처음 오는 wd요일
      dates: {"2026-12": "2027-01-22"}               기관이 공표 예정일을 내놓은 달(자료 달 → 공표일) — 규칙보다 먼저
  쓰는 곳  lead_due(언제부터 30분마다 확인) · lead_home(달력 날짜) · lead_cal_send(일정 시간대)
"""
import calendar
import json
import os
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join(ROOT, "tools", "lead_release_times.json")
# 일본 공휴일(연말연시 휴무 포함) — 공표일 계산용
HOLI = {"2026-01-01", "2026-01-02", "2026-01-12", "2026-02-11", "2026-02-23", "2026-03-20", "2026-04-29", "2026-05-04", "2026-05-05", "2026-05-06",
        "2026-07-20", "2026-08-11", "2026-09-21", "2026-09-22", "2026-09-23", "2026-10-12", "2026-11-03", "2026-11-23", "2026-12-29", "2026-12-30",
        "2026-12-31", "2027-01-01", "2027-01-02", "2027-01-03", "2027-01-11", "2027-02-11", "2027-02-23", "2027-03-22", "2027-04-29", "2027-05-03",
        "2027-05-04", "2027-05-05", "2027-07-19", "2027-08-11", "2027-09-20", "2027-09-23", "2027-10-11", "2027-11-03", "2027-11-23", "2027-12-29",
        "2027-12-30", "2027-12-31"}
_PUBS = None


def pubs():
    global _PUBS
    if _PUBS is None:
        try:
            _PUBS = json.load(open(TABLE, encoding="utf-8"))["pubs"]
        except (OSError, ValueError, KeyError):
            _PUBS = []
    return _PUBS


def match(text):
    t = text or ""
    for p in pubs():
        if any(k in t for k in p.get("match") or []):
            return p
    return None


def bday(d):
    return d.weekday() < 5 and d.isoformat() not in HOLI


def _ym(mi_):
    return mi_ // 12, mi_ % 12 + 1


def release_date(p, e):
    """자료 달 E(정수 월) → 공표일 date, 규칙 없으면 None"""
    r = (p or {}).get("day")
    if not r:
        return None
    fixed = (p.get("dates") or {}).get("%04d-%02d" % _ym(e))
    if fixed:
        return date.fromisoformat(fixed)
    y, m = _ym(e + r.get("off", 1))
    last = calendar.monthrange(y, m)[1]
    t = r["t"]
    if t == "nth_bday":
        d, n = date(y, m, 1), 0
        while True:
            if bday(d):
                n += 1
                if n == r["n"]:
                    return d
            d += timedelta(days=1)
    if t == "last_bday":
        d = date(y, m, last)
        while not bday(d):
            d -= timedelta(days=1)
        return d
    if t == "day":
        d = date(y, m, min(r["d"], last))
        step = -1 if r.get("adj") == "prev" else 1
        while not bday(d):
            d += timedelta(days=step)
        return d
    if t == "wd_from":
        d = date(y, m, r["d"])
        while d.weekday() != r["wd"]:
            d += timedelta(days=1)
        while not bday(d):
            d += timedelta(days=1)
        return d
    if t == "nth_wd":
        d = date(y, m, 1)
        while d.weekday() != r["wd"]:
            d += timedelta(days=1)
        d += timedelta(weeks=r["n"] - 1)
        while not bday(d):
            d += timedelta(days=1)
        return d
    return None
