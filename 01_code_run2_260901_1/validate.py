# -*- coding: utf-8 -*-
"""
응답 검증 (v3_survey.py 검증 로직 계승)
====================================================
- 리커트/객관식/복수선택/중첩 시나리오(S0~S4, N0~N2) 범위·구조 검증
"""

from __future__ import annotations

import math
from typing import Any

LIKERT_TOP_LEVEL = [
    "B5", "B6", "B7", "B8",
    "C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10", "C11", "C12",
    "H4",
    "E1_a", "E1_b", "E1_c", "E1_d", "E1_e", "E3", "E4", "E5", "E6", "E7", "J1", "J2",
    "D1", "D2", "D3", "D4", "D6", "D7", "D8",
    "F1", "F3", "F4", "F5", "F15",
    "I1", "I2", "I3", "I4", "I5", "I6", "I8", "I9", "I10",
]

CHOICE_RANGES_TOP_LEVEL = {
    "B1": (1, 4), "B2": (1, 4), "B3": (1, 4), "B4": (1, 4),
    "H1": (1, 2), "H3": (1, 5),
    "E2": (1, 6),
    # G2·G4·G5 는 '6=해당없음' 보기가 있어 최대 6 (설문 문항 정의 기준)
    # G1 은 복수선택 문항이라 MULTI_SELECT_RANGES 에서 검증한다.
    "G2": (1, 6), "G3": (1, 4), "G4": (1, 6), "G5": (1, 6),
    "F2": (1, 5), "F16": (1, 5), "F17": (1, 5),
    "I7": (1, 7),
    # Part 6 (K1~K7) 은 1~5 척도에 '6=해당 없음'(차량 미운전)을 더한 문항이라 상한이 6이다.
    # 6 은 척도값이 아니므로 평균·상관 계산에서는 결측으로 빼야 한다 → NA_CODE_ITEMS 참조.
    **{f"K{i}": (1, 6) for i in range(1, 8)},
}

# '해당 없음' 코드가 있는 문항 → 분석(평균·상관·SD) 시 결측으로 처리할 값
NA_CODE_ITEMS = {f"K{i}": 6 for i in range(1, 8)}

# 1~5 척도이지만 '해당 없음' 코드가 붙어 리커트 목록에 넣지 않는 문항 (분석 시 NA 처리 후 사용)
LIKERT_WITH_NA = [f"K{i}" for i in range(1, 8)]

# 복수선택 문항 → (허용 하한, 허용 상한)
MULTI_SELECT_RANGES = {
    "D5": (1, 9),
    "G1": (1, 5),
}

COMMON_S_KEYS = {
    "F6": (1, 5), "F7": (1, 5), "F8": (1, 5), "F9": (1, 5), "F10": (1, 5),
    "F11_a": (1, 5), "F11_b": (1, 5), "F11_c": (1, 5), "F12": (1, 5), "F13": (1, 5), "F14": (1, 5),
}

SCENARIO_EXTRA_KEYS = {
    "S0": {},
    "S1": {"F18": (1, 5), "F19": (1, 5), "F20": (1, 5)},
    "S2": {"F21": (1, 5), "F22": (1, 5), "F23": (1, 5)},
    "S3": {"F24": (1, 5), "F25": (1, 5), "F26": (1, 5)},
    "S4": {"F27": (1, 5), "F28": (1, 5), "F29": (1, 5)},
}

INFO_SCENARIO_KEYS = {
    "N0": {"M1": (1, 5), "M2": (1, 5)},
    "N1": {"M3": (1, 5), "M4": (1, 5)},
    "N2": {"M5": (1, 5), "M6": (1, 5)},
}


def check_range(resp: dict[str, Any], key: str, lo: int, hi: int, issues: list[str], prefix: str = "") -> None:
    if key not in resp:
        issues.append(f"누락: {prefix}{key}")
        return
    value = resp.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(float(value)) or value < lo or value > hi:
        issues.append(f"{prefix}{key}={value} (범위 {lo}-{hi} 밖)")


def validate_response(resp: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    if "error" in resp:
        return [f"API 오류: {resp['error']}"]
    if resp.get("_parse_error"):
        return ["JSON 파싱 실패"]

    for key in LIKERT_TOP_LEVEL:
        check_range(resp, key, 1, 5, issues)
    for key, (lo, hi) in CHOICE_RANGES_TOP_LEVEL.items():
        check_range(resp, key, lo, hi, issues)

    for key, (lo, hi) in MULTI_SELECT_RANGES.items():
        value = resp.get(key)
        if not isinstance(value, list) or not value:
            issues.append(f"{key}는 번호 리스트여야 함")
            continue
        for v in value:
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v < lo or v > hi:
                issues.append(f"{key} 항목={v} (범위 {lo}-{hi} 밖)")

    official = resp.get("official_scenarios")
    if not isinstance(official, dict):
        issues.append("누락 또는 형식 오류: official_scenarios")
    else:
        for s_name, extra in SCENARIO_EXTRA_KEYS.items():
            block = official.get(s_name)
            if not isinstance(block, dict):
                issues.append(f"누락 또는 형식 오류: official_scenarios.{s_name}")
                continue
            for key, (lo, hi) in {**extra, **COMMON_S_KEYS}.items():
                check_range(block, key, lo, hi, issues, prefix=f"official_scenarios.{s_name}.")

    info = resp.get("information_scenarios")
    if not isinstance(info, dict):
        issues.append("누락 또는 형식 오류: information_scenarios")
    else:
        for n_name, keys in INFO_SCENARIO_KEYS.items():
            block = info.get(n_name)
            if not isinstance(block, dict):
                issues.append(f"누락 또는 형식 오류: information_scenarios.{n_name}")
                continue
            for key, (lo, hi) in keys.items():
                check_range(block, key, lo, hi, issues, prefix=f"information_scenarios.{n_name}.")

    return issues
