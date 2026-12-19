# -*- coding: utf-8 -*-
"""P6 보조분석 + A2 응답수준 재검증 (2026-10-15, 2차 전문가 검토 대응 — 탐색적, 동결 외)
(1) 동일 실행 내 메시지 효과의 페르소나 쌍대 차이 (S_a − S_b per persona) 와 95% CI  → 원고 Table 8.7b
(2) Run 2·3·A910 응답 수준 A2: 1인가구 G1 '같은 집' 포함 비율, 무자녀 G3 '반드시 데려옴' 비율 → 원고 §8.2
"""
import json, pandas as pd, numpy as np
pop=pd.read_excel('z901/260901_1/data/synthetic_population_30km.xlsx')
runs={'Run 2 (B-0901)':'z901/260901_1/output/v3_survey_results_20260901_152224.json',
      'Run 3 (B-0910)':'z910/260910_AB/output/B/v3_survey_results_20260910_190253.json',
      'Sim arm (A-0910)':'z910/260910_AB/output/A/v3_survey_results_20260910_171957.json'}
def pci(x):
    x=np.asarray(x,float); m=x.mean(); se=x.std(ddof=1)/np.sqrt(len(x)); return m,m-1.96*se,m+1.96*se,se
out=[]
for name,p in runs.items():
    d=json.load(open(p,encoding='utf-8'))
    df=pd.DataFrame([{'person_id':r['person_id'],'G1':r['answers']['G1'],'G3':r['answers']['G3'],
                      **{s:r['answers']['official_scenarios'][s].get('F6') for s in ['S0','S1','S2','S3','S4']}} for r in d]).merge(pop,on='person_id')
    out.append(f"\n=== {name} (N={len(df)}) ===")
    eff={s:df[s]-df['S0'] for s in ['S1','S2','S3','S4']}
    out.append("효과(S_k−S0) 평균: "+", ".join(f"{s} {eff[s].mean():+.3f}" for s in eff))
    for a,b in [('S1','S2'),('S2','S3'),('S3','S4'),('S1','S3'),('S1','S4'),('S2','S4')]:
        m,lo,hi,se=pci(eff[a]-eff[b]); out.append(f"  {a}−{b}: {m:+.3f} [{lo:+.3f}, {hi:+.3f}]  SE {se:.3f}")
    s=df[df['가구원수']==1]; nk=df[df['미성년자녀']=='없음']
    g1=s['G1'].apply(lambda v: v if isinstance(v,list) else [v])
    out.append(f"  [A2] 1인가구 n={len(s)}: G1 '같은 집' 포함 {100*g1.apply(lambda l:1 in l).mean():.1f}% · '해당없음' {100*g1.apply(lambda l:5 in l).mean():.1f}%")
    out.append(f"  [A2] 무자녀 n={len(nk)}: G3 '반드시 가서 데려옴' {100*(nk['G3']==1).mean():.1f}% · '해당 없음' {100*(nk['G3']==4).mean():.1f}%")
txt="\n".join(out); print(txt)
open('/mnt/user-data/outputs/분석결과_P6쌍대차_A2재검증_2026-10-15.txt','w',encoding='utf-8').write(txt)
