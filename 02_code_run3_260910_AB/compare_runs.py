# -*- coding: utf-8 -*-
"""
두 실행 결과 비교 분석 (동일 표본 · 페르소나 속성 조건만 다름)
====================================================
같은 person_id 집합으로 두 번 설문을 돌린 결과를 짝지어(paired) 비교한다.
  · A안(예: 260729_1) — 합성인구 46속성 전체를 페르소나로 부여
  · B안(예: 260729_2) — 19속성만 부여 (survey.py PERSONA_ATTRIBUTES)

비교 층위
  ① 요약        : 무결성·사람다움·조건효과 핵심 지표 나란히
  ② 문항별      : 평균차(paired), Wilcoxon p, 효과크기, 실행 간 개인수준 상관
  ③ 페르소나충실도: 속성↔응답 Spearman 을 A/B 동시 산출 (제거된 속성이 핵심)
  ④ 조건효과    : S0~S4 F6 평균·η²·Cohen d, N0~N2
  ⑤ 개인 재현성  : 응답자별 리커트 프로파일의 A-B 상관 분포
  ⑥ 파생속성    : 10종 평균·분포 비교

사용:
    python compare_runs.py                                  # ../260729_1 vs . (기본)
    python compare_runs.py --run-a ../260729_1 --run-b . --label-a 46속성 --label-b 19속성
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from evaluate import (
    eval_condition_effects,
    eval_humanlike,
    eval_integrity,
    eval_na_codes,
    load_records,
    merge_population,
    recompute_issues,
    to_frame,
)
from validate import COMMON_S_KEYS, LIKERT_TOP_LEVEL, LIKERT_WITH_NA

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE_DIR = Path(__file__).parent

# 페르소나 충실도: (합성인구 속성, 응답, 기대부호, 설명, B안에서 속성을 부여했는지)
FIDELITY_PAIRS = [
    ("방사능지식(0-100)", "B_correct", "+", "지식 ↔ B1~4 정답수", True),
    ("원전거리_km", "C5", "-", "거리 ↔ C5(거주지 영향가능성)", True),
    ("원전거리_km", "F1", "-", "거리 ↔ F1(t0 대피의향)", True),
    ("정부신뢰도(1-5)", "_E56", "+", "정부신뢰 ↔ E5·E6", False),
    ("정부신뢰도(1-5)", "B5", "+", "정부신뢰 ↔ B5(원전 안전)", False),
    ("SNS의존도(1-5)", "E3", "+", "SNS의존 ↔ E3(SNS 편향)", False),
    ("SNS의존도(1-5)", "M1", "+", "SNS의존 ↔ M1(익명SNS 신뢰)", False),
    ("P_t0_초기대피성향", "F1", "+", "P_t0 ↔ F1(t0 대피의향)", False),
    ("P_t0_초기대피성향", "F6__S0", "+", "P_t0 ↔ F6(S0 대피의향)", False),
]


# ============================================================
# 로딩
# ============================================================

def load_frame(run_dir: Path, population: Path, provider: str | None) -> pd.DataFrame:
    # run_dir 은 실행 폴더(하위 output/) 또는 결과 폴더(responses/ 를 가진 output_*/) 모두 허용
    out_dir = run_dir if (run_dir / "responses").exists() else run_dir / "output"
    records = load_records(out_dir, provider)
    if not records:
        raise SystemExit(f"[오류] 응답을 찾을 수 없습니다: {out_dir}")
    recompute_issues(records)
    df = to_frame(records)
    df = merge_population(df, population)
    df["_E56"] = df[[c for c in ("E5", "E6") if c in df.columns]].apply(
        pd.to_numeric, errors="coerce").mean(axis=1)
    return df, records


def numeric_items(df_a: pd.DataFrame, df_b: pd.DataFrame) -> list[str]:
    """양쪽에 공통으로 존재하는 수치 응답 문항 (리커트 + 시나리오 공통문항 + M1~M6)."""
    scen = [f"{k}__{s}" for k in COMMON_S_KEYS for s in ("S0", "S1", "S2", "S3", "S4")]
    # K1~K7 은 '해당 없음'(6)이 to_frame 에서 NaN 처리된 상태로 들어온다
    cand = LIKERT_TOP_LEVEL + scen + [f"M{i}" for i in range(1, 7)] + LIKERT_WITH_NA + ["B_correct"]
    out = []
    for c in cand:
        if c in df_a.columns and c in df_b.columns:
            if pd.to_numeric(df_a[c], errors="coerce").notna().any():
                out.append(c)
    return out


# ============================================================
# ② 문항별 짝지은 비교
# ============================================================

def compare_items(a: pd.DataFrame, b: pd.DataFrame, items: list[str]) -> pd.DataFrame:
    rows = []
    for c in items:
        x = pd.to_numeric(a[c], errors="coerce")
        y = pd.to_numeric(b[c], errors="coerce")
        d = pd.concat([x.rename("a"), y.rename("b")], axis=1).dropna()
        if len(d) < 10:
            continue
        diff = d["b"] - d["a"]
        # 짝지은 비교: 차이가 전부 0이면 Wilcoxon 불가
        if diff.abs().sum() == 0:
            p = 1.0
        else:
            try:
                p = float(stats.wilcoxon(d["a"], d["b"], zero_method="wilcox").pvalue)
            except ValueError:
                p = np.nan
        pooled_sd = np.sqrt((d["a"].var(ddof=1) + d["b"].var(ddof=1)) / 2)
        r = float(stats.spearmanr(d["a"], d["b"]).statistic) if d["a"].nunique() > 1 and d["b"].nunique() > 1 else np.nan
        rows.append({
            "문항": c, "n": len(d),
            "A_평균": round(d["a"].mean(), 3), "B_평균": round(d["b"].mean(), 3),
            "차이(B-A)": round(diff.mean(), 3),
            "Cohen_dz": round(diff.mean() / diff.std(ddof=1), 3) if diff.std(ddof=1) > 0 else np.nan,
            "표준화차(diff/pooledSD)": round(diff.mean() / pooled_sd, 3) if pooled_sd > 0 else np.nan,
            "Wilcoxon_p": round(p, 5) if p == p else np.nan,
            "A_SD": round(d["a"].std(ddof=1), 3), "B_SD": round(d["b"].std(ddof=1), 3),
            "SD비(B/A)": round(d["b"].std(ddof=1) / d["a"].std(ddof=1), 3) if d["a"].std(ddof=1) > 0 else np.nan,
            "실행간_상관(개인수준)": round(r, 3) if r == r else np.nan,
        })
    out = pd.DataFrame(rows)
    if not out.empty:
        # Holm-Bonferroni 보정 (문항 수가 많아 다중검정 보정 필요)
        m = out["Wilcoxon_p"].notna().sum()
        order = out["Wilcoxon_p"].rank(method="first")
        out["p_Holm"] = (out["Wilcoxon_p"] * (m - order + 1)).clip(upper=1.0).round(5)
        out["유의(Holm<0.05)"] = out["p_Holm"] < 0.05
    return out.sort_values("차이(B-A)", key=abs, ascending=False).reset_index(drop=True)


# ============================================================
# ③ 페르소나 충실도 A/B 비교
# ============================================================

def _spearman(df: pd.DataFrame, x: str, y: str) -> tuple[float, float, int]:
    if x not in df.columns or y not in df.columns:
        return (np.nan, np.nan, 0)
    d = df[[x, y]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(d) < 3 or d[x].nunique() < 2 or d[y].nunique() < 2:
        return (np.nan, np.nan, len(d))
    r, p = stats.spearmanr(d[x], d[y])
    return (round(float(r), 3), round(float(p), 5), len(d))


def compare_fidelity(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for xcol, ycol, sign, label, given_in_b in FIDELITY_PAIRS:
        ra, pa, na = _spearman(a, xcol, ycol)
        rb, pb, nb = _spearman(b, xcol, ycol)

        def verdict(r: float) -> str:
            if r != r:
                return "N/A"
            ok_dir = (r > 0) if sign == "+" else (r < 0)
            return "OK" if (ok_dir and abs(r) >= 0.1) else ("방향OK(약함)" if ok_dir else "FAIL(역방향)")

        rows.append({
            "관계": label, "x(페르소나 속성)": xcol, "y(응답)": ycol, "기대부호": sign,
            "B안_속성부여": "O" if given_in_b else "X(제거됨)",
            "A_r": ra, "A_p": pa, "A_판정": verdict(ra),
            "B_r": rb, "B_p": pb, "B_판정": verdict(rb),
            "r_변화(B-A)": round(rb - ra, 3) if (ra == ra and rb == rb) else np.nan,
            "n": min(na, nb),
        })
    return pd.DataFrame(rows)


# ============================================================
# ⑤ 개인 재현성 (응답자별 프로파일 상관)
# ============================================================

def compare_person_profiles(a: pd.DataFrame, b: pd.DataFrame, items: list[str]) -> tuple[pd.DataFrame, dict]:
    ma = a.set_index("person_id")[items].apply(pd.to_numeric, errors="coerce")
    mb = b.set_index("person_id")[items].apply(pd.to_numeric, errors="coerce")
    common = ma.index.intersection(mb.index)
    rows = []
    for pid in common:
        d = pd.concat([ma.loc[pid].rename("a"), mb.loc[pid].rename("b")], axis=1).dropna()
        if len(d) < 10 or d["a"].nunique() < 2 or d["b"].nunique() < 2:
            continue
        r = float(stats.spearmanr(d["a"], d["b"]).statistic)
        rows.append({"person_id": pid, "문항수": len(d),
                     "프로파일_상관": round(r, 3),
                     "평균절대차": round((d["b"] - d["a"]).abs().mean(), 3),
                     "동일응답비율": round(float((d["a"] == d["b"]).mean()), 3)})
    tbl = pd.DataFrame(rows)
    m = {
        "비교_응답자수": len(tbl),
        "프로파일상관_평균": round(tbl["프로파일_상관"].mean(), 3) if len(tbl) else np.nan,
        "프로파일상관_중앙값": round(tbl["프로파일_상관"].median(), 3) if len(tbl) else np.nan,
        "상관<0.3_비율": round(float((tbl["프로파일_상관"] < 0.3).mean()), 3) if len(tbl) else np.nan,
        "문항평균_동일응답비율": round(tbl["동일응답비율"].mean(), 3) if len(tbl) else np.nan,
        "문항평균_절대차": round(tbl["평균절대차"].mean(), 3) if len(tbl) else np.nan,
    }
    return tbl, m


# ============================================================
# ⑥ 파생 속성 비교
# ============================================================

def compare_derived(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    cols = sorted({c for c in a.columns if c.startswith("d_")} & {c for c in b.columns if c.startswith("d_")})
    rows = []
    for c in cols:
        xa, xb = a[c], b[c]
        is_bool = xa.dtype == bool or xb.dtype == bool or set(xa.dropna().unique()) <= {True, False}
        na = pd.to_numeric(xa, errors="coerce").astype(float)
        nb = pd.to_numeric(xb, errors="coerce").astype(float)
        if not is_bool and na.notna().mean() > 0.5:  # 수치형 (1~5 등)
            d = pd.concat([na.rename("a"), nb.rename("b")], axis=1).dropna()
            rows.append({"파생속성": c[2:], "유형": "수치",
                         "A_평균": round(d["a"].mean(), 3), "B_평균": round(d["b"].mean(), 3),
                         "차이(B-A)": round((d["b"] - d["a"]).mean(), 3),
                         "일치율": round(float((d["a"] == d["b"]).mean()), 3), "n": len(d)})
        else:  # bool/범주형
            d = pd.concat([xa.astype(str).rename("a"), xb.astype(str).rename("b")], axis=1).dropna()
            top = d["a"].mode().iat[0] if len(d) else ""
            rows.append({"파생속성": c[2:], "유형": "범주",
                         "A_평균": f"{top}={round(float((d['a'] == top).mean()), 3)}",
                         "B_평균": f"{top}={round(float((d['b'] == top).mean()), 3)}",
                         "차이(B-A)": round(float((d["b"] == top).mean() - (d["a"] == top).mean()), 3),
                         "일치율": round(float((d["a"] == d["b"]).mean()), 3), "n": len(d)})
    return pd.DataFrame(rows)


# ============================================================
# 메인
# ============================================================

def main() -> None:
    ap = argparse.ArgumentParser(description="두 설문 실행 결과 비교 (동일 표본)")
    # [260910_AB] A/B 가 같은 폴더의 output/A · output/B 로 분리 저장된다.
    #   compare_runs 는 responses/ 를 가진 폴더를 그대로 받으므로 아래가 곧 기본 비교쌍이다.
    ap.add_argument("--run-a", default=str(BASE_DIR / "output" / "A"), help="A안 결과 폴더")
    ap.add_argument("--run-b", default=str(BASE_DIR / "output" / "B"), help="B안 결과 폴더")
    ap.add_argument("--label-a", default="A(28속성)")
    ap.add_argument("--label-b", default="B(19속성)")
    ap.add_argument("--provider", default="claude")
    ap.add_argument("--population", default=str(BASE_DIR / "data" / "synthetic_population_30km.xlsx"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--exclude-items", nargs="*", default=[],
                    help="비교에서 제외할 문항 (두 실행에서 의미가 다른 문항 등)")
    args = ap.parse_args()

    pop = Path(args.population)
    a, rec_a = load_frame(Path(args.run_a), pop, args.provider)
    b, rec_b = load_frame(Path(args.run_b), pop, args.provider)

    # 동일 표본으로 제한 (같은 순서로 정렬해 짝짓기)
    common = sorted(set(a["person_id"]) & set(b["person_id"]))
    if not common:
        raise SystemExit("[오류] 두 실행에 공통 person_id 가 없습니다.")
    a = a[a["person_id"].isin(common)].sort_values("person_id").reset_index(drop=True)
    b = b[b["person_id"].isin(common)].sort_values("person_id").reset_index(drop=True)

    print(f"{args.label_a}: {len(rec_a)}건   {args.label_b}: {len(rec_b)}건   "
          f"공통 표본 {len(common)}명 (A만 {len(set(a['person_id']) - set(common))}, "
          f"B만 {len(set(b['person_id']) - set(common))})\n")

    # ① 요약 지표
    ia, _, m1a = eval_integrity(a, rec_a)
    ib, _, m1b = eval_integrity(b, rec_b)
    ha, _, m2a = eval_humanlike(a)
    hb, _, m2b = eval_humanlike(b)
    sa, na_tbl, _, m4a = eval_condition_effects(a)
    sb, nb_tbl, _, m4b = eval_condition_effects(b)

    na_a, m2ba = eval_na_codes(a)
    na_b, m2bb = eval_na_codes(b)

    keys = ["완료율", "검증통과율", "이슈율", "평균_이슈수", "평균_지연초"]
    keys2 = ["응답자별_SD_평균", "직선응답_SD<0.5_비율", "평균_사용척도값수(1~5중)"]
    keys4 = ["F6_S조건_eta2", "CohenD_S0vsS1(옥내지시)", "CohenD_S0vsS2(자제경고)",
             "S1<S0(옥내지시로 의향↓)", "S2<S0(자제경고로 의향↓)",
             "N0<N1<N2(사회압↑→의향↑)", "순서-F6_Spearman(≈0이면 독립)"]
    summary = pd.DataFrame(
        [{"층위": "①무결성", "지표": k, args.label_a: m1a.get(k), args.label_b: m1b.get(k)} for k in keys]
        + [{"층위": "②사람다움", "지표": k, args.label_a: m2a.get(k), args.label_b: m2b.get(k)} for k in keys2]
        + [{"층위": "④조건효과", "지표": k, args.label_a: m4a.get(k), args.label_b: m4b.get(k)} for k in keys4]
        + [{"층위": "②-b해당없음", "지표": k, args.label_a: m2ba.get(k), args.label_b: m2bb.get(k)}
           for k in sorted(set(m2ba) | set(m2bb))]
    )
    na_cmp = (na_a.merge(na_b, on="문항", suffixes=(f"_{args.label_a}", f"_{args.label_b}"))
              if not na_a.empty and not na_b.empty else pd.DataFrame())

    items = [c for c in numeric_items(a, b) if c not in set(args.exclude_items)]
    if args.exclude_items:
        print(f"[비교 제외 문항] {', '.join(args.exclude_items)}\n")
    item_tbl = compare_items(a, b, items)
    fid_tbl = compare_fidelity(a, b)
    prof_tbl, m5 = compare_person_profiles(a, b, items)
    der_tbl = compare_derived(a, b)

    s_cmp = sa.merge(sb, on="조건", suffixes=(f"_{args.label_a}", f"_{args.label_b}"))
    n_cmp = na_tbl.merge(nb_tbl, on="조건", suffixes=(f"_{args.label_a}", f"_{args.label_b}"))
    prof_sum = pd.DataFrame([{"지표": k, "값": v} for k, v in m5.items()])

    # ---- 콘솔 요약 ----
    line = "=" * 74
    print(line); print(f"두 실행 비교 — {args.label_a} vs {args.label_b}  (동일 {len(common)}명)"); print(line)
    print(f"① 무결성    검증통과율 {m1a['검증통과율']:.1%} → {m1b['검증통과율']:.1%}   "
          f"이슈율 {m1a['이슈율']:.1%} → {m1b['이슈율']:.1%}")
    print(f"② 사람다움  응답자SD {m2a['응답자별_SD_평균']} → {m2b['응답자별_SD_평균']}   "
          f"직선응답 {m2a['직선응답_SD<0.5_비율']:.1%} → {m2b['직선응답_SD<0.5_비율']:.1%}")
    ok_a = int((fid_tbl["A_판정"] == "OK").sum()); ok_b = int((fid_tbl["B_판정"] == "OK").sum())
    print(f"③ 충실도    기대방향 OK {ok_a}/{len(fid_tbl)} → {ok_b}/{len(fid_tbl)}")
    keep = fid_tbl[fid_tbl["B안_속성부여"] == "O"]
    drop = fid_tbl[fid_tbl["B안_속성부여"] == "X(제거됨)"]
    print(f"            └ 유지 속성 |r| 평균 {keep['A_r'].abs().mean():.3f} → {keep['B_r'].abs().mean():.3f}   "
          f"제거 속성 |r| 평균 {drop['A_r'].abs().mean():.3f} → {drop['B_r'].abs().mean():.3f}")
    print(f"④ 조건효과  η²(F6) {m4a['F6_S조건_eta2']} → {m4b['F6_S조건_eta2']}   "
          f"순서ρ {m4a['순서-F6_Spearman(≈0이면 독립)']} → {m4b['순서-F6_Spearman(≈0이면 독립)']}")
    print(f"⑤ 재현성    개인 프로파일상관 평균 {m5['프로파일상관_평균']}  "
          f"동일응답비율 {m5['문항평균_동일응답비율']}  평균절대차 {m5['문항평균_절대차']}")
    sig = int(item_tbl["유의(Holm<0.05)"].sum()) if "유의(Holm<0.05)" in item_tbl else 0
    print(f"⑥ 문항차이  {len(item_tbl)}문항 중 Holm 보정 유의 {sig}문항 · "
          f"|표준화차|≥0.2 {int((item_tbl['표준화차(diff/pooledSD)'].abs() >= 0.2).sum())}문항")
    print(line)
    print("\n[변화가 큰 문항 상위 12]")
    cols = ["문항", "A_평균", "B_평균", "차이(B-A)", "표준화차(diff/pooledSD)", "SD비(B/A)", "실행간_상관(개인수준)", "유의(Holm<0.05)"]
    print(item_tbl[[c for c in cols if c in item_tbl.columns]].head(12).to_string(index=False))
    print("\n[페르소나 충실도]")
    print(fid_tbl[["관계", "B안_속성부여", "A_r", "B_r", "r_변화(B-A)", "A_판정", "B_판정"]].to_string(index=False))

    # ---- 저장 ----
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    # [260910_AB] run-b 가 output/B 처럼 결과 폴더일 수 있으므로 리포트는 항상 output/ 아래로.
    out = Path(args.out) if args.out else BASE_DIR / "output" / f"comparison_report_{ts}.xlsx"
    out.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        summary.to_excel(w, sheet_name="0_요약비교", index=False)
        item_tbl.to_excel(w, sheet_name="1_문항별비교", index=False)
        fid_tbl.to_excel(w, sheet_name="2_페르소나충실도", index=False)
        s_cmp.to_excel(w, sheet_name="3_S조건_F6", index=False)
        n_cmp.to_excel(w, sheet_name="3_N조건", index=False)
        prof_sum.to_excel(w, sheet_name="4_개인재현성요약", index=False)
        prof_tbl.to_excel(w, sheet_name="4_개인재현성", index=False)
        der_tbl.to_excel(w, sheet_name="5_파생속성", index=False)
        if not na_cmp.empty:
            na_cmp.to_excel(w, sheet_name="6_해당없음_K1K7", index=False)
    print(f"\n비교 리포트 저장: {out}")


if __name__ == "__main__":
    main()
