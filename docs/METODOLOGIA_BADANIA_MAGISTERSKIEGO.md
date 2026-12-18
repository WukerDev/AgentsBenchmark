# Metodologia Badawcza do Pracy Magisterskiej 🎓
**Tytuł roboczy:** *Empiryczna analiza skuteczności i dynamiki roju wieloagentowego w porównaniu z zaawansowanymi baseline'ami jednoagentowymi przy zrównanym budżecie obliczeniowym na konsumenckim akceleratorze RTX 5080 (16 GB).*

---

## 1. Wprowadzenie i Teoretyczny Model Badawczy

Współczesne badania nad systemami opartymi na wielkich modelach językowych (LLM) koncentrują się na paradygmacie agentowym. W literaturze naukowej kluczowym pytaniem pozostaje:
> **Pytanie badawcze:** Czy wyższa skuteczność roju wieloagentowego (*Multi-Agent Swarm*) wynika z rzeczywistej synergii kognitywnej i podziału ról, czy jest jedynie artefaktem zwiększonego budżetu obliczeniowego w fazie wnioskowania (*Test-Time Compute Scaling*)?

Niniejsza platforma badawcza została zaprojektowana, aby odpowiedzieć na to pytanie z zachowaniem rygoru metodologicznego wymaganego w pracach magisterskich oraz publikacjach naukowych.

### 1.1. Formalizacja Matematyczna Grafu Roju
Rój wieloagentowy modelowany jest jako sterowany graf kognitywny $G = (V, E)$, gdzie:
- $V = \{v_{\text{orch}}, v_{\text{analyst}}, v_{\text{archivist}}, v_{\text{coder}}, v_{\text{qa}}, v_{\text{sec}}, v_{\text{fact}}, v_{\text{solver}}, v_{\text{devil}}, v_{\text{critic}}, v_{\text{secr}}\}$ to zbiór 10 wyspecjalizowanych agentów kognitywnych oraz koordynatora.
- $E \subseteq V \times V$ to dopuszczalne krawędzie przekazywania wątku. W przeciwieństwie do statycznych łańcuchów (Linear Chains), wybór następnika $v_{t+1} \in V$ w turze $t$ jest funkcją dyskusji i bieżącego stanu hipotezy:
  $$v_{t+1} = \operatorname{Orchestrator}(H_t, Q, v_t)$$
  gdzie $H_t$ oznacza historię wypowiedzi, a $Q$ treść zadania.

### 1.2. Model Pojedynczego Agenta ReAct
Architektura jednoagentowa bazuje na kanonicznym paradygmacie ReAct (Yao et al., 2022):
$$\text{Krok } t: \quad \tau_t = (\text{Thought}_t, \text{Action}_t, \text{Observation}_t)$$
Agent ma do dyspozycji interpreter kodu Python, kalkulator symboliczny oraz wyszukiwarkę.

---

## 2. Hipotezy Badawcze

W pracy weryfikowane są cztery główne hipotezy:
- **$H_1$ (Przewaga Merytoryczna):** Rój agentów osiąga statystycznie istotnie wyższy wynik punktowy ($p < 0.05$, test Wilcoxona, $d \ge 0.8$) niż pojedynczy agent ReAct na problemach trudnych (*hard*) wymagających wieloaspektowej weryfikacji.
- **$H_2$ (Synergia Ponad Skalowanie Tokenów):** Skuteczność roju przewyższa zaawansowany baseline **Solo Best-of-N** oraz **Solo Reflexion** przy zrównanym koszcie tokenowym, co dowodzi obecności synergii kognitywnej, a nie tylko efektu próbkowania.
- **$H_3$ (Istotność Roli Adwokata Diabła - Badanie Ablacyjne):** Usunięcie roli *Devil's Advocate* lub *Scientific Fact-Checker* prowadzi do mierzalnego wzrostu wskaźnika kaskadowych halucynacji (*Cascading Hallucinations*) oraz spadku wskaźnika samo-korekty (*Self-Correction Rate*).
- **$H_4$ (Wykonalność na Akceleratorze 16 GB):** Zastosowanie skwantyzowanych modeli 14B (Q4_K_M) na architekturze NVIDIA GeForce RTX 5080 pozwala na stabilną realizację pełnej 15-turowej debaty bez przepełnienia bufora VRAM (Peak VRAM < 15.5 GB).

---

## 3. Zrównanie Kosztu Obliczeniowego (Compute & Token Parity Baselines)

Podstawowy zarzut recenzentów wobec badań wieloagentowych brzmi: *„Swarm wygrał, bo zużył 5-10× więcej tokenów”*. Aby wykluczyć ten zarzut, zaimplementowano dwa zaawansowane baseline'y:

