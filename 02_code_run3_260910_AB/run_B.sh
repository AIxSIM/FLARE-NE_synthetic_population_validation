#!/usr/bin/env bash
# 260910_AB — B안 본 실행 (19속성: 심리·정보 성향 제거)
# 실행 전: python make_sample.py  로 data/sample_ids_2000.txt 를 먼저 고정할 것
set -euo pipefail
cd "$(dirname "$0")"
exec python -u run_survey.py \
  --variant B \
  --ids-file data/sample_ids_2000.txt \
  --batch-size 100 --concurrency 8 --resume
