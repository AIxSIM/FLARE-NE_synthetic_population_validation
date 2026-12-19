#!/usr/bin/env bash
# 260901_1 본 실행 — 2,000명 (1인당 6회 호출)
cd "$(dirname "$0")"
exec python -u run_survey.py --n 2000 --batch-size 100 --concurrency 8 --resume