```
[Problem Q]
   │
   ├───> 1. Solo ReAct (Pojedyncza próba, niski koszt: ~800 tokenów)
   │
   ├───> 2. Solo Best-of-N / Self-Consistency (3 niezależne próby + synteza: ~2 500 tokenów)
   │
   ├───> 3. Solo Reflexion (Szkic -> Rygorystyczna samo-krytyka -> Korekta: ~2 800 tokenów)
   │
   └───> 4. Multi-Agent Swarm (Wieloosobowa debata, krzyżowy audyt: ~8 000 - 15 000 tokenów)
```

1. **Solo Best-of-N (`SoloBestOfNRunner`)**:
   - Generuje $N=3$ niezależne trajektorie rozwiązania przy podwyższonej temperaturze ($T=0.7$).
   - Osobny prompt selekcyjny syntetyzuje najlepszą odpowiedź, eliminując przypadkowe błędy pojedynczego przebiegu.
2. **Solo Reflexion (`SoloReflexionRunner`)** (Shinn et al., 2023):
   - Etap 1: Wygenerowanie szkicu rozwiązania.
   - Etap 2: Wymuszenie na modelu roli wewnętrznego krytyka (*Self-Critique*), który punktuje luki logiczne i błędy założeń.
   - Etap 3: Zredagowanie poprawionej wersji finałowej uwzględniającej uwagi.

---

## 4. Metodyka Badań Ablacyjnych (Ablation Study)

Ablacja polega na systematycznym wyłączaniu komponentów systemu w celu zmierzenia ich wkładu krańcowego. Zdefiniowano 5 formalnych wariantów:

| Identyfikator Wariantu | Nazwa | Wykluczone Role | Pytanie Badawcze |
| :--- | :--- | :--- | :--- |
| `full_swarm` | Pełny Rój (10 ról) | *Brak (układ referencyjny)* | Stan wyjściowy. |
| `no_devil` | Rój bez Devil's Advocate | `devil` | Czy brak sceptyka zwiększa podatność na uległość (*sycophancy*) i konformizm? |
| `no_fact_checker` | Rój bez Weryfikatorów | `fact_checker`, `security_auditor` | Jak brak dedykowanych audytorów wpływa na błędy fizykalne i luki bezpieczeństwa? |
| `no_coder_qa` | Czysty Rozum (Bez Kodu) | `coder`, `qa_engineer` | Czy debata czysto werbalna potrafi zastąpić deterministyczną egzekucję kodu? |
| `minimal_triad` | Minimalistyczna Triada | Wszystkie prócz: `orch`, `solver`, `secr` | Czy podział pracy na 10 agentów jest uzasadniony w porównaniu z prostą strukturą 3-agentową? |

---

## 5. Taksonomia Błędów Roju (Failure Mode Taxonomy)

W pracy magisterskiej analiza jakościowa przyczyn porażek jest równie ważna jak statystyka punktowa. Moduł `FailureTaxonomy` kategoryzuje niepowodzenia (wynik < 75%) według 6 formalnych wzorców:

1. **Kaskada Halucynacji (*Cascading Hallucination*)**:
   Jeden z agentów (np. Analyst) wprowadza fałszywą przesłankę, a kolejni agenci przyjmują ją bez weryfikacji jako twardy fakt, budując na niej całe rozwiązanie.
2. **Konformizm Grupowy / Uległość (*Groupthink & Sycophancy*)**:
   Krytyk lub Adwokat Diabła bezkrytycznie akceptują propozycję Codera/Solvera, mimo obecności subtelnego błędu logicznego.
3. **Rozmycie Kontekstu (*Context Dilution*)**:
   W miarę rozrostu historii debaty (powyżej 10 tur / 12 000 tokenów) model traci z pola widzenia kluczowe ograniczenia podane w pierwotnym zapytaniu.
4. **Błąd Wykonania Narzędzia (*Tool Execution Failure*)**:
   Skrypt Python zgłasza nieobsłużony wyjątek lub timeout, którego QA Engineer nie zdołał naprawić w kolejnej turze.
5. **Przedwczesna Konwergencja (*Premature Convergence*)**:
   Orchestrator kieruje wątek do Sekretarza przed zakończeniem pełnego cyklu weryfikacji (np. w 3. turze).
6. **Przekroczenie Limitu Tur (*No-Consensus Timeout*)**:
   Dyskusja osiąga maksymalny limit 15 tur z powodu zapętlenia wymiany zdań między Coderem a QA.

---

## 6. Profilowanie Sprzętowe na NVIDIA GeForce RTX 5080 (16 GB GDDR7)

Projekt bada wykonalność zaawansowanych systemów roju na najnowszej generacji konsumenckich GPU z architekturą NVIDIA Blackwell:
- **Pojemność VRAM:** 16 303 MB GDDR7.
- **Zarządzanie Pamięcią:** Dynamiczne monitorowanie `used_vram_mb`, `free_vram_mb`, `temperature_c` oraz `utilization_pct` w trakcie każdej tury.
- **Bufor KV-Cache:** Analiza narzutu pamięciowego w funkcji długości kontekstu (od 1 000 do 16 000 tokenów).
- **Przepustowość:** Pomiar średniej szybkości generowania w tokenach na sekundę ($Tokens/s$) dla modeli z rodziny 14B Q4_K_M.

