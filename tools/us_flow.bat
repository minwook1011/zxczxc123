@echo off
chcp 65001 >nul
rem US flow screen (#flow): tools/build_us_flow.py. Task Scheduler: Tue-Sat 06:40 KST, after the US close. No Claude tokens. About 7-10 min. Needs tools/private/rules.json (us_ keys, not in git).
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\build_us_flow.py || exit /b 1
python -X utf8 tools\gpush.py "data: 미국 흐름 갱신" docs/data/us/flow
