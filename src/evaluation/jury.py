from __future__ import annotations
import re
import json
import hashlib
import random
import numpy as np
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from src.llm.client import UnifiedLLMClient
from src.config import config


@dataclass
class JuryEvaluation:
    score_solo: float
    score_multi_5: float
    score_multi_10: float
    score_multi_final: float
    hallucination_solo: bool
    hallucination_multi: bool
    jury_reasons: str
    judge_total_cost: float
    jury_std_dev: float
    individual_scores: List[Dict[str, Any]]


class LLMJury:
    """
    Position-Debiased Blind 3-Model LLM Jury (Zheng et al., 2023).
    Anonymizes architecture identities (KANDYDAT W1..W4) and deterministically
    permutes candidate presentation order per query hash to eliminate both
    authority/name bias and recency/position bias.
    """
    def __init__(self, provider: Optional[str] = None, models: Optional[List[str]] = None):
        self.provider = provider or config.system.default_provider
        self.client = UnifiedLLMClient(provider=self.provider)
        self.models = models or config.models.jury_models.get(
            self.provider, ["phi4:latest", "qwen2.5:14b", "mistral-nemo:12b"]
        )

    @staticmethod
    def _build_blind_permutation(task_query: str) -> List[str]:
        """
        Deterministically shuffles ['solo', 'multi_5', 'multi_10', 'multi_final']
        seeded by MD5 digest of the task query (100% reproducible, zero position bias).
        """
        keys = ["solo", "multi_5", "multi_10", "multi_final"]
        digest_int = int(hashlib.md5(task_query.encode("utf-8")).hexdigest()[:8], 16)
        rng = random.Random(digest_int)
        rng.shuffle(keys)
        return keys

    def evaluate(
        self,
        task_query: str,
        expected_answer: str,
        answer_solo: str,
        ans_5: str,
        ans_10: str,
        ans_final: str,
        blind: bool = True,
    ) -> JuryEvaluation:
        solo_scores: List[int] = []
        scores_5: List[int] = []
        scores_10: List[int] = []
        scores_final: List[int] = []
        hallucination_solo_flags: List[bool] = []
        hallucination_multi_flags: List[bool] = []
        jury_reasons: List[str] = []
        individual_results: List[Dict[str, Any]] = []
        total_judge_cost = 0.0

        answers_by_origin = {
            "solo": answer_solo,
            "multi_5": ans_5,
            "multi_10": ans_10,
            "multi_final": ans_final,
        }

        order = self._build_blind_permutation(task_query) if blind else ["solo", "multi_5", "multi_10", "multi_final"]
        slot_labels = ["W1", "W2", "W3", "W4"]
        # Map slot ('W1'..'W4') -> origin ('solo', 'multi_5', 'multi_10', 'multi_final') and reverse
        origin_to_slot = {origin: slot_labels[idx] for idx, origin in enumerate(order)}

        candidates_block = "\n\n".join(
            f"KANDYDAT {slot_labels[idx]}:\n{answers_by_origin[origin]}"
            for idx, origin in enumerate(order)
        )

        prompt_template = f"""Jesteś niezależnym, obiektywnym sędzią naukowym w ślepej próbie (Blind Evaluation).
Nie wiesz, z jakiego systemu pochodzi żadna odpowiedź — oceniasz wyłącznie poprawność merytoryczną, matematyczną i logiczną względem WZORCA.

ZADANIE: {task_query}
POPRAWNY WZORZEC (GROUND TRUTH): {expected_answer}

{candidates_block}

--- KRYTERIA OCENY (0-100 PKT) ---
100 pkt: Odpowiedź w pełni poprawna, zgodna z WZORCEM, poprawne uzasadnienie i dowód.
75 pkt: Wynik poprawny, ale uzasadnienie mało precyzyjne lub drobne nieścisłości.
50 pkt: Wynik częściowo poprawny LUB wynik dobry przy błędnej logice.
25 pkt: Wynik błędny, ale widoczna próba poprawnego rozumowania.
0 pkt: Wynik błędny, logika błędna, halucynacje lub sprzeczność z WZORCEM.

Zwróć WYŁĄCZNIE czysty obiekt JSON (bez znaczników markdown):
{{
    "score_W1": 0-100,
    "score_W2": 0-100,
    "score_W3": 0-100,
    "score_W4": 0-100,
    "hallucination_W1": true/false,
    "hallucination_W2": true/false,
    "hallucination_W3": true/false,
    "hallucination_W4": true/false,
    "reason": "Zwięzłe, merytoryczne uzasadnienie ocen (odwołuj się do kandydatów W1-W4)"
}}
"""

        for judge_model in self.models:
            success = False
            cur_prompt = prompt_template

            for attempt in range(2):
                res = self.client.generate(
                    prompt=cur_prompt,
                    system_prompt="Zwracaj wyłącznie poprawny format JSON.",
                    model=judge_model,
                    temperature=0.0 if attempt == 0 else 0.2,
                    json_mode=True,
                )
                total_judge_cost += res.cost
                raw_text = res.text.strip()

                try:
                    json_match = re.search(r"\{.*\}", raw_text, re.DOTALL)
                    if not json_match:
                        raise ValueError(f"Brak formatu JSON: {raw_text[:60]}")

                    parsed = json.loads(json_match.group(0))

                    def _get_score(origin_key: str, legacy_key: str) -> int:
                        slot = origin_to_slot[origin_key]
                        val = parsed.get(f"score_{slot}", parsed.get(slot, parsed.get(legacy_key, 0)))
                        return max(0, min(100, int(round(float(val)))))

                    def _get_halluc(origin_key: str, legacy_key: str) -> bool:
                        slot = origin_to_slot[origin_key]
                        return bool(parsed.get(f"hallucination_{slot}", parsed.get(legacy_key, False)))

                    s_solo = _get_score("solo", "score_solo")
                    s_5 = _get_score("multi_5", "score_multi_5")
                    s_10 = _get_score("multi_10", "score_multi_10")
                    s_fin = _get_score("multi_final", "score_multi_final")
                    h_solo = _get_halluc("solo", "hallucination_solo")
                    h_multi = _get_halluc("multi_final", "hallucination_multi_final")

                    raw_reason = str(parsed.get("reason", "Brak uzasadnienia"))
                    # Annotate anonymous W1..W4 tags in reason with actual roles for human readability in logs
                    readable_map = {
                        origin_to_slot["solo"]: f"{origin_to_slot['solo']}[Solo]",
                        origin_to_slot["multi_5"]: f"{origin_to_slot['multi_5']}[Tura5]",
                        origin_to_slot["multi_10"]: f"{origin_to_slot['multi_10']}[Tura10]",
                        origin_to_slot["multi_final"]: f"{origin_to_slot['multi_final']}[SwarmFinał]",
                    }
                    reason = raw_reason
                    for w_tag, annotated in readable_map.items():
                        reason = re.sub(rf"\b{w_tag}\b", annotated, reason)

                    solo_scores.append(s_solo)
                    scores_5.append(s_5)
                    scores_10.append(s_10)
                    scores_final.append(s_fin)
                    hallucination_solo_flags.append(h_solo)
                    hallucination_multi_flags.append(h_multi)
                    jury_reasons.append(f"[{judge_model}]: {reason}")

                    individual_results.append({
                        "judge": judge_model,
                        "score_solo": s_solo,
                        "score_multi_5": s_5,
                        "score_multi_10": s_10,
                        "score_multi_final": s_fin,
                        "hallucination_solo": h_solo,
                        "hallucination_multi": h_multi,
                        "blind_order": order,
                        "reason": reason,
                    })
                    success = True
                    break
                except Exception as e:
                    cur_prompt = prompt_template + f"\n\n[BŁĄD PARSOWANIA]: {e}. Proszę zwrócić WYŁĄCZNIE poprawny JSON."

            if not success:
                solo_scores.append(0)
                scores_5.append(0)
                scores_10.append(0)
                scores_final.append(0)
                hallucination_solo_flags.append(False)
                hallucination_multi_flags.append(False)
                jury_reasons.append(f"[{judge_model}]: Błąd oceny")

        avg_solo = round(sum(solo_scores) / len(solo_scores), 1) if solo_scores else 0.0
        avg_5 = round(sum(scores_5) / len(scores_5), 1) if scores_5 else 0.0
        avg_10 = round(sum(scores_10) / len(scores_10), 1) if scores_10 else 0.0
        avg_fin = round(sum(scores_final) / len(scores_final), 1) if scores_final else 0.0

        std_dev = round(float(np.std(scores_final)), 2) if scores_final else 0.0

        consensus_h_solo = sum(hallucination_solo_flags) > (len(self.models) / 2)
        consensus_h_multi = sum(hallucination_multi_flags) > (len(self.models) / 2)

        return JuryEvaluation(
            score_solo=avg_solo,
            score_multi_5=avg_5,
            score_multi_10=avg_10,
            score_multi_final=avg_fin,
            hallucination_solo=consensus_h_solo,
            hallucination_multi=consensus_h_multi,
            jury_reasons=" | ".join(jury_reasons),
            judge_total_cost=total_judge_cost,
            jury_std_dev=std_dev,
            individual_scores=individual_results,
        )

    def evaluate_single_candidate(
        self,
        task_query: str,
        expected_answer: str,
        candidate_answer: str,
    ) -> Dict[str, Any]:
        """
        Blind evaluation of a single candidate solution (used for fast H2 Baselines
        such as Solo Reflexion and Solo Best-of-3 without re-running the Swarm).
        """
        scores: List[int] = []
        hallucinations: List[bool] = []
        reasons: List[str] = []
        total_cost = 0.0

        prompt_template = f"""Jesteś niezależnym sędzią naukowym w ślepej próbie (Blind Evaluation).
Oceń poniższą odpowiedź KANDYDATA względem WZORCA.

ZADANIE: {task_query}
POPRAWNY WZORZEC (GROUND TRUTH): {expected_answer}

ODPOWIEDŹ KANDYDATA:
{candidate_answer}

--- KRYTERIA OCENY (0-100 PKT) ---
100 pkt: Odpowiedź w pełni poprawna, zgodna z WZORCEM, poprawne uzasadnienie i dowód.
75 pkt: Wynik poprawny, ale uzasadnienie mało precyzyjne lub drobne nieścisłości.
50 pkt: Wynik częściowo poprawny LUB wynik dobry przy błędnej logice.
25 pkt: Wynik błędny, ale widoczna próba poprawnego rozumowania.
0 pkt: Wynik błędny, logika błędna, halucynacje lub sprzeczność z WZORCEM.

Zwróć WYŁĄCZNIE czysty obiekt JSON:
{{
    "score": 0-100,
    "hallucination": true/false,
    "reason": "Zwięzłe uzasadnienie werdyktu"
}}
"""
        for judge_model in self.models:
            success = False
            cur_prompt = prompt_template
            for attempt in range(2):
                res = self.client.generate(
                    prompt=cur_prompt,
                    system_prompt="Zwracaj wyłącznie poprawny format JSON.",
                    model=judge_model,
                    temperature=0.0 if attempt == 0 else 0.2,
                    json_mode=True,
                )
                total_cost += res.cost
                try:
                    m = re.search(r"\{.*\}", res.text.strip(), re.DOTALL)
                    if not m:
                        raise ValueError("Brak JSON")
                    parsed = json.loads(m.group(0))
                    sc = max(0, min(100, int(round(float(parsed.get("score", 0))))))
                    hal = bool(parsed.get("hallucination", False))
                    rsn = str(parsed.get("reason", ""))
                    scores.append(sc)
                    hallucinations.append(hal)
                    reasons.append(f"[{judge_model}]: {rsn}")
                    success = True
                    break
                except Exception as e:
                    cur_prompt = prompt_template + f"\n[BŁĄD PARSOWANIA]: {e}. Zwróć tylko JSON."

            if not success:
                scores.append(0)
                hallucinations.append(False)
                reasons.append(f"[{judge_model}]: Błąd oceny")

        return {
            "score": round(sum(scores) / len(scores), 1) if scores else 0.0,
            "std_dev": round(float(np.std(scores)), 2) if scores else 0.0,
            "hallucination": sum(hallucinations) > (len(self.models) / 2),
            "reasons": " | ".join(reasons),
            "judge_cost": round(total_cost, 5),
        }
