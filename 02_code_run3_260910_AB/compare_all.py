# -*- coding: utf-8 -*-
"""
5개 실행 통합 대조 (260910_AB)
====================================================
  기존   : 260729_1(A, 28속성) · 260729_2(B, 19속성)      — 옛 인구, 통합 1회 호출, 지시문 상이
  수정본 : 260901_1(B, 19속성)                            — 수정 인구, 분리 6회 호출
  신규   : 260910_AB/output/A · output/B                  — 수정 인구, 분리 6회, 지시문 통일

주의 — 짝(paired)인 것과 아닌 것을 섞지 말 것:
  · 260729_1 ↔ 260729_2      : 같은 2,000명 (짝)
  · 260910_AB A ↔ B          : 같은 2,000명 (짝)
  · 그 사이(기존 ↔ 수정본/신규): 공통 인물 0명 (짝 아님) → 집단 수준 참고치로만 읽을 것

사용:
    python compare_all.py                    # 콘솔 요약 + output/comparison_all_*.xlsx
    python compare_all.py --no-excel
"""
from __future__ import annotations

import argparse, glob, json, sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

BASE_DIR = Path(__file__).parent
ROOT = BASE_DIR.parent
sys.path.insert(0, str(BASE_DIR))
from validate import LIKERT_TOP_LEVEL, LIKERT_WITH_NA, NA_CODE_ITEMS  # noqa: E402

S_CONDS = ["S0", "S1", "S2", "S3", "S4"]

# (라벨, 응답 폴더, 합성인구 파일, 부여 속성 수)
RUNS = [
    ("기존 A (260729_1)",  ROOT/"260729_1/output_k7/responses/claude", ROOT/"260729_1/data/synthetic_population_30km.xlsx", 28),
    ("기존 B (260729_2)",  ROOT/"260729_2/output_k7/responses/claude", ROOT/"260729_2/data/synthetic_population_30km.xlsx", 19),
    ("수정 B (260901_1)",  ROOT/"260901_1/output/responses/claude",    ROOT/"260901_1/data/synthetic_population_30km.xlsx", 19),
    ("신규 A (260910_AB)", BASE_DIR/"output/A/responses/claude",       BASE_DIR/"data/synthetic_population_30km.xlsx",      28),
    ("신규 B (260910_AB)", BASE_DIR/"output/B/responses/claude",       BASE_DIR/"data/synthetic_population_30km.xlsx",      19),
]

# 페르소나 심리 속성 ↔ 그 값을 거의 그대로 물어보는 문항 (받아쓰기 탐지쌍)
DICTATION_PAIRS = [
    ("미디어신뢰도(1-5)",  "E1_b", "TV/라디오 뉴스 신뢰도"),
    ("정보과부하취약(1-5)", "E4",   "정보 많아 판단 어려움"),
    ("정부신뢰도(1-5)",    "E5",   "정부 발표 신뢰"),
    ("정부신뢰도(1-5)",    "E6",   "정부 대응 신뢰"),
    ("정부신뢰도(1-5)",    "E1_a", "재난문자 신뢰도"),
    ("SNS의존도(1-5)",     "E1_d", "SNS 신뢰도"),
    ("옥내대피불신(1-5)",  "C9",   "대피소 도움 (역방향)"),
]


def load_run(resp_dir: Path, pop_path: Path):
    """응답 폴더 → (평탄화 DataFrame, 해당 인구 DataFrame)."""
    files = sorted(glob.glob(str(Path(resp_dir) / "*.json")))
    if not files:
        return None, None, {}
    rows, stat = [], {"파일": len(files), "오류": 0, "이슈": 0, "부분": 0}
    for f in files:
        r = json.load(open(f, encoding="utf-8"))
        if r.get("_issues"):
            stat["이슈"] += 1
        if r.get("_partial"):
            stat["부분"] += 1
        a = r.get("answers")
        if not a or r.get("_parse_error") or ("error" in r and not r.get("_partial")):
            stat["오류"] += 1
            continue
        row = {"person_id": r["person_id"], "_order": r.get("_scenario_order")}
        for k, v in a.items():
            if k in ("official_scenarios", "info_environment") or not isinstance(v, (int, float)):
                continue
            row[k] = np.nan if (k in NA_CODE_ITEMS and v == NA_CODE_ITEMS[k]) else v
        for s in S_CONDS:
            for k, v in (a.get("official_scenarios", {}).get(s) or {}).items():
                if isinstance(v, (int, float)):
                    row[f"{s}.{k}"] = v
        for k, v in (a.get("info_environment") or {}).items():
            if isinstance(v, dict):
                for kk, vv in v.items():
                    if isinstance(vv, (int, float)):
                        row[f"{k}.{kk}"] = vv
        rows.append(row)
    df = pd.DataFrame(rows).set_index("person_id")
    pop = pd.read_excel(pop_path, sheet_name="합성인구").set_index("person_id")
    pop = pop.loc[[i for i in df.index if i in pop.index]]
    return df, pop, stat


def num(df, cols):
    return df[[c for c in cols if c in df.columns]].apply(pd.to_numeric, errors="coerce")


