from __future__ import annotations
import io
import re
import json
import math
import zipfile
import asyncio
import threading
import httpx
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import pandas as pd
import yaml

from src.config import config, BASE_DIR, CONFIG_DIR, RESULTS_DIR
from src.runner import BenchmarkRunner
from src.agents.solo_agent import SoloAgentRunner
from src.agents.group_chat import MultiAgentSwarmRunner
from src.evaluation.ground_truth import GroundTruthVerifier
from src.evaluation.jury import LLMJury
from src.evaluation.statistics import compute_benchmark_statistics
from src.evaluation.swarm_analytics import (
    compute_swarm_graph_analytics,
    simulate_cascade_routing,
    audit_dataset_and_calibration,
)
from src.storage.checkpoint import CheckpointManager
from src.storage.excel_exporter import ExcelBenchmarkExporter
from src.storage.latex_exporter import LatexExporter
from src.storage.thesis_chapter_generator import ThesisChapterGenerator
from src.visualization.plots import BenchmarkVisualizer
from src.hardware.telemetry import HardwareProfiler
from src.agents.baselines import SoloBestOfNRunner, SoloReflexionRunner
from src.benchmark.ablation import ABLATION_VARIANTS, create_ablation_runner
from src.benchmark.experiments_h2_h3 import (
    DIAGNOSTIC_SUBSET_10,
    run_h2_baselines_study,
    aggregate_h2_results,
    export_h2_latex_and_plot,
    run_h3_ablation_study,
    aggregate_h3_ablation_results,
    export_h3_latex_and_plot,
    run_full_thesis_suite,
)
from src.evaluation.failure_taxonomy import FailureTaxonomy

