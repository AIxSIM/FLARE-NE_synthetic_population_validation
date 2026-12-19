"""
고리원전 30km 반경 합성 인구(Synthetic Population) 생성기 v2
========================================================
변경사항 (v1 → v2):
  - 19세 이상 성인만 생성 (미성년자는 가구 제약 변수로 반영)
  - syntheticpopulation.docx 기반 심리·인지 변수 전부 추가
  - framework2.docx P(t) 모형 입력 변수 사전 계산
  - 그림자 대피 촉발 경로 5유형 배정
  - PADM × EPPM × TPB 통합 이론 변수 구현
"""

import sys

sys.stdout.reconfigure(encoding="utf-8")

import numpy as np
import pandas as pd

np.random.seed(42)

# ============================================================
# 1. 지역별 기초 데이터 (Excel 추정 시트 기반)
# ============================================================

districts_data = {
    ("부산", "동구"): {
        "pop": 16873,
        "male": 6918,
        "female": 7042,
        "age_20_29": 1676,
        "age_30_39": 2141,
        "age_40_49": 2124,
        "age_50_59": 2694,
        "age_60_69": 3063,
        "age_70_79": 2262,
        "vehicles": 9038,
        "medical": 164,
        "fire": 19,
        "bus": 35,
        "police": 49,
        "npp": 0,
        "dist_km": 27,
        "zone": "C",
    },
    ("부산", "부산진구"): {
        "pop": 288384,
        "male": 115337,
        "female": 124092,
        "age_20_29": 37858,
        "age_30_39": 41974,
        "age_40_49": 38833,
        "age_50_59": 44398,
        "age_60_69": 46846,
        "age_70_79": 29520,
        "vehicles": 102170,
        "medical": 2435,
        "fire": 328,
        "bus": 434,
        "police": 840,
        "npp": 0,
        "dist_km": 24,
        "zone": "C",
    },
    ("부산", "동래구"): {
        "pop": 272871,
        "male": 103749,
        "female": 112368,
        "age_20_29": 26431,
        "age_30_39": 32306,
        "age_40_49": 42582,
        "age_50_59": 44231,
        "age_60_69": 42800,
        "age_70_79": 27768,
        "vehicles": 90254,
        "medical": 2022,
        "fire": 311,
        "bus": 550,
        "police": 795,
        "npp": 0,
        "dist_km": 20,
        "zone": "B",
    },
    ("부산", "남구"): {
        "pop": 213805,
        "male": 84062,
        "female": 88138,
        "age_20_29": 26300,
        "age_30_39": 22811,
        "age_40_49": 30087,
        "age_50_59": 35122,
        "age_60_69": 34227,
        "age_70_79": 23653,
        "vehicles": 70793,
        "medical": 1017,
        "fire": 243,
        "bus": 779,
        "police": 623,
        "npp": 0,
        "dist_km": 25,
        "zone": "C",
    },
    ("부산", "북구"): {
        "pop": 251242,
        "male": 102089,
        "female": 104760,
        "age_20_29": 24972,
        "age_30_39": 29956,
        "age_40_49": 32649,
        "age_50_59": 43908,
        "age_60_69": 49172,
        "age_70_79": 26192,
        "vehicles": 84061,
        "medical": 1258,
        "fire": 286,
        "bus": 579,
        "police": 732,
        "npp": 0,
        "dist_km": 25,
        "zone": "C",
    },
    ("부산", "해운대구"): {
        "pop": 372401,
        "male": 142850,
        "female": 155102,
        "age_20_29": 36721,
        "age_30_39": 40998,
        "age_40_49": 55960,
        "age_50_59": 65809,
        "age_60_69": 61997,
        "age_70_79": 36467,
        "vehicles": 145542,
        "medical": 2402,
        "fire": 424,
        "bus": 517,
        "police": 1085,
        "npp": 0,
        "dist_km": 18,
        "zone": "B",
    },
    ("부산", "금정구"): {
        "pop": 207466,
        "male": 84044,
        "female": 86947,
        "age_20_29": 26286,
        "age_30_39": 20751,
        "age_40_49": 25816,
        "age_50_59": 34088,
        "age_60_69": 38847,
        "age_70_79": 25204,
        "vehicles": 66497,
        "medical": 1046,
        "fire": 236,
        "bus": 1605,
        "police": 604,
        "npp": 0,
        "dist_km": 17,
        "zone": "B",
    },
    ("부산", "연제구"): {
        "pop": 211478,
        "male": 81632,
        "female": 89390,
        "age_20_29": 21928,
        "age_30_39": 28031,
        "age_40_49": 31180,
        "age_50_59": 33834,
        "age_60_69": 33817,
        "age_70_79": 22233,
        "vehicles": 118301,
        "medical": 1135,
        "fire": 241,
        "bus": 1060,
        "police": 616,
        "npp": 0,
        "dist_km": 22,
        "zone": "C",
    },
    ("부산", "수영구"): {
        "pop": 169452,
        "male": 65562,
        "female": 74677,
        "age_20_29": 20276,
        "age_30_39": 22906,
        "age_40_49": 23019,
        "age_50_59": 26073,
        "age_60_69": 27898,
        "age_70_79": 20067,
        "vehicles": 58542,
        "medical": 1102,
        "fire": 193,
        "bus": 458,
        "police": 494,
        "npp": 0,
        "dist_km": 20,
        "zone": "B",
    },
    ("부산", "기장군"): {
        "pop": 174796,
        "male": 66923,
        "female": 67173,
        "age_20_29": 15077,
        "age_30_39": 20463,
        "age_40_49": 31712,
        "age_50_59": 27585,
        "age_60_69": 23693,
        "age_70_79": 15567,
        "vehicles": 78015,
        "medical": 628,
        "fire": 199,
        "bus": 1006,
        "police": 509,
        "npp": 1572,
        "dist_km": 8,
        "zone": "A",
    },
    ("울산", "중구"): {
        "pop": 205009,
        "male": 84647,
        "female": 81524,
        "age_20_29": 19780,
        "age_30_39": 24591,
        "age_40_49": 30019,
        "age_50_59": 37108,
        "age_60_69": 36162,
        "age_70_79": 18511,
        "vehicles": 93110,
        "medical": 815,
        "fire": 261,
        "bus": 345,
        "police": 548,
        "npp": 0,
        "dist_km": 25,
        "zone": "C",
    },
    ("울산", "남구"): {
        "pop": 303385,
        "male": 128030,
        "female": 120862,
        "age_20_29": 35508,
        "age_30_39": 41108,
        "age_40_49": 44653,
        "age_50_59": 56722,
        "age_60_69": 48622,
        "age_70_79": 22280,
        "vehicles": 143188,
        "medical": 1967,
        "fire": 387,
        "bus": 519,
        "police": 811,
        "npp": 0,
        "dist_km": 22,
        "zone": "C",
    },
    ("울산", "동구"): {
        "pop": 149632,
        "male": 63219,
        "female": 56478,
        "age_20_29": 14596,
        "age_30_39": 17493,
        "age_40_49": 26173,
        "age_50_59": 24195,
        "age_60_69": 25048,
        "age_70_79": 12193,
        "vehicles": 59893,
        "medical": 861,
        "fire": 191,
        "bus": 291,
        "police": 400,
        "npp": 0,
        "dist_km": 20,
        "zone": "B",
    },
    ("울산", "북구"): {
        "pop": 53864,
        "male": 22014,
        "female": 19848,
        "age_20_29": 5487,
        "age_30_39": 7382,
        "age_40_49": 9541,
        "age_50_59": 9589,
        "age_60_69": 7246,
        "age_70_79": 2617,
        "vehicles": 28335,
        "medical": 166,
        "fire": 69,
        "bus": 139,
        "police": 144,
        "npp": 0,
        "dist_km": 28,
        "zone": "C",
    },
    ("울산", "울주군"): {
        "pop": 167836,
        "male": 69893,
        "female": 62162,
        "age_20_29": 16470,
        "age_30_39": 17607,
        "age_40_49": 23489,
        "age_50_59": 32472,
        "age_60_69": 28478,
        "age_70_79": 13539,
        "vehicles": 85355,
        "medical": 444,
        "fire": 214,
        "bus": 1071,
        "police": 448,
        "npp": 1335,
        "dist_km": 15,
        "zone": "B",
    },
    ("경남", "김해시"): {
        "pop": 53093,
        "male": 21458,
        "female": 20531,
        "age_20_29": 5530,
        "age_30_39": 6380,
        "age_40_49": 8711,
        "age_50_59": 10395,
        "age_60_69": 7612,
        "age_70_79": 3361,
        "vehicles": 16283,
        "medical": 220,
        "fire": 90,
        "bus": 91,
        "police": 121,
        "npp": 0,
        "dist_km": 28,
        "zone": "C",
    },
    ("경남", "양산시"): {
        "pop": 287599,
        "male": 114305,
        "female": 112025,
        "age_20_29": 26241,
        "age_30_39": 35762,
        "age_40_49": 48532,
        "age_50_59": 50499,
        "age_60_69": 43105,
        "age_70_79": 22191,
        "vehicles": 205694,
        "medical": 1616,
        "fire": 485,
        "bus": 677,
        "police": 654,
        "npp": 0,
        "dist_km": 22,
        "zone": "C",
    },
}

