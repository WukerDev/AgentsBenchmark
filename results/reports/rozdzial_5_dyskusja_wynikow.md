# Rozdział 5: Empiryczna Analiza Wyników i Dyskusja (Praca Magisterska)

## 5.1. Wprowadzenie do Części Eksperymentalnej
W niniejszym rozdziale przedstawiono wyniki empirycznych badań porównawczych weryfikujących cztery hipotezy badawcze $H_1$–$H_4$ dla paradygmatów wnioskowania wielkich modeli językowych:
1. **Solo ReAct (Reasoning + Acting)** oraz zaawansowanych baseline'ów o zwiększonym budżecie wnioskowania (*Solo Reflexion*, *Solo Best-of-3*).
2. **Multi-Agent Swarm ($G = (V, E)$)** – skierowanego grafu kognitywnego 10 wyspecjalizowanych agentów z dynamiczną orkiestracją kontekstową $v_{t+1} = \operatorname{Orchestrator}(H_t, Q, v_t)$, adwokatem diabła i izolowanym sandboksem narzędziowym.

Eksperyment zrealizowano lokalnie na akceleratorze **NVIDIA GeForce RTX 5080 (16 GB GDDR7)** na wielodomenowym korpusie **N = 35** zadań algorytmicznych, kryptograficznych, fizycznych, analitycznych i bezpieczeństwa IT, przy zastosowaniu podwójnie ślepego protokołu oceny *Position-Debiased Blind LLM-as-a-Jury*.

---

## 5.2. Skuteczność Rozwiązywania Zadań i Weryfikacja Hipotezy $H_1$

### 5.2.1. Zestawienie Wyników Średnich, Medianowych i Skalowania Trudności
Architektura wieloagentowa uzyskała średni wynik **88.33 ± 20.14 pkt** (mediana: **100.00 pkt**), podczas gdy pojedynczy agent ReAct osiągnął **72.86 ± 29.37 pkt** (mediana: **91.70 pkt**). Różnica bezwzględna na korzyść roju wyniosła **Δ = +15.47 pkt** (zwycięstwa Roju: **17**, remisy: **12**, przewaga Solo: **6**).

Przewaga roju rośnie monotonicznie wraz ze złożonością problemu:
- Zadania łatwe (*Easy*, N=10): Solo **80.8 pkt** vs Swarm **88.3 pkt** (**Δ = +7.5 pkt**).
- Zadania średnie (*Medium*, N=17): Solo **69.6 pkt** vs Swarm **84.3 pkt** (**Δ = +14.7 pkt**).
- Zadania trudne (*Hard*, N=8): Solo **69.8 pkt** vs Swarm **96.9 pkt** (**Δ = +27.1 pkt**).

### 5.2.2. Weryfikacja Normalności Rozkładu i Nieparametryczne Testy Hipotez
Test normalności **Shapiro-Wilka** dla wektora różnic sparowanych $D_i = X_{\text{multi}, i} - X_{\text{solo}, i}$ wykazał **$p_{\text{Shapiro}} = 0.01832 < 0.05$**, formalnie odrzucając hipotezę o normalności rozkładu i uzasadniając wybór nieparametrycznego **testu rang znakowanych Wilcoxona**:
- Statystyka Wilcoxona: **W = 60.0** (**p = 0.01747**) — różnica **statystycznie istotna (p < 0.05)** (potwierdzona również sparowanym testem $t$-Studenta: $p = 0.01216$).
- Nieparametryczna wielkość efektu $\delta$ Cliffa: **δ = 0.343** (*efekt średni (medium)*); parametryczne $d$ Cohena: **d = 0.448** (umiarkowany efekt).
- Nieparametryczny **Bootstrap 95% CI** ($B = 2000$): **[4.27, 26.68] pkt**. Hipoteza **$H_1$ zostaje potwierdzona**.

---

## 5.3. Weryfikacja Hipotezy $H_2$: Zrównanie Budżetu Obliczeniowego (vs *Reflexion* i *Best-of-3*)
Aby wykluczyć hipotezę konkurencyjną głoszącą, że wyższa skuteczność roju jest jedynie artefaktem zwiększonego budżetu tokenowego (*Test-Time Compute Scaling*), porównano rój z zaawansowanymi baseline'ami jednoagentowymi na całym korpusie **N = 35** zadań:

