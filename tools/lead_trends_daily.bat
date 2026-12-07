@echo off
chcp 65001 >nul
rem 구글트렌드 지표 갱신(매시간 20개씩) + 지표별 다음 발표일(rel.json) 다시 계산. Claude 토큰 안 씀.
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\lead_trends_daily.py --limit 20 >> tools\lead_trends_daily.log 2>&1
python -X utf8 tools\lead_due.py --rel >nul 2>&1
python tools\gpush.py "data: 구글트렌드·지표 발표일 갱신" docs/data/jp/lead
