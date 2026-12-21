# -*- coding: utf-8 -*-
"""규칙 불러오기(2026-12-21 사용자: 사이트·공개 저장소에 규칙이 보이지 않게).

점수 가중치·기준값은 tools/private/rules.json 에만 둔다(.gitignore). 파일이 없으면 멈춘다 — 예약 작업 PC 에 파일을 복사해 둘 것.
"""
import json
import os

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "private", "rules.json")
_R = None


def R(sec):
    global _R
    if _R is None:
        if not os.path.exists(P):
            raise SystemExit(f"규칙 파일이 없습니다: {P}")
        _R = json.load(open(P, encoding="utf-8"))
    return _R[sec]
