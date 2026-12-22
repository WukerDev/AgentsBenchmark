# AiAgents Task Solving Benchmark v3.0 🚀
**Platforma Badawcza do Pracy Magisterskiej**
*Empiryczne porównanie skuteczności pojedynczego agenta (Solo ReAct), zaawansowanych baseline'ów o zrównanym budżecie (Solo Reflexion, Solo Best-of-3) oraz skierowanego grafu roju wieloagentowego $G=(V, E)$ (Multi-Agent Swarm) z symulacją hybrydowej architektury kaskadowej na akceleratorze NVIDIA GeForce RTX 5080 (16 GB GDDR7).*

[![CI/CD Pipeline](https://github.com/Wiktor/AgentsBenchmark/actions/workflows/ci.yml/badge.svg)](https://github.com/Wiktor/AgentsBenchmark/actions/workflows/ci.yml)
![Python 3.11 | 3.12](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)
![Tests](https://img.shields.io/badge/tests-60%20passed-brightgreen.svg)
![Vue 3 & Vuetify 3](https://img.shields.io/badge/frontend-Vue%203%20%2B%20Vuetify%203-41B883.svg)
![Ollama Ready](https://img.shields.io/badge/ollama-local%20llm-black.svg)
[![Metodologia Magisterska](https://img.shields.io/badge/docs-Metodologia%20Magisterska-blueviolet.svg)](docs/METODOLOGIA_BADANIA_MAGISTERSKIEGO.md)

> 📘 **Dokumentacja Akademicka:** Szczegółowy model formalny, formalizację grafu kognitywnego $G=(V, E)$ i macierzy przejść Markowa $P(v_{t+1} \mid v_t)$, 4 hipotezy badawcze ($H_1$–$H_4$), badanie ablacyjne, symulację routera kaskadowego oraz nieparametryczny rygor statystyczny znajdziesz w dokumencie: **[`docs/METODOLOGIA_BADANIA_MAGISTERSKIEGO.md`](docs/METODOLOGIA_BADANIA_MAGISTERSKIEGO.md)**.

---

## 📸 Prezentacja Interfejsu Graficznego (Vue 3 + Vuetify 3 SPA)

Projekt posiada rozbudowany, 6-modułowy interfejs graficzny Single Page Application (Vue 3 + Vuetify 3) z pełnym wsparciem dla motywów Dark/Light (zgodność WCAG AAA):

1. **Centrum Sterowania (Control Center)** — syntetyczne karty KPI (postęp korpusu, bilans Wygrane/Remisy/Porażki, średnie wyniki z przedziałami Bootstrap 95% CI, test Wilcoxona i $\delta$ Cliffa), uruchamianie badań masowych i ablacyjnych w tle, telemetria VRAM GPU RTX 5080 oraz strumień zdarzeń na żywo (SSE Live Terminal).
2. **Laboratorium Zadania & Sandbox Obrony Magisterskiej (Task Lab & Live Defense Sandbox)** — inspekcja wieloturowych debat z korpusu 35 zadań, podgląd wewnętrznych kroków *Solo Reflexion* i *Best-of-3*, klikalna ścieżka grafu ról, rozbicie ocen 3 sędziów LLM oraz **tryb rozwiązywania dowolnego własnego problemu na żywo** podczas obrony pracy magisterskiej.
3. **Analityka Badawcza & Graf Kognitywny $G=(V,E)$** — interaktywna wizualizacja SVG skierowanego grafu roju z macierzą przejść Markowa $P(v_{t+1} \mid v_t)$, karty automatycznej weryfikacji hipotez $H_1$–$H_4$, symulator hybrydowych architektur kaskadowych (Pareto Optimum), audyt higieny danych oraz kalibracja *LLM Jury vs Ground Truth*.
4. **Konfiguracja Agentów i Modeli LLM (10 Ról Kognitywnych)** — edycja modeli i promptów systemowych na żywo, pobieranie wag z rejestru Ollama jednym kliknięciem oraz interaktywny podgląd wykluczeń w wariantach ablacyjnych.
5. **Wyniki Pomiarowe & Galeria 8 Wykresów Publikacyjnych (300 DPI)** — wielokryterialne filtrowanie i sortowanie wyników, szybkie przejście do inspekcji debaty, pełnoekranowy podgląd Lightbox wykresów 300 DPI oraz eksport do Excel/CSV.
6. **Generator Pracy Magisterskiej & Eksport Overleaf (.zip)** — sformatowany podgląd akademicki Rozdziału 5 oraz Metodologii, podgląd kodu źródłowego `.tex`, eksplorator 8 gotowych tabel `\begin{table}` z kopiowaniem do schowka oraz pobieranie kompletnej paczki ZIP gotowej do wgrania na **Overleaf**.

![Centrum Sterowania - Dashboard](docs/screenshots/01_dashboard_control_center.png)
![Laboratorium Zadania & Debata Swarm](docs/screenshots/02_task_lab_debate.png)
![Konfiguracja Agentów i Modeli](docs/screenshots/03_agents_configuration.png)
![Galeria Wykresów Publikacyjnych](docs/screenshots/04b_publication_figures_gallery.png)

---

## 📌 Kluczowe Innowacje i Cechy Wersji v3.0 (Magisterium)

- **Kontekstowa Orkiestracja Grafu Kognitywnego $G=(V, E)$**:
  - Dynamiczny wybór mówcy $v_{t+1} = \operatorname{Orchestrator}(H_t, Q, v_t)$ uwzględniający ostatnie wypowiedzi $H_t$, licznik aktywacji ról oraz status błędów narzędziowych.
  - Routing odporny na badania ablacyjne (*ablation-safe fallback chains*) oraz strażnik anty-oscylacyjny eliminujący jałowe pętle `coder <-> qa_engineer`.
- **Izolowany Sandbox Egzekucji Kodu Python**:
  - Każdy blok kodu agenta wykonywany jest w odizolowanym katalogu tymczasowym (`tempfile.TemporaryDirectory` z flagą `-I`), co eliminuje wycieki stanu baz SQLite pomiędzy turami oraz chroni repozytorium przed artefaktami plikowymi.
- **Zaawansowane Baseline'y Zrównanego Budżetu (*Compute & Token Parity*)**:
  - **Solo Best-of-3 (*Self-Consistency*)** z rzeczywistym próbkowaniem różnorodności ($T = 0.7$ oraz niezależne przesunięcia ziarna RNG `seed + 101*i`) i syntezą konsensusu.
  - **Solo Reflexion** ( trójfazowa pętla: *Draft* $\to$ *Self-Critique* $\to$ *Revision*).
- **Symulator Hybrydowej Architektury Kaskadowej (*Adaptive Cascade Router*)**:
  - Empiryczna symulacja 5 polityk routingu (m.in. *Kaskada Trudnościowa* oraz *Dwustopniowa Kaskada Weryfikacyjna / Verifier Gate* z uczciwym dwuetapowym rozliczaniem tokenów i czasu).
- **Podwójnie Ślepa Ocena Sędziowska (*Position-Debiased Blind LLM Jury*)**:
  - Anonimizacja architektur (`KANDYDAT W1–W4`) oraz deterministyczna permutacja kolejności odpowiedzi (zależna od skrótu MD5 zapytania) eliminująca zarówno *authority bias*, jak i *position/recency bias* (Zheng et al., 2023).
- **Szybkie Potoki Badawcze dla Hipotezy $H_2$ i Hipotezy $H_3$**:
  - Dedykowany moduł `experiments_h2_h3.py` dogrywający wyłącznie *Solo Reflexion* i *Solo Best-of-3* do już policzonego Roju (`tabela_hipoteza_h2_baselines.tex` + `hipoteza_h2_baselines.png`, oszczędność ~6–8h GPU) oraz automatycznie agregujący badania ablacyjne (`tabela_ablacji_h3.tex` + `hipoteza_h3_ablacja.png`).
- **Pełny Rygor Statystyczny (Parametryczny i Nieparametryczny)**:
  - Test normalności różnic sparowanych **Shapiro-Wilka** formalnie uzasadniający dobór testów nieparametrycznych.
  - Test rang znakowanych **Wilcoxona** oraz sparowany test **$t$-Studenta**.
  - Nieparametryczny rozmiar efektu **$\delta$ Cliffa** (z interpretacją Romano et al.) oraz parametryczne **$d$ Cohena**.
  - Nieparametryczne przedziały ufności **Bootstrap 95% CI ($B = 2000$)** dla przyrostu $\Delta$ oraz parametryczne 95% CI.
  - Deterministyczny współczynnik zgodności sędziów **Kendalla $W$** z poprawką na rangi wiązane (*tie-corrected*).
  - Audyt kalibracji **LLM Jury vs. Ground Truth** oraz detektor higieny danych (*Dry-Run Mock Isolation*).
- **8 Wykresów Publikacyjnych 300 DPI + 8 Tabel LaTeX + Eksport Overleaf ZIP**:
  - Automatyczna generacja mapy ciepła macierzy Markowa (`macierz_przejsc_roju.png`), rozkładu wyników i krzywej kaskadowej (`rozklad_wynikow_i_kaskada.png`), krzywej Pareto, radaru kompetencji, skalowania trudności i ewolucji tur.

---

## 🛠️ Instalacja i Uruchamianie

### 1. Środowisko Python (3.11 / 3.12)
```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Uruchomienie Platformy Webowej (FastAPI + Vue 3 / Vuetify 3)
```powershell
python main.py gui
```
Otwórz w przeglądarce: **`http://127.0.0.1:8000`**

### 3. Komendy Badawcze CLI
```powershell
# ⭐ JEDNA KOMENDA NA CAŁĄ PRACĘ MAGISTERSKĄ (H1 + H2 + H3 + H4 + Raporty + Paczka Overleaf ZIP):
python main.py run-all --fresh        # czysty start od zera (tworzy automatyczny backup starych wyników)
python main.py run-all                # bezpieczne wznowienie, jeśli przerwiesz badanie w połowie

# Poszczególne etapy osobno (opcjonalnie):
python main.py run                    # tylko główne badanie Solo ReAct vs Swarm (35 zadań)

# Badanie z wybranym baseline'em lub wariantem ablacyjnym
python main.py run --baseline reflexion --ablation no_devil

# Szybki potok Hipotezy H2 (dogrywa tylko Reflexion i Best-of-3 bez ponownego liczenia Roju!)
python main.py run-h2

# Szybki potok Hipotezy H3 (badanie ablacyjne ról na 10 zadaniach diagnostycznych lub --full)
python main.py run-h3 --subset-10

# Audyt hipotez magisterskich H1-H4, higieny danych i symulacji kaskadowej w terminalu
python main.py audit

# Przebudowa tabel LaTeX, arkusza Excel (7 zakładek) i Rozdziału 5 (.md + .tex)
python main.py report
python main.py draft-chapter

# Wygenerowanie wszystkich 8 wykresów publikacyjnych 300 DPI
python main.py plot
```

### 4. Rozwój Frontendu i Testy Automatyczne
```powershell
# Pakiet 60 testów jednostkowych i integracyjnych
pytest -v

# Budowanie produkcyjnego frontendu Vue 3
cd frontend
npm install
npm run build
```

---

## 📁 Struktura Projektu

```text
AgentsBenchmark/
├── .github/workflows/ci.yml        # CI/CD Pipeline (Python 3.11/3.12 + Vite Vue 3 Build)
├── config/
│   ├── benchmark_config.yaml       # Parametry systemowe, modele, ceny referencyjne
│   ├── agents.json                 # Definicje 10 ról kognitywnych i promptów
│   └── tasks.json                  # Korpus 35 wielodomenowych zadań badawczych
├── docs/
│   ├── METODOLOGIA_BADANIA_MAGISTERSKIEGO.md
│   └── screenshots/
├── frontend/                       # Modularny SPA Vue 3 + Vuetify 3
│   ├── src/
│   │   ├── App.vue                 # Główna powłoka aplikacji (6 zakładek + eksporty)
│   │   ├── components/
│   │   │   ├── SwarmGraphPanel.vue # Interaktywny graf SVG G=(V,E), Markow, H1-H4, Kaskada
│   │   │   ├── TaskLabPanel.vue    # Inspektor debaty + Sandbox własnych zadań na żywo
│   │   │   └── ThesisDocsPanel.vue # Renderowanie Rozdziału 5, Metodologii i tabel LaTeX
│   │   └── plugins/vuetify.js      # Motywy Dark / Light (WCAG AAA)
│   └── dist/                       # Zoptymalizowany build serwowany przez FastAPI
├── src/
│   ├── server.py                   # REST API FastAPI v3.0 + SSE + Eksport Overleaf ZIP
│   ├── runner.py                   # Silnik wykonania z izolacją dry-run i telemetrią
│   ├── cli.py                      # CLI Typer (run, gui, audit, report, plot, draft-chapter)
│   ├── agents/                     # Solo ReAct, Best-of-N, Reflexion, Multi-Agent Swarm
│   ├── benchmark/ablation.py       # 5 formalnych wariantów badań ablacyjnych
│   ├── evaluation/                 # Ground Truth, LLM Jury, Statystyka, Graf i Kaskada
│   ├── hardware/telemetry.py       # Profilowanie VRAM i przepustowości GPU RTX 5080
│   ├── storage/                    # Checkpointy, Excel (7 arkuszy), LaTeX (8 tabel), Rozdział 5
│   ├── tools/                      # Izolowany sandbox Python, kalkulator, RAG lokalny, DDGS
│   └── visualization/plots.py      # 8 wykresów publikacyjnych 300 DPI (Seaborn/Matplotlib)
└── tests/                          # 56 testów jednostkowych i integracyjnych (pytest)
```
