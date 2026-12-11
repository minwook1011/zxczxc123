@echo off
chcp 65001 >nul
rem 트레이딩 탭(한국 테마·밸류체인·수급·뉴스) — tools/build_trade.py. 작업 스케줄러: 평일 15:50(장 마감 직후), 18:40(기관 확정치). 토큰 안 씀.
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\build_trade.py || exit /b 1
python -X utf8 tools\gpush.py "data: 트레이딩 — 한국 테마 수급·뉴스" docs/data/kr/trade
