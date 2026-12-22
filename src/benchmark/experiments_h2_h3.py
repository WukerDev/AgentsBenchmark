"""
AiAgents Benchmark - Dedicated Pipelines & Aggregators for Master's Hypotheses H2 & H3
1. H2 (Compute/Token Parity): Evaluates Solo Reflexion and Solo Best-of-3 WITHOUT
   redundantly re-running Multi-Agent Swarm, comparing all 4 paradigms side-by-side.
2. H3 (Ablation Study): Runs and aggregates cognitive role ablations (no_devil,
   no_fact_checker, no_coder_qa, minimal_triad vs full_swarm) on a stratified subset
   or full corpus, generating LaTeX tables and 300 DPI figures automatically.
"""
from __future__ import annotations
import json
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
import httpx
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.config import config, BASE_DIR, CONFIG_DIR, RESULTS_DIR
from src.agents.baselines import SoloReflexionRunner, SoloBestOfNRunner
from src.benchmark.ablation import ABLATION_VARIANTS, create_ablation_runner
from src.evaluation.jury import LLMJury
from src.evaluation.ground_truth import GroundTruthVerifier
from src.hardware.telemetry import prevent_system_sleep
from src.storage.checkpoint import CheckpointManager

# Stratified 10-task diagnostic subset spanning all cognitive domains & traps
DIAGNOSTIC_SUBSET_10: List[str] = [
    "task_02_monty_hall_100",
    "task_04_collatz_conjecture",
    "task_06_relativity",
    "task_08_probability_boy",
    "task_09_logic_grid",
    "task_10_trick_math",
    "task_19_graph_routing",
    "task_20_vigenere_crypto",
    "task_28_local_finance_margin",
    "task_35_sql_injection_defense",
]


def _load_tasks_map() -> Dict[str, Dict[str, Any]]:
    tasks_file = CONFIG_DIR / "tasks.json"
    if not tasks_file.exists():
        tasks_file = BASE_DIR / "tasks.json"
    with open(tasks_file, "r", encoding="utf-8") as f:
        tasks = json.load(f)
    return {t["id"]: t for t in tasks}


# ==============================================================================
# HYPOTHESIS H2: SOLO REACT vs REFLEXION vs BEST-OF-3 vs MULTI-AGENT SWARM
# ==============================================================================

def get_h2_checkpoint_path(dry_run: bool = False) -> Path:
    return RESULTS_DIR / ("checkpoint_h2_baselines_dry_run.jsonl" if dry_run else "checkpoint_h2_baselines.jsonl")


