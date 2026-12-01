@echo off
chcp 65001 >nul
rem 선행지표 발표 일정 텔레그램(2026-12-01 사용자) — daily: 매일 05:00 그날 일정 / weekly: 일요일 18:00 다음 주 달력. Claude 토큰 안 씀.
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\lead_cal_send.py --weekly
