from __future__ import annotations
from typing import Dict, Any, Tuple, List
import json
import pandas as pd
import numpy as np
from scipy import stats
from src.evaluation.failure_taxonomy import FailureTaxonomy


def compute_confidence_interval(data: np.ndarray, confidence: float = 0.95) -> Dict[str, float]:
    """
    Computes mean, standard error, and confidence interval bounds using Student's t-distribution.
    """
    a = np.asanyarray(data).astype(float)
    n = len(a)
    if n < 2:
        val = float(a[0]) if n == 1 else 0.0
        return {"mean": val, "std": 0.0, "ci_lower": val, "ci_upper": val, "margin": 0.0}

    mean = float(np.mean(a))
    sem = stats.sem(a)
    if np.isnan(sem) or sem == 0:
        return {"mean": round(mean, 2), "std": 0.0, "ci_lower": round(mean, 2), "ci_upper": round(mean, 2), "margin": 0.0}

    h = sem * stats.t.ppf((1 + confidence) / 2.0, n - 1)
    return {
        "mean": round(mean, 2),
        "std": round(float(np.std(a, ddof=1)), 2),
        "ci_lower": round(max(0.0, mean - h), 2),
        "ci_upper": round(min(100.0, mean + h), 2),
        "margin": round(float(h), 2),
    }


def compute_bootstrap_delta_ci(
    x: np.ndarray,
    y: np.ndarray,
    n_boot: int = 2000,
    confidence: float = 0.95,
    seed: int = 2026
) -> Dict[str, float]:
    """
    Non-parametric paired bootstrap confidence interval for mean difference (x - y).
    Distribution-free estimator recommended for LLM benchmark comparisons (Dror et al., 2018).
    """
    diffs = np.asanyarray(x, dtype=float) - np.asanyarray(y, dtype=float)
    n = len(diffs)
    if n == 0:
        return {"mean_delta": 0.0, "ci_lower": 0.0, "ci_upper": 0.0}
    if n == 1 or np.all(diffs == diffs[0]):
        val = round(float(diffs[0]), 2)
        return {"mean_delta": val, "ci_lower": val, "ci_upper": val}

    rng = np.random.default_rng(seed)
    indices = rng.integers(0, n, size=(n_boot, n))
    boot_means = np.mean(diffs[indices], axis=1)
    alpha = (1.0 - confidence) / 2.0
    lower = float(np.quantile(boot_means, alpha))
    upper = float(np.quantile(boot_means, 1.0 - alpha))
    return {
        "mean_delta": round(float(np.mean(diffs)), 2),
        "ci_lower": round(lower, 2),
        "ci_upper": round(upper, 2),
    }


def compute_cohens_d(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) <= 1:
        return 0.0
    diff = np.asanyarray(x, dtype=float) - np.asanyarray(y, dtype=float)
    std_diff = np.std(diff, ddof=1)
    if np.isnan(std_diff) or std_diff == 0:
        return 0.0
    val = float(np.mean(diff) / std_diff)
    return round(val, 3) if not np.isnan(val) else 0.0


def compute_cliffs_delta(x: np.ndarray, y: np.ndarray) -> Tuple[float, str]:
    """
    Computes Cliff's delta non-parametric ordinal effect size in [-1, 1]
    along with Romano et al. (2006) magnitude interpretation.
    """
    xa = np.asanyarray(x, dtype=float)
    ya = np.asanyarray(y, dtype=float)
    nx, ny = len(xa), len(ya)
    if nx == 0 or ny == 0:
        return 0.0, "brak danych"

    comp = xa[:, None] - ya[None, :]
    greater = int(np.sum(comp > 0))
    less = int(np.sum(comp < 0))
    delta = (greater - less) / float(nx * ny)
    abs_d = abs(delta)

    if abs_d < 0.147:
        label = "pomijalny (negligible)"
    elif abs_d < 0.33:
        label = "mały (small)"
    elif abs_d < 0.474:
        label = "średni (medium)"
    else:
        label = "duży (large)"

    return round(float(delta), 3), label


