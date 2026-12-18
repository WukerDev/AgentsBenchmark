from __future__ import annotations
from typing import Dict, Any, Optional, Callable, List
from src.llm.client import UnifiedLLMClient
from src.tools.registry import process_tools_in_response
from src.config import config

SOLO_SYSTEM_PROMPT = """Jesteś zaawansowanym asystentem AI rozwiązującym złożone problemy analityczne, programistyczne i logiczne.
Masz dostęp do następujących narzędzi. Używaj ich pisząc dokładnie w nowej linii:
1. SEARCH: zapytanie (Szuka informacji w internecie)
2. LOCAL_DOC: zapytanie (Szuka w bezpiecznej lokalnej bazie danych firmy)
3. CALC: wyrażenie_matematyczne (Bezpieczny, precyzyjny kalkulator symboliczny np. CALC: 2**32 / 1024)
4. ```python
print(2+2)
``` (Wykonuje kod Python w izolowanym środowisku. ZAWSZE używaj print() aby zobaczyć wynik).

Po użyciu narzędzia, system zwróci Ci wynik. Przeanalizuj go i kontynuuj rozumowanie.
Gdy osiągniesz ostateczną, zweryfikowaną odpowiedź, zakończ wypowiedź słowami 'ZATWIERDZAM WYNIK' i podaj ostateczną konkluzję."""


class SoloAgentRunner:
    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
        seed_offset: int = 0
    ):
        self.provider = provider or config.system.default_provider
        self.model = model or config.models.solo_model.get(self.provider, "qwen2.5:14b")
        self.temperature = temperature
        self.seed_offset = seed_offset
        self.client = UnifiedLLMClient(provider=self.provider)

    def run(
        self,
        task_query: str,
        on_turn_callback: Optional[Callable[[int, str, str], None]] = None,
        temperature: Optional[float] = None,
        seed_offset: Optional[int] = None
    ) -> Dict[str, Any]:
        chat_history = f"ZADANIE: {task_query}"
        total_gen_time = 0.0
        total_tool_time = 0.0
        total_tokens = 0
        total_cost = 0.0
        turn_count = 0
        final_answer = ""
        tool_counts: Dict[str, int] = {"python": 0, "calculator": 0, "web_search": 0, "local_docs": 0}
        tool_error_count = 0
        turns_detail: List[Dict[str, Any]] = []
        max_turns = config.execution.max_solo_turns

        eff_temp = temperature if temperature is not None else self.temperature
        eff_seed = config.system.seed + (seed_offset if seed_offset is not None else self.seed_offset)

        while turn_count < max_turns:
            turn_count += 1
            agent_input = (
                f"{chat_history}\n\n"
                "[Oczekuję na Twoją analizę i użycie narzędzi (CALC, SEARCH, LOCAL_DOC, python), "
                "lub słowa 'ZATWIERDZAM WYNIK' jeśli znasz ostateczną odpowiedź]"
            )

            res = self.client.generate(
                prompt=agent_input,
                system_prompt=SOLO_SYSTEM_PROMPT,
                model=self.model,
                temperature=eff_temp,
                seed=eff_seed
            )

            total_gen_time += res.generation_time
            total_tokens += res.tokens
            total_cost += res.cost
            response_text = res.text

            tool_output, tool_time, tool_results = process_tools_in_response(response_text)
            total_tool_time += tool_time

            for tr in tool_results:
                tool_counts[tr.tool_name] = tool_counts.get(tr.tool_name, 0) + 1
                if "BŁĄD" in tr.output or "Error" in tr.output or "Traceback" in tr.output:
                    tool_error_count += 1

            turns_detail.append({
                "turn": turn_count,
                "role": "Solo ReAct",
                "text": response_text,
                "tool_output": tool_output,
                "tokens": res.tokens,
                "time": round(res.generation_time + tool_time, 2)
            })

            chat_history += f"\n\n--- Tura {turn_count} (Solo ReAct) ---\n{response_text}"
            if tool_output:
                chat_history += tool_output

            if on_turn_callback:
                on_turn_callback(turn_count, response_text, tool_output)

            final_answer = response_text

            if "ZATWIERDZAM WYNIK" in response_text.upper():
                break

        return {
            "final_answer": final_answer,
            "turns": turn_count,
            "turns_detail": turns_detail,
            "generation_time": round(total_gen_time, 2),
            "tool_time": round(total_tool_time, 2),
            "total_time": round(total_gen_time + total_tool_time, 2),
            "tokens": total_tokens,
            "cost": round(total_cost, 4),
            "tool_counts": tool_counts,
            "tool_error_count": tool_error_count,
            "chat_history": chat_history
        }