| Architektura | Śr. Wynik | GT Pass | Śr. Tokeny | Śr. Czas | Przewaga Roju | Wilcoxon p |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Solo ReAct (1 próba) | **72.86** | 71.4% | 1699 | 15.3s | +15.47 pkt | 0.01747 |
| Solo Reflexion (Samo-krytyka) | **73.57** | 62.9% | 4273 | 32.1s | +14.76 pkt | 0.01976 |
| Solo Best-of-3 (T=0.7) | **63.10** | 77.1% | 6422 | 43.8s | +25.24 pkt | 0.00064 |
| Multi-Agent Swarm (10 ról) | **88.33** | 74.3% | 13983 | 77.9s | 0.00 pkt | referencja |

1. **Zjawisko ślepoty samo-korekty (*Intrinsic Self-Correction Blindness*, Huang et al., 2024):** Zastosowanie pętli *Solo Reflexion* zwiększyło zużycie tokenów 2.5-krotnie, lecz przyniosło marginalny przyrost jakości (+0.71 pkt względem zwykłego Solo ReAct). Pojedynczy model nie potrafi skutecznie zakwestionować własnych fałszywych założeń bez udziału zewnętrznego, wyspecjalizowanego audytora — Rój wygrywa z *Reflexion* o **+14.76 pkt** ($p = 0.01976 < 0.05$).
2. **Próbkowanie różnorodności (*Solo Best-of-3*, $T=0.7$):** Wielokrotne losowanie trajektorii podniosło co prawda wskaźnik trafień surowego wzorca liczbowego (*GT Pass = 77.1%*), lecz wyższa temperatura próbkowania pogorszyła rygor dowodowy i spójność argumentacji ocenianą w ślepej próbie (*63.10 pkt*, przewaga Roju **+25.24 pkt**, $p = 0.00064 < 0.001$). Hipoteza **$H_2$ zostaje w pełni potwierdzona**.

---

## 5.4. Weryfikacja Hipotezy $H_3$: Systematyczne Badanie Ablacyjne Ról Kognitywnych
W celu ilościowego wyznaczenia krańcowej użyteczności poszczególnych ról roju przeprowadzono kontrolowane badanie ablacyjne na stratyfikowanym podzbiorze diagnostycznym:

| Wariant Ablacyjny | N | Śr. Wynik | Δ vs Pełny Rój | Halucynacje | Śr. Tury | Śr. Tokeny |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Pełny Rój (10 ról) | 10 | **96.67** | referencja | 0.0% | 5.7 | 14497 |
| Rój bez Devil's Advocate | 10 | **70.83** | -25.84 pkt | 20.0% | 5.9 | 14944 |
| Rój bez Fact-Checkera i Security | 10 | **77.51** | -19.16 pkt | 10.0% | 4.7 | 10151 |
| Rój bez Programisty i QA (Czysty Rozum) | 10 | **68.34** | -28.33 pkt | 30.0% | 3.9 | 8189 |
| Minimalna Triada (3 Agentów) | 10 | **57.33** | -39.34 pkt | 40.0% | 2.0 | 2880 |