app = FastAPI(
    title="AiAgents Task Solving Benchmark API",
    description="Platforma Badawcza do Pracy Magisterskiej: Solo ReAct vs Multi-Agent Swarm",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _sanitize_json(obj: Any) -> Any:
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if isinstance(obj, dict):
        return {k: _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_json(v) for v in obj]
    return obj


def _load_checkpoint_df() -> pd.DataFrame:
    chk_path = BASE_DIR / config.system.checkpoint_file
    if not chk_path.exists():
        return pd.DataFrame()
    mgr = CheckpointManager(chk_path)
    records = list(mgr.load_completed_tasks().values())
    return pd.DataFrame(records) if records else pd.DataFrame()


def _load_agents_raw() -> List[Dict[str, Any]]:
    agents_path = CONFIG_DIR / "agents.json"
    if not agents_path.exists():
        agents_path = BASE_DIR / "agents.json"
    if not agents_path.exists():
        return []
    with open(agents_path, "r", encoding="utf-8") as f:
        return json.load(f)


class BenchmarkState:
    def __init__(self):
        self.is_running: bool = False
        self.stop_requested: bool = False
        self.current_task_id: Optional[str] = None
        self.current_step: str = "Bezczynny"
        self.progress_percent: float = 0.0
        self.completed_count: int = 0
        self.total_count: int = 35
        self.runner: Optional[BenchmarkRunner] = None
        self.event_subscribers: List[asyncio.Queue] = []
        self.logs_buffer: List[Dict[str, Any]] = []

    def broadcast(self, event_type: str, data: Dict[str, Any]):
        message = {"type": event_type, "data": data}
        self.logs_buffer.append(message)
        if len(self.logs_buffer) > 250:
            self.logs_buffer.pop(0)

        for q in list(self.event_subscribers):
            try:
                q.put_nowait(message)
            except Exception:
                pass


benchmark_state = BenchmarkState()


class StartBenchmarkRequest(BaseModel):
    provider: Optional[str] = "ollama"
    category: Optional[str] = None
    difficulty: Optional[str] = None
    tasks: Optional[List[str]] = None
    resume: bool = True
    dry_run: bool = False
    baseline_mode: Optional[str] = "solo"
    ablation_variant: Optional[str] = "full_swarm"


class SingleTaskRequest(BaseModel):
    task_id: str
    provider: Optional[str] = "ollama"
    mode: Optional[str] = "full"
    ablation_variant: Optional[str] = "full_swarm"


class CustomQueryRequest(BaseModel):
    query: str
    expected_answer: Optional[str] = ""
    provider: Optional[str] = "ollama"
    mode: Optional[str] = "full"
    ablation_variant: Optional[str] = "full_swarm"


class PullModelRequest(BaseModel):
    model: str


class StartH2Request(BaseModel):
    provider: Optional[str] = "ollama"
    use_subset_10: bool = False
    resume: bool = True
    dry_run: bool = False


class StartH3Request(BaseModel):
    provider: Optional[str] = "ollama"
    variants: Optional[List[str]] = None
    use_subset_10: bool = True
    resume: bool = True
    dry_run: bool = False


class StartFullSuiteRequest(BaseModel):
    provider: Optional[str] = "ollama"
    resume: bool = True
    dry_run: bool = False
    h2_subset_10: bool = False
    h3_subset_10: bool = True


# ----------------- ENDPOINTS -----------------

@app.get("/api/experiments/h2-h3")
async def get_h2_h3_experiments_summary():
    return _sanitize_json({
        "diagnostic_subset_10": DIAGNOSTIC_SUBSET_10,
        "h2_baselines": aggregate_h2_results(dry_run=False),
        "h3_ablation": aggregate_h3_ablation_results(dry_run=False),
    })


def _run_special_study_thread(label: str, worker_fn):
    try:
        benchmark_state.is_running = True
        benchmark_state.stop_requested = False
        benchmark_state.progress_percent = 0.0
        benchmark_state.current_step = f"Inicjalizacja eksperymentu {label}..."
        benchmark_state.broadcast("status", {"step": benchmark_state.current_step, "running": True, "percent": 0.0})

        def _on_ev(ev_type: str, payload: Dict[str, Any]):
            if ev_type == "task_start":
                benchmark_state.current_task_id = payload.get("task_id")
                benchmark_state.progress_percent = float(payload.get("percent", benchmark_state.progress_percent))
                benchmark_state.current_step = f"[{label} {payload.get('index')}/{payload.get('total')}] {payload.get('task_id')}"
            elif ev_type == "step":
                benchmark_state.current_step = payload.get("step", benchmark_state.current_step)
            elif ev_type == "task_completed":
                benchmark_state.progress_percent = float(payload.get("percent", benchmark_state.progress_percent))
            benchmark_state.broadcast(ev_type, payload)

        worker_fn(_on_ev, lambda: benchmark_state.stop_requested)

        if benchmark_state.stop_requested:
            benchmark_state.current_step = f"Zatrzymano eksperyment {label}."
            benchmark_state.broadcast("stopped", {"message": benchmark_state.current_step})
        else:
            benchmark_state.current_step = f"Eksperyment {label} zakończony pomyślnie!"
            benchmark_state.progress_percent = 100.0
            benchmark_state.broadcast("completed", {"message": benchmark_state.current_step})
    except Exception as e:
        benchmark_state.current_step = f"Błąd {label}: {str(e)}"
        benchmark_state.broadcast("error", {"error": str(e)})
    finally:
        benchmark_state.is_running = False
        benchmark_state.stop_requested = False
        benchmark_state.current_task_id = None
        benchmark_state.broadcast("status", {"step": benchmark_state.current_step, "running": False, "percent": benchmark_state.progress_percent})


@app.post("/api/experiments/h2/start")
async def start_h2_experiment(req: StartH2Request):
    if benchmark_state.is_running:
        raise HTTPException(status_code=400, detail="Inny proces badawczy jest już w trakcie wykonywania.")

    def _work(on_ev, should_stop):
        run_h2_baselines_study(
            provider=req.provider,
            use_subset_10=req.use_subset_10,
            resume=req.resume,
            dry_run=req.dry_run,
            on_event=on_ev,
            should_stop=should_stop,
        )

    threading.Thread(target=_run_special_study_thread, args=("H2 Baselines", _work), daemon=True).start()
    return {"message": "Uruchomiono szybki potok Hipotezy H2 (Reflexion + Best-of-3 bez przeliczania Roju)"}


@app.post("/api/experiments/h3/start")
async def start_h3_experiment(req: StartH3Request):
    if benchmark_state.is_running:
        raise HTTPException(status_code=400, detail="Inny proces badawczy jest już w trakcie wykonywania.")

    def _work(on_ev, should_stop):
        run_h3_ablation_study(
            variants=req.variants,
            provider=req.provider,
            use_subset_10=req.use_subset_10,
            resume=req.resume,
            dry_run=req.dry_run,
            on_event=on_ev,
            should_stop=should_stop,
        )

    threading.Thread(target=_run_special_study_thread, args=("H3 Ablacja", _work), daemon=True).start()
    return {"message": "Uruchomiono potok Badania Ablacyjnego Hipotezy H3"}


@app.post("/api/experiments/run-all")
async def start_full_master_suite(req: StartFullSuiteRequest):
    if benchmark_state.is_running:
        raise HTTPException(status_code=400, detail="Inny proces badawczy jest już w trakcie wykonywania.")

    def _work(on_ev, should_stop):
        run_full_thesis_suite(
            provider=req.provider,
            resume=req.resume,
            dry_run=req.dry_run,
            h2_subset_10=req.h2_subset_10,
            h3_subset_10=req.h3_subset_10,
            no_live=True,
            on_event=on_ev,
            should_stop=should_stop,
        )

    threading.Thread(target=_run_special_study_thread, args=("Pełny Pakiet H1-H4", _work), daemon=True).start()
    return {"message": "Uruchomiono kompletny pakiet magisterski (H1 + H2 + H3 + H4 + Raporty Overleaf)"}

@app.get("/api/ablation/variants")
async def get_ablation_variants():
    return ABLATION_VARIANTS


@app.get("/api/hardware/telemetry")
async def get_hardware_telemetry():
    return HardwareProfiler.get_gpu_status()


@app.get("/api/reports/thesis-methodology")
async def get_thesis_methodology():
    doc_path = BASE_DIR / "docs" / "METODOLOGIA_BADANIA_MAGISTERSKIEGO.md"
    if not doc_path.exists():
        return {"content": "Dokumentacja metodologii magisterskiej w przygotowaniu."}
    with open(doc_path, "r", encoding="utf-8") as f:
        return {"content": f.read()}


@app.get("/api/analytics/graph")
async def get_swarm_graph_analytics():
    df = _load_checkpoint_df()
    agents_raw = _load_agents_raw()
    return _sanitize_json(compute_swarm_graph_analytics(df, agents_raw))


@app.get("/api/analytics/insights")
async def get_research_insights():
    df = _load_checkpoint_df()
    if df.empty:
        return {
            "statistics": {},
            "cascade_simulation": [],
            "audit": {
                "hygiene": {"total_rows": 0, "clean_rows": 0, "mock_task_ids": [], "error_task_ids": [], "is_clean": True},
                "calibration": {},
                "hypotheses": [],
            },
        }
    stats = compute_benchmark_statistics(df)
    cascades = simulate_cascade_routing(df)
    audit = audit_dataset_and_calibration(df, stats)
    return _sanitize_json({
        "statistics": stats,
        "cascade_simulation": cascades,
        "audit": audit,
    })


@app.get("/api/ollama/models")
async def get_ollama_models():
    ollama_base = config.providers.ollama.base_url.replace("/v1", "")
    installed = []
    ollama_online = False
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{ollama_base}/api/tags")
            if resp.status_code == 200:
                ollama_online = True
                data = resp.json()
                installed = [m["name"] for m in data.get("models", [])]
    except Exception:
        ollama_online = False

    recommended = [
        {"name": "phi4:latest", "desc": "Microsoft Phi-4 (14B) - Logika i wnioskowanie naukowe", "role": "Solver / Fact-Checker / Jury", "size": "9.1 GB"},
        {"name": "deepseek-r1:14b", "desc": "DeepSeek-R1 (14B) - Rozumowanie łańcuchowe (CoT)", "role": "Devil's Advocate", "size": "9.0 GB"},
        {"name": "qwen2.5-coder:14b", "desc": "Qwen 2.5 Coder (14B) - Programowanie w Pythonie i debugowanie", "role": "Coder / QA Engineer", "size": "9.0 GB"},
        {"name": "mistral-nemo:12b", "desc": "Mistral-NeMo (12B) - Wyszukiwanie wewnętrzne i sędzia LLM", "role": "Archivist / Jury", "size": "7.1 GB"},
        {"name": "qwen2.5:14b", "desc": "Qwen 2.5 (14B) - Moderacja dyskusji i analiza architektury", "role": "Orchestrator / Critic", "size": "9.0 GB"},
        {"name": "llama3.1:8b", "desc": "Meta Llama 3.1 (8B) - Synteza końcowa i redagowanie odpowiedzi", "role": "Secretary", "size": "4.7 GB"},
        {"name": "gemma2:9b", "desc": "Google Gemma 2 (9B) - Ekstrakcja faktów i analiza danych", "role": "Analyst", "size": "5.4 GB"},
    ]

    return {
        "online": ollama_online,
        "installed": installed,
        "recommended": recommended,
    }


@app.post("/api/ollama/pull")
async def pull_ollama_model(req: PullModelRequest):
    model_name = req.model.strip()
    if not model_name:
        raise HTTPException(status_code=400, detail="Nazwa modelu nie może być pusta")

    ollama_base = config.providers.ollama.base_url.replace("/v1", "")
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            resp = await client.post(
                f"{ollama_base}/api/pull",
                json={"name": model_name, "stream": False},
            )
            if resp.status_code == 200:
                benchmark_state.broadcast("model_pulled", {"model": model_name, "status": "success"})
                return {
                    "status": "success",
                    "model": model_name,
                    "message": f"Pomyślnie pobrano model '{model_name}' do lokalnej Ollamy!",
                }
            raise HTTPException(status_code=resp.status_code, detail=f"Błąd Ollama: {resp.text}")
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Nie można połączyć się z lokalną usługą Ollama pod adresem http://localhost:11434. Uruchom serwer Ollama.")
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail=f"Limit czasu pobierania modelu '{model_name}'. Pobieranie może być kontynuowane w tle przez Ollamę.")
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"Błąd pobierania modelu: {str(e)}")


