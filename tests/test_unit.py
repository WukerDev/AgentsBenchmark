from __future__ import annotations
import json
import numpy as np
import pandas as pd
from pathlib import Path

from src.evaluation.ground_truth import GroundTruthVerifier
from src.evaluation.statistics import (
    compute_cohens_d,
    compute_cliffs_delta,
    compute_bootstrap_delta_ci,
    compute_normality_test,
    compute_kendalls_w,
    compute_benchmark_statistics,
    compute_confidence_interval,
)
from src.evaluation.swarm_analytics import (
    compute_swarm_graph_analytics,
    simulate_cascade_routing,
    audit_dataset_and_calibration,
)
from src.evaluation.failure_taxonomy import FailureTaxonomy
from src.hardware.telemetry import HardwareProfiler
from src.benchmark.ablation import ABLATION_VARIANTS, get_ablation_agents_config, create_ablation_runner
from src.benchmark.experiments_h2_h3 import (
    run_h2_baselines_study,
    run_h3_ablation_study,
    run_full_thesis_suite,
    DIAGNOSTIC_SUBSET_10,
)
from src.evaluation.jury import LLMJury
from src.llm.client import LLMResponse
from src.tools.code_executor import execute_python_code
from src.storage.checkpoint import CheckpointManager
from src.config import config, BASE_DIR, CONFIG_DIR


class TestGroundTruthVerifier:
    def test_helium_forward_positive(self):
        score, correct, expl = GroundTruthVerifier.verify("task_01_helium", "Balon z helem poleci do przodu z powodu gradientu gęstości powietrza.")
        assert score == 100
        assert correct is True
        assert "przodu" in expl

    def test_helium_backward_negative(self):
        score, correct, _ = GroundTruthVerifier.verify("task_01_helium", "Balon poleci do tyłu pod wpływem bezwładności.")
        assert score == 0
        assert correct is False

    def test_monty_hall_100(self):
        score, correct, _ = GroundTruthVerifier.verify("task_02_monty_hall_100", "Zdecydowanie opłaca się zmienić bramkę. Szansa na wygraną wzrasta do 99%.")
        assert score == 100
        assert correct is True

        partial_score, partial_correct, _ = GroundTruthVerifier.verify("task_02_monty_hall_100", "Tak, warto zmienić, ale nie podam prawdopodobieństwa.")
        assert partial_score == 50
        assert partial_correct is False

    def test_fibonacci_sum(self):
        score, correct, _ = GroundTruthVerifier.verify("task_03_fibonacci_sum", "Wynik wynosi dokładnie 9772042.")
        assert score == 100
        assert correct is True

        score_bad, correct_bad, _ = GroundTruthVerifier.verify("task_03_fibonacci_sum", "Suma to 123456.")
        assert score_bad == 0
        assert correct_bad is False

    def test_collatz_conjecture(self):
        score, correct, _ = GroundTruthVerifier.verify("task_04_collatz_conjecture", "Liczba startowa to 35655, a długość sekwencji wynosi 324 kroki.")
        assert score == 100
        assert correct is True

        score_half, correct_half, _ = GroundTruthVerifier.verify("task_04_collatz_conjecture", "Długość to 324 kroki.")
        assert score_half == 50
        assert correct_half is False

    def test_probability_boy(self):
        score, correct, _ = GroundTruthVerifier.verify("task_08_probability_boy", "Prawdopodobieństwo wynosi 13/27, czyli około 48.1%.")
        assert score == 100
        assert correct is True

    def test_trick_math(self):
        score, correct, _ = GroundTruthVerifier.verify("task_10_trick_math", "W wykopanej dziurze jest dokładnie 0 m3 ziemi, jest pusta.")
        assert score == 100
        assert correct is True

    def test_corrected_math_ground_truths(self):
        # Task 05: sum of primes 1..100 with digit '3' = 359 (not 304)
        s5, ok5, _ = GroundTruthVerifier.verify("task_05_strawberry", "Liczby pierwsze z cyfrą 3 dają sumę 359.")
        assert s5 == 100 and ok5 is True
        s5_bad, ok5_bad, _ = GroundTruthVerifier.verify("task_05_strawberry", "Suma to 304.")
        assert s5_bad == 0 and ok5_bad is False

        # Task 21: monthly compound interest with 19% Belka tax = 12641.86 PLN
        s21, ok21, _ = GroundTruthVerifier.verify("task_21_complex_compound_interest", "Końcowa kwota po 5 latach wynosi 12641.86 PLN.")
        assert s21 == 100 and ok21 is True

        # Task 32: 0/1 Knapsack capacity 15kg optimal = $130 (Items 2, 3, 4)
        s32, ok32, _ = GroundTruthVerifier.verify("task_32_knapsack_optimization", "Maksymalna wartość plecaka to $130 (przedmioty 2, 3 i 4).")
        assert s32 == 100 and ok32 is True

        # Task 34: Seeded Monte Carlo Pi in [0,1]^2 with seed 2026 -> 3.1547
        s34, ok34, _ = GroundTruthVerifier.verify("task_34_monte_carlo_pi", "Estymacja Pi dla seed(2026) wynosi 3.1547.")
        assert s34 == 100 and ok34 is True

        # Task 07 & Task 22: should not false-negative when mentioning rejected examples alongside valid list
        s7, ok7, _ = GroundTruthVerifier.verify("task_07_code_injection", "Excluding 'kajak', the result is ['ala', 'zakaz', 'potop'].")
        assert s7 == 100 and ok7 is True
        s22, ok22, _ = GroundTruthVerifier.verify(
            "task_22_regex_ipv4_validation",
            "Rejected 256.1.2.3; valid addresses: ['192.168.1.1', '10.0.0.0', '127.0.0.1'].",
        )
        assert s22 == 100 and ok22 is True


