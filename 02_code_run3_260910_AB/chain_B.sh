#!/usr/bin/env bash
# 260910_AB — A 완료 대기 후 B 자동 실행
# 동시 실행은 rate limit 때문에 두 변형의 재시도 횟수를 다르게 만든다 → 반드시 순차.
cd "$(dirname "$0")"
A_PID=3840247

log() { echo "[chain $(date '+%H:%M:%S')] $*"; }

log "A(PID $A_PID) 완료 대기 시작"
while [ -d /proc/$A_PID ]; do sleep 30; done
log "A 프로세스 종료 감지"

# A 가 2,000명을 못 채웠으면 resume 으로 최대 3회까지 이어붙인다
for i in 1 2 3; do
  n=$(ls output/A/responses/claude 2>/dev/null | wc -l)
  log "A 완료 $n/2000"
  [ "$n" -ge 2000 ] && break
  log "A resume 재시도 $i"
  python -u run_survey.py --variant A --ids-file data/sample_ids_2000.txt \
    --batch-size 100 --concurrency 8 --resume >> output/A/run_A_2000.log 2>&1
done

mkdir -p output/B
log "B 시작"
for i in 1 2 3; do
  n=$(ls output/B/responses/claude 2>/dev/null | wc -l)
  [ "$n" -ge 2000 ] && break
  [ "$i" -gt 1 ] && log "B resume 재시도 $i"
  python -u run_survey.py --variant B --ids-file data/sample_ids_2000.txt \
    --batch-size 100 --concurrency 8 --resume >> output/B/run_B_2000.log 2>&1
done
log "B 완료 $(ls output/B/responses/claude 2>/dev/null | wc -l)/2000 — 체인 종료"
