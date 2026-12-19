# -*- coding: utf-8 -*-
"""
설문 완료 품질 평가 (내부 검증 · 실제 데이터 불필요)
====================================================
output/responses/<provider>/*.json (없으면 통합 JSON)을 읽어 4개 층위를 평가:

  ① 무결성        : 완료율·파싱실패·오류·이슈, 문항별 이슈 빈도
  ② 사람다움      : 응답자별 리커트 SD(직선응답), 문항별 척도 사용 폭
  ③ 페르소나 충실도: 합성인구 속성 ↔ 응답 상관 (기대 방향 성립 여부)
  ④ 조건 효과·독립성: S0~S4 / N0~N2 조작 점검, effect size, 순서(carryover) 점검

결과 → output/evaluation_report_YYYYMMDD_HHMMSS.xlsx (다중 시트) + 콘솔 요약

사용:
    python evaluate.py                       # output/ 자동 탐색
    python evaluate.py --provider claude
    python evaluate.py --results-dir output --population data/synthetic_population_30km.xlsx
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from validate import LIKERT_TOP_LEVEL, LIKERT_WITH_NA, NA_CODE_ITEMS, validate_response

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE_DIR = Path(__file__).parent

# 지식 문항 정답 (survey.py 문항 정의 기준)
B_CORRECT = {"B1": 1, "B2": 2, "B3": 2, "B4": 1}
S_CONDS = ["S0", "S1", "S2", "S3", "S4"]
N_CONDS = ["N0", "N1", "N2"]


# ============================================================
# 데이터 로딩
# ============================================================

def load_records(results_dir: Path, provider: str | None) -> list[dict[str, Any]]:
    resp_root = results_dir / "responses"
    records: list[dict[str, Any]] = []
    if resp_root.exists():
        prov_dirs = [resp_root / provider] if provider else [d for d in resp_root.iterdir() if d.is_dir()]
        for d in prov_dirs:
            for fp in sorted(d.glob("*.json")):
                try:
                    records.append(json.load(open(fp, encoding="utf-8")))
                except Exception:
                    continue
    if records:
        return records

    # 폴백: 최신 통합 JSON
    combined = sorted(results_dir.glob("v3_survey_results_*.json"))
    if combined:
        data = json.load(open(combined[-1], encoding="utf-8"))
        if provider:
            data = [r for r in data if r.get("provider") == provider]
        return data
    return []


def recompute_issues(records: list[dict[str, Any]]) -> None:
    """저장된 _issues 대신 현재(수정된) 검증 규칙으로 재계산해 r['_eval_issues'] 부착."""
    for r in records:
        answers = r.get("answers")
        if r.get("_parse_error"):
            r["_eval_issues"] = ["JSON 파싱 실패"]
        elif "error" in r:
            r["_eval_issues"] = [f"API 오류: {r['error']}"]
        elif answers:
            r["_eval_issues"] = validate_response(answers)
        else:
            r["_eval_issues"] = r.get("_issues", [])


def to_frame(records: list[dict[str, Any]]) -> pd.DataFrame:
    """레코드 → 분석용 평탄 프레임 (문항 + 시나리오 공통문항 + 파생속성)."""
    rows: list[dict[str, Any]] = []
    for r in records:
        answers = r.get("answers") or {}
        issues = r.get("_eval_issues", r.get("_issues", []))
        if r.get("_parse_error"):
            status = "PARSE_FAIL"
        elif "error" in r:
            status = "ERROR"
        elif issues:
            status = "ISSUES"
        elif answers:
            status = "OK"
        else:
            status = "EMPTY"

        m = r.get("_meta", {})
        row: dict[str, Any] = {
            "person_id": str(r.get("person_id")),
            "provider": r.get("provider"),
            "status": status,
            "n_issues": len(r.get("_eval_issues", r.get("_issues", []))),
            "retries": m.get("retries"),
            "latency_sec": m.get("latency_sec"),
            "cache_read": m.get("cache_read"),
            "cache_write": m.get("cache_write"),
        }

        # [260901_1] 응답자별 S조건 제시 순서 (분리 호출 + 순서 무작위화).
        # 없으면(260729_1/2 저장본) S0~S4 고정 순서로 간주한다.
        order = r.get("_scenario_order") or ["S0", "S1", "S2", "S3", "S4"]
        for pos, cond in enumerate(order):
            row[f"_order__{cond}"] = pos

        # top-level 문항 (리스트/딕셔너리 제외)
        for k, v in answers.items():
            if k in ("official_scenarios", "information_scenarios"):
                continue
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                # '해당 없음' 코드(K1~K7=6)는 척도값이 아니므로 결측 처리하고 별도 플래그로 남긴다
                if k in NA_CODE_ITEMS and v == NA_CODE_ITEMS[k]:
                    row[k] = np.nan
                    row[f"{k}__na"] = 1
                else:
                    row[k] = v
                    if k in NA_CODE_ITEMS:
                        row[f"{k}__na"] = 0

        # 지식 점수 (B1~B4 정답 수)
        row["B_correct"] = sum(1 for k, c in B_CORRECT.items() if answers.get(k) == c) \
            if all(k in answers for k in B_CORRECT) else np.nan

        # 공식 시나리오 공통/특수 문항
        off = answers.get("official_scenarios", {})
        if isinstance(off, dict):
            for s in S_CONDS:
                b = off.get(s, {})
                if isinstance(b, dict):
                    for key in ("F6", "F7", "F8", "F12", "F13", "F14", "F18", "F21", "F24", "F27"):
                        if isinstance(b.get(key), (int, float)) and not isinstance(b.get(key), bool):
                            row[f"{key}__{s}"] = b[key]

        # 정보환경 시나리오 (M1~M6)
        info = answers.get("information_scenarios", {})
        if isinstance(info, dict):
            for n in N_CONDS:
                b = info.get(n, {})
                if isinstance(b, dict):
                    for key, val in b.items():
                        if isinstance(val, (int, float)) and not isinstance(val, bool):
                            row[key] = val

        # 파생 속성
        for k, v in (r.get("derived_attributes") or {}).items():
            row[f"d_{k}"] = v

        rows.append(row)
    return pd.DataFrame(rows)


def merge_population(df: pd.DataFrame, pop_path: Path) -> pd.DataFrame:
    """person_id 로 합성인구 속성 병합 (페르소나 충실도 분석용)."""
    try:
        pop = pd.read_excel(pop_path, sheet_name="합성인구")
    except Exception:
        return df
    keep = ["person_id", "방사능지식(0-100)", "정부신뢰도(1-5)", "SNS의존도(1-5)",
            "그림자대피_촉발경로", "P_t0_초기대피성향", "원전거리_km", "차량보유", "대피유형"]
    keep = [c for c in keep if c in pop.columns]
    pop = pop[keep].copy()
    pop["person_id"] = pop["person_id"].astype(str)
    return df.merge(pop, on="person_id", how="left", suffixes=("", "_pop"))


# ============================================================
# ① 무결성
# ============================================================

_ISSUE_KEY_RE = re.compile(r"(?:누락:\s*)?([\w.]+?)(?:=|\s|$)")


def eval_integrity(df: pd.DataFrame, records: list[dict[str, Any]]) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    n = len(df)
    ok = int((df["status"] == "OK").sum())
    issues = int((df["status"] == "ISSUES").sum())
    parse_fail = int((df["status"] == "PARSE_FAIL").sum())
    error = int((df["status"] == "ERROR").sum())
    completed = ok + issues  # answers 존재

    metrics = {
        "총_응답자": n,
        "완료(answers 존재)": completed,
        "완료율": round(completed / n, 4) if n else 0,
        "검증통과(이슈0)": ok,
        "검증통과율": round(ok / n, 4) if n else 0,
        "이슈_있음": issues,
        "파싱실패": parse_fail,
        "API오류": error,
        "이슈율": round((issues + parse_fail + error) / n, 4) if n else 0,
        "평균_이슈수": round(df["n_issues"].mean(), 3) if n else 0,
        "평균_재시도": round(pd.to_numeric(df["retries"], errors="coerce").mean(), 3),
        "평균_지연초": round(pd.to_numeric(df["latency_sec"], errors="coerce").mean(), 2),
    }
    cr = pd.to_numeric(df["cache_read"], errors="coerce").fillna(0)
    metrics["캐시적중_응답비율"] = round((cr > 0).mean(), 4) if n else 0

    summary = pd.DataFrame([{"지표": k, "값": v} for k, v in metrics.items()])

    # 문항별 이슈 빈도
    counter: dict[str, int] = {}
    for r in records:
        for msg in r.get("_eval_issues", r.get("_issues", [])):
            mobj = _ISSUE_KEY_RE.search(str(msg))
            key = mobj.group(1) if mobj else str(msg)[:30]
            counter[key] = counter.get(key, 0) + 1
    issue_freq = pd.DataFrame(
        sorted(({"문항/키": k, "이슈_건수": v} for k, v in counter.items()),
               key=lambda x: -x["이슈_건수"])
    ) if counter else pd.DataFrame(columns=["문항/키", "이슈_건수"])

    return summary, issue_freq, metrics


# ============================================================
# ② 사람다움 (직선응답 · 척도 사용 폭)
# ============================================================

def eval_humanlike(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    likert_cols = [c for c in LIKERT_TOP_LEVEL if c in df.columns]
    sub = df[df["status"].isin(["OK", "ISSUES"])]
    mat = sub[likert_cols].apply(pd.to_numeric, errors="coerce")

    row_sd = mat.std(axis=1, ddof=0)
    row_nunique = mat.nunique(axis=1)
    valid = row_sd.dropna()
    n = len(valid)

    metrics = {
        "분석_응답자수": n,
        "리커트_문항수": len(likert_cols),
        "응답자별_SD_평균": round(valid.mean(), 3) if n else 0,
        "응답자별_SD_중앙값": round(valid.median(), 3) if n else 0,
        "직선응답_SD<0.5_비율": round((valid < 0.5).mean(), 4) if n else 0,
        "직선응답_SD==0_비율": round((valid == 0).mean(), 4) if n else 0,
        "평균_사용척도값수(1~5중)": round(row_nunique.dropna().mean(), 2) if n else 0,
    }
    summary = pd.DataFrame([{"지표": k, "값": v} for k, v in metrics.items()])

    # 문항별 척도 사용 분포 (1~5 비율 + 최빈 몰림)
    dist_rows = []
    for c in likert_cols:
        col = pd.to_numeric(sub[c], errors="coerce").dropna()
        if col.empty:
            continue
        vc = col.value_counts(normalize=True)
        rec = {"문항": c, "n": int(col.count())}
        for v in range(1, 6):
            rec[f"p{v}"] = round(float(vc.get(v, 0.0)), 3)
        rec["최빈비율"] = round(float(vc.max()), 3)
        rec["표준편차"] = round(float(col.std(ddof=0)), 3)
        dist_rows.append(rec)
    item_dist = pd.DataFrame(dist_rows)
    return summary, item_dist, metrics


# ============================================================
# ②-b '해당 없음' 응답 점검 (K1~K7: 차량 미운전자)
# ============================================================

def eval_na_codes(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """K1~K7 의 '해당 없음'(6) 비율과, 차량보유 속성과의 정합성을 본다."""
    sub = df[df["status"].isin(["OK", "ISSUES"])]
    na_cols = [f"{k}__na" for k in LIKERT_WITH_NA if f"{k}__na" in sub.columns]
    if not na_cols:
        return pd.DataFrame(columns=["문항", "해당없음_건수", "해당없음_비율", "유효응답"]), {}

    rows = []
    for k in LIKERT_WITH_NA:
        col = f"{k}__na"
        if col not in sub.columns:
            continue
        s = pd.to_numeric(sub[col], errors="coerce").fillna(0)
        rows.append({"문항": k, "해당없음_건수": int(s.sum()),
                     "해당없음_비율": round(float(s.mean()), 4),
                     "유효응답": int(pd.to_numeric(sub[k], errors="coerce").notna().sum())})
    tbl = pd.DataFrame(rows)

    na_mat = sub[na_cols].apply(pd.to_numeric, errors="coerce").fillna(0)
    all_na = na_mat.sum(axis=1) == len(na_cols)
    metrics = {
        "문항평균_해당없음_비율": round(float(tbl["해당없음_비율"].mean()), 4) if len(tbl) else 0,
        "전문항_해당없음(차량미운전)_인원": int(all_na.sum()),
        "전문항_해당없음_비율": round(float(all_na.mean()), 4),
        "일부문항만_해당없음_인원": int(((na_mat.sum(axis=1) > 0) & ~all_na).sum()),
    }
    # 차량보유 속성과의 정합성 (합성인구 병합된 경우)
    if "차량보유" in sub.columns:
        no_car = sub["차량보유"].astype(str).eq("미보유")
        metrics["차량_미보유_인원"] = int(no_car.sum())
        metrics["미보유중_전문항해당없음_비율"] = round(float(all_na[no_car].mean()), 4) if no_car.any() else np.nan
        metrics["보유중_전문항해당없음_비율"] = round(float(all_na[~no_car].mean()), 4) if (~no_car).any() else np.nan
    return tbl, metrics


# ============================================================
# ③ 페르소나 충실도 (기대 방향 상관)
# ============================================================

def _spearman(df: pd.DataFrame, xcol: str, ycol: str) -> tuple[float, float, int]:
    if xcol not in df.columns or ycol not in df.columns:
        return (np.nan, np.nan, 0)
    d = df[[xcol, ycol]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(d) < 3 or d[xcol].nunique() < 2 or d[ycol].nunique() < 2:
        return (np.nan, np.nan, len(d))
    r, p = stats.spearmanr(d[xcol], d[ycol])
    return (round(float(r), 3), round(float(p), 4), len(d))


def eval_persona_fidelity(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    # E5·E6 평균, F6(S0) 준비
    for base in ["E5", "E6"]:
        if base not in df.columns:
            df[base] = np.nan
    df["_E56"] = df[["E5", "E6"]].apply(pd.to_numeric, errors="coerce").mean(axis=1)

    # (x 페르소나속성, y 응답, 기대부호)
    pairs = [
        ("방사능지식(0-100)", "B_correct", "+", "지식↔B1~4 정답수"),
        ("정부신뢰도(1-5)", "_E56", "+", "정부신뢰↔E5·E6"),
        ("정부신뢰도(1-5)", "B5", "+", "정부신뢰↔B5(원전안전)"),
        ("SNS의존도(1-5)", "E3", "+", "SNS의존↔E3(SNS편향)"),
        ("SNS의존도(1-5)", "M1", "+", "SNS의존↔M1(익명SNS신뢰)"),
        ("P_t0_초기대피성향", "F1", "+", "P_t0↔F1(t0대피의향)"),
        ("P_t0_초기대피성향", "F6__S0", "+", "P_t0↔F6(S0대피의향)"),
        ("원전거리_km", "C5", "-", "거리↔C5(거주지영향가능성)"),
    ]
    rows = []
    for xcol, ycol, sign, label in pairs:
        r, p, k = _spearman(df, xcol, ycol)
        if np.isnan(r):
            verdict = "N/A"
        else:
            dir_ok = (r > 0) if sign == "+" else (r < 0)
            strong = abs(r) >= 0.1
            verdict = "OK" if (dir_ok and strong) else ("방향OK(약함)" if dir_ok else "FAIL(역방향)")
        rows.append({"관계": label, "x(페르소나)": xcol, "y(응답)": ycol,
                     "기대부호": sign, "Spearman_r": r, "p": p, "n": k, "판정": verdict})
    corr_tbl = pd.DataFrame(rows)

    # 촉발경로별 집단 평균 (저항형→reactance↑, 위협과잉→위협인식↑)
    grp_rows = []
    if "그림자대피_촉발경로" in df.columns:
        c_threat = [f"C{i}" for i in range(1, 9) if f"C{i}" in df.columns]
        tmp = df.copy()
        tmp["_위협인식"] = tmp[c_threat].apply(pd.to_numeric, errors="coerce").mean(axis=1) if c_threat else np.nan
        tmp["_reactance"] = pd.to_numeric(tmp.get("d_reactance"), errors="coerce")
        for path, g in tmp.groupby("그림자대피_촉발경로"):
            grp_rows.append({
                "촉발경로": path, "n": len(g),
                "reactance_평균": round(g["_reactance"].mean(), 2),
                "위협인식(C1-8)_평균": round(g["_위협인식"].mean(), 2),
                "F6(S0)_평균": round(pd.to_numeric(g.get("F6__S0"), errors="coerce").mean(), 2),
            })
    grp_tbl = pd.DataFrame(grp_rows)

    n_ok = int((corr_tbl["판정"] == "OK").sum())
    n_eval = int((corr_tbl["판정"] != "N/A").sum())
    metrics = {"상관_평가쌍": n_eval, "기대방향+유의(OK)": n_ok,
               "OK비율": round(n_ok / n_eval, 3) if n_eval else 0}
    return corr_tbl, grp_tbl, metrics


# ============================================================
# ④ 조건 효과 · 독립성
# ============================================================

def _eta_squared(groups: list[np.ndarray]) -> float:
    groups = [g[~np.isnan(g)] for g in groups if len(g)]
    allv = np.concatenate(groups) if groups else np.array([])
    if len(allv) < 2:
        return np.nan
    grand = allv.mean()
    ssb = sum(len(g) * (g.mean() - grand) ** 2 for g in groups if len(g))
    sst = ((allv - grand) ** 2).sum()
    return round(float(ssb / sst), 4) if sst > 0 else np.nan


def _cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a[~np.isnan(a)], b[~np.isnan(b)]
    if len(a) < 2 or len(b) < 2:
        return np.nan
    na, nb = len(a), len(b)
    sp = np.sqrt(((na - 1) * a.var(ddof=1) + (nb - 1) * b.var(ddof=1)) / (na + nb - 2))
    return round(float((a.mean() - b.mean()) / sp), 3) if sp > 0 else np.nan


def eval_condition_effects(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    # (a) S조건별 F6 평균
    f6_cols = {s: f"F6__{s}" for s in S_CONDS}
    means = {}
    arrays = {}
    for s, c in f6_cols.items():
        col = pd.to_numeric(df.get(c), errors="coerce") if c in df.columns else pd.Series(dtype=float)
        arrays[s] = col.dropna().to_numpy()
        means[s] = round(col.mean(), 3) if len(col.dropna()) else np.nan
    s_rows = [{"조건": s, "F6평균": means[s], "n": len(arrays[s]),
               "S0대비차": (round(means[s] - means["S0"], 3) if not np.isnan(means.get(s, np.nan)) and not np.isnan(means.get("S0", np.nan)) else np.nan)}
              for s in S_CONDS]
    s_tbl = pd.DataFrame(s_rows)
    eta2_S = _eta_squared([arrays[s] for s in S_CONDS])
    d_S1_S0 = _cohens_d(arrays.get("S0", np.array([])), arrays.get("S1", np.array([])))  # S0-S1
    d_S2_S0 = _cohens_d(arrays.get("S0", np.array([])), arrays.get("S2", np.array([])))

    # (b) N조건: 대피의향 증가 문항 (M2,M4,M6), 신뢰이동 (M1,M3,M5)
    n_map = {"N0": ("M1", "M2"), "N1": ("M3", "M4"), "N2": ("M5", "M6")}
    n_rows = []
    for n, (trust_k, intent_k) in n_map.items():
        n_rows.append({
            "조건": n,
            "신뢰이동(→SNS/지인)_평균": round(pd.to_numeric(df.get(trust_k), errors="coerce").mean(), 3),
            "대피의향증가_평균": round(pd.to_numeric(df.get(intent_k), errors="coerce").mean(), 3),
        })
    n_tbl = pd.DataFrame(n_rows)

    # (c) 순서(carryover) 점검: 실제 제시순서 ↔ F6  pooled Spearman
    # [260901_1] 260729_1/2 는 제시 순서가 S0→S4 로 고정이어서 순서 효과와 조건 효과가
    # 분리되지 않았다. 분리 호출 + 순서 무작위화 이후에는 응답자마다 순서가 다르므로
    # `_order__S*` 열(레코드의 _scenario_order)로 실제 순서를 쓴다.
    long_order, long_val = [], []
    for i, s in enumerate(S_CONDS):
        val = pd.to_numeric(df.get(f6_cols[s]), errors="coerce")
        if val is None or val.dropna().empty:
            continue
        oc = f"_order__{s}"
        pos = pd.to_numeric(df[oc], errors="coerce") if oc in df.columns else pd.Series(i, index=val.index)
        pair = pd.concat([pos.rename("pos"), val.rename("val")], axis=1).dropna()
        long_order.extend(pair["pos"].tolist())
        long_val.extend(pair["val"].tolist())
    if len(set(long_order)) > 1 and len(long_val) > 3:
        rho_order, p_order = stats.spearmanr(long_order, long_val)
        rho_order, p_order = round(float(rho_order), 3), round(float(p_order), 4)
    else:
        rho_order, p_order = np.nan, np.nan

    # 판정
    s1_lt_s0 = (not np.isnan(means.get("S1", np.nan)) and not np.isnan(means.get("S0", np.nan)) and means["S1"] < means["S0"])
    s2_lt_s0 = (not np.isnan(means.get("S2", np.nan)) and not np.isnan(means.get("S0", np.nan)) and means["S2"] < means["S0"])
    n_inc = n_tbl["대피의향증가_평균"].is_monotonic_increasing if len(n_tbl) == 3 else False

    metrics = {
        "F6_S조건_eta2": eta2_S,
        "CohenD_S0vsS1(옥내지시)": d_S1_S0,
        "CohenD_S0vsS2(자제경고)": d_S2_S0,
        "S1<S0(옥내지시로 의향↓)": bool(s1_lt_s0),
        "S2<S0(자제경고로 의향↓)": bool(s2_lt_s0),
        "N0<N1<N2(사회압↑→의향↑)": bool(n_inc),
        "순서-F6_Spearman(≈0이면 독립)": rho_order,
        "순서_p": p_order,
    }
    return s_tbl, n_tbl, pd.DataFrame([{"지표": k, "값": v} for k, v in metrics.items()]), metrics


# ============================================================
# 메인
# ============================================================

def main() -> None:
    ap = argparse.ArgumentParser(description="설문 완료 품질 평가 (내부 검증)")
    ap.add_argument("--results-dir", default=str(BASE_DIR / "output"))
    ap.add_argument("--population", default=str(BASE_DIR / "data" / "synthetic_population_30km.xlsx"))
    ap.add_argument("--provider", default=None, help="특정 제공자만 (예: claude)")
    ap.add_argument("--out", default=None, help="리포트 경로 (기본: output/evaluation_report_*.xlsx)")
    args = ap.parse_args()

    results_dir = Path(args.results_dir)
    records = load_records(results_dir, args.provider)
    if not records:
        print(f"[오류] 평가할 응답이 없습니다: {results_dir}")
        sys.exit(1)

    recompute_issues(records)  # 현재 검증 규칙으로 이슈 재계산 (저장본의 옛 규칙 무시)
    df = to_frame(records)
    df = merge_population(df, Path(args.population))
    print(f"불러온 응답: {len(df)}건  (provider={args.provider or '전체'})\n")

    integ_sum, issue_freq, m1 = eval_integrity(df, records)
    human_sum, item_dist, m2 = eval_humanlike(df)
    na_tbl, m2b = eval_na_codes(df)
    corr_tbl, grp_tbl, m3 = eval_persona_fidelity(df)
    s_tbl, n_tbl, cond_sum, m4 = eval_condition_effects(df)

    # 콘솔 요약
    def verdict(cond: bool) -> str:
        return "✅ PASS" if cond else "⚠️ CHECK"

    print("=" * 68)
    print("설문 완료 품질 평가 — 요약")
    print("=" * 68)
    print(f"① 무결성      완료율 {m1['완료율']:.1%} · 검증통과율 {m1['검증통과율']:.1%} · 이슈율 {m1['이슈율']:.1%}  "
          f"{verdict(m1['완료율'] >= 0.99 and m1['이슈율'] <= 0.02)}")
    print(f"② 사람다움    직선응답(SD<0.5) {m2['직선응답_SD<0.5_비율']:.1%} · 평균SD {m2['응답자별_SD_평균']}  "
          f"{verdict(m2['직선응답_SD<0.5_비율'] <= 0.05)}")
    if m2b:
        extra = ""
        if "미보유중_전문항해당없음_비율" in m2b:
            extra = (f" · 차량미보유 중 {m2b['미보유중_전문항해당없음_비율']:.1%}"
                     f" / 보유 중 {m2b['보유중_전문항해당없음_비율']:.1%}")
        print(f"②-b 해당없음  K1~K7 평균 {m2b['문항평균_해당없음_비율']:.1%} · "
              f"전문항 해당없음 {m2b['전문항_해당없음_비율']:.1%}({m2b['전문항_해당없음(차량미운전)_인원']}명){extra}")
    print(f"③ 페르소나    기대방향 상관 OK {m3['기대방향+유의(OK)']}/{m3['상관_평가쌍']}  "
          f"{verdict(m3['OK비율'] >= 0.6)}")
    print(f"④ 조건효과    η²(F6)={m4['F6_S조건_eta2']} · S1<S0={m4['S1<S0(옥내지시로 의향↓)']} · "
          f"S2<S0={m4['S2<S0(자제경고로 의향↓)']} · 순서ρ={m4['순서-F6_Spearman(≈0이면 독립)']}  "
          f"{verdict(bool(m4['S1<S0(옥내지시로 의향↓)']) and bool(m4['S2<S0(자제경고로 의향↓)']))}")
    print("=" * 68)
    if m4["F6_S조건_eta2"] == 0 or (isinstance(m4["F6_S조건_eta2"], float) and m4["F6_S조건_eta2"] < 0.01):
        print("※ η²≈0 → 조건 간 F6 차이 거의 없음: LLM이 S 비네트를 반영하지 않았을 가능성 점검 필요")
    print()

    # 리포트 저장
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = Path(args.out) if args.out else results_dir / f"evaluation_report_{ts}.xlsx"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out_path, engine="openpyxl") as w:
        integ_sum.to_excel(w, sheet_name="1_무결성", index=False)
        issue_freq.to_excel(w, sheet_name="1_문항별이슈", index=False)
        human_sum.to_excel(w, sheet_name="2_사람다움", index=False)
        item_dist.to_excel(w, sheet_name="2_문항별척도분포", index=False)
        na_tbl.to_excel(w, sheet_name="2_해당없음_K1K7", index=False)
        pd.DataFrame([{"지표": k, "값": v} for k, v in m2b.items()]).to_excel(
            w, sheet_name="2_해당없음_요약", index=False)
        corr_tbl.to_excel(w, sheet_name="3_페르소나상관", index=False)
        grp_tbl.to_excel(w, sheet_name="3_촉발경로별평균", index=False)
        cond_sum.to_excel(w, sheet_name="4_조건효과요약", index=False)
        s_tbl.to_excel(w, sheet_name="4_S조건_F6평균", index=False)
        n_tbl.to_excel(w, sheet_name="4_N조건_평균", index=False)
    print(f"리포트 저장: {out_path}")


if __name__ == "__main__":
    main()