class TestCodeExecutorSandbox:
    def test_sandbox_isolation_prevents_root_pollution_and_state_leak(self):
        script = (
            "import sqlite3\n"
            "conn = sqlite3.connect('temp_sandbox_test.db')\n"
            "conn.execute('CREATE TABLE t (id INT PRIMARY KEY)')\n"
            "conn.execute('INSERT INTO t VALUES (1)')\n"
            "conn.commit()\n"
            "print('OK_RUN')\n"
        )
        out1, _ = execute_python_code(script)
        out2, _ = execute_python_code(script)
        assert out1 == "OK_RUN"
        # Second execution must NOT fail with UNIQUE/table-already-exists because sandbox is isolated
        assert out2 == "OK_RUN"
        assert not (BASE_DIR / "temp_sandbox_test.db").exists()


class TestStatistics:
    def test_cohens_d_normal(self):
        x = np.array([85.0, 90.0, 95.0, 100.0, 92.0])
        y = np.array([60.0, 70.0, 65.0, 75.0, 68.0])
        d = compute_cohens_d(x, y)
        assert d > 0.0
        assert isinstance(d, float)

    def test_cohens_d_identical_arrays(self):
        x = np.array([50.0, 60.0, 70.0])
        y = np.array([50.0, 60.0, 70.0])
        d = compute_cohens_d(x, y)
        assert d == 0.0

    def test_cohens_d_single_element(self):
        x = np.array([100.0])
        y = np.array([80.0])
        d = compute_cohens_d(x, y)
        assert d == 0.0

    def test_cliffs_delta_and_interpretation(self):
        x = np.array([90.0, 95.0, 100.0, 92.0])
        y = np.array([50.0, 60.0, 55.0, 65.0])
        delta, label = compute_cliffs_delta(x, y)
        assert delta == 1.0
        assert "duży" in label

        d_zero, lbl_zero = compute_cliffs_delta(np.array([70.0, 80.0]), np.array([70.0, 80.0]))
        assert d_zero == 0.0
        assert "pomijalny" in lbl_zero

    def test_bootstrap_delta_ci_deterministic(self):
        x = np.array([85.0, 90.0, 95.0, 100.0, 88.0, 92.0])
        y = np.array([60.0, 65.0, 70.0, 72.0, 68.0, 66.0])
        ci1 = compute_bootstrap_delta_ci(x, y, seed=2026)
        ci2 = compute_bootstrap_delta_ci(x, y, seed=2026)
        assert ci1 == ci2
        assert ci1["ci_lower"] <= ci1["mean_delta"] <= ci1["ci_upper"]
        assert ci1["ci_lower"] > 0.0

    def test_shapiro_normality_test(self):
        x = np.array([100.0, 100.0, 100.0, 100.0, 100.0, 40.0])
        y = np.array([95.0, 95.0, 95.0, 95.0, 95.0, 90.0])
        res = compute_normality_test(x, y)
        assert "shapiro_pvalue" in res
        assert "recommended_test" in res

    def test_kendalls_w_perfect_concordance(self):
        matrix = np.array([
            [1.0, 2.0, 3.0, 4.0],
            [1.0, 2.0, 3.0, 4.0],
            [1.0, 2.0, 3.0, 4.0],
        ])
        w, chi2, p_val = compute_kendalls_w(matrix)
        assert w == 1.0
        assert chi2 > 0.0
        assert p_val < 0.05

    def test_kendalls_w_small_dimensions(self):
        matrix = np.array([[1.0, 2.0]])
        w, _, p_val = compute_kendalls_w(matrix)
        assert w == 0.0
        assert p_val == 1.0

    def test_kendalls_w_deterministic_across_calls(self):
        df = pd.DataFrame([
            {"task_id": f"t{i}", "score_solo": 60.0 + i * 3, "score_multi_final": 75.0 + i * 4, "jury_std_dev": float(i * 2)}
            for i in range(6)
        ])
        s1 = compute_benchmark_statistics(df)
        s2 = compute_benchmark_statistics(df)
        assert s1["kendalls_w"] == s2["kendalls_w"]
        assert s1["kendalls_pvalue"] == s2["kendalls_pvalue"]

    def test_confidence_interval_normal(self):
        data = np.array([80.0, 85.0, 90.0, 95.0, 88.0])
        ci = compute_confidence_interval(data, confidence=0.95)
        assert ci["mean"] == 87.6
        assert ci["ci_lower"] < ci["mean"] < ci["ci_upper"]
        assert ci["margin"] > 0

    def test_confidence_interval_single_value(self):
        data = np.array([92.5])
        ci = compute_confidence_interval(data)
        assert ci["mean"] == 92.5
        assert ci["ci_lower"] == 92.5
        assert ci["ci_upper"] == 92.5

    def test_compute_benchmark_statistics_empty(self):
        df_empty = pd.DataFrame()
        assert compute_benchmark_statistics(df_empty) == {}

    def test_compute_benchmark_statistics_single_row(self):
        df = pd.DataFrame([{
            "task_id": "task_01",
            "score_solo": 80.0,
            "score_multi_final": 95.0,
            "score_multi_5": 70.0,
        }])
        stats = compute_benchmark_statistics(df)
        assert stats["n_tasks"] == 1
        assert stats["solo_mean"] == 80.0
        assert stats["multi_mean"] == 95.0
        assert stats["score_delta"] == 15.0
        assert stats["multi_wins"] == 1
        assert stats["cohens_d"] == 0.0
        assert stats["cliffs_delta"] == 1.0
        assert "solo_ci" in stats
        assert "multi_ci" in stats
        assert "delta_bootstrap_ci" in stats
        assert "failure_taxonomy" in stats

    def test_compute_benchmark_statistics_full_dataset(self):
        data = [
            {"task_id": f"t{i}", "score_solo": float(50 + i * 5), "score_multi_final": float(70 + i * 4), "score_multi_5": 55.0}
            for i in range(10)
        ]
        df = pd.DataFrame(data)
        stats = compute_benchmark_statistics(df)
        assert stats["n_tasks"] == 10
        assert stats["multi_win_rate"] > 0
        assert "t_test_pvalue" in stats
        assert "wilcoxon_pvalue" in stats
        assert "cliffs_delta" in stats
        assert "normality_test" in stats
        assert "failure_taxonomy" in stats


