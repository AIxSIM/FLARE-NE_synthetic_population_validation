# 260901_1 — 고리원전 그림자 대피 설문 시뮬레이션 (검증 수정본)

**상태: 실행 완료 (2026-09-01).** 2,000명 × 1인 6회 = **12,000 API 호출**, 완료율 100%,
최종 검증 이슈 0건. 상세 결과는 [REPORT_260901.md](REPORT_260901.md), 수정 근거는
[CHANGES.md](CHANGES.md).

260729_2(B안 — 심리 성향 미부여, 페르소나 19속성) 코드를 기반으로, 외부 검증팀의
재실행 요청 5건을 6건의 코드 수정으로 반영해 한 번 더 돌린 실행 폴더다.

---

## 1. 검증팀 요청 ↔ 수정 대조

| 요청 | 수정 # | 파일 | 결과 |
|---|---|---|---|
| ① 미성년 자녀 표집에 연령 조건 | 1 | `generate_synthetic_population.py` | 고정 0.28 → 연령대 조건부(40대 정점 0.58) |
| ② 최근접 권역(A) 표집 교정 | 2a, 2b | `generate_synthetic_population.py`, `run_survey.py` | 표본 권역 A **26명(1.30%) → 93명(4.65%)**, 모집단 4.67% |
| ③ S0~S4 별도 호출 + 순서 무작위 | 6 | `survey.py`, `llm_client.py`, `run_survey.py`, `evaluate.py` | 1인 6회 분리 호출, 순서 ρ = −0.005 (p=0.62) |
| ④ '공직' 문구 중립화 | 5 | `survey.py` | "재난 대응 절차에 익숙" → "직업 분류: 공직" |
| ⑤ 새 인구로 통계청 대조 재실행 | 3, 4 | `data/*.xlsx`, `compare_stats.py` | 합성인구 재생성 + 3층 대조 (층1 29/29 OK) |

## 2. 260729_1/2와 달라진 점

| 항목 | 260729_1/2 | 260901_1 |
|---|---|---|
| 미성년 자녀 표집 | 연령 무관 고정 0.28 | 연령대 조건부 (40대 정점 0.58) |
| 기장군 거리 분포 | `Tri(3, 8, 16)` | `Tri(3, 14, 24)` |
| 표본 층화 | 촉발경로 5유형만 | **권역 비례 × 촉발경로 이중 층화** |
| 표본 권역 A | 26명 (1.30%) | 93명 (4.65%) |
| 공직 페르소나 | "재난 대응 절차에 익숙합니다" | "직업 분류: 공직" (사실만) |
| S0~S4 호출 | 1회 통합, 순서 S0→S4 고정 | **조건별 6회 분리, 순서 무작위** |
| 페르소나 속성 | 19종 (B안) | 19종 (동일) |

## 3. 파일 구성

```
260901_1/
├─ generate_synthetic_population.py   # 합성인구 생성기 (수정 1, 2a)       [실행함]
├─ compare_stats.py                   # 통계청 3층 대조 (신규)             [실행함]
├─ run_survey.py                      # 오케스트레이터 (수정 2b, 6)        [실행함]
│   ├─ survey.py                      #   프롬프트·페르소나 빌더 (수정 5, 6)
│   ├─ llm_client.py                  #   LLM 클라이언트·캐싱·재시도 (수정 6)
│   ├─ validate.py                    #   응답 검증 147값
│   └─ derive_attributes.py           #   파생 속성 10종 (결정론적)
├─ evaluate.py                        # 품질 평가 4층위 (수정 6: 순서효과)  [실행함]
├─ run_full.sh                        # 본 실행 래퍼
├─ compare_runs.py                    # 실행 간 비교 (A안 vs B안)          [미실행 — 260910_AB에서 수행]
├─ export_person_ids.py               # 표본 ID 내보내기                   [미실행]
├─ data/
│   ├─ synthetic_population_30km.xlsx # 재생성 합성인구 10,500명 × 46속성
│   └─ reference_marginals.csv        # 통계청 대조 기준표 (출처 열 공란)
└─ output/                            # 산출물 (§5)
```

## 4. 실행한 파일과 순서 (실측 타임라인, 2026-09-01)

| 시각 | 실행 | 산출물 |
|---|---|---|
| 13:24:28 | `python generate_synthetic_population.py` | `data/synthetic_population_30km.xlsx` (10,500명 × 46속성) |
| 13:31:33 | `data/reference_marginals.csv` 작성 (층2 기준표, 모델 가정값) | — |
| 13:32:04 | `python compare_stats.py` | `output/stats_check_20260901_133204.xlsx` |
| 13:32:27 | `compare_stats.py` 보완 후 재실행 | `output/stats_check_20260901_133227.xlsx` ← **최종본** |
| 13:38:51 ~ 15:21:28 | `./run_full.sh` → `python -u run_survey.py --n 2000 --batch-size 100 --concurrency 8 --resume` (백그라운드, 100명 × 20배치) | `output/run_n2000.log`, `output/responses/claude/*.json` 2,000건 |
| 15:22:05 | 동일 명령 `--resume` 재호출 — P09703의 S0 `parse_error` 1건 복구 | `output/responses/claude/P09703.json` 갱신 |
| 15:22:24 | 통합 저장 (재집계) | `output/v3_survey_results_20260901_152224.{json,xlsx}` ← **최종본** |
| 15:22:39 | `python evaluate.py` | `output/evaluation_report_20260901_152239.xlsx` |

> 로그 말미의 `...152122.{json,xlsx}` 는 1차 저장본(이슈 1건 상태)이며, 복구 후
> 재집계한 `152224` 본으로 대체되었다. 분석에는 `152224` 본을 쓴다.

