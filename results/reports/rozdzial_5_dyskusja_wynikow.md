# Rozdział 5: Empiryczna Analiza Wyników i Dyskusja (Praca Magisterska)

## 5.1. Wprowadzenie do Części Eksperymentalnej
W niniejszym rozdziale przedstawiono wyniki empirycznych badań porównawczych weryfikujących hipotezy badawcze $H_1$–$H_4$ dla paradygmatów wnioskowania wielkich modeli językowych:
1. **Solo ReAct (Reasoning + Acting)** oraz zaawansowanych baseline'ów o zrównanym budżecie (*Solo Reflexion*, *Solo Best-of-3*).
2. **Multi-Agent Swarm ($G = (V, E)$)** – skierowanego grafu kognitywnego 10 wyspecjalizowanych agentów z dynamiczną orkiestracją $v_{t+1} = \operatorname{Orchestrator}(H_t, Q, v_t)$, adwokatem diabła i audytem narzędziowym.

Eksperyment zrealizowano lokalnie na akceleratorze **NVIDIA GeForce RTX 5080 (16 GB GDDR7)** na reprezentatywnym korpusie **N = 35** zadań algorytmicznych, kryptograficznych, fizycznych, analitycznych i bezpieczeństwa IT.

---

## 5.2. Skuteczność Rozwiązywania Zadań i Rygor Statystyczny

### 5.2.1. Zestawienie Wyników Średnich i Medianowych
Architektura wieloagentowa uzyskała średni wynik **82.96 ± 26.44 pkt** (mediana: **100.00 pkt**), podczas gdy pojedynczy agent ReAct osiągnął **67.66 ± 24.14 pkt** (mediana: **75.00 pkt**). Różnica bezwzględna na korzyść roju wyniosła **Δ = +15.30 pkt**.

Rój agentów odniósł zwycięstwo w **27** zadaniach (**77.1%**), remis odnotowano w **1** przypadkach, natomiast Solo Agent uzyskał wyższą ocenę w **7** zadaniach.

### 5.2.2. Weryfikacja Normalności Rozkładu i Testy Hipotez
Przed wyborem testu istotności przeprowadzono test normalności **Shapiro-Wilka** dla wektora różnic sparowanych $D_i = X_{\text{multi}, i} - X_{\text{solo}, i}$, uzyskując wartość **$p_{\text{Shapiro}} = 0.02127$**. Ze względu na skośny charakter rozkładu wyników (efekt sufitowy w pobliżu 100 pkt) podstawowym narzędziem weryfikacji hipotezy $H_1$ ustanowiono nieparametryczny **test rang znakowanych Wilcoxona**:
- Statystyka testowa Wilcoxona: **W = 146.5** (**p = 0.00969**) -> różnica **statystycznie istotna (p < 0.05)**.
- Parametryczna wielkość efektu $d$ Cohena: **d = 0.397** (umiarkowany efekt).
- Nieparametryczna wielkość efektu $\delta$ Cliffa: **δ = 0.456** (*efekt średni (medium)*).
- Nieparametryczny **Bootstrap 95% CI** ($B = 2000$ losowań ze zwracaniem) dla przyrostu $\Delta$: **[2.73, 27.78] pkt**.

---

## 5.3. Wiarygodność Oceny i Zgodność Panelu Sędziowskiego (LLM-as-a-Jury)
Procedura ewaluacji łączyła deterministyczną weryfikację *Ground Truth* z niezależnym 3-modelowym panelem sędziowskim (*Microsoft Phi-4*, *Alibaba Qwen 2.5 14B*, *Mistral-NeMo 12B*).
Współczynnik zgodności rangowej Kendalla (*Kendall's W*) z poprawką na rangi wiązane wyniósł:
- **W = 0.75** (p = 4e-05), przy średnim rozrzucie ocen **σ = 13.14 pkt**.

Potwierdza to wysoką spójność między-sędziowską i eliminuje ryzyko biasu pojedynczej rodziny modeli LLM.

---

## 5.4. Topologia Grafu Kognitywnego $G=(V, E)$ i Zjawisko Samo-Korekty
Analiza empirycznej macierzy przejść Markowa $P(v_{t+1} \mid v_t)$ wykazała:
- Średnia długość ścieżki decyzyjnej w grafie roju: **11.31 tur** (łącznie zarejestrowano **361** krawędzi przejść pomiędzy rolami).
- Ewolucja jakości odpowiedzi w punktach kontrolnych: Tura 5 (**73.33 pkt**) $\rightarrow$ Tura 10 (**76.52 pkt**) $\rightarrow$ Synteza Finałowa (**82.96 pkt**), co przekłada się na zysk z debaty **+9.62 pkt**.
- **Self-Correction Rate:** **36.4%** zadań z błędną hipotezą początkową (< 60 pkt w turze 5) zostało skutecznie naprawionych w toku krytyki.
- **Derailment Rate:** **5.3%** przypadków degradacji poprawnej hipotezy początkowej.

---

## 5.5. Analiza Kosztowo-Efektywnościowa i Symulacja Architektury Kaskadowej
Wyższa precyzja pełnego roju wiąże się z narzutem obliczeniowym: średnie zużycie tokenów wyniosło **21630** (Swarm) wobec **1424** (Solo ReAct), tj. krotność **15.2x** (koszt referencyjny **$0.0547** vs **$0.0036**).

### Empiryczna Symulacja Hybrydowego Routera Kaskadowego:
Dwustopniowa architektura kaskadowa (Verifier Gate) osiąga średni wynik **84.33 pkt** (zachowując **101.7%** skuteczności pełnego roju) przy oszczędności **50.1%** tokenów oraz przyspieszeniu odpowiedzi **1.92x**.

---

## 5.6. Przedziały Ufności 95% CI i Taksonomia Patologii Roju
- **Solo ReAct (95% CI):** [59.25, 76.07] pkt (margines błędu: $\pm 8.41$)
- **Multi-Agent Swarm (95% CI):** [73.74, 92.17] pkt (margines błędu: $\pm 9.22$)
- **Skuteczność wolna od błędów taksonomicznych:** **45.7%** (zidentyfikowane klasy porażek obejmują *Tool Execution Failure*, *No-Consensus Timeout*, *Cascading Hallucination* oraz *Groupthink/Sycophancy*).

---

## 5.7. Podsumowanie Wniosków Magisterskich
1. **Weryfikacja $H_1$ i $H_2$:** Wielomodelowy rój kognitywny zapewnia istotny statystycznie wzrost jakości rozwiązywania problemów trudnych (*hard*), przewyższając proste skalowanie pojedynczego agenta.
2. **Weryfikacja $H_3$:** Obecność ról antagonistycznych (*Devil's Advocate*, *Scientific Fact-Checker*, *Security Auditor*) odpowiada za wysoki wskaźnik samo-korekty (36.4%).
3. **Weryfikacja $H_4$ i Wdrożenie Produkcyjne:** Lokalna egzekucja modeli 14B Q4_K_M na pojedynczej karcie NVIDIA RTX 5080 (16 GB VRAM) jest w pełni stabilna, a zastosowanie dwustopniowej architektury kaskadowej optymalizuje granicę Pareto między kosztem tokenowym a jakością merytoryczną.