# ============================================================
# 2. 보조 분포 테이블
# ============================================================

# 80+ 인구 비율 (원본 시트에서 추출)
ratio_80plus = {
    ("부산", "동구"): 6490 / 84363,
    ("부산", "부산진구"): 18647 / 360481,
    ("부산", "동래구"): 12952 / 272871,
    ("부산", "남구"): 14141 / 251534,
    ("부산", "북구"): 12358 / 264465,
    ("부산", "해운대구"): 18554 / 372401,
    ("부산", "금정구"): 12739 / 207466,
    ("부산", "연제구"): 12077 / 211478,
    ("부산", "수영구"): 8899 / 169452,
    ("부산", "기장군"): 7815 / 174796,
    ("울산", "중구"): 7807 / 205009,
    ("울산", "남구"): 8478 / 303385,
    ("울산", "동구"): 3921 / 149632,
    ("울산", "북구"): 4565 / 215452,
    ("울산", "울주군"): 14038 / 223335,
    ("경남", "김해시"): 16590 / 530916,
    ("경남", "양산시"): 13578 / 359498,
}

household_size_dist = {1: 0.34, 2: 0.28, 3: 0.18, 4: 0.14, 5: 0.06}

# ------------------------------------------------------------
# [260901_1 수정 1] 미성년 자녀 표집에 연령 조건 추가
# ------------------------------------------------------------
# 260729_1까지는 본인 연령과 무관하게 `가구원수>=2 and rand<0.28` 로 미성년 자녀를
# 부여했다. 그 결과 70대의 20.9%, 80대의 20.4%가 미성년 자녀를 갖는 비현실적 인구가
# 생성되었다(학령기 자녀도 80대에서 74명). 아래는 본인 연령대를 조건으로 한
# '미성년(18세 미만) 자녀와 동거' 확률이다(가구원 2인 이상일 때의 조건부 확률).
#
# ※ 출처 확인 필요 — 통계청 인구주택총조사 '18세 이하 자녀가 있는 가구'의 가구주
#   연령 분포를 근거로 한 잠정값이다. KOSIS 원표로 확정한 뒤 교체할 것.
minor_child_prob_by_age = {
    "20-29": 0.12,
    "30-39": 0.52,
    "40-49": 0.58,
    "50-59": 0.22,
    "60-69": 0.05,
    "70-79": 0.01,
    "80+": 0.00,
}

# 미성년 자녀 중 '학령기(초·중·고)' 비율도 부모 연령에 의존한다.
# 20대 부모의 자녀는 대부분 미취학이므로 기존 고정값 0.65 를 연령 조건부로 바꾼다.
school_age_prob_by_age = {
    "20-29": 0.15,
    "30-39": 0.45,
    "40-49": 0.80,
    "50-59": 0.85,
    "60-69": 0.70,
    "70-79": 0.50,
    "80+": 0.40,
}

housing_type_dist_by_zone = {
    "A": {"아파트": 0.55, "단독주택": 0.25, "다세대/연립": 0.15, "기타": 0.05},
    "B": {"아파트": 0.65, "단독주택": 0.15, "다세대/연립": 0.15, "기타": 0.05},
    "C": {"아파트": 0.70, "단독주택": 0.10, "다세대/연립": 0.15, "기타": 0.05},
    "D": {
        "아파트": 0.68,
        "단독주택": 0.12,
        "다세대/연립": 0.15,
        "기타": 0.05,
    },  # UPZ 밖(30km+)
}

education_dist_by_age = {
    "20-29": {"대졸이상": 0.55, "고졸": 0.35, "중졸이하": 0.10},
    "30-39": {"대졸이상": 0.55, "고졸": 0.35, "중졸이하": 0.10},
    "40-49": {"대졸이상": 0.45, "고졸": 0.40, "중졸이하": 0.15},
    "50-59": {"대졸이상": 0.35, "고졸": 0.40, "중졸이하": 0.25},
    "60-69": {"대졸이상": 0.25, "고졸": 0.35, "중졸이하": 0.40},
    "70-79": {"대졸이상": 0.15, "고졸": 0.30, "중졸이하": 0.55},
    "80+": {"대졸이상": 0.10, "고졸": 0.25, "중졸이하": 0.65},
}