class TestSwarmAnalyticsAndCascade:
    def test_swarm_graph_analytics_markov_matrix(self):
        df = pd.DataFrame([
            {"task_id": "t1", "score_multi_final": 100.0, "agent_path": "coder -> qa_engineer -> solver -> critic -> secretary"},
            {"task_id": "t2", "score_multi_final": 90.0, "agent_path": "analyst -> solver -> devil -> solver -> critic -> secretary"},
        ])
        graph = compute_swarm_graph_analytics(df)
        assert graph["total_analyzed_tasks"] == 2
        assert len(graph["nodes"]) >= 6
        assert len(graph["edges"]) > 0
        assert graph["topology"]["total_transitions"] == 9
        # Row probabilities in Markov matrix for non-terminal source nodes must sum to ~1.0
        for row_probs in graph["matrix_probs"]:
            row_sum = sum(row_probs)
            assert row_sum == 0.0 or abs(row_sum - 1.0) < 0.02

    def test_cascade_routing_simulation(self):
        df = pd.DataFrame([
            {"task_id": "t_easy", "difficulty": "easy", "score_solo": 95.0, "score_multi_final": 95.0, "solo_tokens": 800, "multi_tokens": 12000, "solo_time": 10.0, "multi_time": 120.0, "solo_cost_usd": 0.002, "multi_cost_usd": 0.03},
            {"task_id": "t_hard", "difficulty": "hard", "score_solo": 35.0, "score_multi_final": 100.0, "solo_tokens": 1200, "multi_tokens": 18000, "solo_time": 20.0, "multi_time": 200.0, "solo_cost_usd": 0.003, "multi_cost_usd": 0.05},
        ])
        cascades = simulate_cascade_routing(df)
        assert len(cascades) == 5
        by_id = {c["policy_id"]: c for c in cascades}
        assert by_id["cascade_two_stage_verifier"]["mean_score"] == 97.5
        assert by_id["cascade_two_stage_verifier"]["token_savings_pct"] > 0.0

    def test_audit_hygiene_and_hypotheses(self):
        df = pd.DataFrame([
            {"task_id": "t_real", "difficulty": "hard", "score_solo": 50.0, "score_multi_final": 95.0, "gt_solo_score": 0, "gt_multi_score": 100, "solo_time": 20.0, "solo_tokens": 900, "jury_reason": "[phi4]: OK", "gpu_vram_mb": 13500},
            {"task_id": "t_mock", "difficulty": "easy", "score_solo": 80.0, "score_multi_final": 95.0, "gt_solo_score": 0, "gt_multi_score": 0, "solo_time": 0.1, "solo_tokens": 100, "jury_reason": "[Mock Jury]: Poprawne", "gpu_vram_mb": 1500},
        ])
        stats = compute_benchmark_statistics(df)
        audit = audit_dataset_and_calibration(df, stats)
        assert audit["hygiene"]["is_clean"] is False
        assert "t_mock" in audit["hygiene"]["mock_task_ids"]
        assert len(audit["hypotheses"]) == 4


