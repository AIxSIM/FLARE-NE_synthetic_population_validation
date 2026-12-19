# -*- coding: utf-8 -*-
"""
설문으로 생성되는 파생 속성 (10종)
====================================================
설문을 진행한 후, 응답(JSON)과 페르소나 기반 속성으로부터 결정론적으로
아래 10개 속성을 도출한다. LLM이 새로 지어내지 않고, 실제 응답에 근거하여
계산하므로 재현 가능하고 감사 가능하다.

  1. location_at_t2            : t2(평일 15:00) 시점 본인 위치       (범주)
  2. family_scattered          : 가족 분산 여부                      (bool)
  3. child_at_school           : 자녀가 학교/학원에 있음             (bool)
  4. elderly_or_disabled_family: 고령자/이동약자 동거                (bool)
  5. car_available_at_t2       : t2 시점 차량 이동 가능성            (bool)
  6. gov_trust                 : 정부 신뢰 (1~5)                     (int)
  7. sns_dependency            : SNS 의존도 (1~5)                    (int)
  8. shelter_trust             : 대피소 신뢰 (1~5)                   (int)
  9. reactance                 : 통제 반발 성향 (1~5)                (int)
 10. congestion_patinet        : 혼잡 인내도 (1~5)  [스펙 철자 그대로]

각 속성의 근거 문항은 함수 내 주석 참조.
"""

from __future__ import annotations

from typing import Any

from survey import as_float, as_int, safe_get

# 파생 속성 컬럼 순서 (스펙에 명시된 영문 식별자 그대로 사용)
DERIVED_KEYS = [
    "location_at_t2",
    "family_scattered",
    "child_at_school",
    "elderly_or_disabled_family",
    "car_available_at_t2",
    "gov_trust",
    "sns_dependency",
    "shelter_trust",
    "reactance",
    "congestion_patinet",
]

# 직업 → t2(평일 낮) 위치 매핑
_WORK_JOBS = {"일반", "자영업", "의료인력", "소방인력", "버스기사", "경찰", "원전직원"}


def _num_ans(answers: dict[str, Any], key: str) -> float | None:
    """top-level 응답에서 숫자 값을 안전하게."""
    return as_float(answers.get(key)) if isinstance(answers, dict) else None


def _multi_ans(answers: dict[str, Any], key: str) -> set[int]:
    """복수선택 응답을 보기 번호 집합으로 (단일 숫자 응답도 허용)."""
    value = answers.get(key) if isinstance(answers, dict) else None
    if value is None:
        return set()
    values = value if isinstance(value, list) else [value]
    picked: set[int] = set()
    for v in values:
        f = as_float(v)
        if f is not None:
            picked.add(int(round(f)))
    return picked


def _num_scenario(answers: dict[str, Any], block: str, key: str) -> float | None:
    """official_scenarios[block][key] 숫자 값을 안전하게."""
    off = answers.get("official_scenarios") if isinstance(answers, dict) else None
    if isinstance(off, dict):
        b = off.get(block)
        if isinstance(b, dict):
            return as_float(b.get(key))
    return None


def _mean_round(vals: list[float | None], default: int) -> int:
    nums = [v for v in vals if v is not None]
    if not nums:
        return default
    return int(max(1, min(5, round(sum(nums) / len(nums)))))