income_dist_by_age = {
    "20-29": {
        "200만원미만": 0.30,
        "200-400만원": 0.40,
        "400-600만원": 0.20,
        "600만원이상": 0.10,
    },
    "30-39": {
        "200만원미만": 0.10,
        "200-400만원": 0.30,
        "400-600만원": 0.35,
        "600만원이상": 0.25,
    },
    "40-49": {
        "200만원미만": 0.10,
        "200-400만원": 0.25,
        "400-600만원": 0.30,
        "600만원이상": 0.35,
    },
    "50-59": {
        "200만원미만": 0.15,
        "200-400만원": 0.30,
        "400-600만원": 0.30,
        "600만원이상": 0.25,
    },
    "60-69": {
        "200만원미만": 0.30,
        "200-400만원": 0.35,
        "400-600만원": 0.20,
        "600만원이상": 0.15,
    },
    "70-79": {
        "200만원미만": 0.45,
        "200-400만원": 0.30,
        "400-600만원": 0.15,
        "600만원이상": 0.10,
    },
    "80+": {
        "200만원미만": 0.55,
        "200-400만원": 0.25,
        "400-600만원": 0.12,
        "600만원이상": 0.08,
    },
}


# ============================================================
# 3. 심리·인지 변수 조건부 확률 함수들
#    (syntheticpopulation.docx 페르소나 템플릿 기반)
# ============================================================


def clamp(val, lo=1.0, hi=5.0):
    """리커트 5점 척도 범위 제한"""
    return max(lo, min(hi, val))


def sample_likert(mean, std=0.8):
    """정규분포에서 샘플링 후 1-5 클램핑, 반올림"""
    return round(clamp(np.random.normal(mean, std)))


def sample_radiation_knowledge(education, age, dist_km):
    """방사능 지식 수준 (0-100): P(지식|교육, 연령, 거리)"""
    base = {"대졸이상": 55, "고졸": 40, "중졸이하": 25}[education]
    # 가까이 살수록 관심도 높아 지식 약간 상승
    dist_bonus = max(0, (30 - dist_km) * 0.5)
    # 중장년이 가장 높고, 청년/노년이 낮음
    age_mod = {
        "20-29": -5,
        "30-39": 5,
        "40-49": 10,
        "50-59": 8,
        "60-69": 0,
        "70-79": -8,
        "80+": -15,
    }
    age_group = get_age_group(age)
    score = base + dist_bonus + age_mod.get(age_group, 0) + np.random.normal(0, 10)
    return round(max(0, min(100, score)))


def sample_gov_trust(age, education, knows_gori_2012):
    """기관 신뢰도 (1-5 리커트): P(신뢰|연령, 교육, 고리2012인지)"""
    base = 2.8  # 한국 평균 정부 신뢰도는 중하위
    edu_mod = {"대졸이상": 0.2, "고졸": 0.0, "중졸이하": -0.1}[education]
    # 고리 2012 사고 은폐 인지 시 신뢰 하락
    gori_mod = -0.6 if knows_gori_2012 else 0.0
    # 고령자는 정부 신뢰가 상대적으로 높음
    age_mod = 0.3 if age >= 60 else (-0.2 if age < 35 else 0.0)
    return sample_likert(base + edu_mod + gori_mod + age_mod, std=0.7)


def sample_media_trust(age, sns_dependency):
    """미디어 신뢰도 (1-5): 전통매체 신뢰"""
    base = 3.2
    age_mod = 0.3 if age >= 50 else -0.2
    sns_mod = -0.2 * (sns_dependency - 3)  # SNS 의존 높으면 전통매체 신뢰 낮음
    return sample_likert(base + age_mod + sns_mod, std=0.6)


def sample_sns_dependency(age):
    """SNS 의존도 (1-5): P(SNS|연령)"""
    age_means = {
        "20-29": 4.2,
        "30-39": 3.8,
        "40-49": 3.3,
        "50-59": 2.7,
        "60-69": 2.2,
        "70-79": 1.6,
        "80+": 1.3,
    }
    age_group = get_age_group(age)
    return sample_likert(age_means.get(age_group, 3.0), std=0.6)


def sample_past_disaster_experience(age, zone):
    """과거 재난 경험 여부: P(경험|연령, 권역)"""
    # 2016 경주(울산 근접), 2017 포항, 각종 태풍
    base_prob = 0.25
    if age >= 30:
        base_prob += 0.15  # 나이 많을수록 경험 확률 높음
    if zone in ("A", "B"):
        base_prob += 0.10  # 원전 인근은 대피 훈련 등 경험 높음
    return np.random.random() < min(0.8, base_prob)


def sample_gori_2012_awareness(age, education, zone):
    """2012 고리 1호기 사고 은폐 인지 여부"""
    base_prob = 0.40  # 전반적 인지율
    if education == "대졸이상":
        base_prob += 0.15
    if age >= 35:
        base_prob += 0.15  # 당시 성인이었던 사람
    if zone == "A":
        base_prob += 0.20  # 기장군 주민은 인지율 높음
    elif zone == "B":
        base_prob += 0.10
    return np.random.random() < min(0.90, base_prob)


def sample_perceived_severity(knowledge, zone, dist_km):
    """EPPM: 지각된 심각성 (1-5) — 이론·문헌 prior 기반 (부산 보정 미반영, hold-out)"""
    base = 3.5
    # 지식 높으면 심각성 인식 높음
    knowledge_mod = (knowledge - 50) / 100 * 1.0
    # 가까울수록 심각성 높게 인식 (이론적 거리 기울기)
    dist_mod = max(0, (20 - dist_km) / 20 * 1.0)
    return sample_likert(base + knowledge_mod + dist_mod, std=0.7)


def sample_perceived_vulnerability(dist_km, knowledge):
    """EPPM: 지각된 취약성 (1-5) — 이론·문헌 prior 기반 (부산 보정 미반영, hold-out)"""
    base = 2.5
    # 거리가 가까울수록 취약성 높게 인식 (이론적 거리 기울기)
    dist_mod = max(0, (25 - dist_km) / 10 * 0.8)
    knowledge_mod = (knowledge - 50) / 100 * 0.5
    return sample_likert(base + dist_mod + knowledge_mod, std=0.8)


def sample_response_efficacy(gov_trust, knowledge):
    """EPPM: 대응 효능감 (1-5) - 정부 대응 능력에 대한 믿음"""
    # 정부 신뢰가 높고 지식이 높으면 대응 효능감 높음
    base = 2.5
    trust_mod = (gov_trust - 3) * 0.5
    knowledge_mod = (knowledge - 50) / 100 * 0.5
    return sample_likert(base + trust_mod + knowledge_mod, std=0.7)


def sample_self_efficacy(age, has_vehicle, has_vulnerable):
    """EPPM: 자기 효능감 (1-5) - 본인의 대피 수행 능력"""
    base = 3.2
    if not has_vehicle:
        base -= 0.8
    if has_vulnerable:
        base -= 0.5  # 취약 가구원 돌봄 부담
    if age >= 70:
        base -= 0.6
    elif age >= 60:
        base -= 0.3
    return sample_likert(base, std=0.7)


def sample_subjective_norms(age, household_size, housing_type):
    """TPB: 주관적 규범 (1-5) - 주변인 대피 시 동조 압력"""
    base = 3.3
    # 아파트 거주 = 이웃 관측 용이 → 사회적 전염 높음
    if housing_type == "아파트":
        base += 0.4
    # 가구원 많으면 가족 의견 영향 큼
    if household_size >= 3:
        base += 0.3
    # 청년층은 SNS 통한 간접 규범 영향 큼
    if age < 35:
        base += 0.2
    return sample_likert(base, std=0.7)