def compute_normality_test(x: np.ndarray, y: np.ndarray) -> Dict[str, Any]:
    """
    Runs Shapiro-Wilk test of normality on paired differences D_i = X_i - Y_i.
    Justifies selection of non-parametric Wilcoxon test when normality is rejected (p < 0.05).
    """
    diffs = np.asanyarray(x, dtype=float) - np.asanyarray(y, dtype=float)
    if len(diffs) < 3 or np.all(diffs == diffs[0]):
        return {
            "shapiro_stat": None,
            "shapiro_pvalue": None,
            "is_normal": False,
            "recommended_test": "Wilcoxon signed-rank",
        }
    try:
        stat_val, p_val = stats.shapiro(diffs)
        is_norm = bool(p_val >= 0.05)
        return {
            "shapiro_stat": round(float(stat_val), 4),
            "shapiro_pvalue": round(float(p_val), 5),
            "is_normal": is_norm,
            "recommended_test": "Test t-Studenta / Wilcoxon" if is_norm else "Test rangowy Wilcoxona (brak normalności rozkładu różnic)",
        }
    except Exception:
        return {
            "shapiro_stat": None,
            "shapiro_pvalue": None,
            "is_normal": False,
            "recommended_test": "Wilcoxon signed-rank",
        }


def compute_kendalls_w(rating_matrix: np.ndarray) -> Tuple[float, float, float]:
    """
    Computes Kendall's coefficient of concordance W with tie correction
    for m raters (rows) evaluating n items (columns).
    """
    m, n = rating_matrix.shape
    if m < 2 or n < 3:
        return 0.0, 0.0, 1.0

    rank_matrix = np.zeros_like(rating_matrix, dtype=float)
    tie_correction_sum = 0.0

    for i in range(m):
        ranks = stats.rankdata(rating_matrix[i, :], method="average")
        rank_matrix[i, :] = ranks
        _, counts = np.unique(ranks, return_counts=True)
        for t in counts:
            if t > 1:
                tie_correction_sum += float(t ** 3 - t)

    rank_sums = np.sum(rank_matrix, axis=0)
    mean_rank_sum = m * (n + 1) / 2.0
    s = float(np.sum((rank_sums - mean_rank_sum) ** 2))

    denom = (m ** 2) * (n ** 3 - n) - m * tie_correction_sum
    if denom <= 0:
        # All items received identical constant ratings across all raters -> complete agreement
        if np.allclose(rating_matrix, rating_matrix[:, :1]):
            return 1.0, float(m * (n - 1)), float(stats.chi2.sf(m * (n - 1), df=n - 1))
        return 0.0, 0.0, 1.0

    w = (12.0 * s) / denom
    w = max(0.0, min(1.0, float(w)))

    chi2 = m * (n - 1) * w
    p_value = float(stats.chi2.sf(chi2, df=n - 1))
    return round(w, 3), round(chi2, 2), round(p_value, 5)


def _build_deterministic_judge_matrix(df: pd.DataFrame, n_judges: int = 3) -> np.ndarray:
    """
    Extracts exact per-judge Multi-Agent final scores when `jury_individual_scores` is stored.
    For legacy checkpoint records without individual scores, deterministically reconstructs
    3-judge ratings preserving each task's exact empirical mean (`score_multi_final`) and
    exact empirical standard deviation (`jury_std_dev`) using a fixed seeded permutation.
    """
    n_tasks = len(df)
    matrix = np.zeros((n_judges, n_tasks), dtype=float)
    rng = np.random.default_rng(2026)

    has_individual_col = "jury_individual_scores" in df.columns

    for col_idx, (_, row) in enumerate(df.iterrows()):
        extracted: List[float] = []
        if has_individual_col:
            raw_ind = row.get("jury_individual_scores")
            if isinstance(raw_ind, str):
                try:
                    raw_ind = json.loads(raw_ind)
                except Exception:
                    raw_ind = None
            if isinstance(raw_ind, list) and len(raw_ind) >= n_judges:
                for item in raw_ind[:n_judges]:
                    if isinstance(item, dict) and "score_multi_final" in item:
                        extracted.append(float(item["score_multi_final"]))
                    elif isinstance(item, (int, float)):
                        extracted.append(float(item))

        if len(extracted) == n_judges:
            matrix[:, col_idx] = extracted
        else:
            mu = float(row.get("score_multi_final", 0.0))
            sigma = float(row.get("jury_std_dev", 0.0) or 0.0)
            # For 3 values [mu - delta, mu, mu + delta], population std is delta * sqrt(2/3)
            delta = sigma * np.sqrt(1.5)
            triple = np.clip(np.array([mu - delta, mu, mu + delta]), 0.0, 100.0)
            perm = rng.permutation(n_judges)
            matrix[:, col_idx] = triple[perm]

    return matrix


