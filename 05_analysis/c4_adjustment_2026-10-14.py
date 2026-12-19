# -*- coding: utf-8 -*-
"""C4(공직→F6 at S0) 원시 vs 공변량 보정 대비 — 2026-10-14 사후 탐색 분석 (동결 외, 탐색 라벨)
입력: 260901_1 / 260910_AB 패키지의 v3_survey_results_*.json + synthetic_population_30km.xlsx
결과(실행 기록):
  B901: n_off=106 raw d=+0.004 raw diff=+0.002 | adj coef=-0.063 (p=0.047) adj d~-0.172
  B910: n_off=106 raw d=+0.026 raw diff=+0.013 | adj coef=-0.094 (p=0.020) adj d~-0.193
  A910: n_off=106 raw d=-0.257 raw diff=-0.108 | adj coef=-0.142 (p=0.001) adj d~-0.335
  합성 공직 연령 평균 44.8 vs 비공직 52.2 (공직 50대 42.5%, 60+ 0%) · F6>=4 공직 85.8% vs 86.1%
"""
import json, sys, pandas as pd, numpy as np, statsmodels.formula.api as smf
pop = pd.read_excel(sys.argv[1])          # synthetic_population_30km.xlsx
runs = dict(a.split('=',1) for a in sys.argv[2:])  # name=path/to/v3_survey_results.json
def load(p):
    d = json.load(open(p, encoding='utf-8'))
    return pd.DataFrame([{'person_id': r['person_id'],
                          'F6': r['answers']['official_scenarios']['S0'].get('F6'),
                          'F7': r['answers']['official_scenarios']['S0'].get('F7')} for r in d])
def cohend(a, b):
    s = np.sqrt(((len(a)-1)*a.var(ddof=1) + (len(b)-1)*b.var(ddof=1)) / (len(a)+len(b)-2)); return (a.mean()-b.mean())/s
for name, path in runs.items():
    df = load(path).merge(pop, on='person_id', how='left')
    df['off'] = (df['공직여부'] == '공직').astype(int); df['female'] = (df['성별'] == '여성').astype(int)
    df['car'] = (df['차량보유'] == '보유').astype(int); df['kids'] = (df['미성년자녀'] == '있음').astype(int)
    df['dist'] = df['원전거리_km']; df['age'] = df['나이']
    a, b = df[df.off == 1]['F6'], df[df.off == 0]['F6']
    m = smf.ols('F6 ~ off + female + age + dist + car + kids', data=df).fit()
    print(f"{name}: n_off={len(a)} raw d={cohend(a,b):+.3f} | adj coef={m.params['off']:+.3f} (p={m.pvalues['off']:.3f}) adj d~{m.params['off']/df['F6'].std():+.3f}")