def sample_perceived_behavioral_control(has_vehicle, has_vulnerable, knowledge):
    """TPB: 지각된 행동 통제감 (1-5) - 대피를 실제로 할 수 있는 통제력"""
    base = 3.0
    if has_vehicle:
        base += 0.7
    if has_vulnerable:
        base -= 0.6
    if knowledge >= 60:
        base += 0.3  # 대피 경로 알고 있음
    return sample_likert(base, std=0.7)


def sample_primary_info_channel(age, sns_dependency):
    """주요 정보 채널 — 연령 기반 이론/전국 분포 근사 (부산 보정 미반영, hold-out)"""
    if age < 35:
        probs = [0.20, 0.10, 0.15, 0.35, 0.20]  # CBS, TV, 포털, SNS, 가족
    elif age < 55:
        probs = [0.25, 0.25, 0.20, 0.15, 0.15]
    else:
        probs = [0.20, 0.40, 0.10, 0.05, 0.25]
    return np.random.choice(
        ["정부재난문자", "TV뉴스", "포털사이트", "SNS(카톡/카페)", "가족지인연락"],
        p=probs,
    )


def assign_shadow_trigger(
    perceived_severity,
    perceived_vulnerability,
    gov_trust,
    sns_dependency,
    subjective_norms,
    has_vulnerable,
    self_efficacy,
):
    """
    그림자 대피 촉발 경로 5유형 배정 (framework2.docx 2.2절)
    ① 위협과잉: 위협 인식이 과도하게 높은 사람
    ② 정보불신: 정부 불신 + SNS 의존으로 비공식 정보에 휩쓸림
    ③ 사회적전염: 주변 대피 행렬에 동조
    ④ 보호대상: 취약 가구원 보호 동기
    ⑤ 저항형: 대피하지 않으려는 성향
    """
    scores = {
        "위협과잉": (perceived_severity + perceived_vulnerability)
        / 2
        * (6 - self_efficacy)
        / 5,
        "정보불신": (6 - gov_trust) / 5 * sns_dependency / 5 * 4,
        "사회적전염": subjective_norms / 5 * sns_dependency / 5 * 4,
        "보호대상": (4.0 if has_vulnerable else 0.5) * perceived_severity / 5,
        "저항형": self_efficacy / 5 * (6 - perceived_vulnerability) / 5 * 3,
    }
    total = sum(scores.values())
    if total == 0:
        return "저항형"
    probs = {k: v / total for k, v in scores.items()}
    return np.random.choice(list(probs.keys()), p=list(probs.values()))


def get_age_group(age):
    if age < 20:
        return "10-19"
    if age < 30:
        return "20-29"
    if age < 40:
        return "30-39"
    if age < 50:
        return "40-49"
    if age < 60:
        return "50-59"
    if age < 70:
        return "60-69"
    if age < 80:
        return "70-79"
    return "80+"


# ============================================================
# 4. 합성 인구 생성 (19세 이상 성인만)
# ============================================================

N_SYNTHETIC = 10000
total_pop = sum(d["pop"] for d in districts_data.values())

# 성인 비율 추정 (20세 이상 인구): 추정 시트의 20-79세 합 + 80+
adult_pop_approx = 0
for key, dd in districts_data.items():
    adult = (
        dd["age_20_29"]
        + dd["age_30_39"]
        + dd["age_40_49"]
        + dd["age_50_59"]
        + dd["age_60_69"]
        + dd["age_70_79"]
    )
    r80 = ratio_80plus.get(key, 0.05)
    adult += dd["pop"] * r80
    adult_pop_approx += adult

adult_ratio = adult_pop_approx / total_pop
print(f"총 추정 인구 (30km 내): {total_pop:,.0f}명")
print(f"성인(19+) 추정 비율: {adult_ratio:.1%}")
print(f"합성 인구 목표: {N_SYNTHETIC:,}명 (모두 19세 이상 성인)")
print(f"샘플링 비율: 1:{int(adult_pop_approx / N_SYNTHETIC)}")

records = []
person_id = 0

