@echo off
chcp 65001 >nul
rem Japan all-stock board (new high, near, turnaround, limit-up), sectors, earnings calendar, last report dates. Task Scheduler: daily 09-16 hourly (2026-11-23). No Claude tokens.
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\build_pxall.py || exit /b 1
python -X utf8 tools\build_cal.py
rem 2026-12-22: consumer list market cap and YTD from the same daily prices
python -X utf8 tools\build_consumer_all.py
rem 2026-12-22: links between company windows (screening, small-cap, lead, monthly, report)
python -X utf8 tools\build_xlink.py
for /f "delims=" %%t in ('powershell -NoProfile -Command "Get-Date -Format \"yyyy-MM-dd HH:mm\""') do set NOW=%%t
python -X utf8 tools\gpush.py "data: 일본 주요 전 종목 판·캘린더 %NOW% KST" docs/data/jp/pxall docs/data/jp/cal.json docs/data/jp/sectors.json docs/data/jp/ann.json docs/data/jp/kq.json docs/data/jp/consumer_all.json docs/data/jp/xlink.json
rem 2026-12-16: new report companies get their briefing deck (setsumei.pdf) automatically - once a day at the 16:00 run
for /f "delims=" %%h in ('powershell -NoProfile -Command "Get-Date -Format HH"') do set HH=%%h
if "%HH%"=="16" (
  python -X utf8 tools\deck_refresh.py
  python -X utf8 tools\gpush.py "data: 새 리포트 설명회 자료 %NOW% KST" docs/research docs/data/jp/pdf.json tools/deck_src.json
)
