# -*- coding: utf-8 -*-
"""
고리원전 그림자 대피 — v3 설문 시뮬레이션 (260721_1)
====================================================
- 페르소나 생성 방식: 코드 폴더(generate_synthetic_population.py → 합성인구 46열) 참고
- 설문 문항: v3_survey.py 의 SURVEY_PROMPT 그대로 진행 (B~K, S0~S4, N0~N2)
- 설문 후: 파생 속성 10종(location_at_t2 … congestion_patinet)을 페르소나에 생성
- 진행 인원(N)은 터미널에서 --n 으로 지정 (기본 100)
- 실행 단위: --batch-size 명씩 배치로 끊어서 진행(기본 100), 배치마다 중간 집계 출력
- 재시작(resume): 페르소나별 JSON 저장 → 이미 완료된 응답자는 자동 건너뜀

사용 예:
    export ANTHROPIC_API_KEY=sk-ant-...
    python run_survey.py --dry-run                  # 프롬프트 미리보기(API 미호출)
    python run_survey.py --n 2                      # 2명 소규모 점검
    python run_survey.py --n 100                    # 본 실행(100명 = 1배치)
    python run_survey.py --n 2000 --batch-size 100  # 2,000명을 100명 배치 20회로
    python run_survey.py --n 100 --resume           # 중단된 실행 이어서
    python run_survey.py --n 50 --model claude-opus-4-8   # 모델 교체
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from derive_attributes import DERIVED_KEYS, derive_survey_attributes
from llm_client import LLMClient
from survey import (BASE_SURVEY_PROMPT, SCENARIO_KEYS, SCENARIO_PROMPTS,
                    VARIANT_LABELS, as_int, build_persona_prompt,
                    persona_attributes, safe_get, set_neutral_labels)
from validate import validate_response

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE_DIR = Path(__file__).parent


# ============================================================
# 표본 추출 (v3 계승: 그림자대피가능 → 촉발경로 층화)
# ============================================================

def load_person_ids(path: str | Path) -> list[str]:
    """person_id 목록 로딩. 지원 형식:
      · .txt  : 한 줄에 하나 (# 주석·빈 줄 무시)
      · .csv  : person_id 컬럼
      · 디렉터리: 응답 JSON(<person_id>.json)이 들어 있는 폴더 (예: 260729_1/output/responses/claude)
    """
    p = Path(path)
    if p.is_dir():
        ids = []
        for fp in sorted(p.glob("*.json")):
            try:
                rec = json.load(open(fp, encoding="utf-8"))
            except Exception:
                continue
            if rec.get("answers") and not rec.get("_parse_error") and "error" not in rec:
                ids.append(str(rec.get("person_id", fp.stem)))
    elif p.suffix.lower() == ".csv":
        ids = [str(v) for v in pd.read_csv(p)["person_id"].tolist()]
    else:
        ids = [
            line.strip()
            for line in p.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

    seen: set[str] = set()
    unique = [i for i in ids if not (i in seen or seen.add(i))]
    if not unique:
        raise ValueError(f"person_id 를 하나도 읽지 못했습니다: {p}")
    return unique


def select_by_person_ids(population_df: pd.DataFrame, ids: list[str]) -> pd.DataFrame:
    """지정한 person_id 만, 주어진 순서대로 추출 (표본 추출 대신 사용).
    다른 실행과 '동일한 사람들'로 설문을 재현할 때 사용한다."""
    df = population_df.copy()
    df["person_id"] = df["person_id"].astype(str)
    available = set(df["person_id"])
    missing = [i for i in ids if i not in available]
    if missing:
        raise ValueError(
            f"합성 인구에 없는 person_id {len(missing)}건: {missing[:5]}"
            f"{' ...' if len(missing) > 5 else ''}"
        )
    return df.set_index("person_id").loc[ids].reset_index()


def _largest_remainder(weights: dict[Any, float], total: int) -> dict[Any, int]:
    """비율 dict → 합이 정확히 total 이 되는 정수 할당 (최대잔여법)."""
    raw = {k: w * total for k, w in weights.items()}
    base = {k: int(v) for k, v in raw.items()}
    rest = total - sum(base.values())
    for k, _ in sorted(raw.items(), key=lambda kv: kv[1] - int(kv[1]), reverse=True):
        if rest <= 0:
            break
        base[k] += 1
        rest -= 1
    return base


def sample_population(
    population_df: pd.DataFrame,
    n_sample: int,
    seed: int = 42,
    zone_balanced: bool = True,
) -> pd.DataFrame:
    """그림자 대피 프레임에서 표본 추출.

    [260901_1 수정 2b] 권역 비례 층화 추가.
      260729_1까지는 `그림자대피_촉발경로` 5유형만 균등 층화했다. 그런데 프레임
      (대피유형=='그림자대피가능')의 권역 구성이 모집단과 다르기 때문에
      — 원전 최인접 권역 A 주민의 상당수가 의무대피대상으로 빠져나간다 —
      최종 표본에서 권역 A 가 26명(1.30%)까지 줄었다(모집단 4.67%).

      수정본은 **권역을 1차 층**으로 두고 모집단 권역 비율에 맞춰 인원을 배정한 뒤,
      각 권역 안에서 촉발경로를 가능한 한 균등하게 배분한다. 프레임이 부족한
      (권역, 촉발경로) 칸은 같은 권역의 다른 촉발경로 → 다른 권역 순으로 보충한다.

      zone_balanced=False 로 두면 260729_1과 동일한 촉발경로 단독 층화로 되돌아간다.
    """
    full = population_df.copy()
    df = full
    if "대피유형" in df.columns:
        shadow = df[df["대피유형"] == "그림자대피가능"].copy()
        if not shadow.empty:
            df = shadow

    has_zone = zone_balanced and "권역" in df.columns and "권역" in full.columns
    has_path = "그림자대피_촉발경로" in df.columns

    if not has_zone:
        # --- 260729_1 방식 (촉발경로 단독 균등 층화) ---
        if has_path:
            parts = []
            per_group = max(1, math.ceil(n_sample / max(1, df["그림자대피_촉발경로"].nunique())))
            for _, subset in df.groupby("그림자대피_촉발경로"):
                parts.append(subset.sample(min(len(subset), per_group), random_state=seed))
            sampled = pd.concat(parts).sample(frac=1, random_state=seed).head(n_sample)
        else:
            sampled = df.sample(min(len(df), n_sample), random_state=seed)
        return sampled.reset_index(drop=True)

    # --- 권역 비례 × 촉발경로 균등 이중 층화 ---
    # 목표 권역 비율은 '프레임'이 아니라 '모집단 전체'에서 잡는다.
    zone_share = full["권역"].value_counts(normalize=True).to_dict()
    zone_quota = _largest_remainder(zone_share, n_sample)

    picked: list[pd.DataFrame] = []
    taken_idx: set[Any] = set()
    shortfall = 0

    for zone in sorted(zone_quota, key=lambda z: -zone_quota[z]):
        want = zone_quota[zone]
        pool = df[df["권역"] == zone]
        if want <= 0 or pool.empty:
            shortfall += want
            continue
        if len(pool) <= want:
            picked.append(pool)
            taken_idx.update(pool.index)
            shortfall += want - len(pool)
            continue

        if has_path:
            groups = {k: v for k, v in pool.groupby("그림자대피_촉발경로")}
            per_path = _largest_remainder({k: 1 / len(groups) for k in groups}, want)
            zone_parts, deficit = [], 0
            for path, sub in groups.items():
                take = per_path[path]
                if len(sub) <= take:
                    zone_parts.append(sub)
                    deficit += take - len(sub)
                else:
                    zone_parts.append(sub.sample(take, random_state=seed))
            chosen = pd.concat(zone_parts) if zone_parts else pool.iloc[:0]
            if deficit > 0:  # 같은 권역 안에서 먼저 보충
                spare = pool.drop(index=chosen.index)
                if not spare.empty:
                    extra = spare.sample(min(len(spare), deficit), random_state=seed)
                    chosen = pd.concat([chosen, extra])
                    deficit -= len(extra)
            shortfall += deficit
        else:
            chosen = pool.sample(want, random_state=seed)

        picked.append(chosen)
        taken_idx.update(chosen.index)

    sampled = pd.concat(picked) if picked else df.iloc[:0]

    # 권역 프레임 부족으로 못 채운 인원은 남은 프레임 전체에서 비례 보충
    if shortfall > 0:
        spare = df.drop(index=list(taken_idx), errors="ignore")
        if not spare.empty:
            sampled = pd.concat([sampled, spare.sample(min(len(spare), shortfall), random_state=seed)])

    sampled = sampled.sample(frac=1, random_state=seed).head(n_sample)
    return sampled.reset_index(drop=True)


# ============================================================
# 결과 평탄화
# ============================================================

def flatten_dict(d: dict[str, Any], parent_key: str = "", sep: str = "_") -> dict[str, Any]:
    items: dict[str, Any] = {}
    for key, value in d.items():
        if key.startswith("_"):
            continue
        new_key = f"{parent_key}{sep}{key}" if parent_key else key
        if isinstance(value, dict):
            items.update(flatten_dict(value, new_key, sep=sep))
        elif isinstance(value, list):
            items[new_key] = ",".join(str(x) for x in value)
        else:
            items[new_key] = value
    return items


# ============================================================
# 저장 유틸 (resume 지원)
# ============================================================

def save_json(obj: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, default=str)


def load_completed_ids(response_dir: Path) -> set[str]:
    done: set[str] = set()
    if not response_dir.exists():
        return done
    for fp in response_dir.glob("*.json"):
        try:
            rec = json.load(open(fp, encoding="utf-8"))
        except Exception:
            continue
        if rec.get("answers") and not rec.get("_parse_error") and "error" not in rec:
            done.add(str(rec.get("person_id", fp.stem)))
    return done


def persona_summary(row: pd.Series) -> dict[str, Any]:
    return {
        "나이": safe_get(row, "나이"),
        "성별": safe_get(row, "성별"),
        "구군": safe_get(row, "구군"),
        "거리": safe_get(row, "원전거리_km"),
        "대피유형": safe_get(row, "대피유형", "정보 없음"),
        "촉발경로": safe_get(row, "그림자대피_촉발경로", "정보 없음"),
        "P_t0": safe_get(row, "P_t0_초기대피성향", "정보 없음"),
    }


# ============================================================
# 배치 실행
# ============================================================

def scenario_order_for(person_id: str, seed: int) -> list[str]:
    """[260901_1 수정 4] 응답자별 S0~S4 제시 순서를 무작위화한다.

    (seed, person_id) 로만 결정되므로 --resume 이나 재실행에서도 같은 순서가 재현된다.
    """
    order = list(SCENARIO_KEYS)
    random.Random(f"{seed}:{person_id}").shuffle(order)
    return order


def _merge_meta(metas: list[dict[str, Any]]) -> dict[str, Any]:
    """조건별 호출 메타를 하나로 합산."""
    if not metas:
        return {}
    merged = {k: metas[0].get(k) for k in ("provider", "model")}
    for key in ("tokens_in", "tokens_out", "cache_read", "cache_write", "retries"):
        merged[key] = sum(int(m.get(key) or 0) for m in metas)
    merged["latency_sec"] = round(sum(float(m.get("latency_sec") or 0) for m in metas), 2)
    merged["n_calls"] = len(metas)
    return merged


def _run_split_scenarios(
    client: LLMClient,
    persona_text: str,
    person_id: str,
    temperature: float,
    max_tokens: int,
    seed: int,
) -> tuple[dict[str, Any], list[str], list[dict[str, Any]], list[str]]:
    """베이스 1회 + S0~S4 각 1회 = 총 6회 호출. 조건 순서는 응답자별 무작위.

    각 조건은 별도의 API 호출(= 별도 대화)이므로 모델이 다른 조건의 응답을
    물리적으로 볼 수 없다.
    """
    metas: list[dict[str, Any]] = []
    errors: list[str] = []

    base = client.generate(persona_text, temperature=temperature,
                           max_tokens=max_tokens, survey_prompt=BASE_SURVEY_PROMPT)
    metas.append(base.get("_meta", {}))
    if "error" in base:
        errors.append(f"base: {base['error']}")
    elif base.get("_parse_error"):
        errors.append("base: parse_error")

    order = scenario_order_for(person_id, seed)
    scenarios: dict[str, Any] = {}
    for cond in order:
        r = client.generate(persona_text, temperature=temperature,
                            max_tokens=max_tokens, survey_prompt=SCENARIO_PROMPTS[cond])
        metas.append(r.get("_meta", {}))
        if "error" in r:
            errors.append(f"{cond}: {r['error']}")
        elif r.get("_parse_error"):
            errors.append(f"{cond}: parse_error")
        scenarios[cond] = {k: v for k, v in r.items() if not k.startswith("_")}

    merged = {k: v for k, v in base.items() if not k.startswith("_")}
    # 저장 순서는 항상 S0~S4 로 정규화(분석 편의). 실제 제시 순서는 _scenario_order 에 남긴다.
    merged["official_scenarios"] = {c: scenarios.get(c, {}) for c in SCENARIO_KEYS}
    return merged, order, metas, errors


def _process_person(
    client: LLMClient,
    provider_name: str,
    person_id: str,
    row: pd.Series,
    out_path: Path,
    temperature: float,
    max_tokens: int,
    split_scenarios: bool = True,
    seed: int = 42,
    variant: str = "B",
    attrs: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """페르소나 1명 처리 (스레드 워커). API 호출 → 검증 → 파생 → 저장 후 record 반환."""
    # [260910_AB] 변형별 속성 화이트리스트로 페르소나를 만든다.
    persona_text = build_persona_prompt(row, variant=variant, attrs=attrs)
    scenario_order: list[str] | None = None
    split_errors: list[str] = []

    if split_scenarios:
        result, scenario_order, metas, split_errors = _run_split_scenarios(
            client, persona_text, person_id, temperature, max_tokens, seed
        )
        result["_meta"] = _merge_meta(metas)
        if split_errors:
            result["error"] = "; ".join(split_errors)
    else:
        result = client.generate(persona_text, temperature=temperature, max_tokens=max_tokens)

    issues = validate_response(result)

    answers = {k: v for k, v in result.items() if not k.startswith("_")}
    derived = derive_survey_attributes(answers, row)

    record: dict[str, Any] = {
        "person_id": person_id,
        "provider": provider_name,
        # [260910_AB] 어느 변형으로 만든 응답인지 레코드 자체에 남긴다.
        #   폴더가 섞이거나 --extra-attrs 로 화이트리스트를 손댔을 때 사후 판별용.
        "_variant": variant,
        "_persona_attrs": list(attrs) if attrs is not None else list(persona_attributes(variant)),
        "_meta": result.get("_meta", {}),
        "_persona": persona_summary(row),
        "_scenario_order": scenario_order,
        "_issues": issues,
        "derived_attributes": derived,
    }
    if "error" in result:
        record["error"] = result["error"]
        # [260901_1] 분리 호출은 6회 중 일부만 실패할 수 있다. 성공한 응답은 버리지 않는다.
        if split_scenarios and answers:
            record["answers"] = answers
            record["_partial"] = True
    elif result.get("_parse_error"):
        record["_parse_error"] = True
        record["_raw"] = result.get("_raw", "")
    else:
        record["answers"] = answers

    save_json(record, out_path)
    return record


def run_survey_batch(
    population_df: pd.DataFrame,
    providers: list[str],
    n_sample: int,
    temperature: float,
    max_tokens: int,
    seed: int,
    output_dir: Path,
    resume: bool,
    concurrency: int = 8,
    batch_size: int = 100,
    ids_file: str | None = None,
    split_scenarios: bool = True,
    zone_balanced: bool = True,
    variant: str = "B",
    attrs: tuple[str, ...] | None = None,
) -> None:
    attrs = tuple(attrs) if attrs is not None else persona_attributes(variant)
    if ids_file:
        ids = load_person_ids(ids_file)
        sample = select_by_person_ids(population_df, ids)
        sample_desc = f"지정 ID 목록 {len(sample)}명 ({ids_file})"
    else:
        sample = sample_population(population_df, n_sample=n_sample, seed=seed,
                                   zone_balanced=zone_balanced)
        strat = "권역비례×촉발경로" if zone_balanced else "촉발경로"
        sample_desc = f"{strat} 층화 추출 {len(sample)}명 (seed={seed})"
    clients = {p: LLMClient(p) for p in providers}

    print(f"\n{'=' * 70}")
    print("v3 설문 시뮬레이션 — A/B 페르소나 속성 비교 (260910_AB) 시작")
    print(f"  변형: {variant} — {VARIANT_LABELS.get(variant, variant)}")
    print(f"  부여 속성: {len(attrs)}종")
    default_attrs = persona_attributes(variant)
    if tuple(attrs) != tuple(default_attrs):
        print(f"  ⚠️ 화이트리스트 수동 변경됨 (기본 {len(default_attrs)}종) — A/B 짝이 깨질 수 있음")
    print(f"  표본: {sample_desc}")
    print(f"  대상: {len(sample)}명   LLM: {', '.join(providers)}")
    print(f"  모델: {', '.join(f'{p}={c.model}' for p, c in clients.items())}")
    calls_each = (1 + len(SCENARIO_KEYS)) if split_scenarios else 1
    mode = f"조건별 분리 호출 (1인당 {calls_each}회: 베이스 1 + S0~S4 {len(SCENARIO_KEYS)})" if split_scenarios \
        else "통합 호출 (1인당 1회, 260729_1/2 방식)"
    print(f"  호출 방식: {mode}")
    print(f"  총 API 호출(예정): {len(sample) * len(providers) * calls_each}   resume={resume}   동시성={concurrency}")
    print(f"  배치 단위: {batch_size}명   (배치가 끝날 때마다 중간 집계를 출력)")
    print(f"{'=' * 70}\n")

    all_results: list[dict[str, Any]] = []
    print_lock = threading.Lock()

    for provider_name, client in clients.items():
        resp_dir = output_dir / "responses" / provider_name
        completed = load_completed_ids(resp_dir) if resume else set()
        if resume and completed:
            print(f"[{provider_name}] 이미 완료 {len(completed)}명 → 건너뜀\n")

        # resume 완료분은 저장본에서 즉시 로드, 나머지는 병렬 처리 대상으로 수집
        to_process: list[tuple[str, pd.Series, Path]] = []
        for idx, row in sample.iterrows():
            person_id = str(safe_get(row, "person_id", idx))
            out_path = resp_dir / f"{person_id}.json"
            if resume and person_id in completed:
                try:
                    all_results.append(json.load(open(out_path, encoding="utf-8")))
                    continue
                except Exception:
                    pass
            to_process.append((person_id, row, out_path))

        total = len(to_process)
        done = 0
        # batch_size 명씩 끊어서 배치 단위로 실행한다.
        # 배치 안에서는 concurrency 개 스레드로 병렬 호출하고, 배치가 끝나야 다음 배치로 넘어간다.
        batches = [to_process[i : i + batch_size] for i in range(0, total, batch_size)]
        n_batches = len(batches)

        for b_idx, batch in enumerate(batches, start=1):
            batch_start = time.time()
            batch_ok = 0
            batch_issue = 0
            print(f"\n--- [{provider_name}] 배치 {b_idx}/{n_batches} 시작 ({len(batch)}명) ---")

            with ThreadPoolExecutor(max_workers=concurrency) as executor:
                future_to_pid = {
                    executor.submit(
                        _process_person, client, provider_name, pid, row, out_path,
                        temperature, max_tokens, split_scenarios, seed, variant, attrs,
                    ): pid
                    for pid, row, out_path in batch
                }
                for future in as_completed(future_to_pid):
                    pid = future_to_pid[future]
                    try:
                        record = future.result()
                    except Exception as e:  # noqa: BLE001 — 워커 예외를 결과로 기록해 진행 지속
                        record = {
                            "person_id": pid,
                            "provider": provider_name,
                            "error": f"worker exception: {e}",
                            "_meta": {},
                            "_issues": [],
                            "derived_attributes": {},
                        }
                    issues = record.get("_issues", [])
                    meta = record.get("_meta", {})
                    with print_lock:
                        all_results.append(record)
                        done += 1
                        if issues:
                            batch_issue += 1
                        else:
                            batch_ok += 1
                        status = "OK" if not issues else f"ISSUES:{len(issues)}"
                        print(f"[{provider_name}][배치 {b_idx}/{n_batches}][{done}/{total}] {pid} ... "
                              f"{status} ({meta.get('latency_sec', '?')}s)")
                        if issues:
                            print("   - " + "; ".join(issues[:5]) + (" ..." if len(issues) > 5 else ""))

            elapsed = round(time.time() - batch_start, 1)
            print(f"--- [{provider_name}] 배치 {b_idx}/{n_batches} 완료: "
                  f"통과 {batch_ok}건 / 이슈 {batch_issue}건 / {elapsed}초 "
                  f"(누적 {done}/{total}) ---")

    _save_combined(all_results, providers, output_dir)


def _save_combined(all_results: list[dict[str, Any]], providers: list[str], output_dir: Path) -> None:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir.mkdir(parents=True, exist_ok=True)

    json_path = output_dir / f"v3_survey_results_{timestamp}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2, default=str)

    rows: list[dict[str, Any]] = []
    derived_rows: list[dict[str, Any]] = []
    for r in all_results:
        base = {
            "person_id": r.get("person_id"),
            "provider": r.get("provider"),
            "issues": len(r.get("_issues", [])),
            "issue_text": " | ".join(r.get("_issues", [])),
        }
        base.update({f"persona_{k}": v for k, v in r.get("_persona", {}).items()})

        # 응답데이터 시트 (설문 응답 평탄화 + 파생 속성)
        flat = dict(base)
        if r.get("answers"):
            flat.update(flatten_dict(r["answers"]))
        flat.update(r.get("derived_attributes", {}))
        rows.append(flat)

        # 파생속성 전용 시트
        d = dict(base)
        d.update({k: r.get("derived_attributes", {}).get(k) for k in DERIVED_KEYS})
        derived_rows.append(d)

    summary_df = pd.DataFrame(rows)
    derived_df = pd.DataFrame(derived_rows)
    excel_path = output_dir / f"v3_survey_results_{timestamp}.xlsx"
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        summary_df.to_excel(writer, sheet_name="응답데이터", index=False)
        derived_df.to_excel(writer, sheet_name="파생속성", index=False)
        numeric_cols = summary_df.select_dtypes(include="number").columns.tolist()
        response_cols = [c for c in numeric_cols if c != "issues" and not c.startswith("persona_")]
        if response_cols and "provider" in summary_df.columns:
            summary_df.groupby("provider")[response_cols].mean().round(3).to_excel(writer, sheet_name="LLM별_평균")

    n_ok = sum(1 for r in all_results if not r.get("_issues"))
    print(f"\n{'=' * 70}")
    print("결과 저장 완료")
    print(f"  JSON : {json_path}")
    print(f"  Excel: {excel_path}")
    print(f"  총 응답: {len(all_results)}건  |  검증 통과: {n_ok}건  |  이슈: {len(all_results) - n_ok}건")
    print(f"{'=' * 70}")


# ============================================================
# dry-run: 프롬프트 미리보기
# ============================================================

def dry_run(population_df: pd.DataFrame, n_sample: int, seed: int, ids_file: str | None = None,
            zone_balanced: bool = True, split_scenarios: bool = True,
            variant: str = "B", attrs: tuple[str, ...] | None = None) -> None:
    from survey import (BASE_SURVEY_PROMPT, SCENARIO_PROMPTS, SURVEY_PROMPT,
                        SYSTEM_PROMPT)

    if ids_file:
        ids = load_person_ids(ids_file)
        sample = select_by_person_ids(population_df, ids)
        print(f"[표본] 지정 ID 목록 {len(sample)}명 ({ids_file}) — 앞 3명: {ids[:3]}")
    else:
        sample = sample_population(population_df, n_sample=max(1, n_sample), seed=seed,
                                   zone_balanced=zone_balanced)
    row = sample.iloc[0]
    print("=" * 70, "\n[SYSTEM_PROMPT — A/B 공통]\n", SYSTEM_PROMPT, "\n")

    # [260910_AB] A/B 페르소나를 나란히 찍어 '차이가 심리 섹션 하나뿐'임을 눈으로 확인한다.
    persona_a = build_persona_prompt(row, variant="A")
    persona_b = build_persona_prompt(row, variant="B")
    print("=" * 70, f"\n[PERSONA A — {len(persona_attributes('A'))}속성] 예시 1명\n", persona_a)
    print("=" * 70, f"\n[PERSONA B — {len(persona_attributes('B'))}속성] 예시 1명\n", persona_b)

    a_lines, b_lines = persona_a.splitlines(), persona_b.splitlines()
    only_a = [l for l in a_lines if l not in b_lines]
    only_b = [l for l in b_lines if l not in a_lines]
    print("=" * 70)
    print(f"[A/B 차이] A에만 {len(only_a)}줄 · B에만 {len(only_b)}줄")
    for l in only_a:
        print("   A> " + l)
    for l in only_b:
        print("   B> " + l)
    if only_b:
        print("   ⚠️ B에만 있는 줄이 있으면 단일 요인 조작이 아니다 — 화이트리스트를 확인할 것")
    print(f"[페르소나 길이] A {len(persona_a)}자 · B {len(persona_b)}자")

    print("=" * 70, f"\n[이번 실행 변형: {variant}]\n",
          build_persona_prompt(row, variant=variant, attrs=attrs))
    if split_scenarios:
        pid0 = str(row.get("person_id", "P00001"))
        order = scenario_order_for(pid0, seed)
        print("=" * 70, f"\n[호출 구조] 분리 호출 — 1인당 6회 (베이스 1 + S0~S4 각 1)")
        print(f"  · 베이스 설문 {len(BASE_SURVEY_PROMPT)}자")
        for c in ("S0", "S1", "S2", "S3", "S4"):
            print(f"  · {c} {len(SCENARIO_PROMPTS[c])}자")
        print(f"  · 제시 순서 예시({pid0}): {' → '.join(order)}")
        print("=" * 70, f"\n[BASE_SURVEY_PROMPT 앞 400자]\n", BASE_SURVEY_PROMPT[:400], "...")
        print("=" * 70, f"\n[S2 조건 프롬프트 전문]\n", SCENARIO_PROMPTS["S2"])
    else:
        print("=" * 70, f"\n[호출 구조] 통합 호출 — 1인당 1회 (260729_1/2 방식)")
        print("=" * 70, f"\n[SURVEY_PROMPT] (총 {len(SURVEY_PROMPT)}자, 앞 400자)\n", SURVEY_PROMPT[:400], "...")
    print("=" * 70, "\n[표본 요약]")
    if "그림자대피_촉발경로" in sample.columns:
        print(sample["그림자대피_촉발경로"].value_counts().to_dict())
    if "권역" in sample.columns:
        share = (sample["권역"].value_counts(normalize=True) * 100).round(2).sort_index()
        pop = (population_df["권역"].value_counts(normalize=True) * 100).round(2).sort_index()
        print("권역 표본% / 모집단%:", {z: f"{share.get(z, 0)} / {pop.get(z, 0)}" for z in pop.index})


# ============================================================
# 메인
# ============================================================

def main() -> None:
    parser = argparse.ArgumentParser(
        description="고리원전 그림자 대피 v3 설문 — A/B 페르소나 속성 비교 (260910_AB)")
    parser.add_argument("--variant", choices=["A", "B"], default="B",
                        help="페르소나 속성 변형. A=28종(심리·정보 성향 부여) / B=19종(제거). "
                             "출력 폴더는 기본적으로 output/<variant> 로 분리된다")
    parser.add_argument("--extra-attrs", nargs="*", default=[],
                        help="화이트리스트에 추가할 합성인구 열 (실험용 탈출구). "
                             "예: 260729_1 A안 구성 재현 → --extra-attrs 시도 구군 연령대")
    parser.add_argument("--drop-attrs", nargs="*", default=[],
                        help="화이트리스트에서 뺄 합성인구 열 (실험용 탈출구). "
                             "예: --drop-attrs 권역 대피구역 취약가구원")
    parser.add_argument("--neutral-labels", action="store_true",
                        help="해석 유도 문구 중립화(대피구역 '그림자' 설명, 학령기 자녀 문구). "
                             "기본 OFF — 260901_1 실행과 프롬프트를 동일하게 유지하기 위함. "
                             "켤 경우 A·B 양쪽에 동시에 켜야 짝이 유지된다")
    parser.add_argument("--input", default=str(BASE_DIR / "data" / "synthetic_population_30km.xlsx"),
                        help="합성 인구 Excel 파일")
    parser.add_argument("--sheet", default="합성인구", help="합성 인구 시트명")
    parser.add_argument("--providers", nargs="+", default=["claude"],
                        choices=["claude", "gpt", "gemini"], help="사용할 LLM 제공자")
    parser.add_argument("--n", type=int, default=100, help="진행 인원 수 (터미널에서 지정, 기본 100)")
    parser.add_argument("--ids-file", default=None,
                        help="설문 대상 person_id 목록 (txt/csv 또는 응답 JSON 폴더). "
                             "지정 시 층화 추출 대신 이 목록으로 진행 → 다른 실행과 동일 표본 재현용. --n/--seed 무시")
    parser.add_argument("--model", default=None, help="모델 ID 교체 (미지정 시 제공자 기본값)")
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--max-tokens", type=int, default=8000, help="응답 최대 토큰 수")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--concurrency", type=int, default=8,
                        help="동시 API 호출 수 (스레드 병렬화, 기본 8). rate limit 발생 시 낮추세요")
    parser.add_argument("--batch-size", type=int, default=100,
                        help="한 배치에 처리할 인원 수 (기본 100). 배치가 끝날 때마다 중간 집계 출력")
    parser.add_argument("--output-dir", default=None,
                        help="기본값: output/<variant> (A안과 B안 결과가 섞이지 않도록 분리)")
    parser.add_argument("--resume", action="store_true", help="이미 완료된 응답자는 건너뜀")
    parser.add_argument("--dry-run", action="store_true", help="프롬프트만 미리보기 (API 미호출)")
    parser.add_argument("--no-split-scenarios", dest="split_scenarios", action="store_false",
                        help="S0~S4 를 한 번의 호출로 묶어서 진행 (260729_1/2 방식). "
                             "기본값은 조건별 분리 호출 + 순서 무작위화")
    parser.set_defaults(split_scenarios=True)
    parser.add_argument("--no-zone-balanced", dest="zone_balanced", action="store_false",
                        help="권역 비례 층화를 끄고 촉발경로 단독 층화로 추출 (260729_1 방식)")
    parser.set_defaults(zone_balanced=True)
    args = parser.parse_args()

    # [260910_AB] 변형 → 속성 화이트리스트 · 출력 폴더 · 문구 모드 확정
    attrs = persona_attributes(args.variant, extra=args.extra_attrs, drop=args.drop_attrs)
    set_neutral_labels(args.neutral_labels)
    output_dir = Path(args.output_dir) if args.output_dir else BASE_DIR / "output" / args.variant

    print(f"합성 인구 로딩: {args.input}")
    pop_df = pd.read_excel(args.input, sheet_name=args.sheet)
    print(f"  로딩 완료: {len(pop_df)}명, {len(pop_df.columns)}개 변수\n")

    if args.dry_run:
        dry_run(pop_df, args.n, args.seed, ids_file=args.ids_file,
                zone_balanced=args.zone_balanced, split_scenarios=args.split_scenarios,
                variant=args.variant, attrs=attrs)
        return

    # --model 은 모든 제공자에 적용 (제공자별 개별 지정이 필요하면 코드 확장)
    if args.model:
        import llm_client
        for p in args.providers:
            llm_client.DEFAULT_MODELS[p] = args.model

    run_survey_batch(
        pop_df,
        providers=args.providers,
        n_sample=args.n,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        seed=args.seed,
        output_dir=output_dir,
        resume=args.resume,
        concurrency=args.concurrency,
        batch_size=args.batch_size,
        ids_file=args.ids_file,
        split_scenarios=args.split_scenarios,
        zone_balanced=args.zone_balanced,
        variant=args.variant,
        attrs=attrs,
    )


if __name__ == "__main__":
    main()