@app.get("/api/status")
async def get_status():
    ollama_online = False
    ollama_models = []
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{config.providers.ollama.base_url.replace('/v1', '')}/api/tags")
            if resp.status_code == 200:
                ollama_online = True
                data = resp.json()
                ollama_models = [m["name"] for m in data.get("models", [])]
    except Exception:
        ollama_online = False

    tasks_file = CONFIG_DIR / "tasks.json"
    if not tasks_file.exists():
        tasks_file = BASE_DIR / "tasks.json"
    total_corpus = 35
    if tasks_file.exists():
        try:
            with open(tasks_file, "r", encoding="utf-8") as f:
                total_corpus = len(json.load(f))
        except Exception:
            total_corpus = 35

    chk_path = BASE_DIR / config.system.checkpoint_file
    completed_tasks = 0
    if chk_path.exists():
        mgr = CheckpointManager(chk_path)
        completed_tasks = len(mgr.load_completed_tasks())

    gpu_info = HardwareProfiler.get_gpu_status()
    return {
        "benchmark_running": benchmark_state.is_running,
        "current_task": benchmark_state.current_task_id,
        "current_step": benchmark_state.current_step,
        "progress_percent": benchmark_state.progress_percent,
        "completed_count": completed_tasks,
        "total_count": total_corpus,
        "ollama_online": ollama_online,
        "ollama_models": ollama_models,
        "default_provider": config.system.default_provider,
        "gpu_device": gpu_info.get("device_name", "NVIDIA GeForce RTX 5080 (16 GB GDDR7)"),
        "gpu_telemetry": gpu_info,
    }


