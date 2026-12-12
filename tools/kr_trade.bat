@echo off
chcp 65001 >nul
rem 트레이딩 탭(한국 테마·밸류체인·수급·뉴스) — tools/build_trade.py. 작업 스케줄러: 평일 08:00·13:00·16:00 (2026-12-11 사용자 지정). 토큰 안 씀.
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\build_trade.py || exit /b 1
rem 한국 전 종목 + 시장 추세(200일선 EMA·시장 폭) — tools/build_kr_all.py (2026-12-12 사용자). 처음엔 4분, 다음부터 2~3분
python -X utf8 tools\build_kr_all.py
python -X utf8 tools\gpush.py "data: 트레이딩 — 한국 테마 수급·뉴스" docs/data/kr/trade docs/data/kr/all