for (sido, gugun), ddata in districts_data.items():
    # 구군별 성인 인구 추정
    adult_ages = (
        ddata["age_20_29"]
        + ddata["age_30_39"]
        + ddata["age_40_49"]
        + ddata["age_50_59"]
        + ddata["age_60_69"]
        + ddata["age_70_79"]
    )
    r80 = ratio_80plus.get((sido, gugun), 0.05)
    adult_ages += ddata["pop"] * r80
    n_district = max(1, round(N_SYNTHETIC * adult_ages / adult_pop_approx))

    # --- 성인 연령대별 분포 (20+ only) ---
    age_pops = {
        "20-29": ddata["age_20_29"],
        "30-39": ddata["age_30_39"],
        "40-49": ddata["age_40_49"],
        "50-59": ddata["age_50_59"],
        "60-69": ddata["age_60_69"],
        "70-79": ddata["age_70_79"],
        "80+": ddata["pop"] * r80,
    }
    total_age = sum(age_pops.values())
    age_probs = {k: v / total_age for k, v in age_pops.items()}
    age_groups = list(age_probs.keys())
    age_weights = list(age_probs.values())

    # 성별 비율
    total_sex = ddata["male"] + ddata["female"]
    male_ratio = ddata["male"] / total_sex if total_sex > 0 else 0.5

    # 차량 보유율
    vehicle_per_pop = ddata["vehicles"] / ddata["pop"] if ddata["pop"] > 0 else 0.3
    hh_vehicle_rate = min(0.95, vehicle_per_pop * 2.3)

    zone = ddata["zone"]
    dist_km = ddata["dist_km"]

    for i in range(n_district):
        person_id += 1

        # --- 기본 인구통계 ---
        age_group = np.random.choice(age_groups, p=age_weights)
        age_ranges = {
            "20-29": (19, 29),
            "30-39": (30, 39),
            "40-49": (40, 49),
            "50-59": (50, 59),
            "60-69": (60, 69),
            "70-79": (70, 79),
            "80+": (80, 95),
        }
        age_min, age_max = age_ranges[age_group]
        age = np.random.randint(age_min, age_max + 1)

        sex = "남성" if np.random.random() < male_ratio else "여성"

        hh_sizes = list(household_size_dist.keys())
        hh_probs = list(household_size_dist.values())
        household_size = np.random.choice(hh_sizes, p=hh_probs)

        ht_dist = housing_type_dist_by_zone[zone]
        housing_type = np.random.choice(list(ht_dist.keys()), p=list(ht_dist.values()))

        edu_dist = education_dist_by_age[age_group]
        education = np.random.choice(list(edu_dist.keys()), p=list(edu_dist.values()))

        inc_dist = income_dist_by_age[age_group]
        income = np.random.choice(list(inc_dist.keys()), p=list(inc_dist.values()))

        has_vehicle = np.random.random() < hh_vehicle_rate

        # --- 직업 ---
        if age >= 65:
            occupation = np.random.choice(
                ["은퇴/무직", "자영업", "기타"], p=[0.60, 0.25, 0.15]
            )
        else:
            total_special = (
                ddata["medical"]
                + ddata["fire"]
                + ddata["bus"]
                + ddata["police"]
                + ddata["npp"]
            )
            if ddata["pop"] > 0 and total_special > 0:
                p_med = ddata["medical"] / ddata["pop"]
                p_fir = ddata["fire"] / ddata["pop"]
                p_bus = ddata["bus"] / ddata["pop"]
                p_pol = ddata["police"] / ddata["pop"]
                p_npp = ddata["npp"] / ddata["pop"]
                p_gen = max(0, 1.0 - p_med - p_fir - p_bus - p_pol - p_npp)
                occupation = np.random.choice(
                    ["의료인력", "소방인력", "버스기사", "경찰", "원전직원", "일반"],
                    p=[p_med, p_fir, p_bus, p_pol, p_npp, p_gen],
                )
            else:
                occupation = "일반"

        # --- 거리·대피유형 ---
        if (sido, gugun) == ("부산", "기장군"):
            # [260901_1 수정 2a] 기장군 개인 거리 분포 재보정
            #   기존 Tri(3, 8, 16) 은 최빈값 8km 로 원전 쪽에 지나치게 몰려 있어
            #   기장군 490명 중 320명(65%)이 <=10km 로 분류되고, 이들이
            #   의무대피대상/실제피해대상으로 빠지면서 그림자 대피 표본 프레임의
            #   권역 A 가 170명(1.67%)까지 줄었다(모집단 4.67%).
            #   실제 기장군 인구는 정관읍·기장읍·일광읍(원전에서 10~20km)에 집중되어
            #   있고 원전 최인접 장안읍은 소수이므로 최빈값을 14km 로 옮긴다.
            #   Tri(3, 14, 24): P(<=5km)=1.7%, P(<=10km)=21.2%
            # ※ 출처 확인 필요 — 기장군 읍면별 인구·거리로 확정할 것.
            individual_dist = np.random.triangular(3, 14, 24)
            if individual_dist <= 5:
                evac_type, evac_zone = "실제피해대상", "EPZ_핵심"
            elif individual_dist <= 10:
                evac_type, evac_zone = "의무대피대상", "EPZ"
            else:
                evac_type, evac_zone = "그림자대피가능", "그림자"
            dist_km_ind = round(individual_dist, 1)
        elif (sido, gugun) == ("울산", "울주군"):
            individual_dist = np.random.triangular(8, 15, 25)
            if individual_dist <= 10:
                evac_type, evac_zone = "의무대피대상", "EPZ"
            else:
                evac_type, evac_zone = "그림자대피가능", "그림자"
            dist_km_ind = round(individual_dist, 1)
        else:
            evac_type, evac_zone = "그림자대피가능", "그림자"
            dist_km_ind = round(dist_km * np.random.uniform(0.8, 1.2), 1)

        # --- 가구 취약성 (미성년자는 가구 제약 변수로만 반영) ---
        # 가구 내 미성년 자녀 유무: 가구원 2인 이상 + 본인 연령대 조건부 확률
        # [260901_1 수정 1] 기존 고정값 0.28 → minor_child_prob_by_age
        p_minor = minor_child_prob_by_age.get(age_group, 0.0)
        has_minor_children = household_size >= 2 and np.random.random() < p_minor
        has_elderly_member = household_size >= 2 and np.random.random() < 0.18
        if age >= 65:
            has_elderly_member = True
        has_disabled = np.random.random() < 0.05
        has_pet = np.random.random() < 0.28
        has_vulnerable = has_minor_children or has_elderly_member or has_disabled

        # --- 학령기 자녀 (가족 집결 지연 핵심 변수) ---
        # [260901_1 수정 1] 기존 고정값 0.65 → school_age_prob_by_age
        p_school = school_age_prob_by_age.get(age_group, 0.65)
        has_school_age_child = has_minor_children and np.random.random() < p_school

        # =====================================================
        # 심리·인지 변수 (syntheticpopulation.docx 기반)
        # =====================================================

        # (1) 2012 고리 사고 인지 여부
        knows_gori_2012 = sample_gori_2012_awareness(age, education, zone)

        # (2) 방사능 지식 수준 (0-100)
        radiation_knowledge = sample_radiation_knowledge(education, age, dist_km_ind)

        # (3) 기관 신뢰 수준 (1-5)
        gov_trust = sample_gov_trust(age, education, knows_gori_2012)

        # (4) SNS 의존도 (1-5)
        sns_dependency = sample_sns_dependency(age)

        # (5) 미디어 신뢰도 (1-5)
        media_trust = sample_media_trust(age, sns_dependency)

        # (6) 과거 재난 경험
        past_disaster_exp = sample_past_disaster_experience(age, zone)

        # =====================================================
        # EPPM 변수 (framework2.docx 기반)
        # =====================================================

        # (7) 지각된 심각성 (1-5)
        perceived_severity = sample_perceived_severity(
            radiation_knowledge, zone, dist_km_ind
        )

        # (8) 지각된 취약성 (1-5)
        perceived_vulnerability = sample_perceived_vulnerability(
            dist_km_ind, radiation_knowledge
        )

        # (9) 대응 효능감 (1-5)
        response_efficacy = sample_response_efficacy(gov_trust, radiation_knowledge)

        # (10) 자기 효능감 (1-5)
        self_efficacy = sample_self_efficacy(age, has_vehicle, has_vulnerable)

        # =====================================================
        # TPB 변수 (framework2.docx 기반)
        # =====================================================

        # (11) 주관적 규범 (1-5)
        subjective_norms = sample_subjective_norms(age, household_size, housing_type)

        # (12) 지각된 행동 통제감 (1-5)
        pbc = sample_perceived_behavioral_control(
            has_vehicle, has_vulnerable, radiation_knowledge
        )

        # =====================================================
        # 정보 환경 변수
        # =====================================================

        # (13) 주요 정보 채널
        primary_info_channel = sample_primary_info_channel(age, sns_dependency)

        # (14) 정보 과부하 취약성 (1-5)
        info_overload = sample_likert(2.5 + sns_dependency * 0.3, std=0.7)

        # =====================================================
        # 그림자 대피 촉발 경로 배정
        # =====================================================

        shadow_trigger = assign_shadow_trigger(
            perceived_severity,
            perceived_vulnerability,
            gov_trust,
            sns_dependency,
            subjective_norms,
            has_vulnerable,
            self_efficacy,
        )

        # =====================================================
        # P(t) 모형 사전 계산 (framework2 4.1절)
        # T, E, N, C, I, F 값 + 초기 대피 성향
        # =====================================================

        # T: 위협 지수 (심각성+취약성 평균, 0-1 정규화)
        T_score = ((perceived_severity + perceived_vulnerability) / 2 - 1) / 4

        # E: 효능감 지수 (대응효능감+자기효능감 평균, 0-1 정규화)
        E_score = ((response_efficacy + self_efficacy) / 2 - 1) / 4

        # N: 사회적 규범 (0-1 정규화)
        N_score = (subjective_norms - 1) / 4

        # C: 물리적 제약 (0-1, 높을수록 제약 큼)
        constraint_count = sum(
            [
                not has_vehicle,
                has_minor_children,
                has_elderly_member and age < 65,  # 본인이 아닌 고령 동거인
                has_disabled,
            ]
        )
        C_score = min(1.0, constraint_count / 3)

        # I: 정보 환경 압력 (0-1)
        I_score = ((sns_dependency + info_overload) / 2 - 1) / 4

        # F: 가족 요인 (0-1)
        F_score = 0.0
        if has_school_age_child:
            F_score += 0.4
        if has_minor_children:
            F_score += 0.3
        if has_elderly_member and age < 65:
            F_score += 0.3
        F_score = min(1.0, F_score)

        # 초기 대피 성향 P(t0) = σ(weighted sum)
        w_T, w_E, w_N, w_C, w_I, w_F = 0.30, 0.15, 0.20, 0.15, 0.10, 0.10
        logit = (
            w_T * T_score
            + w_E * E_score
            + w_N * N_score
            - w_C * C_score
            + w_I * I_score
            + w_F * F_score
        )
        P_t0 = round(1 / (1 + np.exp(-5 * (logit - 0.3))), 3)  # 스케일링

        records.append(
            {
                # === 기본 인구통계 ===
                "person_id": f"P{person_id:05d}",
                "시도": sido,
                "구군": gugun,
                "원전거리_km": dist_km_ind,
                "권역": zone,
                "대피유형": evac_type,
                "대피구역": evac_zone,
                "나이": age,
                "연령대": age_group,
                "성별": sex,
                "가구원수": household_size,
                "주거유형": housing_type,
                "교육수준": education,
                "월가구소득": income,
                "차량보유": "보유" if has_vehicle else "미보유",
                "직업": occupation,
                # === 가구 취약성 (미성년자는 가구 속성으로만 반영) ===
                "미성년자녀": "있음" if has_minor_children else "없음",
                "학령기자녀": "있음" if has_school_age_child else "없음",
                "고령자동거": "있음" if has_elderly_member else "없음",
                "장애인동거": "있음" if has_disabled else "없음",
                "반려동물": "있음" if has_pet else "없음",
                "취약가구원": "있음" if has_vulnerable else "없음",
                # === 심리·인지 변수 (syntheticpopulation.docx) ===
                "방사능지식(0-100)": radiation_knowledge,
                "고리2012인지": "인지" if knows_gori_2012 else "미인지",
                "정부신뢰도(1-5)": gov_trust,
                "미디어신뢰도(1-5)": media_trust,
                "SNS의존도(1-5)": sns_dependency,
                "과거재난경험": "있음" if past_disaster_exp else "없음",
                "주요정보채널": primary_info_channel,
                "정보과부하취약(1-5)": info_overload,
                # === EPPM 변수 ===
                "지각된심각성(1-5)": perceived_severity,
                "지각된취약성(1-5)": perceived_vulnerability,
                "대응효능감(1-5)": response_efficacy,
                "자기효능감(1-5)": self_efficacy,
                # === TPB 변수 ===
                "주관적규범(1-5)": subjective_norms,
                "행동통제감(1-5)": pbc,
                # === 그림자 대피 ===
                "그림자대피_촉발경로": shadow_trigger,
                # === P(t) 모형 입력값 ===
                "T_위협지수": round(T_score, 3),
                "E_효능감지수": round(E_score, 3),
                "N_규범지수": round(N_score, 3),
                "C_제약지수": round(C_score, 3),
                "I_정보압력지수": round(I_score, 3),
                "F_가족요인지수": round(F_score, 3),
                "P_t0_초기대피성향": P_t0,
            }
        )