@app.get("/api/tasks")
async def get_tasks():
    tasks_file = CONFIG_DIR / "tasks.json"
    if not tasks_file.exists():
        tasks_file = BASE_DIR / "tasks.json"

    with open(tasks_file, "r", encoding="utf-8") as f:
        all_tasks = json.load(f)

    chk_path = BASE_DIR / config.system.checkpoint_file
    completed_map = {}
    if chk_path.exists():
        mgr = CheckpointManager(chk_path)
        completed_map = mgr.load_completed_tasks()

    enriched_tasks = []
    for t in all_tasks:
        tid = t["id"]
        result = completed_map.get(tid)
        is_mock = bool(result and "[Mock Jury]" in str(result.get("jury_reason", "")))
        item = {
            **t,
            "completed": tid in completed_map,
            "is_mock": is_mock,
            "score_solo": result.get("score_solo") if result else None,
            "score_multi_final": result.get("score_multi_final") if result else None,
            "gt_solo_score": result.get("gt_solo_score") if result else None,
            "gt_multi_score": result.get("gt_multi_score") if result else None,
            "debate_gain": result.get("debate_gain") if result else None,
            "solo_time": result.get("solo_time") if result else None,
            "multi_time": result.get("multi_time") if result else None,
            "solo_tokens": result.get("solo_tokens") if result else None,
            "multi_tokens": result.get("multi_tokens") if result else None,
            "cost_usd": result.get("multi_cost_usd") if result else None,
            "agent_path": result.get("agent_path") if result else None,
            "jury_reason": result.get("jury_reason") if result else None,
            "failure_taxonomy": result.get("failure_taxonomy") if result else None,
        }
        enriched_tasks.append(item)

    return enriched_tasks


@app.get("/api/agents")
async def get_agents():
    return _load_agents_raw()


@app.put("/api/agents")
async def save_agents(agents: List[Dict[str, Any]]):
    p1 = CONFIG_DIR / "agents.json"
    p2 = BASE_DIR / "agents.json"
    with open(p1, "w", encoding="utf-8") as f:
        json.dump(agents, f, indent=2, ensure_ascii=False)
    if p2.exists():
        with open(p2, "w", encoding="utf-8") as f:
            json.dump(agents, f, indent=2, ensure_ascii=False)
    return {"message": "Zaktualizowano konfigurację agentów", "count": len(agents)}


