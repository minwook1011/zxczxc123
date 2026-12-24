@echo off
chcp 65001 >nul
rem Monthly tab (all companies, 24 months). Task Scheduler: daily 09:00 14:00 21:40 (21:40 added 2026-12-10, after 100eok 21:00 run). Ledger = 100eok repo (updated 18:30-19:05). No Claude tokens.
cd /d "%~dp0.."
python tools\gpush.py --pull
python -X utf8 tools\build_monthly.py || exit /b 1
rem 2026-12-10: monthly also feeds jp-screening company charts (kd) and leading indicators
python -X utf8 tools\kd_monthly_sync.py
rem 2026-12-16: 결산단신 XBRL → 일본 스크리닝 종목 창 분기·연간 표(최근 3일 결산 낸 회사)
python -X utf8 tools\kd_q_sync.py
rem 2026-12-22: 10-year quarterly table (company windows, JP+US) - only companies with a new report
python -X utf8 tools\build_q10.py --fresh
rem 2026-12-24: 발표일(최근 분기 밑 날짜) — 결산단신 낸 회사는 그날 바로
python -X utf8 tools\build_ann.py
python -X utf8 tools\lead_monthly_sync.py
rem 2026-12-15: 정부 조달포털 낙찰 실적(베이커런트) → 선행지표
python -X utf8 tools\pp_bids_sync.py

rem 2026-12-16: 핏이지 점포 지도(주 1회 점포 사이트에서 다시 셈)

python -X utf8 tools\fe_shops.py
python -X utf8 tools\gpush.py "data: 월차 갱신" docs/data/jp/monthly docs/data/jp/kd docs/data/jp/lead docs/data/jp/geo docs/data/jp/q10 docs/data/us/q10 docs/data/jp/ann.json docs/data/jp/kq.json
rem 2026-12-24: 새 결산이 나온 회사의 데이터 그래프(부문·점포·수주…)에 새 분기를 붙이고, 못 붙인 곳·설명회 자료 예정일을 목록으로(kd_due.json) — 나머지는 예약 작업 jp-data-due 가 읽어 채움
python -X utf8 tools\kd_due.py
python -X utf8 tools\gpush.py "data: 새 결산 데이터 그래프 갱신" docs/data/jp/kd docs/data/jp/kd_due.json
