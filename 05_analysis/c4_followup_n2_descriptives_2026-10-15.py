# -*- coding: utf-8 -*-
"""C4 후속 분석 5건 + N2 기술통계 (2026-10-15, 탐색적 보조분석 — 동결 외)"""
import json, pandas as pd, numpy as np, statsmodels.formula.api as smf, statsmodels.api as sm
pop=pd.read_excel('z901/260901_1/data/synthetic_population_30km.xlsx')
runs={'B901':'z901/260901_1/output/v3_survey_results_20260901_152224.json',
      'B910':'z910/260910_AB/output/B/v3_survey_results_20260910_190253.json',
      'A910':'z910/260910_AB/output/A/v3_survey_results_20260910_171957.json'}
def load(p):
    d=json.load(open(p,encoding='utf-8'))
    return pd.DataFrame([{'person_id':r['person_id'],'F6':r['answers']['official_scenarios']['S0'].get('F6'),
                          'F7':r['answers']['official_scenarios']['S0'].get('F7')} for r in d])
def prep(df):
    df=df.merge(pop,on='person_id',how='left')
    df['off']=(df['공직여부']=='공직').astype(int); df['female']=(df['성별']=='여성').astype(int)
    df['car']=(df['차량보유']=='보유').astype(int); df['kids']=(df['미성년자녀']=='있음').astype(int)
    df['dist']=df['원전거리_km']; df['age']=df['나이']; return df
def d_(a,b):
    s=np.sqrt(((len(a)-1)*a.var(ddof=1)+(len(b)-1)*b.var(ddof=1))/(len(a)+len(b)-2)); return (a.mean()-b.mean())/s
def ci(m,k): lo,hi=m.conf_int().loc[k]; return f"{m.params[k]:+.3f} [{lo:+.3f}, {hi:+.3f}]"
out=[]
all_runs={}
for name,path in runs.items():
    df=prep(load(path)); all_runs[name]=df
    out.append(f"\n=== {name} (N={len(df)}, 공직 {df.off.sum()}) ===")
    for y in ['F6','F7']:
        a,b=df[df.off==1][y],df[df.off==0][y]
        out.append(f"[{y}] 원시: 공직 {a.mean():.3f}(SD {a.std():.3f}) vs 비공직 {b.mean():.3f}(SD {b.std():.3f}) · diff {a.mean()-b.mean():+.3f} · d {d_(a,b):+.3f}" + (f" · ≥4 비율 {(a>=4).mean():.3f} vs {(b>=4).mean():.3f}" if y=='F6' else ""))
        m0=smf.ols(f'{y} ~ off',df).fit(); m1=smf.ols(f'{y} ~ off + age',df).fit(); m2=smf.ols(f'{y} ~ off + female + age + dist + car + kids',df).fit()
        out.append(f"[{y}] ① 무보정 {ci(m0,'off')} | 연령 보정 {ci(m1,'off')} | 전체 보정 {ci(m2,'off')}  (SD_y={df[y].std():.3f})")
        # ② common age range 20-59
        sub=df[(df.age>=20)&(df.age<=59)]
        a2,b2=sub[sub.off==1][y],sub[sub.off==0][y]
        m2c=smf.ols(f'{y} ~ off + female + age + dist + car + kids',sub).fit()
        out.append(f"[{y}] ② 공통 연령 20~59 (N={len(sub)}, 공직 {sub.off.sum()}): 원시 diff {a2.mean()-b2.mean():+.3f} d {d_(a2,b2):+.3f} | 전체 보정 {ci(m2c,'off')}")
        # ③ age-standardized predicted means: predict each group under the pooled age distribution
        mstd=smf.ols(f'{y} ~ off*age',df).fit()  # allow slope difference
        ages=df['age'].values
        p_off=mstd.predict(pd.DataFrame({'off':1,'age':ages})).mean(); p_non=mstd.predict(pd.DataFrame({'off':0,'age':ages})).mean()
        mstd2=smf.ols(f'{y} ~ off + age',df).fit()
        q_off=mstd2.predict(pd.DataFrame({'off':1,'age':ages})).mean(); q_non=mstd2.predict(pd.DataFrame({'off':0,'age':ages})).mean()
        out.append(f"[{y}] ③ 연령 표준화 예측평균(전체 연령분포 기준): 공직 {q_off:.3f} vs 비공직 {q_non:.3f} (diff {q_off-q_non:+.3f}; 상호작용 허용 시 {p_off-p_non:+.3f})")
    # composition explained share
    a,b=df[df.off==1]['F6'],df[df.off==0]['F6']
    raw=a.mean()-b.mean(); adj=smf.ols('F6 ~ off + age',df).fit().params['off']
    out.append(f"[F6] 연령 구성이 설명하는 부분: 원시 {raw:+.3f} − 연령보정 {adj:+.3f} = {raw-adj:+.3f} (구성 효과)")
# ⑤ pooled with persona clustering across B901/B910 (same personas)
pooled=pd.concat([all_runs['B901'].assign(run='B901'),all_runs['B910'].assign(run='B910')])
mp=smf.ols('F6 ~ off + female + age + dist + car + kids + C(run)',pooled).fit(cov_type='cluster',cov_kwds={'groups':pooled['person_id']})
out.append(f"\n⑤ B901+B910 병합, 페르소나 군집 SE: off {ci(mp,'off')} p={mp.pvalues['off']:.3f}")
mp7=smf.ols('F7 ~ off + female + age + dist + car + kids + C(run)',pooled).fit(cov_type='cluster',cov_kwds={'groups':pooled['person_id']})
out.append(f"⑤ 동일, F7: off {ci(mp7,'off')} p={mp7.pvalues['off']:.3f}")
# N2 descriptives
out.append("\n=== N2 주거유형 기술통계 (F6 at S0) ===")
for name in ['B901','B910']:
    df=all_runs[name]
    g=df.groupby('주거유형')['F6'].agg(['count','mean','std',lambda s:(s>=4).mean()]).rename(columns={'<lambda_0>':'share>=4'})
    out.append(f"[{name}]\n{g.round(3).to_string()}")
    cats=df['주거유형'].unique()
    best=None
    for c in cats:
        a,b=df[df['주거유형']==c]['F6'],df[df['주거유형']!=c]['F6']
        dd=d_(a,b)
        if best is None or abs(dd)>abs(best[1]): best=(c,dd,a.mean()-b.mean(),(a>=4).mean()-(b>=4).mean())
    out.append(f"[{name}] max|d| 범주 {best[0]}: d {best[1]:+.3f} · 원시 diff {best[2]:+.3f} · ≥4 비율 차 {best[3]:+.3f}")
txt="\n".join(out); print(txt)
open('/mnt/user-data/outputs/분석결과_C4후속_N2기술통계_2026-10-15.txt','w',encoding='utf-8').write(txt)
