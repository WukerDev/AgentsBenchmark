from __future__ import annotations
import json
import time
from datetime import datetime
from typing import List, Dict, Any, Optional, Callable
import pandas as pd
from rich.live import Live

from src.config import config, BASE_DIR, CONFIG_DIR, RESULTS_DIR
from src.agents.solo_agent import SoloAgentRunner
from src.agents.baselines import SoloBestOfNRunner, SoloReflexionRunner
from src.agents.group_chat import MultiAgentSwarmRunner
from src.benchmark.ablation import create_ablation_runner
from src.evaluation.ground_truth import GroundTruthVerifier
from src.evaluation.jury import LLMJury
from src.evaluation.statistics import compute_benchmark_statistics
from src.storage.checkpoint import CheckpointManager
from src.storage.excel_exporter import ExcelBenchmarkExporter
from src.storage.latex_exporter import LatexExporter
from src.storage.thesis_chapter_generator import ThesisChapterGenerator
from src.evaluation.failure_taxonomy import FailureTaxonomy
from src.hardware.telemetry import HardwareProfiler, prevent_system_sleep
from src.storage.html_reporter import HTMLReporter
from src.visualization.plots import BenchmarkVisualizer
from src.ui.console import BenchmarkLiveConsole, console


class BenchmarkRunner:
    def __init__(
        self,
        provider: Optional[str] = None,
        task_filter: Optional[List[str]] = None,
        category_filter: Optional[str] = None,
        difficulty_filter: Optional[str] = None,
        resume: bool = True,
        dry_run: bool = False,
        no_live: bool = False,
        baseline_mode: str = "solo",
        ablation_variant: str = "full_swarm",
        on_event: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        should_stop: Optional[Callable[[], bool]] = None,
    ):
        self.provider = provider or config.system.default_provider
        self.task_filter = task_filter
        self.category_filter = category_filter
        self.difficulty_filter = difficulty_filter
        self.resume = resume
        self.dry_run = dry_run
        self.no_live = no_live
        self.baseline_mode = baseline_mode or "solo"
        self.ablation_variant = ablation_variant or "full_swarm"
        self.on_event = on_event
        self.should_stop = should_stop

        # Isolate dry-run, ablation, and non-default baseline checkpoints so canonical results stay intact
        if self.dry_run:
            self.checkpoint_path = RESULTS_DIR / "checkpoint_dry_run.jsonl"
            self.excel_path = RESULTS_DIR / "badanie_dry_run_wyniki.xlsx"
        elif self.ablation_variant != "full_swarm":
            self.checkpoint_path = RESULTS_DIR / f"checkpoint_ablation_{self.ablation_variant}.jsonl"
            self.excel_path = RESULTS_DIR / f"badanie_ablation_{self.ablation_variant}.xlsx"
        elif self.baseline_mode != "solo":
            self.checkpoint_path = RESULTS_DIR / f"checkpoint_baseline_{self.baseline_mode}.jsonl"
            self.excel_path = RESULTS_DIR / f"badanie_baseline_{self.baseline_mode}.xlsx"
        else:
            self.checkpoint_path = BASE_DIR / config.system.checkpoint_file
            self.excel_path = BASE_DIR / config.system.excel_output

        self.reports_dir = RESULTS_DIR / "reports"
        self.figures_dir = RESULTS_DIR / "figures"
        self.logs_dir = RESULTS_DIR / "logs"

        self.checkpoint_mgr = CheckpointManager(self.checkpoint_path)
        self.tasks = self._load_tasks()

    def _emit(self, event_type: str, payload: Dict[str, Any]):
        if self.on_event:
            try:
                self.on_event(event_type, payload)
            except Exception:
                pass

    def _load_tasks(self) -> List[Dict[str, Any]]:
        tasks_file = CONFIG_DIR / "tasks.json"
        if not tasks_file.exists():
            tasks_file = BASE_DIR / "tasks.json"

        with open(tasks_file, "r", encoding="utf-8") as f:
            all_tasks = json.load(f)

        if self.category_filter:
            all_tasks = [t for t in all_tasks if t.get("category") == self.category_filter]

        if self.difficulty_filter:
            all_tasks = [t for t in all_tasks if t.get("difficulty") == self.difficulty_filter]

        if self.task_filter:
            all_tasks = [t for t in all_tasks if t["id"] in self.task_filter]

        return all_tasks

    def _build_solo_or_baseline_runner(self):
        if self.baseline_mode == "reflexion":
            return SoloReflexionRunner(provider=self.provider)
        if self.baseline_mode == "best_of_n":
            return SoloBestOfNRunner(provider=self.provider, n_samples=3)
        return SoloAgentRunner(provider=self.provider)

    def _build_multi_runner(self) -> MultiAgentSwarmRunner:
        if self.ablation_variant != "full_swarm":
            return create_ablation_runner(self.ablation_variant, provider=self.provider)
        return MultiAgentSwarmRunner(provider=self.provider)

    def run(self):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        completed_records = self.checkpoint_mgr.load_completed_tasks() if self.resume else {}

        remaining_tasks = [t for t in self.tasks if t["id"] not in completed_records]
        total_tasks_count = len(self.tasks)

        console.print(
            f"[bold cyan]Rozpoczynam badanie:[/bold cyan] {len(remaining_tasks)} zadań do wykonania "
            f"(ukończono wcześniej: {len(completed_records)})"
        )
        console.print(
            f"[dim]Dostawca LLM:[/dim] [magenta]{self.provider}[/magenta] | "
            f"[dim]Baseline:[/dim] {self.baseline_mode} | "
            f"[dim]Wariant Roju:[/dim] {self.ablation_variant} | "
            f"[dim]Wznawianie:[/dim] {self.resume}"
        )

        live_ui = BenchmarkLiveConsole(total_tasks=total_tasks_count)

        for tid, row in completed_records.items():
            if any(t["id"] == tid for t in self.tasks):
                live_ui.add_completed_row(
                    tid,
                    row.get("category", "ogólne"),
                    row.get("score_solo", 0),
                    row.get("score_multi_final", 0),
                    row.get("solo_time", 0),
                    row.get("multi_time", 0),
                    row.get("multi_cost_usd", 0),
                )

        all_results = list(completed_records.values())

        solo_runner = self._build_solo_or_baseline_runner()
        multi_runner = self._build_multi_runner()
        jury = LLMJury(provider=self.provider)

        def execute_loop(live_ctx: Optional[Live] = None):
            for idx, task in enumerate(self.tasks):
                if self.should_stop and self.should_stop():
                    self._emit("stopped", {"message": "Zatrzymano wykonywanie kolejnych zadań."})
                    break

                task_id = task["id"]
                category = task.get("category", "general")
                difficulty = task.get("difficulty", "medium")
                required_tool = task.get("required_tool", "none")

                if task_id in completed_records:
                    continue

                percent = round((idx / max(total_tasks_count, 1)) * 100.0, 1)
                self._emit(
                    "task_start",
                    {
                        "task_id": task_id,
                        "index": idx + 1,
                        "total": total_tasks_count,
                        "category": category,
                        "difficulty": difficulty,
                        "percent": percent,
                    },
                )

                live_ui.set_task(task_id, category, idx)
                if live_ctx:
                    live_ctx.update(live_ui.get_renderable())

                try:
                    tracker = HardwareProfiler.profile_session()

                    if self.dry_run:
                        time.sleep(0.25)
                        solo_res = {
                            "final_answer": "Dry run mock answer",
                            "generation_time": 0.1,
                            "tool_time": 0.0,
                            "total_time": 0.1,
                            "tokens": 100,
                            "cost": 0.0001,
                            "turns": 1,
                            "tool_counts": {"python": 1},
                            "tool_error_count": 0,
                            "chat_history": "Mock history",
                        }
                        group_res = {
                            "final_answer": "Dry run mock answer",
                            "snapshot_5": "Mock 5",
                            "snapshot_10": "Mock 10",
                            "generation_time": 0.2,
                            "tool_time": 0.0,
                            "total_time": 0.2,
                            "tokens": 300,
                            "cost": 0.0003,
                            "turns": 3,
                            "agent_path": "analyst -> solver -> secretary",
                            "role_counts": {"analyst": 1, "solver": 1, "secretary": 1},
                            "tool_counts": {"python": 1},
                            "tool_error_count": 0,
                            "chat_history": "Mock swarm history",
                        }
                        scores = {
                            "score_solo": 80.0,
                            "score_multi_5": 70.0,
                            "score_multi_10": 85.0,
                            "score_multi_final": 95.0,
                            "hallucination_solo": False,
                            "hallucination_multi": False,
                            "jury_reasons": "[Mock Jury]: Poprawne",
                            "judge_total_cost": 0.0001,
                            "jury_std_dev": 2.5,
                            "individual_scores": [],
                        }
                    else:
                        step_solo = f"Zadanie [{idx+1}/{total_tasks_count}] ({task_id}): Uruchamiam {self.baseline_mode.upper()}..."
                        live_ui.set_step(step_solo)
                        if live_ctx:
                            live_ctx.update(live_ui.get_renderable())
                        self._emit("step", {"step": step_solo, "task_id": task_id, "percent": percent})

                        solo_res = solo_runner.run(task["query"])
                        tracker.sample()

                        step_multi = f"Zadanie [{idx+1}/{total_tasks_count}] ({task_id}): Debata Multi-Agent ({self.ablation_variant})..."
                        live_ui.set_step(step_multi)
                        if live_ctx:
                            live_ctx.update(live_ui.get_renderable())
                        self._emit("step", {"step": step_multi, "task_id": task_id, "percent": percent})

                        def _on_swarm_turn(t_idx: int, role_name: str, _txt: str, _tool: str):
                            tracker.sample()
                            self._emit(
                                "turn",
                                {
                                    "task_id": task_id,
                                    "turn": t_idx,
                                    "role": role_name,
                                },
                            )

                        group_res = multi_runner.run(task["query"], on_turn_callback=_on_swarm_turn)

                        step_jury = f"Zadanie [{idx+1}/{total_tasks_count}] ({task_id}): Ewaluacja Panelu LLM Jury..."
                        live_ui.set_step(step_jury)
                        if live_ctx:
                            live_ctx.update(live_ui.get_renderable())
                        self._emit("step", {"step": step_jury, "task_id": task_id, "percent": percent})

                        jury_eval = jury.evaluate(
                            task["query"],
                            task.get("expected_answer", ""),
                            solo_res["final_answer"],
                            group_res["snapshot_5"],
                            group_res["snapshot_10"],
                            group_res["final_answer"],
                        )
                        scores = {
                            "score_solo": jury_eval.score_solo,
                            "score_multi_5": jury_eval.score_multi_5,
                            "score_multi_10": jury_eval.score_multi_10,
                            "score_multi_final": jury_eval.score_multi_final,
                            "hallucination_solo": jury_eval.hallucination_solo,
                            "hallucination_multi": jury_eval.hallucination_multi,
                            "jury_reasons": jury_eval.jury_reasons,
                            "judge_total_cost": jury_eval.judge_total_cost,
                            "jury_std_dev": jury_eval.jury_std_dev,
                            "individual_scores": jury_eval.individual_scores,
                        }

                    telemetry = tracker.finish(total_tokens=solo_res["tokens"] + group_res["tokens"])
                    gt_solo_score, _, _ = GroundTruthVerifier.verify(task_id, solo_res["final_answer"])
                    gt_multi_score, _, _ = GroundTruthVerifier.verify(task_id, group_res["final_answer"])

                    multi_total_cost = group_res["cost"] + scores.get("judge_total_cost", 0.0)
                    debate_gain = round(scores.get("score_multi_final", 0.0) - scores.get("score_multi_5", 0.0), 1)

                    row_record = {
                        "task_id": task_id,
                        "category": category,
                        "difficulty": difficulty,
                        "required_tool": required_tool,
                        "baseline_mode": self.baseline_mode,
                        "ablation_variant": self.ablation_variant,
                        "score_solo": scores.get("score_solo", 0.0),
                        "score_multi_5": scores.get("score_multi_5", 0.0),
                        "score_multi_10": scores.get("score_multi_10", 0.0),
                        "score_multi_final": scores.get("score_multi_final", 0.0),
                        "debate_gain": debate_gain,
                        "gt_solo_score": gt_solo_score,
                        "gt_multi_score": gt_multi_score,
                        "hallucination_solo": scores.get("hallucination_solo", False),
                        "hallucination_multi": scores.get("hallucination_multi", False),
                        "solo_time": solo_res["total_time"],
                        "solo_generation_time": solo_res.get("generation_time", solo_res["total_time"]),
                        "solo_tool_time": solo_res.get("tool_time", 0.0),
                        "multi_time": group_res["total_time"],
                        "multi_generation_time": group_res["generation_time"],
                        "multi_tool_time": group_res["tool_time"],
                        "solo_tokens": solo_res["tokens"],
                        "multi_tokens": group_res["tokens"],
                        "solo_cost_usd": solo_res["cost"],
                        "multi_cost_usd": multi_total_cost,
                        "solo_turns": solo_res.get("turns", 1),
                        "multi_turns": group_res["turns"],
                        "solo_tools_used": sum(solo_res.get("tool_counts", {}).values()),
                        "multi_tools_used": sum(group_res.get("tool_counts", {}).values()),
                        "multi_tool_errors": group_res.get("tool_error_count", 0),
                        "jury_std_dev": scores.get("jury_std_dev", 0.0),
                        "jury_individual_scores": scores.get("individual_scores", []),
                        "agent_path": group_res.get("agent_path", ""),
                        "jury_reason": scores.get("jury_reasons", ""),
                        "failure_taxonomy": FailureTaxonomy.classify_record(
                            {
                                "score_multi_final": scores.get("score_multi_final", 0.0),
                                "gt_multi_score": gt_multi_score,
                                "multi_turns": group_res.get("turns", 0),
                                "multi_tool_errors": group_res.get("tool_error_count", 0),
                                "hallucination_multi": scores.get("hallucination_multi", False),
                                "agent_path": group_res.get("agent_path", ""),
                            }
                        ),
                        "gpu_vram_mb": telemetry.get("peak_vram_mb", 0),
                        "gpu_util_pct": telemetry.get("peak_utilization_pct", 0),
                        "tokens_per_sec": telemetry.get("tokens_per_second", 0.0),
                    }

                    self.checkpoint_mgr.save_task_result(row_record)
                    completed_records[task_id] = row_record
                    all_results = list(completed_records.values())

                    live_ui.add_completed_row(
                        task_id,
                        category,
                        row_record["score_solo"],
                        row_record["score_multi_final"],
                        row_record["solo_time"],
                        row_record["multi_time"],
                        row_record["multi_cost_usd"],
                    )
                    if live_ctx:
                        live_ctx.update(live_ui.get_renderable())

                    done_pct = round(((idx + 1) / max(total_tasks_count, 1)) * 100.0, 1)
                    self._emit(
                        "task_completed",
                        {
                            "task_id": task_id,
                            "score_solo": row_record["score_solo"],
                            "score_multi": row_record["score_multi_final"],
                            "debate_gain": debate_gain,
                            "percent": done_pct,
                        },
                    )

                    if not self.dry_run:
                        HTMLReporter.generate_task_log(
                            self.logs_dir / f"log_{timestamp}_{task_id}.html",
                            task_id,
                            task["query"],
                            task.get("expected_answer", ""),
                            solo_res,
                            group_res,
                            scores,
                        )
                except Exception as task_err:
                    console.print(f"[bold red][BŁĄD ZADANIA {task_id}]:[/bold red] {task_err}")
                    self._emit("error", {"task_id": task_id, "error": str(task_err)})
                    error_record = {
                        "task_id": task_id,
                        "category": category,
                        "difficulty": difficulty,
                        "required_tool": required_tool,
                        "score_solo": 0.0,
                        "score_multi_5": 0.0,
                        "score_multi_10": 0.0,
                        "score_multi_final": 0.0,
                        "debate_gain": 0.0,
                        "gt_solo_score": 0,
                        "gt_multi_score": 0,
                        "hallucination_solo": False,
                        "hallucination_multi": False,
                        "solo_time": 0.0,
                        "solo_generation_time": 0.0,
                        "solo_tool_time": 0.0,
                        "multi_time": 0.0,
                        "multi_generation_time": 0.0,
                        "multi_tool_time": 0.0,
                        "solo_tokens": 0,
                        "multi_tokens": 0,
                        "solo_cost_usd": 0.0,
                        "multi_cost_usd": 0.0,
                        "solo_turns": 0,
                        "multi_turns": 0,
                        "solo_tools_used": 0,
                        "multi_tools_used": 0,
                        "multi_tool_errors": 1,
                        "jury_std_dev": 0.0,
                        "agent_path": "ERROR",
                        "jury_reason": f"Błąd wykonania: {str(task_err)}",
                        "failure_taxonomy": "Błąd Wykonania Kodu / Narzędzia (Tool Execution Failure)",
                        "gpu_vram_mb": HardwareProfiler.get_gpu_status().get("used_vram_mb", 0),
                        "gpu_util_pct": HardwareProfiler.get_gpu_status().get("utilization_pct", 0),
                    }
                    self.checkpoint_mgr.save_task_result(error_record)
                    completed_records[task_id] = error_record
                    all_results = list(completed_records.values())
                    live_ui.add_completed_row(task_id, category, 0.0, 0.0, 0.0, 0.0, 0.0)
                    if live_ctx:
                        live_ctx.update(live_ui.get_renderable())

        with prevent_system_sleep():
            if self.no_live:
                execute_loop(None)
            else:
                with Live(live_ui.get_renderable(), refresh_per_second=4, console=console) as live:
                    execute_loop(live)

        console.print(live_ui.results_table)

        if not all_results:
            return

        df_final = pd.DataFrame(all_results)
        stats = compute_benchmark_statistics(df_final)

        ExcelBenchmarkExporter.export(self.excel_path, df_final, stats)
        console.print(f"[bold green][OK] Zapisano arkusz Excel:[/bold green] [underline]{self.excel_path}[/underline]")

        if not self.dry_run and self.ablation_variant == "full_swarm":
            LatexExporter.export(self.reports_dir, df_final, stats)
            console.print(f"[bold green][OK] Wygenerowano tabele LaTeX w:[/bold green] [underline]{self.reports_dir}[/underline]")

            ThesisChapterGenerator.generate(self.reports_dir, df_final, stats)
            console.print(f"[bold green][OK] Wygenerowano szkic rozdziału magisterskiego w:[/bold green] [underline]{self.reports_dir}[/underline]")

            BenchmarkVisualizer.generate_all_plots(df_final, self.figures_dir, show=False)
            console.print(f"[bold green][OK] Wygenerowano wykresy badawcze w:[/bold green] [underline]{self.figures_dir}[/underline]")

        console.print(
            f"[bold green]Badanie zakończone![/bold green] "
            f"Średni wynik Solo: [bold]{stats.get('solo_mean', 0)}[/bold] | "
            f"Multi: [bold]{stats.get('multi_mean', 0)}[/bold]"
        )