---

## 7. Rygor Statystyczny, Macierz Markowa i Symulacja Kaskadowa

1. **Test Normalności Różnic Sparowanych Shapiro-Wilka:**
   Weryfikacja założenia gaussowskiego dla wektora różnic $D_i = X_{\text{multi}, i} - X_{\text{solo}, i}$. Odrzucenie normalności ($p < 0.05$) stanowi formalne uzasadnienie wyboru metod nieparametrycznych.
2. **Test Rang Znakowanych Wilcoxona dla Prób Zależnych:**
   Weryfikacja hipotezy zerowej $H_0: \text{Med}(X_{\text{multi}} - X_{\text{solo}}) = 0$ przy poziomie istotności $\alpha = 0.05$.
3. **Parametryczna ($d$ Cohena) oraz Nieparametryczna ($\delta$ Cliffa) Wielkość Efektu:**
   $$d = \frac{\bar{X}_{\text{multi}} - \bar{X}_{\text{solo}}}{s_{\text{diff}}}, \qquad \delta_{\text{Cliff}} = \frac{\#(X_{\text{multi}} > X_{\text{solo}}) - \#(X_{\text{multi}} < X_{\text{solo}})}{N^2}$$
   Progi interpretacyjne $\delta$ Cliffa wg Romano et al. (2006): $|\delta| \ge 0.474$ (duży efekt), $|\delta| \ge 0.33$ (średni efekt).
4. **Nieparametryczny Bootstrap 95% CI ($B = 2000$ replikacji):**
   Przedział ufności dla przyrostu $\Delta = \mu_{\text{multi}} - \mu_{\text{solo}}$ wyznaczany metodą percentylową bez założeń rozkładowych (Dror et al., 2018), uzupełniony klasycznymi przedziałami 95% CI z rozkładu $t$-Studenta.
5. **Podwójnie Ślepy Panel Sędziowski (*Position-Debiased Blind LLM Jury*) i Współczynnik Kendalla ($W$):**
   Odpowiedzi architektur prezentowane są sędziom pod anonimowymi etykietami `KANDYDAT W1–W4` w deterministycznie zrandomizowanej kolejności zależnej od skrótu MD5 zapytania, co eliminuje *authority bias* oraz *position/recency bias* (Zheng et al., 2023). Spójność 3-modelowego panelu (Phi-4, Qwen 2.5, Mistral-NeMo) mierzona jest współczynnikiem Kendalla $W$ z poprawką na rangi wiązane oraz audytem kalibracji względem *Ground Truth*.
6. **Empiryczna Macierz Przejść Markowa $P(v_{t+1} \mid v_t)$ i Symulacja Architektury Kaskadowej:**
   Wyznaczenie rozkładu prawdopodobieństw przekazywania sterowania pomiędzy węzłami grafu $G=(V, E)$ oraz symulacja dwustopniowego routera kaskadowego (*Verifier Gate*), w którym zapytanie trafia najpierw do szybkiego agenta Solo ReAct, a pełny rój uruchamiany jest wyłącznie w przypadku niskiej pewności lub błędu weryfikacji (z pełnym rozliczeniem sumy tokenów obu etapów).

---

## 8. Wykorzystanie w CLI i REST API (v3.0)

Wszystkie moduły magisterskie są w pełni zintegrowane z backendem FastAPI, CLI oraz GUI Vue 3:
- `src/agents/baselines.py`: `SoloBestOfNRunner` ($T=0.7$, niezależne ziarna RNG), `SoloReflexionRunner`
- `src/benchmark/ablation.py`: `ABLATION_VARIANTS`, `create_ablation_runner` (routing odporny na wykluczenia ról)
- `src/evaluation/swarm_analytics.py`: `compute_swarm_graph_analytics`, `simulate_cascade_routing`, `audit_dataset_and_calibration`
- `src/evaluation/failure_taxonomy.py`: `FailureTaxonomy.analyze_dataset`
- `src/hardware/telemetry.py`: `HardwareProfiler.get_gpu_status`
- Kluczowe endpointy badawcze REST:
  - `GET /api/analytics/graph` (graf kognitywny $G=(V,E)$ i macierz Markowa)
  - `GET /api/analytics/insights` (hipotezy $H_1$–$H_4$, symulacja kaskadowa, audyt higieny danych i kalibracji)
  - `POST /api/interactive/custom-query` (sandbox własnych problemów na żywo na obronę pracy magisterskiej)
  - `GET /api/export/download/overleaf_zip` (kompletna paczka `.tex` + wykresy 300 DPI do Overleaf)
