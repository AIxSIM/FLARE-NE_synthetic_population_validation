# -*- coding: utf-8 -*-
"""
설문 완료자 person_id 목록 추출
====================================================
다른 실행(예: 260729_1)에서 설문을 완료한 사람들의 person_id 를 텍스트로 뽑아
`run_survey.py --ids-file` 로 동일 표본을 재현할 때 사용한다.

사용 예:
    python export_person_ids.py --from ../260729_1/output/responses/claude \
                                --out data/person_ids_260729_1.txt
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent


def main() -> None:
    parser = argparse.ArgumentParser(description="설문 완료자 person_id 목록 추출")
    parser.add_argument("--from", dest="src", required=True,
                        help="응답 JSON 폴더 (예: ../260729_1/output/responses/claude)")
    parser.add_argument("--out", default=str(BASE_DIR / "data" / "person_ids.txt"),
                        help="저장할 텍스트 파일 경로")
    parser.add_argument("--include-failed", action="store_true",
                        help="응답 실패(error/파싱오류) 건도 포함")
    args = parser.parse_args()

    src = Path(args.src)
    files = sorted(src.glob("*.json"))
    if not files:
        raise SystemExit(f"응답 JSON을 찾을 수 없습니다: {src}")

    ok: list[str] = []
    failed: list[str] = []
    for fp in files:
        try:
            rec = json.load(open(fp, encoding="utf-8"))
        except Exception:
            failed.append(fp.stem)
            continue
        pid = str(rec.get("person_id", fp.stem))
        if rec.get("answers") and not rec.get("_parse_error") and "error" not in rec:
            ok.append(pid)
        else:
            failed.append(pid)

    ids = sorted(set(ok + failed)) if args.include_failed else sorted(set(ok))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    header = [
        f"# source: {src}",
        f"# 완료(정상 응답): {len(set(ok))}명 / 실패: {len(set(failed))}명 / 파일: {len(files)}건",
        f"# include_failed={args.include_failed} → 목록 {len(ids)}명",
    ]
    out.write_text("\n".join(header + ids) + "\n", encoding="utf-8")

    print(f"응답 JSON {len(files)}건 스캔 → 정상 {len(set(ok))}명 / 실패 {len(set(failed))}명")
    if failed:
        print(f"  실패 예: {sorted(set(failed))[:5]}")
    print(f"person_id {len(ids)}명 저장: {out}")


if __name__ == "__main__":
    main()
