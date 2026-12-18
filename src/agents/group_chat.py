from __future__ import annotations
import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Callable
from src.agents.base_agent import AgentConfig
from src.llm.client import UnifiedLLMClient, LLMResponse
from src.tools.registry import process_tools_in_response
from src.config import config, CONFIG_DIR

DEFAULT_AGENTS_PATH = CONFIG_DIR / "agents.json"
FALLBACK_AGENTS_PATH = Path("agents.json")


def load_agents_config(path: Optional[Path] = None) -> List[AgentConfig]:
    p = path or (DEFAULT_AGENTS_PATH if DEFAULT_AGENTS_PATH.exists() else FALLBACK_AGENTS_PATH)
    with open(p, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return [AgentConfig(**item) for item in raw]


class MultiAgentSwarmRunner:
    """
    Directed Cognitive Graph Multi-Agent Swarm G = (V, E).
    Implements dynamic history-conditioned orchestration v_{t+1} = Orchestrator(H_t, Q, v_t),
    ablation-safe speaker routing, and anti-oscillation guards.
    """
    def __init__(
        self,
        provider: Optional[str] = None,
        agents_config: Optional[List[AgentConfig]] = None,
        model_override: Optional[str] = None
    ):
        self.provider = provider or config.system.default_provider
        self.agents_config = agents_config or load_agents_config()
        self.model_override = model_override
        self.client = UnifiedLLMClient(provider=self.provider)

        self.agents_map: Dict[str, AgentConfig] = {}
        for a in self.agents_config:
            if self.model_override:
                a_copy = a.model_copy(update={"model": self.model_override})
                self.agents_map[a.id] = a_copy
            else:
                self.agents_map[a.id] = a

        self.active_worker_ids: List[str] = [
            a.id for a in self.agents_config if a.id != "orchestrator"
        ]

    def _filter_active(self, candidates: List[str]) -> List[str]:
        return [cid for cid in candidates if cid in self.agents_map and cid != "orchestrator"]

    def _resolve_fallback(self, last_speaker_id: str) -> str:
        """
        Ablation-safe deterministic fallback chain when LLM orchestrator output
        is ambiguous or references an excluded role.
        """
        preferred_chains: Dict[str, List[str]] = {
            "none": ["analyst", "coder", "solver", "secretary"],
            "analyst": ["coder", "solver", "secretary"],
            "archivist": ["coder", "solver", "secretary"],
            "coder": ["qa_engineer", "solver", "critic", "secretary"],
            "qa_engineer": ["solver", "security_auditor", "fact_checker", "critic", "secretary"],
            "security_auditor": ["solver", "critic", "secretary"],
            "fact_checker": ["solver", "critic", "secretary"],
            "solver": ["devil", "critic", "secretary"],
            "devil": ["solver", "coder", "critic", "secretary"],
            "critic": ["secretary", "solver"]
        }
        chain = preferred_chains.get(last_speaker_id, ["solver", "secretary"])
        for candidate in chain:
            if candidate in self.agents_map and candidate != last_speaker_id:
                return candidate
        for candidate in self.active_worker_ids:
            if candidate != last_speaker_id:
                return candidate
        return "finish"

    def _select_next_speaker(
        self,
        history: str,
        task: str,
        last_speaker_id: str,
        role_counts: Dict[str, int],
        last_turn_had_tool_error: bool
    ) -> Tuple[str, LLMResponse]:
        zero_res = lambda label: LLMResponse(
            text=label, tokens=0, generation_time=0.0, cost=0.0, model="", provider=self.provider
        )

        if last_speaker_id == "secretary":
            return "finish", zero_res("finish")

        if not self.active_worker_ids:
            return "finish", zero_res("finish")

        if last_speaker_id == "critic":
            last_msg = history.split("---")[-1].strip().upper() if history else ""
            if "ZATWIERDZAM" in last_msg or "APPROVE" in last_msg:
                target = "secretary" if "secretary" in self.agents_map else "finish"
                return target, zero_res(target)

        devil_count = role_counts.get("devil", 0)
        if last_speaker_id == "solver" and devil_count >= 2:
            if "critic" in self.agents_map:
                return "critic", zero_res("critic")
            if "secretary" in self.agents_map:
                return "secretary", zero_res("secretary")

        # Candidate selection respecting active ablation configuration
        if last_speaker_id == "coder":
            available = self._filter_active(["qa_engineer"])
            if not available:
                available = self._filter_active(["solver", "security_auditor", "fact_checker", "critic", "secretary"])
        elif last_speaker_id == "solver":
            available = self._filter_active(["devil", "critic"])
            if not available:
                available = self._filter_active(["secretary"])
        elif last_speaker_id == "qa_engineer":
            # Anti-ping-pong guard: only return to coder if there was a traceback/error
            # and coder hasn't already retried >= 3 times
            last_block = history.split("---")[-1] if history else ""
            mentions_error = any(
                kw in last_block.lower()
                for kw in ["traceback", "błąd", "syntaxerror", "exception", "error", "popraw"]
            )
            need_fix = (last_turn_had_tool_error or mentions_error) and role_counts.get("coder", 0) < 3
            if need_fix:
                available = self._filter_active(["coder", "solver", "security_auditor", "fact_checker"])
            else:
                available = self._filter_active(["solver", "security_auditor", "fact_checker", "critic", "secretary"])
        else:
            available = [aid for aid in self.active_worker_ids if aid != last_speaker_id]

        if not available:
            return "finish", zero_res("finish")

        # Deterministic short-circuit when only 1 valid transition exists (saves LLM call)
        if len(available) == 1:
            return available[0], zero_res(available[0])

        orch_cfg = self.agents_map.get("orchestrator")
        orch_model = self.model_override or (orch_cfg.model if orch_cfg else "qwen2.5:14b")

        # Provide recent conversation history H_t so Orchestrator makes context-aware transitions
        history_parts = [p.strip() for p in history.split("---") if p.strip()]
        recent_snippet = "\n---\n".join(history_parts[-3:]) if history_parts else "(Brak wypowiedzi - początek dyskusji)"
        if len(recent_snippet) > 1800:
            recent_snippet = "...\n" + recent_snippet[-1800:]

        prompt = f"""ZADANIE: {task}

DOTYCHCZASOWE WYSTĄPIENIA RÓL: {json.dumps(role_counts, ensure_ascii=False)}
OSTATNI MÓWCA: {last_speaker_id}
OSTATNIE WYPOWIEDZI W DYSKUSJI (H_t):
{recent_snippet}

DOSTĘPNI AGENCI DO WYBORU (wybierz TYLKO z tej listy): {available}

ZASADY PRZEPŁYWU:
- Na starcie ('none'): wybierz 'archivist' (gdy zadanie pyta o wewnętrzną bazę firmy/projekt), 'analyst' (gdy wymaga wiedzy z sieci/CVE), 'coder' (gdy wymaga obliczeń/symulacji Python) lub 'solver' (czysta logika/fizyka).
- Po 'analyst' lub 'archivist' -> 'coder' (jeśli trzeba coś policzyć) lub 'solver'.
- Po 'qa_engineer': jeśli kod zadziałał poprawnie i wynik jest znany -> przekaż do 'security_auditor' (bezpieczeństwo/krypto), 'fact_checker' (fizyka/logika) lub bezpośrednio do 'solver'! Wracaj do 'coder' TYLKO gdy w kodzie wystąpił błąd wykonania (Traceback).
- Po 'security_auditor' lub 'fact_checker' -> 'solver'.
- Po 'solver' -> 'devil' (jeśli jeszcze nie krytykował założeń) lub 'critic'.
- Po 'devil' -> 'solver' (by odparł zarzuty) lub 'coder' (by sprawdził kontrprzykład).
- Po 'critic' -> 'secretary' (jeśli zatwierdzono rozwiązanie) lub 'solver' (jeśli wykryto lukę).
- STRAŻNIK: Nie zapętlaj tych samych ról! Gdy rozwiązanie jest zweryfikowane, kieruj do 'critic' -> 'secretary'.

Odpowiedz DOKŁADNIE jednym słowem będącym ID wybranego agenta z listy {available}:"""

        orch_res = self.client.generate(
            prompt=prompt,
            system_prompt=orch_cfg.system_prompt if orch_cfg else "Wybierz jednego agenta z podanej listy.",
            model=orch_model,
            temperature=0.1
        )
        decision = orch_res.text.strip().lower()

        chosen = None
        # Prefer exact token match first, then substring match against available agents
        decision_tokens = [tok.strip(".,:;\"'`()[]") for tok in decision.split()]
        for aid in available:
            if aid in decision_tokens:
                chosen = aid
                break
        if not chosen:
            for aid in available:
                if aid in decision:
                    chosen = aid
                    break

        if not chosen and "finish" in decision_tokens:
            chosen = "finish"

        if not chosen:
            fallback = self._resolve_fallback(last_speaker_id)
            chosen = fallback if (fallback in available or fallback == "finish") else available[0]

        return chosen, orch_res

    def run(
        self,
        task_query: str,
        on_turn_callback: Optional[Callable[[int, str, str, str], None]] = None
    ) -> Dict[str, Any]:
        chat_history = ""
        total_gen_time = 0.0
        total_tool_time = 0.0
        total_tokens = 0
        total_cost = 0.0
        turn_count = 0
        final_answer = ""
        last_speaker = "none"
        last_turn_had_tool_error = False
        agent_path: List[str] = []
        transitions: List[Tuple[str, str]] = []
        role_counts: Dict[str, int] = {}
        role_stats: Dict[str, Dict[str, Any]] = {}
        tool_counts: Dict[str, int] = {"python": 0, "calculator": 0, "web_search": 0, "local_docs": 0}
        tool_error_count = 0
        snapshot_5 = ""
        snapshot_10 = ""
        max_turns = config.execution.max_group_turns

        while turn_count < max_turns:
            turn_count += 1

            if turn_count >= max_turns - 1 and last_speaker != "secretary" and "secretary" in self.agents_map:
                next_agent_id = "secretary"
                orch_res = LLMResponse(
                    text="secretary", tokens=0, generation_time=0.0, cost=0.0, model="", provider=self.provider
                )
            else:
                next_agent_id, orch_res = self._select_next_speaker(
                    chat_history, task_query, last_speaker, role_counts, last_turn_had_tool_error
                )

            total_gen_time += orch_res.generation_time
            total_tokens += orch_res.tokens
            total_cost += orch_res.cost

            if next_agent_id == "finish":
                break

            cur_agent_cfg = self.agents_map.get(next_agent_id)
            if not cur_agent_cfg:
                next_agent_id = self._resolve_fallback(last_speaker)
                cur_agent_cfg = self.agents_map.get(next_agent_id)
                if not cur_agent_cfg:
                    break

            if last_speaker != "none":
                transitions.append((last_speaker, next_agent_id))
            agent_path.append(next_agent_id)
            role_counts[next_agent_id] = role_counts.get(next_agent_id, 0) + 1

            history_parts = chat_history.split("---")
            recent_history = "---".join(history_parts[-6:]) if len(history_parts) > 6 else chat_history

            agent_input = (
                f"ZADANIE: {task_query}\n\n"
                f"OSTATNIE WYDARZENIA W HISTORII:\n{recent_history}\n\n"
                f"Jesteś agentem: {cur_agent_cfg.role} ({cur_agent_cfg.id}).\n"
                f"Użyj narzędzia jeśli potrzebujesz (CALC: wyrażenie, SEARCH: zapytanie, LOCAL_DOC: zapytanie, ```python...```)."
            )

            agent_res = self.client.generate(
                prompt=agent_input,
                system_prompt=cur_agent_cfg.system_prompt,
                model=cur_agent_cfg.model,
                temperature=0.3
            )

            total_gen_time += agent_res.generation_time
            total_tokens += agent_res.tokens
            total_cost += agent_res.cost
            response_text = agent_res.text

            tool_output, tool_time, tool_results = process_tools_in_response(response_text)
            total_tool_time += tool_time

            turn_tool_errors = 0
            for tr in tool_results:
                tool_counts[tr.tool_name] = tool_counts.get(tr.tool_name, 0) + 1
                if "BŁĄD" in tr.output or "Error" in tr.output or "Traceback" in tr.output:
                    tool_error_count += 1
                    turn_tool_errors += 1
            last_turn_had_tool_error = turn_tool_errors > 0

            r_stat = role_stats.setdefault(next_agent_id, {"turns": 0, "tokens": 0, "time": 0.0})
            r_stat["turns"] += 1
            r_stat["tokens"] += agent_res.tokens
            r_stat["time"] = round(r_stat["time"] + agent_res.generation_time + tool_time, 2)

            if tool_output:
                response_text += tool_output

            chat_history += f"\n--- {cur_agent_cfg.role} ({cur_agent_cfg.id}) ---\n{response_text}\n"
            final_answer = response_text
            last_speaker = next_agent_id

            if turn_count == 5:
                snapshot_5 = final_answer
            elif turn_count == 10:
                snapshot_10 = final_answer

            if on_turn_callback:
                on_turn_callback(turn_count, cur_agent_cfg.role, response_text, tool_output)

            if next_agent_id == "secretary":
                break

        if not snapshot_5:
            snapshot_5 = final_answer
        if not snapshot_10:
            snapshot_10 = final_answer

        return {
            "final_answer": final_answer,
            "snapshot_5": snapshot_5,
            "snapshot_10": snapshot_10,
            "turns": turn_count,
            "generation_time": round(total_gen_time, 2),
            "tool_time": round(total_tool_time, 2),
            "total_time": round(total_gen_time + total_tool_time, 2),
            "tokens": total_tokens,
            "cost": round(total_cost, 4),
            "agent_path": " -> ".join(agent_path),
            "transitions": transitions,
            "role_counts": role_counts,
            "role_stats": role_stats,
            "tool_counts": tool_counts,
            "tool_error_count": tool_error_count,
            "chat_history": chat_history
        }