def main() -> None:
    ap = argparse.ArgumentParser(description="5개 실행 통합 대조")
    ap.add_argument("--no-excel", action="store_true")
    args = ap.parse_args()

    loaded = {}
    for label, resp, pop, nattr in RUNS:
        df, pdf, stat = load_run(resp, pop)
        if df is None:
            print(f"[건너뜀] {label} — 응답 없음 ({resp})")
            continue
        loaded[label] = dict(df=df, pop=pdf, stat=stat, nattr=nattr)
    if not loaded:
        print("비교할 실행이 없다."); return

    labels = list(loaded)
    # 공통 문항만 비교 대상으로 삼는다
    lik = sorted(set.intersection(*[{c for c in v["df"].columns
                                     if c in LIKERT_TOP_LEVEL or c in LIKERT_WITH_NA}
                                    for v in loaded.values()]))
    scen = sorted(set.intersection(*[{c for c in v["df"].columns if c.startswith(tuple(f"{s}." for s in S_CONDS))}
                                     for v in loaded.values()]))

    # ---------- 1. 개요 ----------
    rows = []
    for L in labels:
        v = loaded[L]; d = v["df"]
        rows.append({
            "실행": L, "부여속성": f"{v['nattr']}종", "응답": len(d),
            "이슈율%": round(v["stat"]["이슈"] / max(1, v["stat"]["파일"]) * 100, 2),
            "오류": v["stat"]["오류"],
            "순서기록": "있음" if d["_order"].notna().any() else "없음(고정 S0→S4)",
        })
    overview = pd.DataFrame(rows)

    # ---------- 2. 변별력 ----------
    rows = []
    for L in labels:
        d = loaded[L]["df"]
        dl, ds = num(d, lik), num(d, scen)
        wsd = dl.std(axis=1)
        ml = dl.apply(lambda s: s.value_counts(normalize=True).max() if s.notna().any() else np.nan)
        ms = ds.apply(lambda s: s.value_counts(normalize=True).max() if s.notna().any() else np.nan)
        rows.append({
            "실행": L,
            "리커트 SD평균": round(dl.std().mean(), 3),
            "조건문항 SD평균": round(ds.std().mean(), 3),
            "최빈≥90% (리커트)": int((ml >= .90).sum()),
            "최빈≥95% (리커트)": int((ml >= .95).sum()),
            "최빈≥90% (조건)": int((ms >= .90).sum()),
            "응답자내 SD": round(wsd.mean(), 3),
            "직선응답%": round((wsd < .5).mean() * 100, 2),
        })
    discrim = pd.DataFrame(rows)

    # ---------- 3. 받아쓰기 ----------
    rows = []
    for attr, item, desc in DICTATION_PAIRS:
        row = {"페르소나 속성": attr, "문항": item, "내용": desc}
        for L in labels:
            v = loaded[L]
            if attr not in v["pop"].columns or item not in v["df"].columns:
                row[L] = np.nan; continue
            x = pd.to_numeric(v["pop"][attr], errors="coerce")
            y = pd.to_numeric(v["df"].loc[v["pop"].index, item], errors="coerce")
            m = x.notna() & y.notna()
            row[L] = round(spearmanr(x[m], y[m]).statistic, 3) if m.sum() > 10 else np.nan
        rows.append(row)
    dictation = pd.DataFrame(rows)

    # ---------- 4. 조건 효과 (S0 대비 원평균차) ----------
    rows = []
    for item in ("F6", "F7", "F12"):
        cols = [f"{s}.{item}" for s in S_CONDS]
        if not all(c in scen for c in cols):
            continue
        for s in S_CONDS[1:]:
            row = {"문항": item, "조건": f"{s}−S0"}
            for L in labels:
                m = num(loaded[L]["df"], cols).mean()
                row[L] = round(m[f"{s}.{item}"] - m[f"S0.{item}"], 3)
            rows.append(row)
    effects = pd.DataFrame(rows)

    # ---------- 5. 순서 효과 ----------
    rows = []
    for L in labels:
        d = loaded[L]["df"]
        if not d["_order"].notna().any():
            rows.append({"실행": L, "제시순서↔F6 rho": np.nan, "p": np.nan,
                         "비고": "고정 순서 — 순서·조건 교란되어 산출 불가"})
            continue
        rec = [(pos, d.loc[pid, f"{c}.F6"]) for pid, o in d["_order"].dropna().items()
               for pos, c in enumerate(o) if f"{c}.F6" in d.columns]
        r = pd.DataFrame(rec, columns=["pos", "v"]).dropna()
        st = spearmanr(r["pos"], r["v"])
        rows.append({"실행": L, "제시순서↔F6 rho": round(st.statistic, 3),
                     "p": round(st.pvalue, 3), "비고": f"무작위 순서 n={len(r)}"})
    order = pd.DataFrame(rows)

    for title, t in (("1. 개요", overview), ("2. 개인간 변별력", discrim),
                     ("3. 받아쓰기 (Spearman)", dictation),
                     ("4. 조건 효과 (S0 대비 원평균차)", effects),
                     ("5. 순서 효과", order)):
        print("\n" + "=" * 100); print(title); print("=" * 100)
        print(t.to_string(index=False))

    print(f"\n공통 비교 문항: 리커트 {len(lik)}개 · 조건문항 {len(scen)}개")

    if not args.no_excel:
        out = BASE_DIR / "output" / f"comparison_all_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
        out.parent.mkdir(parents=True, exist_ok=True)
        with pd.ExcelWriter(out, engine="openpyxl") as w:
            overview.to_excel(w, sheet_name="개요", index=False)
            discrim.to_excel(w, sheet_name="변별력", index=False)
            dictation.to_excel(w, sheet_name="받아쓰기", index=False)
            effects.to_excel(w, sheet_name="조건효과", index=False)
            order.to_excel(w, sheet_name="순서효과", index=False)
        print(f"저장: {out}")


if __name__ == "__main__":
    main()
