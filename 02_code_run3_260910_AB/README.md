# 260910_AB — A안 · B안 페르소나 속성 비교 (재실행용)

**상태: 코드만 준비됨. 본 실행은 아직 하지 않았다.**

## 무엇을 하는 폴더인가

같은 2,000명에게 **페르소나 속성만 달리해** 같은 설문을 두 번 돌린다.

| 변형 | 부여 속성 | 내용 |
|---|---|---|
| **A** | 28종 | B의 19종 + 심리·정보·경험 축 9종 |
| **B** | 19종 | 거주·인구통계·가구 구성·지식·직역 (260901_1 과 동일) |

인구·표본·모델·온도·설문 문항·호출 방식·검증·파생·평가가 전부 같고,
**시스템 프롬프트까지 동일**하므로 응답 차이는 심리·정보 축 9종의 유무 하나에 귀속된다.

답하려는 질문: **심리 변수를 프롬프트에 주는 것이 페르소나 충실도인가, 단순 받아쓰기인가.**

## 왜 다시 돌리는가

260901_1 에서 합성인구 생성기를 고치면서(미성년 자녀 연령 조건, 기장군 거리 재보정)
난수 스트림이 밀려 **표본이 통째로 바뀌었다.** 260729_1(A) 과 260901_1(B) 의 공통 인물은
2,000명 중 0명이다(person_id 가 겹치는 390명조차 나이 일치율 2.3%).
짝지은 비교의 대조군이 사라졌으므로, 수정된 인구 위에서 A/B 를 새로 맞춰 돌린다.

동시에, 그동안 분리되지 않던 교란 — 속성 축소와 지시문 변경이 함께 들어간 문제 — 도
시스템 프롬프트를 통일해 제거했다. 자세한 내용은 [CHANGES.md](CHANGES.md).

## 260901_1 과의 관계

| | 260901_1 | 260910_AB |
|---|---|---|
| 용도 | **검증 측 제출용 B안 데이터** (2,000명 완료) | A/B 짝 비교 (미실행) |
| 합성인구 | 재생성본 | **동일 파일 복사** (md5 일치) |
| 표본 | 권역비례×촉발경로 2,000명 | 같은 방식으로 다시 뽑아 파일로 고정 |
| 페르소나 텍스트 | B | **B와 완전 동일** (300명 대조 확인) |
| 시스템 프롬프트 | B 전용 문구 | **A/B 공통 통일 문구** ← 유일한 차이 |

→ 260901_1 은 그대로 두고 제출한다. 이 폴더의 A/B 는 자기들끼리 비교한다.

## 실행 순서

```bash
export ANTHROPIC_API_KEY=sk-ant-...

# 0) 프롬프트 미리보기 (API 미호출) — A/B 차이가 심리 섹션뿐인지 눈으로 확인
python run_survey.py --dry-run --ids-file data/sample_ids_2000.txt

# 1) A/B 공통 표본 고정  (이미 생성되어 있음: data/sample_ids_2000.txt)
python make_sample.py

# 2) 소규모 점검 (각 2명)
python run_survey.py --variant A --n 2
python run_survey.py --variant B --n 2

# 3) 본 실행 — 각각 약 1.7시간 (1인당 6회 호출 × 2,000명)
./run_A.sh    # → output/A/
./run_B.sh    # → output/B/

# 4) 개별 평가
python evaluate.py --results-dir output/A
python evaluate.py --results-dir output/B

# 5) A/B 비교
python compare_runs.py            # 기본값이 output/A ↔ output/B

# 6) 합성인구 통계청 대조 (인구는 260901_1 과 동일하므로 결과도 동일)
python compare_stats.py
```

> ⚠️ 두 실행은 **순차로** 돌릴 것. 동시에 돌리면 rate limit 에 걸려
> 한쪽만 재시도가 늘어나고, 그만큼 실행 조건이 달라진다.

## 주요 옵션

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--variant` | `B` | `A`(28속성) / `B`(19속성). 출력 폴더가 `output/<variant>` 로 분리됨 |
| `--ids-file` | 없음 | A/B 공통 표본 지정. **본 실행에서는 반드시 사용** |
| `--extra-attrs` | 없음 | 화이트리스트에 열 추가 (실험용 탈출구) |
| `--drop-attrs` | 없음 | 화이트리스트에서 열 제거 (실험용 탈출구) |
| `--neutral-labels` | off | 해석 유도 문구 중립화. 켤 경우 **A·B 양쪽에 동시에** |
| `--no-split-scenarios` | off | S0~S4 를 1회 호출로 (260729_1/2 방식) |
| `--no-zone-balanced` | off | 권역 비례 층화 끄기 (260729_1 방식) |
| `--model` | `claude-sonnet-4-6` | 기존 시리즈와의 일관성을 위해 교체하지 말 것 |

## 실행 전 확인 사항

- [ ] `data/sample_ids_2000.txt` 가 존재하고, A/B 실행이 **둘 다** 이 파일을 쓴다
- [ ] `--dry-run` 출력에서 **"B에만 N줄"이 0** 이다 (단일 요인 확인)
- [ ] A/B 실행에서 `--neutral-labels` 설정이 **같다**
- [ ] `--model`·`--temperature`·`--seed` 가 **같다**
- [ ] 표본 고정 후에는 `make_sample.py --overwrite` 를 쓰지 않는다

## 파일 구성

```
260910_AB/
├─ make_sample.py       # [신규] A/B 공통 표본 고정 → data/sample_ids_2000.txt
├─ run_survey.py        # [수정] --variant / --extra-attrs / --neutral-labels
├─ survey.py            # [수정] 통일 시스템 프롬프트 + 변형별 화이트리스트 + 섹션 빌더
├─ compare_runs.py      # [수정] 기본 비교쌍 output/A ↔ output/B
├─ run_A.sh / run_B.sh  # [신규] 본 실행 스크립트
├─ llm_client.py · validate.py · derive_attributes.py · evaluate.py
├─ compare_stats.py · export_person_ids.py · generate_synthetic_population.py   # 260901_1 그대로
├─ data/
│  ├─ synthetic_population_30km.xlsx   # 260901_1 복사 (md5 동일)
│  ├─ sample_ids_2000.txt              # A/B 공통 표본 (생성 완료)
│  └─ reference_marginals.csv          # 통계청 대조 기준값 (출처 미기입 = 미검증)
└─ output/{A,B}/                       # 실행 결과 (아직 없음)
```

## 예상 비용·시간

1인당 6회 호출 × 2,000명 × 2변형 = **24,000 호출**.
260901_1 실측 기준 한 변형당 약 1시간 43분이므로 순차 실행 시 **약 3.5시간**.
프롬프트 캐싱이 조건별로 적중하므로 비용은 260901_1 실행의 2배 수준이다.

## 읽을 문서

- [CHANGES.md](CHANGES.md) — 이 폴더가 260901_1 대비 무엇을 왜 바꿨는지
- [../260901_1/CHANGES.md](../260901_1/CHANGES.md) — 검증 측 요청 5개 수정의 내역
- [../260729_2/METHODOLOGY_COMPARISON.md](../260729_2/METHODOLOGY_COMPARISON.md) — 9단계 방법론 대조
- [../v3_심리변수_260729_2.md](../v3_심리변수_260729_2.md) — 옛 인구 기반 A/B 비교 결과