def derive_survey_attributes(answers: dict[str, Any], persona: "Any") -> dict[str, Any]:
    """설문 응답(answers) + 페르소나 행(persona) → 파생 속성 10종 dict."""

    # 1) location_at_t2 : 평일 15:00 본인 위치 (직업 기준)
    job = str(safe_get(persona, "직업", "일반"))
    if "은퇴" in job or "무직" in job:
        location_at_t2 = "집"
    elif "학생" in job:
        location_at_t2 = "학교/학원"
    elif job in _WORK_JOBS:
        location_at_t2 = "직장"
    else:
        location_at_t2 = "집"

    # 2) family_scattered : 가구원수>1 이고 (가족이 다른 장소 G1(복수선택)에 2·3·4 중 하나라도
    #    포함, 또는 집결난이 G4∈{3,4,5})
    hh = as_int(safe_get(persona, "가구원수", 1), 1)
    if hh <= 1:
        family_scattered = False
    else:
        g1 = _multi_ans(answers, "G1")
        g4 = _num_ans(answers, "G4")
        family_scattered = bool((g1 & {2, 3, 4}) or (g4 in (3, 4, 5)))

    # 3) child_at_school : 학령기 자녀 있음 → 평일 낮 학교/학원
    child_at_school = (safe_get(persona, "학령기자녀", "없음") == "있음")

    # 4) elderly_or_disabled_family : 고령자동거/장애인동거/취약가구원
    elderly_or_disabled_family = (
        safe_get(persona, "고령자동거", "없음") == "있음"
        or safe_get(persona, "장애인동거", "없음") == "있음"
        or safe_get(persona, "취약가구원", "없음") == "있음"
    )

    # 5) car_available_at_t2 : 차량 보유 여부
    car_available_at_t2 = (safe_get(persona, "차량보유", "미보유") == "보유")

    # 6) gov_trust : 정부신뢰도(페르소나) + E5(한수원) + E6(원안위) 평균
    gov_trust = _mean_round(
        [as_float(safe_get(persona, "정부신뢰도(1-5)", None)),
         _num_ans(answers, "E5"), _num_ans(answers, "E6")],
        default=as_int(safe_get(persona, "정부신뢰도(1-5)", 3), 3),
    )

    # 7) sns_dependency : SNS의존도(페르소나) + E1_d(SNS 신뢰) 평균
    sns_dependency = _mean_round(
        [as_float(safe_get(persona, "SNS의존도(1-5)", None)), _num_ans(answers, "E1_d")],
        default=as_int(safe_get(persona, "SNS의존도(1-5)", 3), 3),
    )

    # 8) shelter_trust : C9(대피소 도움) + (6 - S3.F24: '대피소로 감' 역코딩) 평균
    f24 = _num_scenario(answers, "S3", "F24")
    inv_f24 = (6 - f24) if f24 is not None else None
    shelter_trust = _mean_round([_num_ans(answers, "C9"), inv_f24], default=3)

    # 9) reactance : J2(스스로 먼저) + S2.F21(경고 무시) + S4.F27(순번 무시) 평균, 저항형이면 +1
    reactance_base = _mean_round(
        [_num_ans(answers, "J2"), _num_scenario(answers, "S2", "F21"),
         _num_scenario(answers, "S4", "F27")],
        default=3,
    )
    if "저항" in str(safe_get(persona, "그림자대피_촉발경로", "")):
        reactance_base = min(5, reactance_base + 1)
    reactance = reactance_base

    # 10) congestion_patinet : K6(정체를 견디는 시간) + F15(혼잡에도 차량대피 시도) 평균
    #     값이 클수록 혼잡을 더 오래 인내. 둘 다 1~5 척도.
    #     K6=6 은 '해당 없음'(차량 미운전)이라 척도값이 아니므로 제외하고 F15 만 사용한다.
    k6 = _num_ans(answers, "K6")
    if k6 is not None and k6 >= 6:
        k6 = None
    congestion_patinet = _mean_round([k6, _num_ans(answers, "F15")], default=3)

    return {
        "location_at_t2": location_at_t2,
        "family_scattered": family_scattered,
        "child_at_school": bool(child_at_school),
        "elderly_or_disabled_family": bool(elderly_or_disabled_family),
        "car_available_at_t2": bool(car_available_at_t2),
        "gov_trust": gov_trust,
        "sns_dependency": sns_dependency,
        "shelter_trust": shelter_trust,
        "reactance": reactance,
        "congestion_patinet": congestion_patinet,
    }
