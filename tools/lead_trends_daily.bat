@echo off
chcp 65001 >nul
rem 1) trending-now keywords every hour  2) lead google-trends indicators (30 per run) + next release dates. No Claude tokens.
rem Keep this file ASCII only: Korean comments broke cmd parsing and stopped this task 2026-12-09 ~ 12-23.
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\build_trend_now.py && python tools\gpush.py "data: trending now" docs/data/trends
python -X utf8 tools\lead_trends_daily.py --limit 30 >> tools\lead_trends_daily.log 2>&1
python -X utf8 tools\lead_due.py --rel >nul 2>&1
python tools\gpush.py "data: google trends and release dates" docs/data/jp/lead
