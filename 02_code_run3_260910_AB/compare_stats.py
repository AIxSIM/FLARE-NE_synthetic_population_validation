# -*- coding: utf-8 -*-
"""
[260901_1] 합성인구 ↔ 통계청 대조
====================================================
새로 생성한 합성인구가 실제 인구 구성과 맞는지 확인한다.

대조는 두 층으로 나뉜다.

  [층 1] 자동 대조 — 근거가 코드 안에 있는 항목
      generate_synthetic_population.py 의 `districts_data`(구군별 인구·성별·
      연령대별 인구·차량등록대수)는 통계청/지자체 공표 통계를 옮겨 담은 것이다.
      합성인구가 이 마진을 재현하는지 검사한다. 여기서 벌어지는 차이는
      표집 오차이므로 기대 오차 범위와 함께 판정한다.

  [층 2] 수동 대조 — 외부 통계표가 필요한 항목
      가구원수·교육수준·월소득·미성년자녀 보유율은 코드 안에 근거가 없고
      모델 가정으로 들어가 있다. data/reference_marginals.csv 에 통계청
      공표치를 채워 넣으면 자동으로 대조하며, `출처` 가 비어 있으면
      '미검증'으로 표시만 하고 판정하지 않는다.

사용법:
    python compare_stats.py
    python compare_stats.py --pop data/synthetic_population_30km.xlsx
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(__file__).resolve().parent
GEN_SRC = BASE_DIR / "generate_synthetic_population.py"
REF_CSV = BASE_DIR / "data" / "reference_marginals.csv"

AGE_ORDER = ["20-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+"]


# ============================================================
# 생성기 소스에서 입력 통계 추출 (실행하지 않고 파싱만)
# ============================================================

def load_literal(name: str, src: str):
    """생성기 소스의 최상위 상수 대입문을 스크립트 실행 없이 읽는다.

    ratio_80plus 처럼 값이 `6490 / 84363` 형태의 산술식인 경우가 있어
    ast.literal_eval 로는 부족하다. 해당 대입문의 우변만 따로 컴파일해
    빈 네임스페이스에서 평가한다(생성기 본문은 실행되지 않는다).
    """
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            expr = ast.Expression(body=node.value)
            ast.fix_missing_locations(expr)
            return eval(compile(expr, "<gen>", "eval"), {"__builtins__": {}}, {})
    raise KeyError(f"{name} 을 생성기 소스에서 찾지 못했습니다.")


def build_reference_from_code(src: str) -> dict:
    districts = load_literal("districts_data", src)
    ratio_80 = load_literal("ratio_80plus", src)

    rows = []
    for (sido, gugun), d in districts.items():
        adult = sum(d[f"age_{a}"] for a in ("20_29", "30_39", "40_49", "50_59", "60_69", "70_79"))
        adult += d["pop"] * ratio_80.get((sido, gugun), 0.05)
        sex_tot = d["male"] + d["female"]
        rows.append({
            "시도": sido, "구군": gugun, "권역": d["zone"],
            "성인인구": adult,
            "남성비": d["male"] / sex_tot if sex_tot else 0.5,
            "차량보유율": min(0.95, (d["vehicles"] / d["pop"] if d["pop"] else 0.3) * 2.3),
            **{f"age_{a}": d[f"age_{a}"] for a in
               ("20_29", "30_39", "40_49", "50_59", "60_69", "70_79")},
            "age_80": d["pop"] * ratio_80.get((sido, gugun), 0.05),
        })
    ref = pd.DataFrame(rows)
    w = ref["성인인구"] / ref["성인인구"].sum()

    age_cols = {"20-29": "age_20_29", "30-39": "age_30_39", "40-49": "age_40_49",
                "50-59": "age_50_59", "60-69": "age_60_69", "70-79": "age_70_79",
                "80+": "age_80"}
    age_tot = {k: ref[c].sum() for k, c in age_cols.items()}
    age_sum = sum(age_tot.values())

    return {
        # 구군명은 시도 간 중복된다(부산/울산 각각 남구·북구·동구). 시도까지 붙여 키를 만든다.
        "구군": (ref.assign(키=ref["시도"] + " " + ref["구군"])
                 .set_index("키")["성인인구"] / ref["성인인구"].sum()).to_dict(),
        "권역": ref.groupby("권역")["성인인구"].sum().div(ref["성인인구"].sum()).to_dict(),
        "성별_남성": float((ref["남성비"] * w).sum()),
        "연령대": {k: v / age_sum for k, v in age_tot.items()},
        "차량보유": float((ref["차량보유율"] * w).sum()),
    }


# ============================================================
# 대조
# ============================================================

def _cmp_rows(label: str, obs: dict, exp: dict, n: int, source: str) -> list[dict]:
    out = []
    for k in exp:
        o, e = float(obs.get(k, 0.0)), float(exp[k])
        se = float(np.sqrt(max(e * (1 - e), 1e-12) / n)) if n else np.nan
        diff = o - e
        out.append({
            "항목": label, "구분": k,
            "합성인구%": round(o * 100, 2),
            "기준통계%": round(e * 100, 2),
            "차이%p": round(diff * 100, 2),
            "표집오차(±2SE)%p": round(2 * se * 100, 2),
            "판정": "OK" if abs(diff) <= 2 * se + 0.005 else "차이",
            "근거": source,
        })
    return out


def compare(pop: pd.DataFrame, ref: dict) -> pd.DataFrame:
    # 권역 D(UPZ 밖 500명)는 17개 구군 통계 밖에서 별도 생성된 분이므로 제외한다.
    inpop = pop[pop["권역"] != "D"]
    n = len(inpop)
    src = "코드 내장 구군 통계 (통계청·지자체 공표치)"
    rows: list[dict] = []

    rows += _cmp_rows("권역 분포", inpop["권역"].value_counts(normalize=True).to_dict(),
                      ref["권역"], n, src)
    rows += _cmp_rows("연령대 분포", inpop["연령대"].value_counts(normalize=True).to_dict(),
                      {k: ref["연령대"][k] for k in AGE_ORDER}, n, src)
    rows += _cmp_rows("성별", {"남성": (inpop["성별"] == "남성").mean()},
                      {"남성": ref["성별_남성"]}, n, src)
    rows += _cmp_rows("차량보유", {"보유": (inpop["차량보유"] == "보유").mean()},
                      {"보유": ref["차량보유"]}, n, src)

    gugun_obs = (inpop["시도"] + " " + inpop["구군"]).value_counts(normalize=True).to_dict()
    rows += _cmp_rows("구군 분포", gugun_obs, ref["구군"], n, src)
    return pd.DataFrame(rows)


def compare_manual(pop: pd.DataFrame) -> pd.DataFrame:
    """data/reference_marginals.csv 기반 대조 (출처 미기입 항목은 '미검증')."""
    if not REF_CSV.exists():
        return pd.DataFrame()
    ref = pd.read_csv(REF_CSV, dtype=str).fillna("")
    inpop = pop[pop["권역"] != "D"]
    n = len(inpop)
    rows = []
    for _, r in ref.iterrows():
        col, key = r["열"], r["구분"]
        try:
            target = float(r["기준통계%"]) / 100.0
        except ValueError:
            continue
        if col not in inpop.columns:
            continue
        if r.get("연령대", ""):
            sub = inpop[inpop["연령대"] == r["연령대"]]
        else:
            sub = inpop
        if sub.empty:
            continue
        obs = (sub[col].astype(str) == key).mean()
        se = float(np.sqrt(max(target * (1 - target), 1e-12) / len(sub)))
        diff = obs - target
        verified = bool(str(r.get("출처", "")).strip())
        rows.append({
            "항목": f"{col}{(' · ' + r['연령대']) if r.get('연령대') else ''}",
            "구분": key,
            "합성인구%": round(obs * 100, 2),
            "기준통계%": round(target * 100, 2),
            "차이%p": round(diff * 100, 2),
            "표집오차(±2SE)%p": round(2 * se * 100, 2),
            "판정": ("OK" if abs(diff) <= 2 * se + 0.01 else "차이") if verified else "미검증(출처 미기입)",
            "근거": r.get("출처", "") or "출처 미기입 — KOSIS 표로 확정 필요",
        })
    return pd.DataFrame(rows)


def sanity_checks(pop: pd.DataFrame) -> pd.DataFrame:
    """통계표가 없어도 성립해야 하는 논리 제약."""
    checks = []

    def add(name, ok, detail):
        checks.append({"점검": name, "판정": "OK" if ok else "위반", "내용": detail})

    minors = pop.assign(v=pop["미성년자녀"].eq("있음")).groupby("연령대")["v"].mean()
    old = float(minors.reindex(["70-79", "80+"]).fillna(0).max())
    add("고령층 미성년 자녀", old <= 0.03,
        f"70대 {minors.get('70-79', 0)*100:.1f}% · 80대 {minors.get('80+', 0)*100:.1f}% (기준 ≤3%)")

    peak = minors.idxmax() if len(minors) else None
    add("미성년 자녀 정점 연령대", peak in ("30-39", "40-49"),
        f"정점 = {peak} ({minors.max()*100:.1f}%)")

    bad = ((pop["학령기자녀"] == "있음") & (pop["미성년자녀"] == "없음")).sum()
    add("학령기 ⊂ 미성년", bad == 0, f"미성년자녀 없음인데 학령기자녀 있음: {bad}건")

    one = pop[(pop["가구원수"] == 1) & (pop["미성년자녀"] == "있음")]
    add("1인 가구 미성년 자녀", len(one) == 0, f"{len(one)}건")

    frame = pop[pop["대피유형"] == "그림자대피가능"]
    a_frame = (frame["권역"] == "A").mean()
    a_pop = (pop["권역"] == "A").mean()
    add("그림자 프레임 권역A 비중", a_frame >= a_pop * 0.6,
        f"프레임 {a_frame*100:.2f}% vs 모집단 {a_pop*100:.2f}% (기준 ≥60% 수준)")

    return pd.DataFrame(checks)


def main() -> None:
    ap = argparse.ArgumentParser(description="합성인구 ↔ 통계청 대조")
    ap.add_argument("--pop", default=str(BASE_DIR / "data" / "synthetic_population_30km.xlsx"))
    ap.add_argument("--sheet", default="합성인구")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    pop = pd.read_excel(args.pop, sheet_name=args.sheet)
    ref = build_reference_from_code(GEN_SRC.read_text(encoding="utf-8"))

    auto = compare(pop, ref)
    manual = compare_manual(pop)
    sanity = sanity_checks(pop)

    print("=" * 78)
    print(f"합성인구 ↔ 통계청 대조 — {args.pop}  (n={len(pop):,}, 구군 내 {len(pop[pop['권역']!='D']):,})")
    print("=" * 78)
    print("\n[층 1] 코드 내장 구군 통계 대비 (통계청·지자체 공표치)")
    print(auto.to_string(index=False))
    ng = auto[auto["판정"] == "차이"]
    print(f"\n  → {len(auto)}개 항목 중 {len(ng)}개가 표집오차를 벗어남")

    if not manual.empty:
        print("\n[층 2] 외부 통계표 대비 (data/reference_marginals.csv)")
        print(manual.to_string(index=False))
        unver = (manual["판정"].str.startswith("미검증")).sum()
        print(f"\n  → {len(manual)}개 중 {unver}개는 출처 미기입 상태(판정 보류)")

    print("\n[층 3] 논리 제약 점검")
    print(sanity.to_string(index=False))

    out = Path(args.out) if args.out else BASE_DIR / "output" / (
        f"stats_check_{datetime.now():%Y%m%d_%H%M%S}.xlsx")
    out.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        auto.to_excel(w, sheet_name="층1_코드내장통계", index=False)
        if not manual.empty:
            manual.to_excel(w, sheet_name="층2_외부통계표", index=False)
        sanity.to_excel(w, sheet_name="층3_논리제약", index=False)
    print(f"\n>>> 저장: {out}")


if __name__ == "__main__":
    main()