# ============================================================
# 4-B. 30km 밖(UPZ 밖) 인구 코호트 추가 (약 500명)
#   - 공식 보호조치 대상이 아닌 "순수 자발적 그림자 대피" 후보군
#   - 새 PAZ/UPZ 시나리오의 "ⓐ UPZ밖 자발대피" 유형에 대응
#   - 권역="D", 대피구역="UPZ밖", 거리 30~50km
#   - 메인 루프 이후에 생성하므로 기존 10,000명(P00001~P10000)은 불변
# ============================================================

# 30km 밖 대표 지역(고리 기준 남서·내륙 방향) + 목표 인원(합계 500)
districts_beyond = {
    ("부산", "사상구"): {"dist_km": 38, "n": 90, "male_ratio": 0.51},
    ("부산", "사하구"): {"dist_km": 43, "n": 110, "male_ratio": 0.50},
    ("부산", "강서구"): {"dist_km": 45, "n": 60, "male_ratio": 0.52},
    ("경남", "창원시"): {"dist_km": 50, "n": 180, "male_ratio": 0.51},
    ("경남", "밀양시"): {"dist_km": 46, "n": 60, "male_ratio": 0.50},
}

# 30km 밖 성인 연령 분포(부울경 도시부 일반 성인 구성 근사)
beyond_age_probs = {
    "20-29": 0.16,
    "30-39": 0.17,
    "40-49": 0.19,
    "50-59": 0.20,
    "60-69": 0.16,
    "70-79": 0.09,
    "80+": 0.03,
}
beyond_age_groups = list(beyond_age_probs.keys())
beyond_age_weights = list(beyond_age_probs.values())
age_ranges_b = {
    "20-29": (19, 29),
    "30-39": (30, 39),
    "40-49": (40, 49),
    "50-59": (50, 59),
    "60-69": (60, 69),
    "70-79": (70, 79),
    "80+": (80, 95),
}

