@echo off
chcp 65001 >nul
rem 선행지표 발표 일정 텔레그램(2026-12-01 사용자) — weekly: 월요일 06:00 그 주 달력만(2026-12-23 사용자: 주 1회) / daily: 꺼 둠. Claude 토큰 안 씀.
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\lead_cal_send.py --weekly
