@echo off
chcp 65001 >nul
rem 구글트렌드 지표 매일 갱신(2026-12-07 사용자) — 작업 스케줄러 매시간 20분. 한 번에 20개씩 45초 간격(구글이 몰아 받으면 막음),
rem 그날 받은 지표는 건너뛰므로 하루에 전체가 한 번씩 돈다. 구글 트렌드에서 직접 받음, Claude 토큰 안 씀.
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\lead_trends_daily.py --limit 20 >> tools\lead_trends_daily.log 2>&1
if errorlevel 3 goto end
python tools\gpush.py "data: 구글트렌드 갱신" docs/data/jp/lead
:end