n_beyond_total = 0
for (sido, gugun), bd in districts_beyond.items():
    zone = "D"
    dist_km = bd["dist_km"]
    male_ratio = bd["male_ratio"]
    hh_vehicle_rate = 0.80  # 30km 밖 도시부 가구 차량 보유율 근사

    for _ in range(bd["n"]):
        person_id += 1

        age_group = np.random.choice(beyond_age_groups, p=beyond_age_weights)
        age_min, age_max = age_ranges_b[age_group]
        age = np.random.randint(age_min, age_max + 1)

        sex = "남성" if np.random.random() < male_ratio else "여성"

        household_size = np.random.choice(
            list(household_size_dist.keys()), p=list(household_size_dist.values())
        )

        ht_dist = housing_type_dist_by_zone[zone]
        housing_type = np.random.choice(list(ht_dist.keys()), p=list(ht_dist.values()))

        edu_dist = education_dist_by_age[age_group]
        education = np.random.choice(list(edu_dist.keys()), p=list(edu_dist.values()))

        inc_dist = income_dist_by_age[age_group]
        income = np.random.choice(list(inc_dist.keys()), p=list(inc_dist.values()))

        has_vehicle = np.random.random() < hh_vehicle_rate

        # 직업 (30km 밖은 원전/특수직 가중 없이 일반 분포)
        if age >= 65:
            occupation = np.random.choice(
                ["은퇴/무직", "자영업", "기타"], p=[0.60, 0.25, 0.15]
            )
        else:
            occupation = np.random.choice(
                ["일반", "자영업", "의료인력", "기타"], p=[0.70, 0.18, 0.05, 0.07]
            )

        # 거리·대피유형: 30km 밖은 공식 대상이 아님 → 그림자(자발) 후보, 구역만 UPZ밖
        dist_km_ind = round(dist_km * np.random.uniform(0.92, 1.12), 1)
        dist_km_ind = max(30.5, dist_km_ind)
        evac_type, evac_zone = "그림자대피가능", "UPZ밖"

        # 가구 취약성 — [260901_1 수정 1] 본체 루프와 동일하게 연령 조건 적용
        p_minor = minor_child_prob_by_age.get(age_group, 0.0)
        has_minor_children = household_size >= 2 and np.random.random() < p_minor
        has_elderly_member = household_size >= 2 and np.random.random() < 0.18
        if age >= 65:
            has_elderly_member = True
        has_disabled = np.random.random() < 0.05
        has_pet = np.random.random() < 0.28
        has_vulnerable = has_minor_children or has_elderly_member or has_disabled
        p_school = school_age_prob_by_age.get(age_group, 0.65)
        has_school_age_child = has_minor_children and np.random.random() < p_school

        # 심리·인지 (거리 기반 함수가 자동으로 낮은 위협·취약성 산출 → 순수 사회적/정보 동인)
        knows_gori_2012 = sample_gori_2012_awareness(age, education, zone)
        radiation_knowledge = sample_radiation_knowledge(education, age, dist_km_ind)
        gov_trust = sample_gov_trust(age, education, knows_gori_2012)
        sns_dependency = sample_sns_dependency(age)
        media_trust = sample_media_trust(age, sns_dependency)
        past_disaster_exp = sample_past_disaster_experience(age, zone)

        perceived_severity = sample_perceived_severity(
            radiation_knowledge, zone, dist_km_ind
        )
        perceived_vulnerability = sample_perceived_vulnerability(
            dist_km_ind, radiation_knowledge
        )
        response_efficacy = sample_response_efficacy(gov_trust, radiation_knowledge)
        self_efficacy = sample_self_efficacy(age, has_vehicle, has_vulnerable)
        subjective_norms = sample_subjective_norms(age, household_size, housing_type)
        pbc = sample_perceived_behavioral_control(
            has_vehicle, has_vulnerable, radiation_knowledge
        )
        primary_info_channel = sample_primary_info_channel(age, sns_dependency)
        info_overload = sample_likert(2.5 + sns_dependency * 0.3, std=0.7)

        shadow_trigger = assign_shadow_trigger(
            perceived_severity,
            perceived_vulnerability,
            gov_trust,
            sns_dependency,
            subjective_norms,
            has_vulnerable,
            self_efficacy,
        )

        T_score = ((perceived_severity + perceived_vulnerability) / 2 - 1) / 4
        E_score = ((response_efficacy + self_efficacy) / 2 - 1) / 4
        N_score = (subjective_norms - 1) / 4
        constraint_count = sum(
            [
                not has_vehicle,
                has_minor_children,
                has_elderly_member and age < 65,
                has_disabled,
            ]
        )
        C_score = min(1.0, constraint_count / 3)
        I_score = ((sns_dependency + info_overload) / 2 - 1) / 4
        F_score = 0.0
        if has_school_age_child:
            F_score += 0.4
        if has_minor_children:
            F_score += 0.3
        if has_elderly_member and age < 65:
            F_score += 0.3
        F_score = min(1.0, F_score)

        w_T, w_E, w_N, w_C, w_I, w_F = 0.30, 0.15, 0.20, 0.15, 0.10, 0.10
        logit = (
            w_T * T_score
            + w_E * E_score
            + w_N * N_score
            - w_C * C_score
            + w_I * I_score
            + w_F * F_score
        )
        P_t0 = round(1 / (1 + np.exp(-5 * (logit - 0.3))), 3)

        records.append(
            {
                "person_id": f"P{person_id:05d}",
                "시도": sido,
                "구군": gugun,
                "원전거리_km": dist_km_ind,
                "권역": zone,
                "대피유형": evac_type,
                "대피구역": evac_zone,
                "나이": age,
                "연령대": age_group,
                "성별": sex,
                "가구원수": household_size,
                "주거유형": housing_type,
                "교육수준": education,
                "월가구소득": income,
                "차량보유": "보유" if has_vehicle else "미보유",
                "직업": occupation,
                "미성년자녀": "있음" if has_minor_children else "없음",
                "학령기자녀": "있음" if has_school_age_child else "없음",
                "고령자동거": "있음" if has_elderly_member else "없음",
                "장애인동거": "있음" if has_disabled else "없음",
                "반려동물": "있음" if has_pet else "없음",
                "취약가구원": "있음" if has_vulnerable else "없음",
                "방사능지식(0-100)": radiation_knowledge,
                "고리2012인지": "인지" if knows_gori_2012 else "미인지",
                "정부신뢰도(1-5)": gov_trust,
                "미디어신뢰도(1-5)": media_trust,
                "SNS의존도(1-5)": sns_dependency,
                "과거재난경험": "있음" if past_disaster_exp else "없음",
                "주요정보채널": primary_info_channel,
                "정보과부하취약(1-5)": info_overload,
                "지각된심각성(1-5)": perceived_severity,
                "지각된취약성(1-5)": perceived_vulnerability,
                "대응효능감(1-5)": response_efficacy,
                "자기효능감(1-5)": self_efficacy,
                "주관적규범(1-5)": subjective_norms,
                "행동통제감(1-5)": pbc,
                "그림자대피_촉발경로": shadow_trigger,
                "T_위협지수": round(T_score, 3),
                "E_효능감지수": round(E_score, 3),
                "N_규범지수": round(N_score, 3),
                "C_제약지수": round(C_score, 3),
                "I_정보압력지수": round(I_score, 3),
                "F_가족요인지수": round(F_score, 3),
                "P_t0_초기대피성향": P_t0,
            }
        )
        n_beyond_total += 1

print(f"\n30km 밖(UPZ밖) 코호트 추가: {n_beyond_total}명 (권역 D)")

df = pd.DataFrame(records)