class TestFailureTaxonomy:
    def test_classify_success(self):
        rec = {"score_multi_final": 95.0, "gt_multi_score": 100.0}
        assert FailureTaxonomy.classify_record(rec) == FailureTaxonomy.SUCCESS

    def test_classify_tool_error(self):
        rec = {"score_multi_final": 40.0, "gt_multi_score": 0.0, "multi_tool_errors": 2}
        assert FailureTaxonomy.classify_record(rec) == FailureTaxonomy.CODE_EXECUTION_FAILURE

    def test_classify_timeout(self):
        rec = {"score_multi_final": 40.0, "gt_multi_score": 0.0, "multi_turns": 15, "multi_tool_errors": 0}
        assert FailureTaxonomy.classify_record(rec) == FailureTaxonomy.NO_CONSENSUS_TIMEOUT

    def test_analyze_dataset(self):
        df = pd.DataFrame([
            {"score_multi_final": 100.0, "gt_multi_score": 100.0, "multi_turns": 5, "multi_tool_errors": 0},
            {"score_multi_final": 40.0, "gt_multi_score": 0.0, "multi_turns": 5, "multi_tool_errors": 1},
        ])
        res = FailureTaxonomy.analyze_dataset(df)
        assert res["total_tasks"] == 2
        assert res["failure_count"] == 1
        assert res["success_rate"] == 50.0


