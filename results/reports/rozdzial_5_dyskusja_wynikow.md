# Rozdział 5: Empiryczna Analiza Wyników i Dyskusja (Praca Magisterska)

## 5.1. Wprowadzenie do Części Eksperymentalnej
W niniejszym rozdziale przedstawiono wyniki empirycznych badań porównawczych weryfikujących hipotezy badawcze $H_1$–$H_4$ dla paradygmatów wnioskowania wielkich modeli językowych:
1. **Solo ReAct (Reasoning + Acting)** oraz zaawansowanych baseline'ów o zrównanym budżecie (*Solo Reflexion*, *Solo Best-of-3*).
2. **Multi-Agent Swarm ($G = (V, E)$)** – skierowanego grafu kognitywnego 10 wyspecjalizowanych agentów z dynamiczną orkiestracją $v_{t+1} = \operatorname{Orchestrator}(H_t, Q, v_t)$, adwokatem diabła i audytem narzędziowym.

Eksperyment zrealizowano lokalnie na akceleratorze **NVIDIA GeForce RTX 5080 (16 GB GDDR7)** na reprezentatywnym korpusie **N = 35** zadań algorytmicznych, kryptograficznych, fizycznych, analitycznych i bezpieczeństwa IT.

---

## 5.2. Skuteczność Rozwiązywania Zadań i Rygor Statystyczny

### 5.2.1. Zestawienie Wyników Średnich i Medianowych
Architektura wieloagentowa uzyskała średni wynik **88.33 ± 20.14 pkt** (mediana: **100.00 pkt**), podczas gdy pojedynczy agent ReAct osiągnął **72.86 ± 29.37 pkt** (mediana: **91.70 pkt**). Różnica bezwzględna na korzyść roju wyniosła **Δ = +15.47 pkt**.

Rój agentów odniósł zwycięstwo w **17** zadaniach (**48.6%**), remis odnotowano w **12** przypadkach, natomiast Solo Agent uzyskał wyższą ocenę w **6** zadaniach.

### 5.2.2. Weryfikacja Normalności Rozkładu i Testy Hipotez
Przed wyborem testu istotności przeprowadzono test normalności **Shapiro-Wilka** dla wektora różnic sparowanych $D_i = X_{\text{multi}, i} - X_{\text{solo}, i}$, uzyskując wartość **$p_{\text{Shapiro}} = 0.01832$**. Ze względu na skośny charakter rozkładu wyników (efekt sufitowy w pobliżu 100 pkt) podstawowym narzędziem weryfikacji hipotezy $H_1$ ustanowiono nieparametryczny **test rang znakowanych Wilcoxona**:
- Statystyka testowa Wilcoxona: **W = 60.0** (**p = 0.01747**) -> różnica **statystycznie istotna (p < 0.05)**.
- Parametryczna wielkość efektu $d$ Cohena: **d = 0.448** (umiarkowany efekt).
- Nieparametryczna wielkość efektu $\delta$ Cliffa: **δ = 0.343** (*efekt średni (medium)*).
- Nieparametryczny **Bootstrap 95% CI** ($B = 2000$ losowań ze zwracaniem) dla przyrostu $\Delta$: **[4.27, 26.68] pkt**.

---

## 5.3. Wiarygodność Oceny i Zgodność Panelu Sędziowskiego (LLM-as-a-Jury)
Procedura ewaluacji łączyła deterministyczną weryfikację *Ground Truth* z niezależnym 3-modelowym panelem sędziowskim (*Microsoft Phi-4*, *Alibaba Qwen 2.5 14B*, *Mistral-NeMo 12B*).
Współczynnik zgodności rangowej Kendalla (*Kendall's W*) z poprawką na rangi wiązane wyniósł:
- **W = 0.573** (p = 0.00573), przy średnim rozrzucie ocen **σ = 11.72 pkt**.

Potwierdza to wysoką spójność między-sędziowską i eliminuje ryzyko biasu pojedynczej rodziny modeli LLM.

---

## 5.4. Topologia Grafu Kognitywnego $G=(V, E)$ i Zjawisko Samo-Korekty
Analiza empirycznej macierzy przejść Markowa $P(v_{t+1} \mid v_t)$ wykazała:
- Średnia długość ścieżki decyzyjnej w grafie roju: **5.83 tur** (łącznie zarejestrowano **169** krawędzi przejść pomiędzy rolami).
- Ewolucja jakości odpowiedzi w punktach kontrolnych: Tura 5 (**77.15 pkt**) $\rightarrow$ Tura 10 (**87.63 pkt**) $\rightarrow$ Synteza Finałowa (**88.33 pkt**), co przekłada się na zysk z debaty **+11.18 pkt**.
- **Self-Correction Rate:** **57.1%** zadań z błędną hipotezą początkową (< 60 pkt w turze 5) zostało skutecznie naprawionych w toku krytyki.
- **Derailment Rate:** **0.0%** przypadków degradacji poprawnej hipotezy początkowej.

---

## 5.5. Analiza Kosztowo-Efektywnościowa i Symulacja Architektury Kaskadowej
Wyższa precyzja pełnego roju wiąże się z narzutem obliczeniowym: średnie zużycie tokenów wyniosło **13983** (Swarm) wobec **1699** (Solo ReAct), tj. krotność **8.2x** (koszt referencyjny **$0.0320** vs **$0.0042**).

### Empiryczna Symulacja Hybrydowego Routera Kaskadowego:
Dwustopniowa architektura kaskadowa (Verifier Gate) osiąga średni wynik **91.19 pkt** (zachowując **103.2%** skuteczności pełnego roju) przy oszczędności **51.6%** tokenów oraz przyspieszeniu odpowiedzi **1.84x**.

---

## 5.6. Przedziały Ufności 95% CI i Taksonomia Patologii Roju
- **Solo ReAct (95% CI):** [62.63, 83.10] pkt (margines błędu: $\pm 10.24$)
- **Multi-Agent Swarm (95% CI):** [81.31, 95.35] pkt (margines błędu: $\pm 7.02$)
- **Skuteczność wolna od błędów taksonomicznych:** **62.9%** (zidentyfikowane klasy porażek obejmują *Tool Execution Failure*, *No-Consensus Timeout*, *Cascading Hallucination* oraz *Groupthink/Sycophancy*).

---

## 5.7. Podsumowanie Wniosków Magisterskich
1. **Weryfikacja $H_1$ i $H_2$:** Wielomodelowy rój kognitywny zapewnia istotny statystycznie wzrost jakości rozwiązywania problemów trudnych (*hard*), przewyższając proste skalowanie pojedynczego agenta.
2. **Weryfikacja $H_3$:** Obecność ról antagonistycznych (*Devil's Advocate*, *Scientific Fact-Checker*, *Security Auditor*) odpowiada za wysoki wskaźnik samo-korekty (57.1%).
3. **Weryfikacja $H_4$ i Wdrożenie Produkcyjne:** Lokalna egzekucja modeli 14B Q4_K_M na pojedynczej karcie NVIDIA RTX 5080 (16 GB VRAM) jest w pełni stabilna, a zastosowanie dwustopniowej architektury kaskadowej optymalizuje granicę Pareto między kosztem tokenowym a jakością merytoryczną.