# ============================================================
# 4-C. 전문가 요소 변수 후처리 추가 (기존 컬럼 불변 — 별도 시드)
#   - 공직여부: 세월호형 옥내대피 불신·그림자 대피 경향이 강한 집단(실측: 공무원>시민)
#   - 옥내대피불신(1-5): 세월호형 학습된 불신 — '가만히 있으라' 거부 → 자발 대피
#   * 위험·경보 신뢰 축은 정부신뢰도(r≈0.5)와 거의 중복이라 별도 변수로 두지 않고,
#     설문 Part J(J1)로 측정해 정부신뢰도와 함께 분석한다.
#   * df 빌드 후 벡터화로 추가하므로 기존 44개 컬럼/값은 그대로 보존됨
# ============================================================
_rng = np.random.RandomState(20260624)
_g = df["정부신뢰도(1-5)"].to_numpy()

# 공직여부: 특수직(경찰·소방·원전) + 일반 중 일부(교사·일반공무원 대리, 25~60세 ~7%)
_spec = df["직업"].isin(["경찰", "소방인력", "원전직원"]).to_numpy()
_sprinkle = (
    (df["직업"] == "일반").to_numpy()
    & df["나이"].between(25, 60).to_numpy()
    & (_rng.random(len(df)) < 0.07)
)
df["공직여부"] = np.where(_spec | _sprinkle, "공직", "비공직")

# 옥내대피불신: 세월호형 학습된 불신(한국 맥락 이론 구성) — 기본 3, 고리2012인지·과거재난에서
# 상승, 정부신뢰에서 하락. ※ 부산 보정(공직 가중)은 제거 → 공무원>시민 격차는 '주입'이 아니라
# 검증 대상(가설)으로 남김(hold-out).
_gori = (df["고리2012인지"] == "인지").to_numpy().astype(int)
_past = (df["과거재난경험"] == "있음").to_numpy().astype(int)
_pub = (
    (df["공직여부"] == "공직").to_numpy().astype(int)
)  # 분석/층화용(옥내불신에는 미연동)
_shelter = (
    3.0 + 0.5 * _gori + 0.3 * _past - 0.2 * (_g - 3) + _rng.normal(0, 0.8, len(df))
)
df["옥내대피불신(1-5)"] = np.clip(np.round(_shelter), 1, 5).astype(int)

print(
    f"\n전문가 요소 변수 추가: 공직 {int(_pub.sum())}명 | "
    f"옥내대피불신 평균 {df['옥내대피불신(1-5)'].mean():.2f}"
)

# ============================================================
# 5. 검증 통계 출력
# ============================================================

print(f"\n=== 합성 인구 생성 완료: {len(df):,}명 (19세 이상 성인) ===\n")

print(f"--- 변수 수: {len(df.columns)}개 ---")
print(f"컬럼: {list(df.columns)}\n")

print("--- 대피유형별 ---")
print(df["대피유형"].value_counts().to_string())

print("\n--- 연령대별 ---")
age_order = ["20-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+"]
print(df["연령대"].value_counts().reindex(age_order).to_string())

print("\n--- 성별 ---")
print(df["성별"].value_counts().to_string())

print("\n--- 그림자 대피 촉발 경로 (그림자대피가능 인구만) ---")
shadow_df = df[df["대피유형"] == "그림자대피가능"]
print(shadow_df["그림자대피_촉발경로"].value_counts().to_string())

print("\n--- 심리 변수 기술통계 ---")
psych_cols = [
    "방사능지식(0-100)",
    "정부신뢰도(1-5)",
    "SNS의존도(1-5)",
    "지각된심각성(1-5)",
    "지각된취약성(1-5)",
    "대응효능감(1-5)",
    "자기효능감(1-5)",
    "주관적규범(1-5)",
    "행동통제감(1-5)",
]
print(df[psych_cols].describe().round(2).to_string())

print("\n--- P(t0) 초기 대피 성향 분포 ---")
print(df["P_t0_초기대피성향"].describe().round(3).to_string())

print("\n--- 대피유형별 P(t0) 평균 ---")
print(df.groupby("대피유형")["P_t0_초기대피성향"].mean().round(3).to_string())

# ============================================================
# 6. Excel 파일 저장
# ============================================================

output_path = "data/synthetic_population_30km.xlsx"   # [260901_1] data/ 아래에 바로 생성

with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
    df.to_excel(writer, sheet_name="합성인구", index=False)

    # 요약 통계
    summary = []
    summary.append({"항목": "총 합성 인구 (19세+)", "값": len(df)})
    summary.append({"항목": "실제 추정 인구 (30km)", "값": total_pop})
    summary.append({"항목": "성인 추정 비율", "값": f"{adult_ratio:.1%}"})
    summary.append({"항목": "총 변수 수", "값": len(df.columns)})
    summary.append({"항목": "", "값": ""})
    for evac_type, count in df["대피유형"].value_counts().items():
        summary.append({"항목": f"  {evac_type}", "값": count})
    summary.append({"항목": "", "값": ""})
    for trigger, count in shadow_df["그림자대피_촉발경로"].value_counts().items():
        pct = count / len(shadow_df) * 100
        summary.append(
            {"항목": f"  촉발경로: {trigger}", "값": f"{count} ({pct:.1f}%)"}
        )
    pd.DataFrame(summary).to_excel(writer, sheet_name="요약통계", index=False)

    # 심리 변수 기술통계
    df[psych_cols].describe().round(2).to_excel(writer, sheet_name="심리변수_기술통계")

    # 대피유형별 교차표
    pd.crosstab([df["시도"], df["구군"]], df["대피유형"], margins=True).to_excel(
        writer, sheet_name="대피유형_교차표"
    )

    # 촉발경로별 심리 프로파일
    trigger_profile = (
        shadow_df.groupby("그림자대피_촉발경로")[psych_cols].mean().round(2)
    )
    trigger_profile.to_excel(writer, sheet_name="촉발경로별_심리프로파일")

    # 구군별 요약
    district_summary = (
        df.groupby(["시도", "구군"])
        .agg(
            인구수=("person_id", "count"),
            평균나이=("나이", "mean"),
            남성비율=("성별", lambda x: (x == "남성").mean()),
            차량보유율=("차량보유", lambda x: (x == "보유").mean()),
            평균거리=("원전거리_km", "mean"),
            평균_정부신뢰=("정부신뢰도(1-5)", "mean"),
            평균_위협인식=("지각된심각성(1-5)", "mean"),
            평균_SNS의존=("SNS의존도(1-5)", "mean"),
            평균_P_t0=("P_t0_초기대피성향", "mean"),
        )
        .round(3)
    )
    district_summary.to_excel(writer, sheet_name="구군별_요약")

    # P(t) 모형 입력값 분포
    pt_cols = [
        "T_위협지수",
        "E_효능감지수",
        "N_규범지수",
        "C_제약지수",
        "I_정보압력지수",
        "F_가족요인지수",
        "P_t0_초기대피성향",
    ]
    df[pt_cols].describe().round(3).to_excel(writer, sheet_name="P(t)모형_기술통계")

print(f"\n>>> Excel 파일 저장 완료: {output_path}")
print("시트: 합성인구, 요약통계, 심리변수_기술통계, 대피유형_교차표,")
print("      촉발경로별_심리프로파일, 구군별_요약, P(t)모형_기술통계")