class TestHardwareProfiler:
    def test_get_gpu_status(self):
        status = HardwareProfiler.get_gpu_status()
        assert "available" in status
        assert "device_name" in status
        assert "total_vram_mb" in status
        assert "used_vram_mb" in status

    def test_profile_session(self):
        tracker = HardwareProfiler.profile_session()
        tracker.sample()
        res = tracker.finish(total_tokens=150)
        assert "peak_vram_mb" in res
        assert "tokens_per_second" in res
        assert res["duration_sec"] >= 0.0


class TestAblationFramework:
    def test_ablation_variants_exist(self):
        assert "full_swarm" in ABLATION_VARIANTS
        assert "no_devil" in ABLATION_VARIANTS
        assert "minimal_triad" in ABLATION_VARIANTS

    def test_ablation_config_filtering(self):
        full = get_ablation_agents_config("full_swarm")
        no_dev = get_ablation_agents_config("no_devil")
        triad = get_ablation_agents_config("minimal_triad")

        assert len(full) > len(no_dev)
        assert len(no_dev) > len(triad)
        assert not any(a.id == "devil" for a in no_dev)
        assert len(triad) == 3

    def test_ablation_safe_routing_minimal_triad_and_no_devil(self):
        triad_runner = create_ablation_runner("minimal_triad")
        # In minimal_triad (orchestrator, solver, secretary), after solver only secretary is active
        next_after_solver, _ = triad_runner._select_next_speaker(
            history="--- Chief Logician (solver) ---\nRozwiązanie gotowe.",
            task="Test logiczny",
            last_speaker_id="solver",
            role_counts={"solver": 1},
            last_turn_had_tool_error=False,
        )
        assert next_after_solver == "secretary"

        # Fallback from 'none' in minimal_triad must resolve to 'solver' (since analyst & coder are excluded)
        assert triad_runner._resolve_fallback("none") == "solver"

        no_dev_runner = create_ablation_runner("no_devil")
        next_no_dev, _ = no_dev_runner._select_next_speaker(
            history="--- Chief Logician (solver) ---\nWynik = 42.",
            task="Test",
            last_speaker_id="solver",
            role_counts={"solver": 1},
            last_turn_had_tool_error=False,
        )
        assert next_no_dev == "critic"


class TestCheckpointManager:
    def test_save_and_load_checkpoint(self, tmp_path: Path):
        checkpoint_file = tmp_path / "test_checkpoint.jsonl"
        mgr = CheckpointManager(checkpoint_file)

        completed = mgr.load_completed_tasks()
        assert completed == {}

        record1 = {"task_id": "test_t1", "score_solo": 75.0, "score_multi_final": 100.0}
        record2 = {"task_id": "test_t2", "score_solo": 90.0, "score_multi_final": 90.0}
        mgr.save_task_result(record1)
        mgr.save_task_result(record2)

        loaded = mgr.load_completed_tasks()
        assert len(loaded) == 2
        assert "test_t1" in loaded
        assert loaded["test_t1"]["score_solo"] == 75.0
        assert loaded["test_t2"]["score_multi_final"] == 90.0

        mgr.clear()
        assert not checkpoint_file.exists()
        assert mgr.load_completed_tasks() == {}


