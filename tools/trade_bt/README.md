# 트레이딩 탭 백테스트 (2026-12-16)

> 실행 규칙: `RULES.md` — 비교군(바로 사기·무작위), 구간·기간 나누기, MFE·손절 표현법, 올리는 순서.

결과 화면: 200억 사이트 #trd/bt — 내용은 `docs/data/kr/trade/bt.json` 하나. 숫자·문구를 바꾸려면 그 파일만 고치면 된다.

다시 돌리기(회사 PC·노트북, 토큰 안 씀):
1. `cache/themes.json` 만들기 — 트레이딩 index.json의 테마 구성(아래 한 줄)
   `python -X utf8 -c "import json;i=json.load(open('docs/data/kr/trade/index.json',encoding='utf-8'));json.dump({x['id']:{'name':x['name'],'codes':[c for g in x['chain'] for c in g['codes']]} for x in i['themes']},open('tools/trade_bt/cache/themes.json','w',encoding='utf-8'),ensure_ascii=False)"`
2. `python -X utf8 tools/trade_bt/fetch.py` — 네이버 일봉(최근 3000일)·외국인/기관 순매수(2007~) → cache/px/
3. `python -X utf8 tools/trade_bt/ext.py` — 2006~2014 일봉 덧붙임
4. `python -X utf8 tools/trade_bt/bt.py` — res.json(테마 추천·수급 5분위), grid.csv(손절·익절·보유 격자), entries.csv
5. `python -X utf8 tools/trade_bt/ep.py` — 하락장 구간별 / `flt.py` — 하락장 진입 조건별

국면: 코스피나 코스닥이 250일 고점 대비 -20% 이하이면서 200일선 아래 = 하락장(bear), 코스피 200일선 위이고 고점 -10% 안 = 상승장(bull), 나머지 = 중간(mid).
6. `python -X utf8 tools/trade_bt/sim.py 6 bear` — 계좌 시뮬레이션(6칸, 하락장 추천 대장, 손절·익절·보유 1,320개 조합) → cache/sim_K6_bear.csv
   `python -X utf8 tools/trade_bt/sim.py 6 rand1,rand2,rand3` — 같은 날 같은 수 무작위 종목 대조군(시드 3개, 평균해서 비교)
7. `python -X utf8 tools/trade_bt/ma.py` — 이평선 눌림 매수(추천 뒤 10거래일 안에 5·10·20일선 닿으면 그 값에 매수): 보유 기간별 수익, 20·40일 안 최대 수익(MFE)·고점 전 낙폭, 손절·익절·보유 격자 → cache/ma_res.json, cache/ma_grid.csv
8. 최근 기간만: `START=20230101 GSETS=bear,nonbear,all TAG=_2023 python -X utf8 tools/trade_bt/ma.py` → cache/ma_res_2023.json, ma_grid_2023.csv
9. `python -X utf8 tools/trade_bt/mfe_rand.py` — 추천 vs 같은 날 무작위 종목(바로·10일선), 20일 안 고점 비율과 20일 보유 평균
10. `python -X utf8 tools/trade_bt/stop_check.py` — 손절선을 실제로 걸었을 때 익절·손절·만기 비율

새 백테스트는 `RULES.md`(실행 규칙)를 먼저 읽고 그 순서대로 돌린다.