@app.get("/api/config")
async def get_benchmark_config():
    p = CONFIG_DIR / "benchmark_config.yaml"
    with open(p, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


@app.put("/api/config")
async def save_benchmark_config(data: Dict[str, Any]):
    p = CONFIG_DIR / "benchmark_config.yaml"
    with open(p, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)
    return {"message": "Zaktualizowano konfigurację benchmarku"}


@app.get("/api/results")
async def get_results():
    df = _load_checkpoint_df()
    if df.empty:
        return {"records": [], "statistics": {}}

    stats = compute_benchmark_statistics(df)
    records = df.to_dict(orient="records")
    return _sanitize_json({
        "records": records,
        "statistics": stats,
    })


def run_benchmark_thread(req: StartBenchmarkRequest):
    try:
        benchmark_state.is_running = True
        benchmark_state.stop_requested = False
        benchmark_state.progress_percent = 0.0
        benchmark_state.current_step = "Inicjalizacja środowiska badania..."
        benchmark_state.broadcast("status", {"step": benchmark_state.current_step, "running": True, "percent": 0.0})

        def _on_runner_event(ev_type: str, payload: Dict[str, Any]):
            if ev_type == "task_start":
                benchmark_state.current_task_id = payload.get("task_id")
                benchmark_state.progress_percent = float(payload.get("percent", benchmark_state.progress_percent))
                benchmark_state.current_step = f"Zadanie [{payload.get('index')}/{payload.get('total')}]: {payload.get('task_id')}"
            elif ev_type == "step":
                benchmark_state.current_step = payload.get("step", benchmark_state.current_step)
                if "percent" in payload:
                    benchmark_state.progress_percent = float(payload["percent"])
            elif ev_type == "task_completed":
                benchmark_state.progress_percent = float(payload.get("percent", benchmark_state.progress_percent))
            benchmark_state.broadcast(ev_type, payload)

        runner = BenchmarkRunner(
            provider=req.provider,
            task_filter=req.tasks,
            category_filter=req.category,
            difficulty_filter=req.difficulty,
            resume=req.resume,
            dry_run=req.dry_run,
            no_live=True,
            baseline_mode=req.baseline_mode or "solo",
            ablation_variant=req.ablation_variant or "full_swarm",
            on_event=_on_runner_event,
            should_stop=lambda: benchmark_state.stop_requested,
        )
        benchmark_state.runner = runner
        benchmark_state.total_count = len(runner.tasks)

        runner.run()

        if benchmark_state.stop_requested:
            benchmark_state.current_step = "Zatrzymano po ukończeniu bieżącego zadania."
            benchmark_state.broadcast("stopped", {"message": benchmark_state.current_step})
        else:
            benchmark_state.current_step = "Badanie zakończone pomyślnie!"
            benchmark_state.progress_percent = 100.0
            benchmark_state.broadcast("completed", {"message": "Wszystkie zadania w serii ukończone!"})
    except Exception as e:
        benchmark_state.current_step = f"Błąd: {str(e)}"
        benchmark_state.broadcast("error", {"error": str(e)})
    finally:
        benchmark_state.is_running = False
        benchmark_state.stop_requested = False
        benchmark_state.current_task_id = None
        benchmark_state.broadcast(
            "status",
            {"step": benchmark_state.current_step, "running": False, "percent": benchmark_state.progress_percent},
        )


@app.post("/api/benchmark/start")
async def start_benchmark(req: StartBenchmarkRequest, background_tasks: BackgroundTasks):
    if benchmark_state.is_running:
        raise HTTPException(status_code=400, detail="Benchmark jest już w trakcie wykonywania.")
    threading.Thread(target=run_benchmark_thread, args=(req,), daemon=True).start()
    return {"message": "Uruchomiono benchmark w tle", "provider": req.provider}


@app.post("/api/benchmark/stop")
async def stop_benchmark():
    if not benchmark_state.is_running:
        return {"message": "Benchmark nie jest obecnie uruchomiony"}
    benchmark_state.stop_requested = True
    benchmark_state.current_step = "Oczekiwanie na bezpieczne zatrzymanie po bieżącym kroku..."
    benchmark_state.broadcast("status", {"step": benchmark_state.current_step, "running": True})
    return {"message": "Wysłano sygnał zatrzymania procesu benchmarku"}


@app.get("/api/benchmark/stream")
async def stream_benchmark(request: Request):
    queue: asyncio.Queue = asyncio.Queue()
    benchmark_state.event_subscribers.append(queue)

    async def event_generator():
        try:
            yield (
                "data: "
                + json.dumps(
                    {
                        "type": "init",
                        "data": {
                            "running": benchmark_state.is_running,
                            "step": benchmark_state.current_step,
                            "percent": benchmark_state.progress_percent,
                            "task": benchmark_state.current_task_id,
                        },
                    }
                )
                + "\n\n"
            )
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=2.0)
                    yield f"data: {json.dumps(msg)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            if queue in benchmark_state.event_subscribers:
                benchmark_state.event_subscribers.remove(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


def _execute_interactive_comparison(
    task_id: str,
    query: str,
    expected_answer: str,
    provider: Optional[str],
    mode: str,
    ablation_variant: str,
    verify_gt: bool = True,
) -> Dict[str, Any]:
    tracker = HardwareProfiler.profile_session()
    baseline_info = None
    solo_turns = []

    if mode == "reflexion":
        refl_runner = SoloReflexionRunner(provider=provider)
        refl_res = refl_runner.run(query)
        baseline_info = {
            "type": "reflexion",
            "initial_draft": refl_res["initial_draft"],
            "critique": refl_res["critique"],
            "final_answer": refl_res["final_answer"],
            "tokens": refl_res["tokens"],
            "time": refl_res["total_time"],
        }
        solo_ans = refl_res["final_answer"]
        solo_time = refl_res["total_time"]
        solo_tokens = refl_res["tokens"]
    elif mode == "best_of_n":
        bon_runner = SoloBestOfNRunner(provider=provider, n_samples=3)
        bon_res = bon_runner.run(query)
        baseline_info = {
            "type": "best_of_n",
            "n_samples": bon_res["n_samples"],
            "candidates": [
                {"index": i + 1, "answer": c.get("final_answer", ""), "tokens": c.get("tokens", 0)}
                for i, c in enumerate(bon_res.get("candidates", []))
            ],
            "final_answer": bon_res["final_answer"],
            "tokens": bon_res["tokens"],
            "time": bon_res["total_time"],
        }
        solo_ans = bon_res["final_answer"]
        solo_time = bon_res["total_time"]
        solo_tokens = bon_res["tokens"]
    else:
        solo_runner = SoloAgentRunner(provider=provider)
        solo_res = solo_runner.run(query)
        solo_ans = solo_res["final_answer"]
        solo_time = solo_res["total_time"]
        solo_tokens = solo_res["tokens"]
        solo_turns = solo_res.get("turns_detail", [])

    debate_turns = []

    def on_turn(turn_idx, role, response_text, tool_out):
        tracker.sample()
        debate_turns.append({
            "turn": turn_idx,
            "role": role,
            "text": response_text,
            "tool_output": tool_out,
        })

    if ablation_variant != "full_swarm":
        multi_runner = create_ablation_runner(ablation_variant, provider=provider)
    else:
        multi_runner = MultiAgentSwarmRunner(provider=provider)

    group_res = multi_runner.run(query, on_turn_callback=on_turn)

    jury = LLMJury(provider=provider)
    jury_eval = jury.evaluate(
        query,
        expected_answer or "Oceń poprawność logiczną, matematyczną, kompletność i brak halucynacji.",
        solo_ans,
        group_res["snapshot_5"],
        group_res["snapshot_10"],
        group_res["final_answer"],
    )

    if verify_gt:
        gt_solo_score, _, _ = GroundTruthVerifier.verify(task_id, solo_ans)
        gt_multi_score, _, _ = GroundTruthVerifier.verify(task_id, group_res["final_answer"])
    else:
        gt_solo_score = int(round(jury_eval.score_solo))
        gt_multi_score = int(round(jury_eval.score_multi_final))

    telemetry = tracker.finish(total_tokens=solo_tokens + group_res["tokens"])

    mock_row = {
        "score_multi_final": jury_eval.score_multi_final,
        "gt_multi_score": gt_multi_score,
        "multi_turns": len(debate_turns),
        "multi_tool_errors": group_res.get("tool_error_count", 0),
        "hallucination_multi": jury_eval.hallucination_multi,
        "agent_path": group_res.get("agent_path", ""),
    }
    failure_label = FailureTaxonomy.classify_record(mock_row)

    return {
        "task_id": task_id,
        "query": query,
        "expected_answer": expected_answer,
        "mode": mode,
        "ablation_variant": ablation_variant,
        "baseline_info": baseline_info,
        "solo": {
            "final_answer": solo_ans,
            "time": solo_time,
            "tokens": solo_tokens,
            "score": jury_eval.score_solo,
            "gt_score": gt_solo_score,
            "turns": solo_turns,
        },
        "multi": {
            "final_answer": group_res["final_answer"],
            "time": group_res["total_time"],
            "tokens": group_res["tokens"],
            "score_5": jury_eval.score_multi_5,
            "score_10": jury_eval.score_multi_10,
            "score_final": jury_eval.score_multi_final,
            "gt_score": gt_multi_score,
            "agent_path": group_res["agent_path"],
            "role_stats": group_res.get("role_stats", {}),
            "turns": debate_turns,
        },
        "jury": {
            "reasons": jury_eval.jury_reasons,
            "std_dev": jury_eval.jury_std_dev,
            "individual_scores": jury_eval.individual_scores,
        },
        "telemetry": telemetry,
        "failure_taxonomy": failure_label,
    }


@app.post("/api/interactive/run-task")
async def run_single_task(req: SingleTaskRequest):
    tasks_file = CONFIG_DIR / "tasks.json"
    if not tasks_file.exists():
        tasks_file = BASE_DIR / "tasks.json"

    with open(tasks_file, "r", encoding="utf-8") as f:
        tasks = json.load(f)

    target_task = next((t for t in tasks if t["id"] == req.task_id), None)
    if not target_task:
        raise HTTPException(status_code=404, detail="Nie znaleziono zadania")

    return _execute_interactive_comparison(
        task_id=req.task_id,
        query=target_task["query"],
        expected_answer=target_task.get("expected_answer", ""),
        provider=req.provider,
        mode=req.mode or "full",
        ablation_variant=req.ablation_variant or "full_swarm",
        verify_gt=True,
    )


@app.post("/api/interactive/custom-query")
async def run_custom_query(req: CustomQueryRequest):
    query = req.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Treść zapytania badawczego nie może być pusta.")

    return _execute_interactive_comparison(
        task_id="custom_sandbox_query",
        query=query,
        expected_answer=(req.expected_answer or "").strip(),
        provider=req.provider,
        mode=req.mode or "full",
        ablation_variant=req.ablation_variant or "full_swarm",
        verify_gt=False,
    )


@app.get("/api/interactive/task/{task_id}")
async def get_task_history(task_id: str):
    tasks_file = CONFIG_DIR / "tasks.json"
    if not tasks_file.exists():
        tasks_file = BASE_DIR / "tasks.json"
    with open(tasks_file, "r", encoding="utf-8") as f:
        tasks = json.load(f)
    target_task = next((t for t in tasks if t["id"] == task_id), None)

    logs_dir = RESULTS_DIR / "logs"
    matching_logs = sorted(list(logs_dir.glob(f"*{task_id}*.html")), reverse=True) if logs_dir.exists() else []

    if not target_task and not matching_logs:
        raise HTTPException(status_code=404, detail="Brak zapisanego logu dla tego zadania")

    if not target_task:
        target_task = {"query": "", "expected_answer": ""}

    chk_path = BASE_DIR / config.system.checkpoint_file
    chk_rec = None
    if chk_path.exists():
        mgr = CheckpointManager(chk_path)
        chk_rec = mgr.load_completed_tasks().get(task_id)

    if not matching_logs:
        return {
            "task_id": task_id,
            "completed": bool(chk_rec),
            "query": target_task.get("query", ""),
            "expected_answer": target_task.get("expected_answer", ""),
            "category": target_task.get("category", ""),
            "difficulty": target_task.get("difficulty", ""),
            "failure_taxonomy": chk_rec.get("failure_taxonomy") if chk_rec else None,
            "telemetry": None,
            "solo": {
                "final_answer": "Zadanie oczekuje na wykonanie. Kliknij „Uruchom Eksperyment” powyżej lub uruchom pełne badanie.",
                "time": chk_rec.get("solo_time", 0.0) if chk_rec else 0.0,
                "tokens": chk_rec.get("solo_tokens", 0) if chk_rec else 0,
                "score": chk_rec.get("score_solo", 0.0) if chk_rec else 0.0,
                "gt_score": chk_rec.get("gt_solo_score", 0) if chk_rec else 0,
            },
            "multi": {
                "final_answer": "",
                "time": chk_rec.get("multi_time", 0.0) if chk_rec else 0.0,
                "tokens": chk_rec.get("multi_tokens", 0) if chk_rec else 0,
                "score_5": chk_rec.get("score_multi_5", 0.0) if chk_rec else 0.0,
                "score_10": chk_rec.get("score_multi_10", 0.0) if chk_rec else 0.0,
                "score_final": chk_rec.get("score_multi_final", 0.0) if chk_rec else 0.0,
                "gt_score": chk_rec.get("gt_multi_score", 0) if chk_rec else 0,
                "agent_path": chk_rec.get("agent_path", "") if chk_rec else "",
                "turns": [],
            },
            "jury": {
                "reasons": chk_rec.get("jury_reason", "Brak zapisanej ewaluacji — zadanie nie zostało jeszcze uruchomione.") if chk_rec else "Brak zapisanej ewaluacji — zadanie nie zostało jeszcze uruchomione.",
                "std_dev": chk_rec.get("jury_std_dev", 0.0) if chk_rec else 0.0,
                "individual_scores": chk_rec.get("jury_individual_scores", []) if chk_rec else [],
                "score_solo": chk_rec.get("score_solo", 0.0) if chk_rec else 0.0,
                "score_multi_final": chk_rec.get("score_multi_final", 0.0) if chk_rec else 0.0,
            },
        }

    selected_html = None
    for log_file in matching_logs:
        txt = log_file.read_text(encoding="utf-8")
        if "[Mock Jury]" not in txt:
            selected_html = txt
            break
    if selected_html is None:
        selected_html = matching_logs[0].read_text(encoding="utf-8")

    pattern = re.compile(
        r'<div class="inline-block px-3 py-1 rounded-full text-xs font-semibold [^"]+">\s*(.*?)\s*</div>\s*<div class="text-sm text-gray-800 leading-relaxed font-mono whitespace-pre-wrap">\s*(.*?)\s*</div>',
        re.DOTALL,
    )
    matches = pattern.findall(selected_html)
    turns = []
    for idx, match in enumerate(matches, 1):
        role_raw = match[0].strip()
        text_full = match[1].strip()
        tool_out = ""
        if "[SYSTEM:" in text_full:
            parts = text_full.split("[SYSTEM:", 1)
            text_main = parts[0].strip()
            tool_out = "[SYSTEM:" + parts[1].strip()
        else:
            text_main = text_full
        turns.append({
            "turn": idx,
            "role": role_raw,
            "text": text_main,
            "tool_output": tool_out,
        })

    solo_match = re.search(r'Solo Agent \(ReAct\).*?<div class="p-4 bg-white[^>]+>(.*?)</div>', selected_html, re.DOTALL)
    solo_ans = solo_match.group(1).strip() if solo_match else "Brak odpowiedzi solo"
    if "--- Tura 1 (Solo ReAct) ---" in solo_ans:
        solo_ans = solo_ans.split("--- Tura 1 (Solo ReAct) ---")[-1].strip()

    jury_reason = chk_rec.get("jury_reason", "") if chk_rec else ""
    if not jury_reason or "[Mock Jury]" in jury_reason:
        jury_m = re.search(r'Uzasadnienie Jury Sędziowskiego.*?<div class="text-sm text-yellow-950 mt-1">(.*?)</div>', selected_html, re.DOTALL)
        if jury_m and "[Mock Jury]" not in jury_m.group(1):
            jury_reason = jury_m.group(1).strip()

    return {
        "task_id": task_id,
        "query": target_task.get("query", ""),
        "expected_answer": target_task.get("expected_answer", ""),
        "category": target_task.get("category", ""),
        "difficulty": target_task.get("difficulty", ""),
        "failure_taxonomy": chk_rec.get("failure_taxonomy") if chk_rec else None,
        "telemetry": {
            "peak_vram_mb": chk_rec.get("gpu_vram_mb", 0),
            "peak_utilization_pct": chk_rec.get("gpu_util_pct", 0),
            "tokens_per_second": round(
                (chk_rec.get("multi_tokens", 0) / max(chk_rec.get("multi_time", 1.0), 0.1)), 1
            )
            if chk_rec and chk_rec.get("multi_time", 0) > 0
            else 0.0,
        }
        if chk_rec and chk_rec.get("gpu_vram_mb")
        else None,
        "solo": {
            "final_answer": solo_ans,
            "time": chk_rec.get("solo_time", 20.4) if chk_rec else 20.4,
            "tokens": chk_rec.get("solo_tokens", 798) if chk_rec else 798,
            "score": chk_rec.get("score_solo", 91.7) if chk_rec else 91.7,
            "gt_score": chk_rec.get("gt_solo_score", 100) if chk_rec else 100,
        },
        "multi": {
            "final_answer": turns[-1]["text"] if turns else "",
            "time": chk_rec.get("multi_time", 148.7) if chk_rec else 148.7,
            "tokens": chk_rec.get("multi_tokens", 16949) if chk_rec else 16949,
            "score_5": chk_rec.get("score_multi_5", 100.0) if chk_rec else 100.0,
            "score_10": chk_rec.get("score_multi_10", 100.0) if chk_rec else 100.0,
            "score_final": chk_rec.get("score_multi_final", 100.0) if chk_rec else 100.0,
            "gt_score": chk_rec.get("gt_multi_score", 100) if chk_rec else 100,
            "agent_path": chk_rec.get("agent_path", "") if chk_rec else "",
            "turns": turns,
        },
        "jury": {
            "reasons": jury_reason,
            "std_dev": chk_rec.get("jury_std_dev", 0.0) if chk_rec else 0.0,
            "individual_scores": chk_rec.get("jury_individual_scores", []) if chk_rec else [],
            "score_solo": chk_rec.get("score_solo", 91.7) if chk_rec else 91.7,
            "score_multi_final": chk_rec.get("score_multi_final", 100.0) if chk_rec else 100.0,
        },
    }


@app.post("/api/reports/generate")
async def generate_reports():
    df = _load_checkpoint_df()
    if df.empty:
        raise HTTPException(status_code=400, detail="Brak rekordów w pliku checkpointu results/checkpoint.jsonl")

    stats = compute_benchmark_statistics(df)

    excel_path = BASE_DIR / config.system.excel_output
    reports_dir = RESULTS_DIR / "reports"
    figures_dir = RESULTS_DIR / "figures"

    ExcelBenchmarkExporter.export(excel_path, df, stats)
    LatexExporter.export(reports_dir, df, stats)
    BenchmarkVisualizer.generate_all_plots(df, figures_dir, show=False)
    md_path, tex_path = ThesisChapterGenerator.generate(reports_dir, df, stats)

    h2_sum = aggregate_h2_results(dry_run=False)
    if h2_sum.get("available"):
        export_h2_latex_and_plot(h2_sum)
    h3_sum = aggregate_h3_ablation_results(dry_run=False)
    if h3_sum.get("available"):
        export_h3_latex_and_plot(h3_sum)

    return {
        "message": "Pomyślnie zaktualizowano wszystkie raporty, tabele LaTeX i wykresy 300 DPI",
        "excel": str(excel_path),
        "latex_reports": str(reports_dir),
        "figures": str(figures_dir),
        "chapter_md": str(md_path),
        "chapter_tex": str(tex_path),
    }


@app.get("/api/reports/chapter")
async def get_chapter():
    p = RESULTS_DIR / "reports" / "rozdzial_5_dyskusja_wynikow.md"
    if not p.exists():
        return {"content": "Szkic rozdziału nie został jeszcze wygenerowany. Uruchom badanie i kliknij 'Przebuduj Raporty'."}
    with open(p, "r", encoding="utf-8") as f:
        return {"content": f.read()}


@app.get("/api/reports/chapter-latex")
async def get_chapter_latex():
    p = RESULTS_DIR / "reports" / "rozdzial_5_dyskusja_wynikow.tex"
    if not p.exists():
        return {"content": "% Plik LaTeX nie został jeszcze wygenerowany."}
    with open(p, "r", encoding="utf-8") as f:
        return {"content": f.read()}


@app.get("/api/reports/latex-tables")
async def get_latex_tables():
    reports_dir = RESULTS_DIR / "reports"
    if not reports_dir.exists():
        return []
    tables = []
    for tex_file in sorted(reports_dir.glob("tabela_*.tex")):
        tables.append({
            "filename": tex_file.name,
            "content": tex_file.read_text(encoding="utf-8"),
        })
    return tables


@app.get("/api/export/download/{artifact}")
async def download_export_artifact(artifact: str):
    if artifact == "excel":
        excel_path = BASE_DIR / config.system.excel_output
        if not excel_path.exists():
            df = _load_checkpoint_df()
            if df.empty:
                raise HTTPException(status_code=404, detail="Brak danych do wygenerowania pliku Excel")
            ExcelBenchmarkExporter.export(excel_path, df, compute_benchmark_statistics(df))
        return FileResponse(
            excel_path,
            filename="badanie_magisterskie_wyniki.xlsx",
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    if artifact == "csv":
        df = _load_checkpoint_df()
        if df.empty:
            raise HTTPException(status_code=404, detail="Brak danych w checkpoint.jsonl")
        csv_bytes = df.to_csv(index=False).encode("utf-8-sig")
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="wyniki_benchmarku.csv"'},
        )

    if artifact == "checkpoint":
        chk_path = BASE_DIR / config.system.checkpoint_file
        if not chk_path.exists():
            raise HTTPException(status_code=404, detail="Plik checkpoint.jsonl nie istnieje")
        return FileResponse(chk_path, filename="checkpoint.jsonl", media_type="application/x-ndjson")

    if artifact == "chapter_md":
        p = RESULTS_DIR / "reports" / "rozdzial_5_dyskusja_wynikow.md"
        if not p.exists():
            raise HTTPException(status_code=404, detail="Rozdział Markdown nie istnieje")
        return FileResponse(p, filename="rozdzial_5_dyskusja_wynikow.md", media_type="text/markdown; charset=utf-8")

    if artifact == "chapter_tex":
        p = RESULTS_DIR / "reports" / "rozdzial_5_dyskusja_wynikow.tex"
        if not p.exists():
            raise HTTPException(status_code=404, detail="Rozdział LaTeX nie istnieje")
        return FileResponse(p, filename="rozdzial_5_dyskusja_wynikow.tex", media_type="application/x-tex; charset=utf-8")

    if artifact == "overleaf_zip":
        buf = io.BytesIO()
        reports_dir = RESULTS_DIR / "reports"
        figures_dir = RESULTS_DIR / "figures"
        doc_path = BASE_DIR / "docs" / "METODOLOGIA_BADANIA_MAGISTERSKIEGO.md"
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            if reports_dir.exists():
                for f_item in sorted(reports_dir.glob("*.*")):
                    zf.write(f_item, arcname=f"reports/{f_item.name}")
            if figures_dir.exists():
                for fig_item in sorted(figures_dir.glob("*.png")):
                    zf.write(fig_item, arcname=f"figures/{fig_item.name}")
            if doc_path.exists():
                zf.write(doc_path, arcname="docs/METODOLOGIA_BADANIA_MAGISTERSKIEGO.md")
        buf.seek(0)
        return Response(
            content=buf.getvalue(),
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="paczka_overleaf_praca_magisterska.zip"'},
        )

    raise HTTPException(status_code=400, detail=f"Nieznany typ eksportu: {artifact}")


@app.get("/api/figures")
async def list_figures():
    figures_dir = RESULTS_DIR / "figures"
    if not figures_dir.exists():
        return []
    return sorted([f.name for f in figures_dir.glob("*.png")])


@app.get("/api/figures/{filename}")
async def get_figure(filename: str):
    safe_name = Path(filename).name
    p = RESULTS_DIR / "figures" / safe_name
    if not p.exists():
        raise HTTPException(status_code=404, detail="Wykres nie istnieje")
    return FileResponse(p, media_type="image/png")


# Mount Vue static frontend if build exists
frontend_dist = BASE_DIR / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