**실행 자원** — 소요 1시간 43분, 12,000 호출, 재시도 0, 캐시 적중 100%.
토큰 실측 입력 3,968,472 / 출력 2,930,705 / 캐시 읽기 37,763,907 / 캐시 쓰기 74,093.
(Sonnet 단가 가정 시 약 $67 수준 — 단가는 가정값이므로 정산 기준 아님)

## 5. 산출물

| 파일 | 내용 |
|---|---|
| `output/v3_survey_results_20260901_152224.json` / `.xlsx` | 최종 통합 응답 2,000건 (`answers` 147값 + `derived_attributes` 10종 + `_scenario_order` + `_meta`) |
| `output/responses/claude/P*.json` (2,000) | 개인별 응답 — `--resume` 단위 |
| `output/evaluation_report_20260901_152239.xlsx` | 품질 평가 4층위 11시트 |
| `output/stats_check_20260901_133227.xlsx` | 통계청 대조 3층 (층1 29항목 / 층2 33항목 / 층3 5항목) |
| `output/run_n2000.log` | 본 실행 로그 (배치별 중간 집계) |

## 6. 결과 요약

| 층위 | 지표 | 값 | 기준 | 판정 |
|---|---|---|---|---|
| ① 무결성 | 완료율 / 검증통과율 / 이슈율 | 100% / 100% / 0% | ≥99% / ≤2% | **통과** |
| ② 사람다움 | 응답자별 SD 평균 / 직선응답 비율 | 0.914 / 0.0% | ≤5% | **통과** |
| ③ 페르소나 충실도 | 기대방향 OK 비율 | 7/8 (87.5%) | ≥60% | **통과** |
| ④ 조건 효과 | S1<S0, S2<S0, N0<N1<N2 | 전부 성립 (η²=0.45) | — | **통과** |
| ④ 조건 독립성 | 순서–F6 Spearman | **−0.005 (p=0.62)** | ≈0 | **통과** (260729_2: −0.137, p<0.001) |

세부·해석은 [REPORT_260901.md](REPORT_260901.md).

## 7. 호출 구조

1인당 **6회** 호출이다.

| 호출 | 내용 |
|---|---|
| 1 | 베이스 설문 — Part 1~3, t0/t1(F1~F5), N0~N2, t3(F15~F17), Part 5, Part 6 |
| 2~6 | S0~S4 각 1회 — t0/t1 상황 요약 + 해당 조건 비네트 + 조건 전용 3문항 + 공통 F6~F14 |

호출 2~6의 순서는 `scenario_order_for(person_id, seed)` 로 응답자마다 무작위이며
레코드의 `_scenario_order` 에 기록된다(실측 120개 순열 전부 출현, 첫 조건 373~423회).
저장은 항상 `official_scenarios.S0~S4` 로 정규화하므로 `validate.py`·`derive_attributes.py`·
`compare_runs.py` 를 260729_1/2 저장본과 공용으로 쓸 수 있다.

## 8. 재현 방법

```bash
export ANTHROPIC_API_KEY=sk-ant-...

# 0) 합성인구 재생성 (seed=42 — 현재 data/ 와 동일 결과)
python generate_synthetic_population.py

# 1) 통계청 대조
python compare_stats.py

# 2) 프롬프트·표본 미리보기 (API 미호출)
python run_survey.py --dry-run --n 2000

# 3) 소규모 점검
python run_survey.py --n 3 --batch-size 3 --concurrency 3 --output-dir output/smoke

# 4) 본 실행 — 백그라운드 (세션 종료와 무관하게 유지)
pgrep -af "python .*run_survey.py" || \
  setsid nohup ./run_full.sh > output/run_n2000.log 2>&1 < /dev/null &
tail -f output/run_n2000.log

# 5) 품질 평가
python evaluate.py
```

### 주요 옵션 (260729_2에서 추가된 것)

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--no-split-scenarios` | off | S0~S4를 1회 호출로 묶음 (260729_1/2 방식) |
| `--no-zone-balanced` | off | 권역 비례 층화 해제, 촉발경로 단독 층화 (260729_1 방식) |

두 플래그를 함께 주면 260729_2와 동일한 실행이 된다(합성인구는 다름).

**재현 범위** — 합성인구·표본·조건 제시 순서는 시드로 완전히 재현되지만,
temperature 0.7이므로 응답 자체는 재현되지 않는다.

## 9. 확인이 필요한 가정 (미해결)

[CHANGES.md](CHANGES.md) 에 ⚠️ 로 표시한 3건이다. **수정은 적용했으나 출처 미확정** 상태다.

1. `minor_child_prob_by_age` — 통계청 인구주택총조사 원표로 확정 필요 (현재 잠정값)
2. 기장군 `Tri(3, 14, 24)` — 읍면별 인구·원전 거리로 확정 필요
3. `data/reference_marginals.csv` 의 `출처` 열 공란 → 통계청 대조 **층2 33항목 전부 '미검증'**

그리고 공직 문구 외 해석 유도 문구 2건은 이번 범위에서 손대지 않았다
(`EVAC_ZONE_LABELS["그림자"]`, 학령기 자녀 문장 — CHANGES.md §5).

## 10. 후속 실행

이 실행 이후 [../260910_AB/](../260910_AB/) 에서 같은 수정본 기준으로 A안(심리 부여)과
B안을 각 2,000명씩 돌려 비교했다 — `REPORT_260910_AB.md`,
`output/comparison_B901_vs_B910.xlsx` (본 실행과 B안 재현성 대조).
