@echo off
chcp 65001 >nul
rem 트레이딩 탭(한국 테마·밸류체인·수급·뉴스) — tools/build_trade.py. 작업 스케줄러: 평일 10:00·13:00·15:00·16:00 (2026-12-22 사용자 지정 — 테마 갱신은 이 네 번만, 16시가 마지막이고 그 뒤 16:20 「테마 현재 상황 글」 예약 작업이 리서치 글을 씀). 토큰 안 씀.
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\build_trade.py || exit /b 1
rem 시황 탭 달력 — 오늘 상위 6 테마(notes/index.json)
python -X utf8 tools\build_notes.py daily
rem 한국 전 종목 + 시장 추세(200일선 EMA·시장 폭) — tools/build_kr_all.py (2026-12-12 사용자). 처음엔 4분, 다음부터 2~3분
python -X utf8 tools\build_kr_all.py
rem 개별 종목 달력(#solo) — 테마와 상관없이 혼자 오른 종목, tools/build_solo.py (2026-12-27 사용자). 전 종목 일봉 캐시를 쓰므로 build_kr_all 뒤에. 기준은 tools/private/rules.json 의 solo 칸(공개 안 함) — 없으면 새로 고르지 않고 넘어감. 처음 한 번만 4분, 다음부터 1~2분. 이유 글은 예약 작업이 따로(tools/solo_spec.md)
python -X utf8 tools\build_solo.py
rem 초기 상승 달력(#trd/early, 테마 단위) — tools/build_early.py (2026-12-22 사용자). 전 종목 일봉 캐시를 쓰므로 build_kr_all 뒤에. 기준은 tools/private/rules.json(공개 안 함)
python -X utf8 tools\build_early.py
rem 지수 탭·대표 지수 일봉(한국·미국·일본·금리·원자재·코인) — tools/build_idx.py (2026-12-13 사용자). 30초쯤
python -X utf8 tools\build_idx.py
rem 한국 스크리닝(#krs) — 일본 스크리닝과 같은 틀, tools/build_kr_sc.py (2026-12-13 사용자). 전 종목 주가·재무 캐시를 쓰므로 build_kr_all 뒤에. 처음 5분쯤, 다음부터 1~2분
python -X utf8 tools\build_kr_sc.py
python -X utf8 tools\gpush.py "data: 트레이딩 — 한국 테마 수급·뉴스" docs/data/kr/trade docs/data/kr/all docs/data/kr/sc docs/data/kr/solo
