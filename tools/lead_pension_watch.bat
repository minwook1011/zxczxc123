@echo off
chcp 65001 >nul
cd /d "%~dp0.."
python -X utf8 tools\lead_pension_watch.py >> tools\lead_pension_watch.log 2>&1