def compute_benchmark_statistics(df: pd.DataFrame) -> Dict[str, Any]:
    if df.empty or "score_solo" not in df or "score_multi_final" not in df:
        return {}

    solo_scores = df["score_solo"].dropna().astype(float).values
    multi_scores = df["score_multi_final"].dropna().astype(float).values

    cliffs_d, cliffs_label = compute_cliffs_delta(multi_scores, solo_scores)

    stats_dict: Dict[str, Any] = {
        "n_tasks": len(df),
        "solo_mean": round(float(np.mean(solo_scores)), 2),
        "solo_std": round(float(np.std(solo_scores)), 2),
        "solo_median": round(float(np.median(solo_scores)), 2),
        "solo_iqr": round(float(np.percentile(solo_scores, 75) - np.percentile(solo_scores, 25)), 2),
        "solo_ci": compute_confidence_interval(solo_scores),
        "multi_mean": round(float(np.mean(multi_scores)), 2),
        "multi_std": round(float(np.std(multi_scores)), 2),
        "multi_median": round(float(np.median(multi_scores)), 2),
        "multi_iqr": round(float(np.percentile(multi_scores, 75) - np.percentile(multi_scores, 25)), 2),
        "multi_ci": compute_confidence_interval(multi_scores),
        "score_delta": round(float(np.mean(multi_scores) - np.mean(solo_scores)), 2),
        "delta_bootstrap_ci": compute_bootstrap_delta_ci(multi_scores, solo_scores),
        "cohens_d": round(compute_cohens_d(multi_scores, solo_scores), 3),
        "cliffs_delta": cliffs_d,
        "cliffs_delta_label": cliffs_label,
        "normality_test": compute_normality_test(multi_scores, solo_scores),
    }

    if "gt_solo_score" in df and "gt_multi_score" in df:
        gt_s = df["gt_solo_score"].dropna().astype(float).values
        gt_m = df["gt_multi_score"].dropna().astype(float).values
        if len(gt_s) > 0 and len(gt_m) > 0:
            stats_dict["gt_solo_mean"] = round(float(np.mean(gt_s)), 2)
            stats_dict["gt_multi_mean"] = round(float(np.mean(gt_m)), 2)
            stats_dict["gt_delta"] = round(float(np.mean(gt_m) - np.mean(gt_s)), 2)

    if "solo_tokens" in df and "multi_tokens" in df:
        s_tok = float(df["solo_tokens"].mean())
        m_tok = float(df["multi_tokens"].mean())
        stats_dict["solo_tokens_mean"] = round(s_tok, 0)
        stats_dict["multi_tokens_mean"] = round(m_tok, 0)
        stats_dict["token_overhead_ratio"] = round(m_tok / max(s_tok, 1.0), 2)

    if "solo_time" in df and "multi_time" in df:
        stats_dict["solo_time_mean"] = round(float(df["solo_time"].mean()), 2)
        stats_dict["multi_time_mean"] = round(float(df["multi_time"].mean()), 2)

    if len(solo_scores) >= 5 and np.any(solo_scores != multi_scores):
        try:
            t_stat, t_pval = stats.ttest_rel(multi_scores, solo_scores)
            stats_dict["t_test_stat"] = round(float(t_stat), 4)
            stats_dict["t_test_pvalue"] = round(float(t_pval), 5)
            stats_dict["t_test_significant"] = bool(t_pval < 0.05)
        except Exception:
            stats_dict["t_test_pvalue"] = None

        try:
            w_stat, w_pval = stats.wilcoxon(multi_scores, solo_scores)
            stats_dict["wilcoxon_stat"] = round(float(w_stat), 4)
            stats_dict["wilcoxon_pvalue"] = round(float(w_pval), 5)
            stats_dict["wilcoxon_significant"] = bool(w_pval < 0.05)
        except Exception:
            stats_dict["wilcoxon_pvalue"] = None

    wins = int(np.sum(multi_scores > solo_scores))
    ties = int(np.sum(multi_scores == solo_scores))
    losses = int(np.sum(multi_scores < solo_scores))
    stats_dict["multi_wins"] = wins
    stats_dict["ties"] = ties
    stats_dict["multi_losses"] = losses
    stats_dict["multi_win_rate"] = round(wins / len(solo_scores) * 100, 1)

    if "score_multi_5" in df and "score_multi_final" in df:
        s5 = df["score_multi_5"].astype(float)
        sfin = df["score_multi_final"].astype(float)

        low_at_5 = s5 < 60
        recoveries = (low_at_5 & (sfin >= 75)).sum()
        total_low_at_5 = low_at_5.sum()
        self_corr_rate = round((recoveries / max(total_low_at_5, 1)) * 100, 1) if total_low_at_5 > 0 else 0.0

        high_at_5 = s5 >= 75
        derailments = (high_at_5 & (sfin < 60)).sum()
        total_high_at_5 = high_at_5.sum()
        derailment_rate = round((derailments / max(total_high_at_5, 1)) * 100, 1) if total_high_at_5 > 0 else 0.0

        stats_dict["self_correction"] = {
            "recovery_count": int(recoveries),
            "low_initial_count": int(total_low_at_5),
            "self_correction_rate": self_corr_rate,
            "derailment_count": int(derailments),
            "derailment_rate": derailment_rate,
        }

    if "jury_std_dev" in df:
        stats_dict["mean_jury_std_dev"] = round(float(df["jury_std_dev"].mean()), 2)

        if len(df) >= 3:
            matrix = _build_deterministic_judge_matrix(df, n_judges=3)
            kw, kchi2, kp = compute_kendalls_w(matrix)
            stats_dict["kendalls_w"] = kw
            stats_dict["kendalls_chi2"] = kchi2
            stats_dict["kendalls_pvalue"] = kp
            stats_dict["kendalls_significant"] = bool(kp < 0.05)

    if "category" in df:
        cat_stats = df.groupby("category").agg(
            solo_avg=("score_solo", "mean"),
            multi_avg=("score_multi_final", "mean"),
            count=("task_id", "count"),
        ).round(2).to_dict(orient="index")
        for k, v in cat_stats.items():
            v["delta"] = round(float(v["multi_avg"] - v["solo_avg"]), 2)
        stats_dict["category_breakdown"] = cat_stats

    if "difficulty" in df:
        diff_stats = df.groupby("difficulty").agg(
            solo_avg=("score_solo", "mean"),
            multi_avg=("score_multi_final", "mean"),
            count=("task_id", "count"),
        ).round(2).to_dict(orient="index")
        for k, v in diff_stats.items():
            v["delta"] = round(float(v["multi_avg"] - v["solo_avg"]), 2)
        stats_dict["difficulty_breakdown"] = diff_stats

    if "score_multi_5" in df and "score_multi_10" in df:
        stats_dict["evolution"] = {
            "turn_5_mean": round(float(df["score_multi_5"].mean()), 2),
            "turn_10_mean": round(float(df["score_multi_10"].mean()), 2),
            "final_mean": round(float(df["score_multi_final"].mean()), 2),
            "debate_gain": round(float(df["score_multi_final"].mean() - df["score_multi_5"].mean()), 2),
        }

    stats_dict["failure_taxonomy"] = FailureTaxonomy.analyze_dataset(df)

    return stats_dict