Wyniki ablacji układają się w jednoznaczną, monotoniczną zależność przyczynowo-skutkową:
- Usunięcie weryfikatorów dziedzinowych (*Fact-Checker* i *Security Auditor*) powoduje spadek wyniku o **-19.16 pkt** oraz pojawienie się **10.0%** halucynacji.
- Wyłączenie roli antagonistycznej (*Devil's Advocate*) skutkuje degradacją o **-25.84 pkt** i podwojeniem wskaźnika halucynacji do **20.0%** wskutek konformizmu grupowego (*Groupthink / Sycophancy*).
- Pozbawienie roju egzekucji kodu (*Czysty Rozum: bez Codera i QA*) obniża skuteczność o **-28.33 pkt** (30.0% halucynacji), dowodząc niezbędności uziemienia obliczeniowego w izolowanym sandboksie Python.
- Redukcja systemu do 3-agentowej *Minimalnej Triady* prowadzi do załamania jakości o **-39.34 pkt** i aż **40.0%** halucynacji. Hipoteza **$H_3$ zostaje jednoznacznie potwierdzona**.

---

## 5.5. Rzetelność Oceny Ślepego Panelu Sędziowskiego i Dynamika Grafu $G=(V, E)$
Zastosowanie protokołu *Position-Debiased Blind LLM Jury* (`KANDYDAT W1–W4` w deterministycznie permutowanej kolejności) wyeliminowało efekt autorytetu nazwy oraz efekt pozycji. Współczynnik zgodności rangowej Kendalla wyniósł **W = 0.573** (**p = 0.00573**), potwierdzając wysoką spójność orzekania modeli *Phi-4*, *Qwen 2.5* i *Mistral-NeMo*.

Analiza empirycznej macierzy Markowa $P(v_{t+1} \mid v_t)$ wykazała:
- Średnia długość trajektorii decyzyjnej w grafie roju: **5.83 tur** (**169** krawędzi przejść).
- Progres jakości w punktach kontrolnych: Tura 5 (**77.15 pkt**) $\rightarrow$ Tura 10 (**87.63 pkt**) $\rightarrow$ Finał (**88.33 pkt**; zysk z debaty **+11.18 pkt**).
- **Self-Correction Rate:** **57.1%** skutecznie naprawionych błędnych hipotez początkowych przy zerowym wskaźniku degradacji (**Derailment Rate = 0.0%**).

---

## 5.6. Analiza Kosztowo-Efektywnościowa, Zjawisko *Overthinking* i Architektura Kaskadowa
Średnie zużycie tokenów wyniosło **13983** (Swarm) wobec **1699** (Solo ReAct), tj. krotność **8.2x** (koszt referencyjny **$0.0320** vs **$0.0042**). Analiza domenowa ujawniła, że podczas gdy na zadaniach RAG (+58.3 pkt), grafowych (+45.8 pkt) i kryptograficznych (+38.9 pkt) rój deklasuje pojedynczego agenta, na prostych zapytaniach ekstrakcyjnych i OSINT wymuszanie wieloturowej debaty może prowadzić do nadmiernego komplikowania odpowiedzi (*overthinking*).

### Empiryczne Optimum Pareto — Dwustopniowy Router Kaskadowy:
Dwustopniowa architektura kaskadowa (*Verifier Gate*) osiąga średni wynik **91.19 pkt** (przewyższając pełny rój o **+2.86 pkt**, tj. **103.2%** skuteczności referencyjnej) przy oszczędności **51.6%** tokenów oraz przyspieszeniu odpowiedzi **1.84x**.

---

## 5.7. Weryfikacja Hipotezy $H_4$: Profilowanie Sprzętowe NVIDIA GeForce RTX 5080 (16 GB GDDR7)
Telemetria GPU zarejestrowana podczas pełnego cyklu eksperymentalnego potwierdziła pełną wykonalność lokalną architektury wielomodelowej:
- Szczytowe zużycie pamięci VRAM (*Peak VRAM*): **15820 MiB (15.45 GiB)** wobec dostępnego bufora **16 303 MiB (15.92 GiB)**, co mieści się poniżej progu projektowego **15.50 GiB (15 872 MiB)** i odpowiada wysyceniu **97.0%** pamięci karty (średnio podczas aktywnej debaty: **15804 MiB**).
- Stabilność operacyjna: **100% (0 błędów Out-Of-Memory)** w trakcie ~145 pełnych przebiegów ewaluacyjnych z dynamicznym przełączaniem 7 skwantyzowanych modeli 14B/12B/9B/8B (`Q4_K_M`). Hipoteza **$H_4$ zostaje potwierdzona**, wskazując jednocześnie, że akceleratory 16 GB VRAM stanowią minimalny próg sprzętowy dla heterogenicznych rojów klasy 14B.

---

## 5.8. Podsumowanie Wniosków Magisterskich
1. **Potwierdzenie kompletu hipotez $H_1$–$H_4$:** Rój wieloagentowy zapewnia istotną statystycznie przewagę merytoryczną ($p = 0.01747$), osiągając **96.9 pkt (+27.1 pkt)** na zadaniach trudnych (*hard*) oraz przewyższając *Solo Reflexion* ($p = 0.0198$) i *Solo Best-of-3* ($p = 0.00064$).
2. **Dowód ablacyjny użyteczności ról:** Wyłączenie *Devil's Advocate*, audytorów lub interpretera kodu powoduje drastyczny spadek jakości (od -19.2 do -39.3 pkt) i wzrost halucynacji z 0% do 40%.
3. **Rekomendacja architektoniczna dla systemów produkcyjnych:** Najwyższą efektywność na granicy Pareto zapewnia **Dwustopniowa Architektura Kaskadowa (*Verifier Gate*)**, podnosząca średni wynik do **91.19 pkt** przy redukcji zużycia tokenów o **51.6%**.