def run_h2_baselines_study(
    provider: Optional[str] = None,
    task_ids: Optional[List[str]] = None,
    use_subset_10: bool = False,
    resume: bool = True,
    dry_run: bool = False,
    on_event: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> Dict[str, Any]:
    """
    Runs ONLY Solo Reflexion and Solo Best-of-3 on target tasks, pairing them with
    existing Solo ReAct and Multi-Agent Swarm measurements from checkpoint.jsonl.
    """
    prov = provider or config.system.default_provider
    tasks_map = _load_tasks_map()

    if task_ids:
        selected_ids = [tid for tid in task_ids if tid in tasks_map]
    elif use_subset_10:
        selected_ids = [tid for tid in DIAGNOSTIC_SUBSET_10 if tid in tasks_map]
    else:
        selected_ids = list(tasks_map.keys())

    h2_chk_path = get_h2_checkpoint_path(dry_run=dry_run)
    chk_mgr = CheckpointManager(h2_chk_path)
    if not resume and not dry_run and h2_chk_path.exists():
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(h2_chk_path, h2_chk_path.parent / f"{h2_chk_path.stem}_backup_{ts}.jsonl")
        chk_mgr.clear()
    completed = chk_mgr.load_completed_tasks() if resume else {}

    reflexion_runner = SoloReflexionRunner(provider=prov)
    best_of_n_runner = SoloBestOfNRunner(provider=prov, n_samples=3)
    jury = LLMJury(provider=prov)

    total = len(selected_ids)
    for idx, tid in enumerate(selected_ids):
        if should_stop and should_stop():
            if on_event:
                on_event("stopped", {"message": "Zatrzymano badanie H2 Baselines."})
            break

        if tid in completed:
            continue

        task = tasks_map[tid]
        pct = round((idx / max(total, 1)) * 100.0, 1)
        if on_event:
            on_event(
                "task_start",
                {"task_id": tid, "index": idx + 1, "total": total, "category": f"H2 Baselines ({task.get('category', '')})", "percent": pct},
            )

        if dry_run:
            time.sleep(0.1)
            rec = {
                "task_id": tid,
                "category": task.get("category", ""),
                "difficulty": task.get("difficulty", "medium"),
                "score_reflexion": 76.0,
                "gt_reflexion_score": 100,
                "hallucination_reflexion": False,
                "reflexion_tokens": 2650,
                "reflexion_time": 42.5,
                "reflexion_cost_usd": 0.0066,
                "score_best_of_3": 79.5,
                "gt_best_of_3_score": 100,
                "hallucination_best_of_3": False,
                "best_of_3_tokens": 3400,
                "best_of_3_time": 55.0,
                "best_of_3_cost_usd": 0.0085,
            }
        else:
            if on_event:
                on_event("step", {"step": f"[H2 {idx+1}/{total}] {tid}: Uruchamiam Solo Reflexion...", "percent": pct})
            refl_res = reflexion_runner.run(task["query"])
            refl_eval = jury.evaluate_single_candidate(task["query"], task.get("expected_answer", ""), refl_res["final_answer"])
            gt_refl, _, _ = GroundTruthVerifier.verify(tid, refl_res["final_answer"])

            if on_event:
                on_event("step", {"step": f"[H2 {idx+1}/{total}] {tid}: Uruchamiam Solo Best-of-3 (T=0.7)...", "percent": pct})
            bon_res = best_of_n_runner.run(task["query"])
            bon_eval = jury.evaluate_single_candidate(task["query"], task.get("expected_answer", ""), bon_res["final_answer"])
            gt_bon, _, _ = GroundTruthVerifier.verify(tid, bon_res["final_answer"])

            rec = {
                "task_id": tid,
                "category": task.get("category", ""),
                "difficulty": task.get("difficulty", "medium"),
                "score_reflexion": refl_eval["score"],
                "gt_reflexion_score": gt_refl,
                "hallucination_reflexion": refl_eval["hallucination"],
                "reflexion_tokens": refl_res["tokens"],
                "reflexion_time": refl_res["total_time"],
                "reflexion_cost_usd": round(refl_res["cost"] + refl_eval["judge_cost"], 5),
                "score_best_of_3": bon_eval["score"],
                "gt_best_of_3_score": gt_bon,
                "hallucination_best_of_3": bon_eval["hallucination"],
                "best_of_3_tokens": bon_res["tokens"],
                "best_of_3_time": bon_res["total_time"],
                "best_of_3_cost_usd": round(bon_res["cost"] + bon_eval["judge_cost"], 5),
            }

        chk_mgr.save_task_result(rec)
        completed[tid] = rec
        if on_event:
            on_event(
                "task_completed",
                {
                    "task_id": tid,
                    "score_solo": rec["score_reflexion"],
                    "score_multi": rec["score_best_of_3"],
                    "percent": round(((idx + 1) / max(total, 1)) * 100.0, 1),
                },
            )

    summary = aggregate_h2_results(dry_run=dry_run)
    if not dry_run and summary.get("n_paired_tasks", 0) > 0:
        export_h2_latex_and_plot(summary)
    return summary


def aggregate_h2_results(dry_run: bool = False) -> Dict[str, Any]:
    h2_path = get_h2_checkpoint_path(dry_run=dry_run)
    main_path = BASE_DIR / config.system.checkpoint_file

    h2_map = CheckpointManager(h2_path).load_completed_tasks() if h2_path.exists() else {}
    main_map = CheckpointManager(main_path).load_completed_tasks() if main_path.exists() else {}

    if not h2_map:
        return {"available": False, "n_paired_tasks": 0, "architectures": [], "records": []}

    merged_rows: List[Dict[str, Any]] = []
    for tid, h2_rec in h2_map.items():
        base_rec = main_map.get(tid, {})
        merged_rows.append({
            "task_id": tid,
            "category": h2_rec.get("category") or base_rec.get("category", ""),
            "difficulty": h2_rec.get("difficulty") or base_rec.get("difficulty", ""),
            "score_solo": float(base_rec.get("score_solo", 0.0)),
            "gt_solo_score": float(base_rec.get("gt_solo_score", 0.0)),
            "solo_tokens": float(base_rec.get("solo_tokens", 0.0)),
            "solo_time": float(base_rec.get("solo_time", 0.0)),
            "score_reflexion": float(h2_rec.get("score_reflexion", 0.0)),
            "gt_reflexion_score": float(h2_rec.get("gt_reflexion_score", 0.0)),
            "reflexion_tokens": float(h2_rec.get("reflexion_tokens", 0.0)),
            "reflexion_time": float(h2_rec.get("reflexion_time", 0.0)),
            "score_best_of_3": float(h2_rec.get("score_best_of_3", 0.0)),
            "gt_best_of_3_score": float(h2_rec.get("gt_best_of_3_score", 0.0)),
            "best_of_3_tokens": float(h2_rec.get("best_of_3_tokens", 0.0)),
            "best_of_3_time": float(h2_rec.get("best_of_3_time", 0.0)),
            "score_swarm": float(base_rec.get("score_multi_final", 0.0)),
            "gt_swarm_score": float(base_rec.get("gt_multi_score", 0.0)),
            "swarm_tokens": float(base_rec.get("multi_tokens", 0.0)),
            "swarm_time": float(base_rec.get("multi_time", 0.0)),
        })

    df = pd.DataFrame(merged_rows)
    swarm_vec = df["score_swarm"].values

    specs = [
        ("solo_react", "Solo ReAct (1 próba)", "score_solo", "gt_solo_score", "solo_tokens", "solo_time"),
        ("solo_reflexion", "Solo Reflexion (Samo-krytyka)", "score_reflexion", "gt_reflexion_score", "reflexion_tokens", "reflexion_time"),
        ("solo_best_of_3", "Solo Best-of-3 (T=0.7)", "score_best_of_3", "gt_best_of_3_score", "best_of_3_tokens", "best_of_3_time"),
        ("multi_agent_swarm", "Multi-Agent Swarm (10 ról)", "score_swarm", "gt_swarm_score", "swarm_tokens", "swarm_time"),
    ]

    archs: List[Dict[str, Any]] = []
    for aid, name, s_col, gt_col, tok_col, t_col in specs:
        vec = df[s_col].values
        mean_s = float(np.mean(vec))
        mean_tok = float(np.mean(df[tok_col].values))
        mean_t = float(np.mean(df[t_col].values))
        gt_pass = float(np.mean(df[gt_col].values >= 75.0) * 100.0)
        delta_vs_swarm = round(float(np.mean(swarm_vec) - mean_s), 2)

        pval = None
        if aid != "multi_agent_swarm" and len(vec) >= 5 and np.any(swarm_vec != vec):
            try:
                _, pv = stats.wilcoxon(swarm_vec, vec)
                pval = round(float(pv), 5)
            except Exception:
                pval = None

        archs.append({
            "id": aid,
            "name": name,
            "mean_score": round(mean_s, 2),
            "std_score": round(float(np.std(vec)), 2),
            "gt_pass_rate_pct": round(gt_pass, 1),
            "mean_tokens": round(mean_tok, 0),
            "mean_time_s": round(mean_t, 1),
            "efficiency_pts_per_1k_tok": round(mean_s / max(mean_tok / 1000.0, 0.01), 2),
            "swarm_advantage_delta": delta_vs_swarm,
            "wilcoxon_p_vs_swarm": pval,
        })

    return {
        "available": True,
        "n_paired_tasks": len(df),
        "architectures": archs,
        "records": merged_rows,
    }


def export_h2_latex_and_plot(summary: Dict[str, Any]):
    archs = summary.get("architectures", [])
    if not archs:
        return

    reports_dir = RESULTS_DIR / "reports"
    figures_dir = RESULTS_DIR / "figures"
    reports_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    rows_tex = []
    for a in archs:
        p_str = f"{a['wilcoxon_p_vs_swarm']}" if a["wilcoxon_p_vs_swarm"] is not None else "referencja"
        d_str = f"+{a['swarm_advantage_delta']:.2f}" if a["swarm_advantage_delta"] > 0 else f"{a['swarm_advantage_delta']:.2f}"
        rows_tex.append(
            f"{a['name']} & {a['mean_score']:.2f} & {a['gt_pass_rate_pct']:.1f}\\% & {a['mean_tokens']:.0f} & {a['mean_time_s']:.1f}s & {d_str} & {p_str} \\\\"
        )

    tex = (
        f"""\\begin{{table}}[htbp]
\\centering
\\small
\\caption{{Weryfikacja Hipotezy $H_2$: Porównanie z zaawansowanymi baseline'ami jednoagentowymi (N={summary.get('n_paired_tasks', 0)})}}
\\label{{tab:hipoteza_h2_baselines}}
\\begin{{tabular}}{{lcccccc}}
\\hline
\\textbf{{Architektura}} & \\textbf{{Śr. Wynik}} & \\textbf{{GT Pass}} & \\textbf{{Śr. Tokeny}} & \\textbf{{Śr. Czas}} & \\textbf{{Przewaga Roju}} & \\textbf{{Wilcoxon $p$}} \\\\
\\hline
"""
        + "\n".join(rows_tex)
        + """
\\hline
\\end{tabular}
\\end{table}
"""
    )
    (reports_dir / "tabela_hipoteza_h2_baselines.tex").write_text(tex, encoding="utf-8")

    # 300 DPI Figure
    fig, ax = plt.subplots(figsize=(9, 5.2))
    names = [a["name"].replace(" (", "\n(") for a in archs]
    scores = [a["mean_score"] for a in archs]
    colors = ["#64748B", "#3B82F6", "#8B5CF6", "#10B981"]
    bars = ax.bar(names, scores, color=colors[: len(archs)], width=0.52)
    ax.set_title(f"Weryfikacja Hipotezy H2: Solo ReAct vs Reflexion vs Best-of-3 vs Swarm (N={summary.get('n_paired_tasks', 0)})")
    ax.set_ylabel("Średni Wynik Punktowy (0-100)")
    ax.set_ylim(0, 110)
    for b, a in zip(bars, archs):
        h = b.get_height()
        ax.text(
            b.get_x() + b.get_width() / 2.0,
            h + 1.8,
            f"{h:.1f} pkt\n({int(a['mean_tokens'])} tok)",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )
    plt.tight_layout()
    fig.savefig(figures_dir / "hipoteza_h2_baselines.png", dpi=300)
    plt.close(fig)


# ==============================================================================
# HYPOTHESIS H3: MULTI-AGENT ABLATION STUDY (5 COGNITIVE VARIANTS)
# ==============================================================================

def get_ablation_checkpoint_path(variant_key: str, dry_run: bool = False) -> Path:
    if variant_key == "full_swarm" and not dry_run:
        return BASE_DIR / config.system.checkpoint_file
    suffix = f"{variant_key}_dry_run" if dry_run else variant_key
    return RESULTS_DIR / f"checkpoint_ablation_{suffix}.jsonl"


def run_h3_ablation_study(
    variants: Optional[List[str]] = None,
    provider: Optional[str] = None,
    task_ids: Optional[List[str]] = None,
    use_subset_10: bool = True,
    resume: bool = True,
    dry_run: bool = False,
    on_event: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> Dict[str, Any]:
    """
    Executes systematic ablation variants on the target task subset (reusing full_swarm
    records from checkpoint.jsonl when available), then exports tabela_ablacji_h3.tex
    and hipoteza_h3_ablacja.png.
    """
    prov = provider or config.system.default_provider
    tasks_map = _load_tasks_map()

    if task_ids:
        selected_ids = [tid for tid in task_ids if tid in tasks_map]
    elif use_subset_10:
        selected_ids = [tid for tid in DIAGNOSTIC_SUBSET_10 if tid in tasks_map]
    else:
        selected_ids = list(tasks_map.keys())

    target_variants = variants or ["no_devil", "no_fact_checker", "no_coder_qa", "minimal_triad"]
    if dry_run and "full_swarm" not in target_variants:
        target_variants = ["full_swarm"] + list(target_variants)

    jury = LLMJury(provider=prov)
    total_steps = len(target_variants) * len(selected_ids)
    step_counter = 0

    for v_key in target_variants:
        if v_key not in ABLATION_VARIANTS:
            continue
        chk_path = get_ablation_checkpoint_path(v_key, dry_run=dry_run)
        chk_mgr = CheckpointManager(chk_path)
        if not resume and not dry_run and v_key != "full_swarm" and chk_path.exists():
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            shutil.copy2(chk_path, chk_path.parent / f"{chk_path.stem}_backup_{ts}.jsonl")
            chk_mgr.clear()
        completed = chk_mgr.load_completed_tasks() if resume else {}
        swarm_runner = create_ablation_runner(v_key, provider=prov)

        for tid in selected_ids:
            if should_stop and should_stop():
                if on_event:
                    on_event("stopped", {"message": "Zatrzymano badanie ablacyjne H3."})
                break

            step_counter += 1
            if tid in completed:
                continue

            task = tasks_map[tid]
            pct = round(((step_counter - 1) / max(total_steps, 1)) * 100.0, 1)
            if on_event:
                on_event(
                    "task_start",
                    {
                        "task_id": f"{v_key}:{tid}",
                        "index": step_counter,
                        "total": total_steps,
                        "category": f"Ablacja {v_key}",
                        "percent": pct,
                    },
                )

            if dry_run:
                time.sleep(0.08)
                mock_scores = {"full_swarm": 92.0, "no_devil": 83.0, "no_fact_checker": 81.0, "no_coder_qa": 64.0, "minimal_triad": 74.0}
                sc = mock_scores.get(v_key, 78.0)
                rec = {
                    "task_id": tid,
                    "ablation_variant": v_key,
                    "category": task.get("category", ""),
                    "difficulty": task.get("difficulty", "medium"),
                    "score_multi_5": max(0.0, sc - 8.0),
                    "score_multi_final": sc,
                    "gt_multi_score": 100 if sc >= 80 else 50,
                    "hallucination_multi": v_key in ("no_devil", "no_fact_checker"),
                    "multi_turns": 4 if v_key == "minimal_triad" else 6,
                    "multi_tokens": 4800 if v_key == "minimal_triad" else 9500,
                    "multi_time": 45.0,
                    "agent_path": "solver -> secretary" if v_key == "minimal_triad" else "analyst -> solver -> critic -> secretary",
                }
            else:
                group_res = swarm_runner.run(task["query"])
                eval_fin = jury.evaluate_single_candidate(task["query"], task.get("expected_answer", ""), group_res["final_answer"])
                eval_t5 = (
                    eval_fin
                    if group_res["snapshot_5"] == group_res["final_answer"]
                    else jury.evaluate_single_candidate(task["query"], task.get("expected_answer", ""), group_res["snapshot_5"])
                )
                gt_sc, _, _ = GroundTruthVerifier.verify(tid, group_res["final_answer"])
                rec = {
                    "task_id": tid,
                    "ablation_variant": v_key,
                    "category": task.get("category", ""),
                    "difficulty": task.get("difficulty", "medium"),
                    "score_multi_5": eval_t5["score"],
                    "score_multi_final": eval_fin["score"],
                    "gt_multi_score": gt_sc,
                    "hallucination_multi": eval_fin["hallucination"],
                    "multi_turns": group_res["turns"],
                    "multi_tokens": group_res["tokens"],
                    "multi_time": group_res["total_time"],
                    "agent_path": group_res["agent_path"],
                }

            chk_mgr.save_task_result(rec)
            completed[tid] = rec

    summary = aggregate_h3_ablation_results(dry_run=dry_run)
    if not dry_run and len(summary.get("variants", [])) > 1:
        export_h3_latex_and_plot(summary)
    return summary


def aggregate_h3_ablation_results(dry_run: bool = False) -> Dict[str, Any]:
    variant_summaries: List[Dict[str, Any]] = []
    full_swarm_mean: Optional[float] = None

    # Determine common evaluated task set if ablation files exist, else summarize each available file
    loaded_by_variant: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for v_key in ABLATION_VARIANTS:
        p = get_ablation_checkpoint_path(v_key, dry_run=dry_run)
        if p.exists():
            recs = CheckpointManager(p).load_completed_tasks()
            if recs:
                loaded_by_variant[v_key] = recs

    # Filter full_swarm to matching ablation tasks when comparing subset ablations fairly
    ablation_task_union = set()
    for vk, rmap in loaded_by_variant.items():
        if vk != "full_swarm":
            ablation_task_union.update(rmap.keys())

    for v_key, v_meta in ABLATION_VARIANTS.items():
        rmap = loaded_by_variant.get(v_key)
        if not rmap:
            continue

        rows = list(rmap.values())
        if v_key == "full_swarm" and ablation_task_union:
            filtered = [r for tid, r in rmap.items() if tid in ablation_task_union]
            if filtered:
                rows = filtered

        df = pd.DataFrame(rows)
        mean_sc = float(df["score_multi_final"].mean())
        if v_key == "full_swarm":
            full_swarm_mean = mean_sc

        gt_pass = float((df["gt_multi_score"].astype(float) >= 75.0).mean() * 100.0) if "gt_multi_score" in df else 0.0
        halluc_pct = float(df["hallucination_multi"].astype(bool).mean() * 100.0) if "hallucination_multi" in df else 0.0

        self_corr_pct = 0.0
        if "score_multi_5" in df:
            s5 = df["score_multi_5"].astype(float)
            sfin = df["score_multi_final"].astype(float)
            low5 = s5 < 60.0
            if low5.sum() > 0:
                self_corr_pct = float(((low5 & (sfin >= 75.0)).sum() / low5.sum()) * 100.0)

        variant_summaries.append({
            "variant_id": v_key,
            "name": v_meta["name"],
            "excluded_roles": v_meta["excluded_roles"],
            "n_tasks": len(df),
            "mean_score": round(mean_sc, 2),
            "gt_pass_rate_pct": round(gt_pass, 1),
            "hallucination_rate_pct": round(halluc_pct, 1),
            "self_correction_rate_pct": round(self_corr_pct, 1),
            "mean_turns": round(float(df["multi_turns"].mean()), 1) if "multi_turns" in df else 0.0,
            "mean_tokens": round(float(df["multi_tokens"].mean()), 0) if "multi_tokens" in df else 0.0,
            "delta_vs_full_swarm": 0.0,
        })

    if full_swarm_mean is not None:
        for item in variant_summaries:
            item["delta_vs_full_swarm"] = round(item["mean_score"] - full_swarm_mean, 2)

    return {
        "available": len(variant_summaries) > 1,
        "diagnostic_subset_10": DIAGNOSTIC_SUBSET_10,
        "variants": variant_summaries,
    }


def export_h3_latex_and_plot(summary: Dict[str, Any]):
    variants = summary.get("variants", [])
    if not variants:
        return

    reports_dir = RESULTS_DIR / "reports"
    figures_dir = RESULTS_DIR / "figures"
    reports_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    rows_tex = []
    for v in variants:
        d_val = v["delta_vs_full_swarm"]
        d_str = "referencja" if v["variant_id"] == "full_swarm" else (f"+{d_val:.2f}" if d_val > 0 else f"{d_val:.2f}")
        rows_tex.append(
            f"{v['name']} & {v['n_tasks']} & {v['mean_score']:.2f} & {d_str} & {v['hallucination_rate_pct']:.1f}\\% & {v['mean_turns']:.1f} & {v['mean_tokens']:.0f} \\\\"
        )

    tex = (
        """\\begin{table}[htbp]
\\centering
\\small
\\caption{Weryfikacja Hipotezy $H_3$: Wyniki badania ablacyjnego ról kognitywnych roju}
\\label{tab:ablacja_h3}
\\begin{tabular}{lcccccc}
\\hline
\\textbf{Wariant Ablacyjny} & \\textbf{N} & \\textbf{Śr. Wynik} & \\textbf{$\\Delta$ vs Pełny} & \\textbf{Halucynacje} & \\textbf{Śr. Tury} & \\textbf{Śr. Tokeny} \\\\
\\hline
"""
        + "\n".join(rows_tex)
        + """
\\hline
\\end{tabular}
\\end{table}
"""
    )
    (reports_dir / "tabela_ablacji_h3.tex").write_text(tex, encoding="utf-8")

    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    names = [v["name"].replace(" (", "\n(") for v in variants]
    scores = [v["mean_score"] for v in variants]
    colors = ["#10B981" if v["variant_id"] == "full_swarm" else "#F59E0B" for v in variants]
    bars = ax.bar(names, scores, color=colors, width=0.5)
    ax.set_title("Weryfikacja Hipotezy H3: Wpływ Ablacji Ról Kognitywnych na Skuteczność Roju")
    ax.set_ylabel("Średni Wynik Punktowy (0-100)")
    ax.set_ylim(0, 110)
    for b, v in zip(bars, variants):
        h = b.get_height()
        delta_lbl = "Ref." if v["variant_id"] == "full_swarm" else f"({v['delta_vs_full_swarm']:+.1f} pkt)"
        ax.text(b.get_x() + b.get_width() / 2.0, h + 1.8, f"{h:.1f}\n{delta_lbl}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    plt.tight_layout()
    fig.savefig(figures_dir / "hipoteza_h3_ablacja.png", dpi=300)
    plt.close(fig)


# ==============================================================================
# MASTER PIPELINE: ONE-COMMAND FULL THESIS SUITE (H1 + H2 + H3 + H4 + OVERLEAF)
# ==============================================================================

def ensure_ollama_ready(provider: str, dry_run: bool = False) -> bool:
    """
    Verifies local Ollama availability before launching a multi-hour run.
    If Ollama is offline, attempts to auto-launch `ollama serve` in the background
    and waits up to 12 seconds for readiness.
    """
    if dry_run or provider != "ollama":
        return True

    ollama_base = config.providers.ollama.base_url.replace("/v1", "")
    tags_url = f"{ollama_base}/api/tags"

    try:
        r = httpx.get(tags_url, timeout=2.5)
        if r.status_code == 200:
            return True
    except Exception:
        pass

    # Attempt automatic background startup of `ollama serve`
    try:
        popen_kwargs: Dict[str, Any] = {
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if sys.platform.startswith("win"):
            popen_kwargs["creationflags"] = (
                getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            )
        else:
            popen_kwargs["start_new_session"] = True

        subprocess.Popen(["ollama", "serve"], **popen_kwargs)
        for _ in range(12):
            time.sleep(1.0)
            try:
                r = httpx.get(tags_url, timeout=2.0)
                if r.status_code == 200:
                    return True
            except Exception:
                continue
    except Exception:
        pass

    raise RuntimeError(
        "Lokalny serwer Ollama jest wyłączony (http://localhost:11434) i nie udało się uruchomić go automatycznie. "
        "Włącz aplikację Ollama (lub wpisz 'ollama serve') i ponów komendę."
    )


def build_overleaf_zip_file(zip_path: Optional[Path] = None) -> Path:
    """
    Bundles all generated LaTeX tables, Chapter 5 (.tex & .md), 300 DPI figures,
    and methodology documentation into a ready-to-upload Overleaf ZIP archive.
    """
    target = zip_path or (RESULTS_DIR / "paczka_overleaf_praca_magisterska.zip")
    target.parent.mkdir(parents=True, exist_ok=True)
    reports_dir = RESULTS_DIR / "reports"
    figures_dir = RESULTS_DIR / "figures"
    doc_path = BASE_DIR / "docs" / "METODOLOGIA_BADANIA_MAGISTERSKIEGO.md"

    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        if reports_dir.exists():
            for f_item in sorted(reports_dir.glob("*.*")):
                zf.write(f_item, arcname=f"reports/{f_item.name}")
        if figures_dir.exists():
            for fig_item in sorted(figures_dir.glob("*.png")):
                zf.write(fig_item, arcname=f"figures/{fig_item.name}")
        if doc_path.exists():
            zf.write(doc_path, arcname="docs/METODOLOGIA_BADANIA_MAGISTERSKIEGO.md")
    return target


def run_full_thesis_suite(
    provider: Optional[str] = None,
    task_ids: Optional[List[str]] = None,
    resume: bool = True,
    dry_run: bool = False,
    h2_subset_10: bool = False,
    h3_subset_10: bool = True,
    no_live: bool = False,
    on_event: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> Dict[str, Any]:
    """
    Executes the complete Master's Thesis research suite end-to-end:
    Stage 1/4: H1 & H4 Main Benchmark (Solo ReAct vs Multi-Agent Swarm)
    Stage 2/4: H2 Compute-Parity Baselines (Solo Reflexion & Solo Best-of-3)
    Stage 3/4: H3 Cognitive Role Ablation Study (4 ablated swarm topologies)
    Stage 4/4: Final Excel, LaTeX tables, Chapter 5, 300 DPI plots & Overleaf ZIP
    """
    prov = provider or config.system.default_provider
    started_at = time.time()
    ensure_ollama_ready(prov, dry_run=dry_run)
    with prevent_system_sleep():
        return _execute_full_thesis_stages(
            prov=prov,
            started_at=started_at,
            task_ids=task_ids,
            resume=resume,
            dry_run=dry_run,
            h2_subset_10=h2_subset_10,
            h3_subset_10=h3_subset_10,
            no_live=no_live,
            on_event=on_event,
            should_stop=should_stop,
        )


def _execute_full_thesis_stages(
    prov: str,
    started_at: float,
    task_ids: Optional[List[str]],
    resume: bool,
    dry_run: bool,
    h2_subset_10: bool,
    h3_subset_10: bool,
    no_live: bool,
    on_event: Optional[Callable[[str, Dict[str, Any]], None]],
    should_stop: Optional[Callable[[], bool]],
) -> Dict[str, Any]:
    from src.runner import BenchmarkRunner
    from src.evaluation.statistics import compute_benchmark_statistics
    from src.storage.excel_exporter import ExcelBenchmarkExporter
    from src.storage.latex_exporter import LatexExporter
    from src.storage.thesis_chapter_generator import ThesisChapterGenerator
    from src.visualization.plots import BenchmarkVisualizer

    def _emit(ev_type: str, data: Dict[str, Any]):
        if on_event:
            on_event(ev_type, data)

    def _stopped() -> bool:
        return bool(should_stop and should_stop())

    # STAGE 1: Main Corpus (H1 + H4)
    _emit("step", {"step": "Etap 1/4: Badanie główne H1+H4 (Solo ReAct vs Multi-Agent Swarm)...", "percent": 2.0})
    main_runner = BenchmarkRunner(
        provider=prov,
        task_filter=task_ids,
        resume=resume,
        dry_run=dry_run,
        no_live=no_live,
        on_event=on_event,
        should_stop=should_stop,
    )
    main_runner.run()

    if _stopped():
        return {"status": "stopped", "stage": "H1_main"}

    # STAGE 2: H2 Baselines (Reflexion + Best-of-3)
    _emit("step", {"step": "Etap 2/4: Potok Hipotezy H2 (Solo Reflexion + Solo Best-of-3)...", "percent": 45.0})
    h2_summary = run_h2_baselines_study(
        provider=prov,
        task_ids=task_ids,
        use_subset_10=h2_subset_10,
        resume=resume,
        dry_run=dry_run,
        on_event=on_event,
        should_stop=should_stop,
    )

    if _stopped():
        return {"status": "stopped", "stage": "H2_baselines"}

    # STAGE 3: H3 Ablation Study
    _emit("step", {"step": "Etap 3/4: Badanie Ablacyjne Hipotezy H3 (4 warianty ról)...", "percent": 70.0})
    h3_summary = run_h3_ablation_study(
        provider=prov,
        task_ids=task_ids,
        use_subset_10=h3_subset_10,
        resume=resume,
        dry_run=dry_run,
        on_event=on_event,
        should_stop=should_stop,
    )

    if _stopped():
        return {"status": "stopped", "stage": "H3_ablation"}

    # STAGE 4: Complete Academic Compilation & Overleaf Bundle
    _emit("step", {"step": "Etap 4/4: Generowanie tabel LaTeX, wykresów 300 DPI, Rozdziału 5 i paczki Overleaf ZIP...", "percent": 95.0})
    overleaf_zip_path: Optional[Path] = None
    if not dry_run:
        chk_path = BASE_DIR / config.system.checkpoint_file
        records = list(CheckpointManager(chk_path).load_completed_tasks().values()) if chk_path.exists() else []
        if records:
            df = pd.DataFrame(records)
            stats_dict = compute_benchmark_statistics(df)
            reports_dir = RESULTS_DIR / "reports"
            figures_dir = RESULTS_DIR / "figures"
            ExcelBenchmarkExporter.export(BASE_DIR / config.system.excel_output, df, stats_dict)
            LatexExporter.export(reports_dir, df, stats_dict)
            BenchmarkVisualizer.generate_all_plots(df, figures_dir, show=False)
            ThesisChapterGenerator.generate(reports_dir, df, stats_dict)
        if h2_summary.get("available"):
            export_h2_latex_and_plot(h2_summary)
        if h3_summary.get("available"):
            export_h3_latex_and_plot(h3_summary)
        overleaf_zip_path = build_overleaf_zip_file()

    elapsed_sec = round(time.time() - started_at, 1)
    return {
        "status": "completed",
        "elapsed_seconds": elapsed_sec,
        "h2_paired_tasks": h2_summary.get("n_paired_tasks", 0),
        "h3_variants_count": len(h3_summary.get("variants", [])),
        "overleaf_zip": str(overleaf_zip_path) if overleaf_zip_path else None,
    }
