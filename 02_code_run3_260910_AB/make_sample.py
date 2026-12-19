# -*- coding: utf-8 -*-
"""
A/B 공통 표본 고정 (260910_AB)
====================================================
A안과 B안은 **완전히 같은 사람**에게 물어야 짝지은(paired) 비교가 성립한다.
`sample_population()` 은 결정론적이라 같은 입력·시드면 같은 표본이 나오지만,
시드 재현에만 의존하면 코드가 조금만 바뀌어도 표본이 조용히 달라진다.
(실제로 260901_1 은 합성인구 생성기 수정으로 난수 스트림이 밀려
 260729_1 과 공통 인물이 0명이 됐다 — 짝이 깨진 원인.)

그래서 표본을 **한 번 뽑아 파일로 굳히고**, 두 실행 모두 그 파일을 읽게 한다.

사용:
    python make_sample.py                 # data/sample_ids_2000.txt 생성
    python make_sample.py --n 100 --out data/sample_ids_100.txt   # 소규모 점검용

생성 후:
    python run_survey.py --variant A --ids-file data/sample_ids_2000.txt ...
    python run_survey.py --variant B --ids-file data/sample_ids_2000.txt ...
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from run_survey import sample_population

BASE_DIR = Path(__file__).parent


def main() -> None:
    ap = argparse.ArgumentParser(description="A/B 공통 표본 person_id 목록 생성")
    ap.add_argument("--input", default=str(BASE_DIR / "data" / "synthetic_population_30km.xlsx"))
    ap.add_argument("--sheet", default="합성인구")
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=None, help="기본: data/sample_ids_<n>.txt")
    ap.add_argument("--overwrite", action="store_true",
                    help="이미 있는 목록을 덮어쓴다. 실행을 시작한 뒤에는 절대 쓰지 말 것")
    args = ap.parse_args()

    out = Path(args.out) if args.out else BASE_DIR / "data" / f"sample_ids_{args.n}.txt"
    if out.exists() and not args.overwrite:
        print(f"이미 존재: {out}\n  → 표본을 다시 뽑으면 기존 실행과 짝이 깨진다. "
              f"정말 바꾸려면 --overwrite")
        return

    pop = pd.read_excel(args.input, sheet_name=args.sheet)
    sample = sample_population(pop, n_sample=args.n, seed=args.seed, zone_balanced=True)

    header = [
        "# 260910_AB — A안·B안 공통 표본",
        f"# 모집단: {Path(args.input).name} ({len(pop)}명)",
        f"# 추출: 권역비례 × 촉발경로 이중 층화, n={args.n}, seed={args.seed}",
        "# 이 목록은 고정이다. A/B 두 실행 모두 --ids-file 로 이 파일을 읽는다.",
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(header + sample["person_id"].astype(str).tolist()) + "\n",
                   encoding="utf-8")

    print(f"저장: {out}  ({len(sample)}명)\n")

    # --- 표본이 요청 반영본대로 뽑혔는지 즉시 확인 ---
    print("[권역] 표본% / 모집단%  ← 260901_1 수정 2 의 확인 기준")
    s_zone = (sample["권역"].value_counts(normalize=True) * 100).round(2)
    p_zone = (pop["권역"].value_counts(normalize=True) * 100).round(2)
    for z in sorted(p_zone.index):
        n_z = int((sample["권역"] == z).sum())
        print(f"  권역 {z}: {s_zone.get(z, 0):5.2f}% ({n_z:4d}명) / {p_zone.get(z, 0):5.2f}%")

    if "그림자대피_촉발경로" in sample.columns:
        print("\n[촉발경로] 균등성")
        for k, v in sample["그림자대피_촉발경로"].value_counts().sort_index().items():
            print(f"  {k}: {v}명")

    if "미성년자녀" in sample.columns and "연령대" in sample.columns:
        print("\n[미성년 자녀 보유율] 연령대별  ← 260901_1 수정 1 의 확인 기준")
        rate = sample.groupby("연령대")["미성년자녀"].apply(lambda s: (s == "있음").mean() * 100)
        for k, v in rate.sort_index().items():
            print(f"  {k}: {v:5.1f}%")


if __name__ == "__main__":
    main()