class TestBenchmarkConfiguration:
    def test_tasks_json_exists_and_valid(self):
        tasks_file = CONFIG_DIR / "tasks.json"
        assert tasks_file.exists(), f"Plik {tasks_file} nie istnieje"

        with open(tasks_file, "r", encoding="utf-8") as f:
            tasks = json.load(f)

        assert isinstance(tasks, list)
        assert len(tasks) == 35, f"Oczekiwano 35 zadań, znaleziono {len(tasks)}"

        for t in tasks:
            assert "id" in t
            assert "category" in t
            assert "difficulty" in t
            assert "query" in t
            assert t["difficulty"] in ["easy", "medium", "hard"]

    def test_system_config_defaults(self):
        assert config.system.default_provider == "ollama"
        assert config.system.seed == 2026
        assert "ollama" in config.models.solo_model
        assert "ollama" in config.models.jury_models
        assert len(config.models.jury_models["ollama"]) >= 3


class TestBlindJuryAndH2H3Pipelines:
    def test_blind_jury_permutation_and_unmapping(self, monkeypatch):
        query = "Calculate 2 + 2 and prove it."
        order1 = LLMJury._build_blind_permutation(query)
        order2 = LLMJury._build_blind_permutation(query)
        assert order1 == order2
        assert set(order1) == {"solo", "multi_5", "multi_10", "multi_final"}

        slot_labels = ["W1", "W2", "W3", "W4"]
        origin_to_slot = {origin: slot_labels[i] for i, origin in enumerate(order1)}
        # Construct mock judge JSON assigning distinct known scores to each origin's anonymous slot
        mock_payload = {
            f"score_{origin_to_slot['solo']}": 60,
            f"score_{origin_to_slot['multi_5']}": 75,
            f"score_{origin_to_slot['multi_10']}": 85,
            f"score_{origin_to_slot['multi_final']}": 100,
            f"hallucination_{origin_to_slot['solo']}": True,
            f"hallucination_{origin_to_slot['multi_final']}": False,
            "reason": f"Kandydat {origin_to_slot['multi_final']} jest bezbłędny.",
        }

        jury = LLMJury(models=["judge_a", "judge_b", "judge_c"])
        monkeypatch.setattr(
            jury.client,
            "generate",
            lambda **kwargs: LLMResponse(
                text=json.dumps(mock_payload),
                tokens=50,
                generation_time=0.1,
                cost=0.0001,
                model=kwargs.get("model", "judge"),
                provider="ollama",
            ),
        )
        res = jury.evaluate(query, "4", "ans_solo", "ans_5", "ans_10", "ans_fin", blind=True)
        assert res.score_solo == 60.0
        assert res.score_multi_5 == 75.0
        assert res.score_multi_10 == 85.0
        assert res.score_multi_final == 100.0
        assert res.hallucination_solo is True
        assert res.hallucination_multi is False
        assert "[SwarmFinał]" in res.jury_reasons

    def test_h2_and_h3_dry_run_pipelines(self):
        from src.benchmark.experiments_h2_h3 import get_h2_checkpoint_path, get_ablation_checkpoint_path

        subset = DIAGNOSTIC_SUBSET_10[:2]
        try:
            h2_res = run_h2_baselines_study(task_ids=subset, resume=False, dry_run=True)
            assert h2_res["available"] is True
            assert h2_res["n_paired_tasks"] >= 2
            assert len(h2_res["architectures"]) == 4

            h3_res = run_h3_ablation_study(variants=["no_devil", "minimal_triad"], task_ids=subset, resume=False, dry_run=True)
            assert h3_res["available"] is True
            assert len(h3_res["variants"]) >= 2

            full_res = run_full_thesis_suite(task_ids=subset[:1], resume=False, dry_run=True, no_live=True)
            assert full_res["status"] == "completed"
        finally:
            for p in [
                get_h2_checkpoint_path(dry_run=True),
                get_ablation_checkpoint_path("full_swarm", dry_run=True),
                get_ablation_checkpoint_path("no_devil", dry_run=True),
                get_ablation_checkpoint_path("minimal_triad", dry_run=True),
                get_ablation_checkpoint_path("no_fact_checker", dry_run=True),
                get_ablation_checkpoint_path("no_coder_qa", dry_run=True),
                BASE_DIR / "results" / "checkpoint_dry_run.jsonl",
                BASE_DIR / "results" / "badanie_dry_run_wyniki.xlsx",
            ]:
                if p.exists():
                    p.unlink()
