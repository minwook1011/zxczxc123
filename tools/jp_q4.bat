@echo off
chcp 65001 >nul
rem 4Q26 Japan screening (2026-12-16): all listed companies -> 1st-stage criteria (build_jx) -> 4Q26 board (build_q4) -> per-quarter report index. Weekdays 15:40 16:10 16:45 17:10 18:00 during earnings. No Claude tokens.
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\build_jx.py || exit /b 1
python -X utf8 tools\build_q4.py
python -X utf8 tools\build_qyoy.py
python -X utf8 tools\res_quarters.py
python -X utf8 tools\build_cal.py
for /f "delims=" %%t in ('powershell -NoProfile -Command "Get-Date -Format \"yyyy-MM-dd HH:mm\""') do set NOW=%%t
python -X utf8 tools\gpush.py "data: 4Q26 jp screening %NOW% KST" docs/data/jp/jx.json docs/data/jp/qyoy.json docs/data/jp/fs.json docs/data/jp/cal.json docs/data/jp/ann.json docs/data/jp/px docs/data/jp/co docs/data/jp/research docs/research tools/qhist/jp.json