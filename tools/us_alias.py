# -*- coding: utf-8 -*-
"""사이트 티커가 미국 거래소에서는 다른 회사인 곳 — 2026-12-28

  ASM  사이트는 ASM인터내셔널(네덜란드 상장, 사용자 목록의 회사). NYSE American 의 ASM 은 아비노 실버(광산)라 주가·PER·발표일·공시가
       전부 아비노 것으로 들어와 있었다. 주가는 미국 장외 예탁증권 ASMIY(달러, 1주 = 보통주 1주)로 받는다.
       ASM인터내셔널은 SEC 에 실적 보고서를 내지 않으므로 SEC 자료는 받지 않는다.

  쓰는 곳  build_us.py(주가·시총·PER·발표일) · build_us_sc.py(일봉·재무) · us_screen.py · build_q10.py · us_xlsx_all.py(SEC 건너뜀)
           화면은 docs/quote.js 의 ALT, docs/app.js 의 바깥 링크가 같은 표를 따로 갖고 있다
"""
ADR = {"ASM": "ASMIY"}      # 사이트 티커 → 주가를 받을 티커
BOND = {"EAI"}              # 주식이 아니라 채권 티커(엔터지 아칸소 채권, 액면 25달러) — 모회사 엔터지의 실적·주식 수가 잘못 붙어 있었다. 목록에서 뺌(2026-12-31)
NO_SEC = set(ADR) | BOND    # 같은 티커의 SEC 회사가 다른 회사


def sym(t):
    """야후 티커"""
    return ADR.get(t) or t.replace(".", "-")
