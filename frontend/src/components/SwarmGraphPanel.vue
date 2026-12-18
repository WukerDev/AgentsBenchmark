<template>
  <div>
    <!-- Data Hygiene Warning Banner (if Dry-Run Mock rows detected in production checkpoint) -->
    <v-alert
      v-if="audit?.hygiene && !audit.hygiene.is_clean"
      type="warning"
      variant="tonal"
      border="start"
      class="mb-4 rounded-lg"
    >
      <div class="d-flex flex-wrap align-center justify-space-between ga-3">
        <div>
          <div class="font-weight-bold text-subtitle-2">
            Audyt Higieny Danych: wykryto rekordy testowe (Dry-Run Mock / Błąd) w pliku checkpoint.jsonl
          </div>
          <div class="text-caption mt-1">
            Zadania z flagą Mock:
            <code v-for="tid in audit.hygiene.mock_task_ids" :key="tid" class="mx-1 px-2 py-0.5 rounded bg-surface font-mono">
              {{ tid }}
            </code>
            <span v-if="audit.hygiene.clean_multi_mean != null" class="ml-2">
              • Średnia po odfiltrowaniu Mock ({{ audit.hygiene.clean_rows }} czystych zadań):
              <strong>Solo {{ audit.hygiene.clean_solo_mean }} pkt</strong> vs
              <strong>Swarm {{ audit.hygiene.clean_multi_mean }} pkt</strong>
              (Δ = +{{ audit.hygiene.clean_score_delta }} pkt)
            </span>
          </div>
        </div>
        <v-btn
          v-if="audit.hygiene.mock_task_ids?.length"
          size="small"
          color="warning"
          variant="elevated"
          prepend-icon="mdi-play-circle"
          @click="$emit('rerun-tasks', audit.hygiene.mock_task_ids)"
        >
          Przelicz zadania Mock na żywo
        </v-btn>
      </div>
    </v-alert>

    <!-- 1. Master's Hypotheses H1-H4 Verification Cards -->
    <div class="d-flex align-center justify-space-between mb-3">
      <div>
        <div class="text-h6 font-weight-bold">Weryfikacja Hipotez Badawczych Pracy Magisterskiej (H₁ – H₄)</div>
        <div class="text-caption text-medium-emphasis">
          Automatyczna synteza dowodów empirycznych na podstawie zarejestrowanych pomiarów (N = {{ stats.n_tasks || 0 }})
        </div>
      </div>
      <v-btn
        size="small"
        variant="tonal"
        color="primary"
        prepend-icon="mdi-folder-zip-outline"
        href="/api/export/download/overleaf_zip"
      >
        Pobierz Paczkę Overleaf (.zip)
      </v-btn>
    </div>

    <v-row class="mb-5">
      <v-col
        v-for="hyp in (audit?.hypotheses || [])"
        :key="hyp.id"
        cols="12"
        md="6"
      >
        <v-card border elevation="0" class="pa-4 rounded-lg h-100 d-flex flex-column justify-space-between">
          <div>
            <div class="d-flex align-center justify-space-between mb-2">
              <div class="d-flex align-center ga-2">
                <v-avatar size="30" :color="getHypColor(hyp.status)" variant="tonal" class="font-weight-bold text-subtitle-2">
                  {{ hyp.id }}
                </v-avatar>
                <span class="font-weight-bold text-subtitle-2">{{ hyp.title }}</span>
              </div>
              <v-chip size="x-small" :color="getHypColor(hyp.status)" variant="tonal" class="font-weight-bold">
                {{ getHypLabel(hyp.status) }}
              </v-chip>
            </div>
            <div class="text-caption font-mono pa-2 rounded bg-surface-variant mb-2">
              {{ hyp.metric_summary }}
            </div>
          </div>
          <div class="text-caption text-medium-emphasis">
            {{ hyp.interpretation }}
          </div>
        </v-card>
      </v-col>
    </v-row>

    <!-- 1b. Dedicated H2 (Baselines) & H3 (Ablation Study) Execution & Results Panels -->
    <v-row class="mb-5">
      <!-- H2 Baselines Card -->
      <v-col cols="12" lg="6">
        <v-card border elevation="0" class="pa-5 rounded-lg h-100 d-flex flex-column justify-space-between">
          <div>
            <div class="d-flex flex-wrap align-center justify-space-between mb-2 ga-2">
              <div>
                <div class="text-subtitle-1 font-weight-bold d-flex align-center">
                  <v-icon icon="mdi-scale-unbalanced" color="primary" class="mr-2"></v-icon>
                  Potok Hipotezy H₂: Reflexion &amp; Best-of-3
                </div>
                <div class="text-caption text-medium-emphasis">
                  Dogrywa tylko zaawansowane baseline'y jednoagentowe bez ponownego liczenia Roju (oszczędność ~6h GPU)
                </div>
              </div>
              <v-chip size="x-small" :color="h2Data?.available ? 'success' : 'info'" variant="tonal">
                {{ h2Data?.available ? `N = ${h2Data.n_paired_tasks} zadań` : 'Gotowy do uruchomienia' }}
              </v-chip>
            </div>

            <div class="d-flex flex-wrap align-center justify-space-between my-3 pa-2 rounded bg-surface-variant ga-2">
              <v-switch
                v-model="h2UseSubset10"
                color="primary"
                label="Szybki podzbiór diagnostyczny (10 zadań zamiast 35)"
                density="compact"
                hide-details
              ></v-switch>
              <v-btn
                size="small"
                color="primary"
                prepend-icon="mdi-play"
                :disabled="benchmarkRunning"
                @click="$emit('start-h2', { use_subset_10: h2UseSubset10 })"
              >
                Uruchom Potok H₂
              </v-btn>
            </div>

            <v-table v-if="h2Data?.available" density="compact" class="text-caption">
              <thead>
                <tr>
                  <th class="text-left">Architektura</th>
                  <th class="text-center">Wynik</th>
                  <th class="text-center">GT Pass</th>
                  <th class="text-center">Tokeny</th>
                  <th class="text-center">Wilcoxon p</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="arch in h2Data.architectures" :key="arch.id">
                  <td class="font-weight-bold">{{ arch.name }}</td>
                  <td class="text-center font-weight-bold">{{ arch.mean_score }}</td>
                  <td class="text-center">{{ arch.gt_pass_rate_pct }}%</td>
                  <td class="text-center font-mono">{{ arch.mean_tokens }}</td>
                  <td class="text-center font-mono">{{ arch.wilcoxon_p_vs_swarm ?? 'Ref.' }}</td>
                </tr>
              </tbody>
            </v-table>
            <div v-else class="text-caption text-medium-emphasis pa-3 rounded border">
              Po uruchomieniu potoku H₂ tutaj oraz w pliku <code class="font-mono">tabela_hipoteza_h2_baselines.tex</code> pojawi się zestawienie 4 architektur: <strong>Solo ReAct</strong>, <strong>Solo Reflexion</strong>, <strong>Solo Best-of-3 (T=0.7)</strong> oraz <strong>Multi-Agent Swarm</strong>.
            </div>
          </div>
        </v-card>
      </v-col>

      <!-- H3 Ablation Study Card -->
      <v-col cols="12" lg="6">
        <v-card border elevation="0" class="pa-5 rounded-lg h-100 d-flex flex-column justify-space-between">
          <div>
            <div class="d-flex flex-wrap align-center justify-space-between mb-2 ga-2">
              <div>
                <div class="text-subtitle-1 font-weight-bold d-flex align-center">
                  <v-icon icon="mdi-puzzle-remove-outline" color="warning" class="mr-2"></v-icon>
                  Potok Hipotezy H₃: Badanie Ablacyjne Ról
                </div>
                <div class="text-caption text-medium-emphasis">
                  Porównuje wyłączanie ról (no_devil, no_fact_checker, no_coder_qa, minimal_triad) względem pełnego roju
                </div>
              </div>
              <v-chip size="x-small" :color="h3Data?.available ? 'success' : 'info'" variant="tonal">
                {{ h3Data?.available ? `${h3Data.variants?.length} wariantów` : 'Gotowy do uruchomienia' }}
              </v-chip>
            </div>

            <div class="d-flex flex-wrap align-center justify-space-between my-3 pa-2 rounded bg-surface-variant ga-2">
              <v-switch
                v-model="h3UseSubset10"
                color="warning"
                label="Podzbiór 10 zadań diagnostycznych (rekomendowane)"
                density="compact"
                hide-details
              ></v-switch>
              <v-btn
                size="small"
                color="warning"
                variant="elevated"
                prepend-icon="mdi-play"
                :disabled="benchmarkRunning"
                @click="$emit('start-h3', { use_subset_10: h3UseSubset10 })"
              >
                Uruchom Ablację H₃
              </v-btn>
            </div>

            <v-table v-if="h3Data?.variants?.length > 1" density="compact" class="text-caption">
              <thead>
                <tr>
                  <th class="text-left">Wariant Roju</th>
                  <th class="text-center">N</th>
                  <th class="text-center">Wynik</th>
                  <th class="text-center">Δ vs Pełny</th>
                  <th class="text-center">Halucynacje</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="v in h3Data.variants" :key="v.variant_id">
                  <td class="font-weight-bold">{{ v.name }}</td>
                  <td class="text-center">{{ v.n_tasks }}</td>
                  <td class="text-center font-weight-bold">{{ v.mean_score }}</td>
                  <td class="text-center font-mono" :class="v.delta_vs_full_swarm < 0 ? 'text-error' : 'text-secondary'">
                    {{ v.variant_id === 'full_swarm' ? 'Ref.' : (v.delta_vs_full_swarm > 0 ? '+' : '') + v.delta_vs_full_swarm }}
                  </td>
                  <td class="text-center">{{ v.hallucination_rate_pct }}%</td>
                </tr>
              </tbody>
            </v-table>
            <div v-else class="text-caption text-medium-emphasis pa-3 rounded border">
              Po uruchomieniu badania ablacyjnego H₃ system automatycznie wygeneruje tabelę <code class="font-mono">tabela_ablacji_h3.tex</code> oraz wykres 300 DPI <code class="font-mono">hipoteza_h3_ablacja.png</code>.
            </div>
          </div>
        </v-card>
      </v-col>
    </v-row>

    <!-- 2. Interactive Directed Cognitive Graph G=(V,E) + Node Inspector -->
    <v-card border elevation="0" class="pa-5 rounded-lg mb-5">
      <div class="d-flex flex-wrap align-center justify-space-between mb-3 ga-2">
        <div>
          <div class="text-h6 font-weight-bold d-flex align-center">
            <v-icon icon="mdi-graph-outline" color="primary" class="mr-2"></v-icon>
            Empiryczny Graf Kognitywny Roju G = (V, E)
          </div>
          <div class="text-caption text-medium-emphasis">
            Wizualizacja rzeczywistych przepływów sterowania v<sub>t+1</sub> = Orchestrator(H<sub>t</sub>, Q, v<sub>t</sub>). Kliknij węzeł roli, aby zbadać krawędzie wejściowe i wyjściowe.
          </div>
        </div>

        <div class="d-flex flex-wrap ga-2" v-if="graphData?.topology">
          <v-chip size="small" color="primary" variant="tonal">
            Śr. długość ścieżki: <strong class="ml-1">{{ graphData.topology.avg_path_length }} tur</strong>
          </v-chip>
          <v-chip size="small" color="secondary" variant="tonal">
            Krawędzie przejść: <strong class="ml-1">{{ graphData.topology.total_transitions }}</strong>
          </v-chip>
          <v-chip size="small" color="accent" variant="tonal">
            Unikalne trajektorie: <strong class="ml-1">{{ graphData.topology.unique_trajectories }}</strong>
          </v-chip>
          <v-chip
            v-if="selectedNodeId"
            size="small"
            color="warning"
            closable
            @click:close="selectedNodeId = null"
          >
            Filtr węzła: {{ selectedNodeId }}
          </v-chip>
        </div>
      </div>

      <v-row>
        <v-col cols="12" lg="8">
          <div class="graph-canvas-wrapper rounded-lg pa-2 bg-surface-variant border">
            <svg
              viewBox="0 0 860 420"
              class="w-100"
              style="max-height: 430px; display: block;"
            >
              <defs>
                <marker
                  id="arrow-active"
                  viewBox="0 0 10 10"
                  refX="9"
                  refY="5"
                  markerWidth="6"
                  markerHeight="6"
                  orient="auto-start-reverse"
                >
                  <path d="M 0 1 L 10 5 L 0 9 z" fill="#58A6FF" />
                </marker>
                <marker
                  id="arrow-muted"
                  viewBox="0 0 10 10"
                  refX="9"
                  refY="5"
                  markerWidth="5"
                  markerHeight="5"
                  orient="auto-start-reverse"
                >
                  <path d="M 0 1 L 10 5 L 0 9 z" fill="#8B949E" opacity="0.55" />
                </marker>
              </defs>

              <!-- Stage Column Headers -->
              <text x="105" y="26" text-anchor="middle" class="svg-stage-label">1. Pozyskiwanie Wiedzy</text>
              <text x="310" y="26" text-anchor="middle" class="svg-stage-label">2. Kod &amp; Debugowanie</text>
              <text x="530" y="26" text-anchor="middle" class="svg-stage-label">3. Audyt &amp; Dedukcja</text>
              <text x="750" y="26" text-anchor="middle" class="svg-stage-label">4. Krytyka &amp; Synteza</text>

              <!-- Directed Curved Edges -->
              <g v-for="(edge, eIdx) in renderedEdges" :key="'e-' + eIdx">
                <path
                  :d="edge.path"
                  fill="none"
                  :stroke="edge.highlighted ? '#58A6FF' : '#8B949E'"
                  :stroke-width="edge.strokeWidth"
                  :stroke-opacity="edge.opacity"
                  :marker-end="edge.highlighted ? 'url(#arrow-active)' : 'url(#arrow-muted)'"
                />
                <text
                  v-if="edge.showLabel"
                  :x="edge.labelX"
                  :y="edge.labelY"
                  text-anchor="middle"
                  class="svg-edge-label"
                >
                  {{ Math.round(edge.probability * 100) }}% ({{ edge.count }})
                </text>
              </g>

              <!-- Cognitive Role Nodes -->
              <g
                v-for="node in positionedNodes"
                :key="node.id"
                class="cursor-pointer"
                @click="toggleNodeSelect(node.id)"
              >
                <rect
                  :x="node.x - 78"
                  :y="node.y - 28"
                  width="156"
                  height="56"
                  rx="12"
                  :fill="selectedNodeId === node.id ? node.color : 'var(--graph-node-bg)'"
                  :fill-opacity="selectedNodeId === node.id ? 0.22 : 0.95"
                  :stroke="node.color"
                  :stroke-width="selectedNodeId === node.id ? 3 : (node.visits > 0 ? 1.8 : 1)"
                  :opacity="!selectedNodeId || isNodeConnected(node.id) ? 1.0 : 0.35"
                />
                <circle
                  :cx="node.x - 58"
                  :cy="node.y - 7"
                  r="6"
                  :fill="node.color"
                />
                <text
                  :x="node.x - 45"
                  :y="node.y - 3"
                  class="svg-node-title"
                >
                  {{ node.label }}
                </text>
                <text
                  :x="node.x"
                  :y="node.y + 16"
                  text-anchor="middle"
                  class="svg-node-sub"
                >
                  {{ node.visits }} wyst. ({{ node.turn_share_pct }}%)
                </text>
              </g>
            </svg>
          </div>
        </v-col>

        <!-- Node & Archetype Inspector -->
        <v-col cols="12" lg="4">
          <v-card v-if="selectedNodeObj" border elevation="0" class="pa-4 rounded-lg bg-surface mb-3">
            <div class="d-flex align-center justify-space-between mb-2">
              <div class="font-weight-bold text-subtitle-1">{{ selectedNodeObj.role_title }}</div>
              <v-chip size="x-small" color="primary" class="font-mono">{{ selectedNodeObj.id }}</v-chip>
            </div>
            <div class="text-caption text-medium-emphasis mb-2" v-if="selectedNodeObj.model">
              Model LLM: <code class="font-mono">{{ selectedNodeObj.model }}</code>
            </div>
            <v-divider class="my-2"></v-divider>
            <div class="d-flex justify-space-between text-body-2 mb-1">
              <span>Łączna liczba zabrania głosu:</span>
              <strong>{{ selectedNodeObj.visits }}</strong>
            </div>
            <div class="d-flex justify-space-between text-body-2 mb-1">
              <span>Udział we wszystkich turach:</span>
              <strong>{{ selectedNodeObj.turn_share_pct }}%</strong>
            </div>
            <div class="d-flex justify-space-between text-body-2 mb-1">
              <span>Obecność w zadaniach korpusu:</span>
              <strong>{{ selectedNodeObj.task_coverage_pct }}%</strong>
            </div>
            <div class="d-flex justify-space-between text-body-2" v-if="selectedNodeObj.avg_score_when_active != null">
              <span>Średni wynik z udziałem roli:</span>
              <strong class="text-secondary">{{ selectedNodeObj.avg_score_when_active }} pkt</strong>
            </div>

            <div class="text-caption font-weight-bold mt-3 mb-1">Główne przejścia wyjściowe P(v<sub>t+1</sub> | {{ selectedNodeObj.id }}):</div>
            <div
              v-for="oe in outgoingForSelected"
              :key="oe.target"
              class="d-flex justify-space-between text-caption py-1 border-b"
            >
              <span class="font-mono">→ {{ oe.target }}</span>
              <strong>{{ (oe.probability * 100).toFixed(1) }}% ({{ oe.count }}×)</strong>
            </div>
            <div v-if="outgoingForSelected.length === 0" class="text-caption text-disabled">
              Węzeł końcowy lub brak przejść wyjściowych.
            </div>
          </v-card>

          <v-card border elevation="0" class="pa-4 rounded-lg bg-surface">
            <div class="text-subtitle-2 font-weight-bold mb-2">
              Dominujące Archetypy Trajektorii Debaty
            </div>
            <div
              v-for="(arch, aIdx) in (graphData?.top_archetypes || []).slice(0, 4)"
              :key="aIdx"
              class="pa-2 mb-2 rounded bg-surface-variant"
            >
              <div class="d-flex justify-space-between text-caption font-weight-bold mb-1">
                <span>{{ arch.count }} zadań ({{ arch.share_pct }}%) • {{ arch.turns }} tur</span>
                <span class="text-secondary">Śr. {{ arch.avg_score }} pkt</span>
              </div>
              <div class="text-caption font-mono text-truncate" :title="arch.path">
                {{ arch.path }}
              </div>
            </div>
            <div v-if="!graphData?.top_archetypes?.length" class="text-caption text-disabled">
              Brak zarejestrowanych ścieżek agentowych.
            </div>
          </v-card>
        </v-col>
      </v-row>

      <!-- Markov Transition Matrix Expandable Table -->
      <v-expansion-panels variant="accordion" class="mt-4">
        <v-expansion-panel>
          <v-expansion-panel-title class="font-weight-bold text-body-2">
            <v-icon icon="mdi-matrix" color="accent" class="mr-2"></v-icon>
            Pełna Macierz Przejść Markowa P(v<sub>t+1</sub> | v<sub>t</sub>) — Tabela Prawdopodobieństw Empirycznych
          </v-expansion-panel-title>
          <v-expansion-panel-text>
            <div class="overflow-x-auto">
              <v-table density="compact" class="text-caption font-mono">
                <thead>
                  <tr>
                    <th class="text-left">Źródło \ Cel</th>
                    <th v-for="lbl in (graphData?.matrix_labels || [])" :key="lbl" class="text-center">
                      {{ lbl }}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(rowProbs, rIdx) in (graphData?.matrix_probs || [])" :key="rIdx">
                    <td class="font-weight-bold">{{ graphData.matrix_labels[rIdx] }}</td>
                    <td
                      v-for="(prob, cIdx) in rowProbs"
                      :key="cIdx"
                      class="text-center"
                      :style="getHeatmapCellStyle(prob)"
                    >
                      {{ prob > 0 ? prob.toFixed(2) : '·' }}
                    </td>
                  </tr>
                </tbody>
              </v-table>
            </div>
          </v-expansion-panel-text>
        </v-expansion-panel>
      </v-expansion-panels>
    </v-card>

    <!-- 3. Hybrid Adaptive Cascade Router Simulator & Non-Parametric Statistical Suite -->
    <v-row class="mb-5">
      <v-col cols="12" lg="7">
        <v-card border elevation="0" class="pa-5 rounded-lg h-100">
          <div class="d-flex align-center mb-1">
            <v-icon icon="mdi-call-split" color="secondary" class="mr-2"></v-icon>
            <div class="text-h6 font-weight-bold">Symulator Hybrydowej Architektury Kaskadowej</div>
          </div>
          <div class="text-caption text-medium-emphasis mb-4">
            Empiryczna weryfikacja rekomendacji wdrożeniowej (Rozdział 5.5): porównanie routingu kaskadowego z pełnym rojem przy uczciwym dwustopniowym rozliczeniu tokenów.
          </div>

          <v-table density="comfortable" hover>
            <thead>
              <tr>
                <th class="text-left">Polityka Routingu</th>
                <th class="text-center">Śr. Wynik</th>
                <th class="text-center">Śr. Tokeny</th>
                <th class="text-center">Oszczędność</th>
                <th class="text-center">Przyspieszenie</th>
                <th class="text-center">Udział Roju</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="pol in cascadeSimulation"
                :key="pol.policy_id"
                :class="pol.policy_id === 'cascade_two_stage_verifier' ? 'pareto-highlight-row' : ''"
              >
                <td>
                  <div class="font-weight-bold text-body-2 d-flex align-center">
                    {{ pol.name }}
                    <v-chip
                      v-if="pol.policy_id === 'cascade_two_stage_verifier'"
                      size="x-small"
                      color="success"
                      class="ml-2 font-weight-bold"
                    >
                      Optimum Pareto
                    </v-chip>
                  </div>
                  <div class="text-caption text-medium-emphasis">{{ pol.description }}</div>
                </td>
                <td class="text-center font-weight-bold text-body-1">
                  {{ pol.mean_score }} pkt
                </td>
                <td class="text-center font-mono text-body-2">
                  {{ pol.mean_tokens }}
                </td>
                <td class="text-center">
                  <v-chip
                    size="x-small"
                    :color="pol.token_savings_pct > 0 ? 'success' : 'default'"
                    variant="tonal"
                    class="font-weight-bold"
                  >
                    {{ pol.token_savings_pct > 0 ? '+' : '' }}{{ pol.token_savings_pct }}%
                  </v-chip>
                </td>
                <td class="text-center font-mono font-weight-medium">
                  {{ pol.speedup_vs_swarm }}×
                </td>
                <td class="text-center text-caption">
                  {{ pol.swarm_usage_pct }}%
                </td>
              </tr>
            </tbody>
          </v-table>
        </v-card>
      </v-col>

      <!-- Non-Parametric Statistical Rigor Panel -->
      <v-col cols="12" lg="5">
        <v-card border elevation="0" class="pa-5 rounded-lg h-100">
          <div class="d-flex align-center mb-1">
            <v-icon icon="mdi-function-variant" color="accent" class="mr-2"></v-icon>
            <div class="text-h6 font-weight-bold">Rygor Statystyczny (Parametryczny i Nieparametryczny)</div>
          </div>
          <div class="text-caption text-medium-emphasis mb-3">
            Komplet testów wymaganych przy obronie pracy magisterskiej i recenzji naukowej
          </div>

          <v-list density="compact" class="bg-transparent pa-0">
            <v-list-item class="px-0 border-b">
              <v-list-item-title class="text-body-2 font-weight-medium">
                Test Normalności Różnic (Shapiro-Wilk)
              </v-list-item-title>
              <v-list-item-subtitle class="text-caption">
                {{ stats.normality_test?.recommended_test || 'Weryfikacja rozkładu Gaussa' }}
              </v-list-item-subtitle>
              <template #append>
                <span class="font-mono font-weight-bold text-body-2">
                  p = {{ stats.normality_test?.shapiro_pvalue ?? 'N/A' }}
                </span>
              </template>
            </v-list-item>

            <v-list-item class="px-0 border-b">
              <v-list-item-title class="text-body-2 font-weight-medium">
                Test Rang Znakowanych Wilcoxona
              </v-list-item-title>
              <v-list-item-subtitle class="text-caption">
                Główny test nieparametryczny dla prób zależnych
              </v-list-item-subtitle>
              <template #append>
                <v-chip
                  size="small"
                  :color="stats.wilcoxon_significant ? 'success' : 'warning'"
                  variant="tonal"
                  class="font-mono font-weight-bold"
                >
                  p = {{ stats.wilcoxon_pvalue ?? 'N/A' }}
                </v-chip>
              </template>
            </v-list-item>

            <v-list-item class="px-0 border-b">
              <v-list-item-title class="text-body-2 font-weight-medium">
                Bootstrap 95% CI dla Przyrostu Δ (B = 2000)
              </v-list-item-title>
              <v-list-item-subtitle class="text-caption">
                Przedział ufności wolny od założeń rozkładowych
              </v-list-item-subtitle>
              <template #append>
                <span class="font-mono font-weight-bold text-secondary text-body-2" v-if="stats.delta_bootstrap_ci">
                  [+{{ stats.delta_bootstrap_ci.ci_lower }}, +{{ stats.delta_bootstrap_ci.ci_upper }}] pkt
                </span>
              </template>
            </v-list-item>

            <v-list-item class="px-0 border-b">
              <v-list-item-title class="text-body-2 font-weight-medium">
                Nieparametryczny Efekt δ Cliffa vs d Cohena
              </v-list-item-title>
              <v-list-item-subtitle class="text-caption">
                Interpretacja δ: {{ stats.cliffs_delta_label || 'N/A' }}
              </v-list-item-subtitle>
              <template #append>
                <span class="font-mono font-weight-bold text-body-2">
                  δ = {{ stats.cliffs_delta ?? 'N/A' }} | d = {{ stats.cohens_d ?? 'N/A' }}
                </span>
              </template>
            </v-list-item>

            <v-list-item class="px-0 border-b">
              <v-list-item-title class="text-body-2 font-weight-medium">
                Zgodność Sędziów LLM Jury (Kendall's W)
              </v-list-item-title>
              <v-list-item-subtitle class="text-caption">
                Phi-4 • Qwen 2.5 • Mistral-NeMo (śr. σ = {{ stats.mean_jury_std_dev ?? 0 }} pkt)
              </v-list-item-subtitle>
              <template #append>
                <span class="font-mono font-weight-bold text-body-2">
                  W = {{ stats.kendalls_w ?? 'N/A' }}
                </span>
              </template>
            </v-list-item>

            <v-list-item class="px-0" v-if="audit?.calibration?.evaluated_tasks">
              <v-list-item-title class="text-body-2 font-weight-medium">
                Zgodność LLM Jury z Weryfikacją Ground Truth
              </v-list-item-title>
              <v-list-item-subtitle class="text-caption">
                Zbieżność werdyktu binarnego (próg ≥ 75 pkt)
              </v-list-item-subtitle>
              <template #append>
                <span class="font-mono font-weight-bold text-primary text-body-2">
                  {{ audit.calibration.multi_verdict_agreement_pct }}%
                </span>
              </template>
            </v-list-item>
          </v-list>
        </v-card>
      </v-col>
    </v-row>

    <!-- 4. Failure Mode Taxonomy Breakdown -->
    <v-card border elevation="0" class="pa-5 rounded-lg" v-if="stats.failure_taxonomy?.breakdown?.length">
      <div class="d-flex align-center justify-space-between mb-3">
        <div>
          <div class="text-h6 font-weight-bold">Jakościowa Taksonomia Błędów i Patologii Komunikacji Roju</div>
          <div class="text-caption text-medium-emphasis">
            Rozkład trybów niepowodzeń według 6-klasowej taksonomii akademickiej
          </div>
        </div>
        <v-chip color="success" variant="tonal" class="font-weight-bold">
          Skuteczność Merytoryczna: {{ stats.failure_taxonomy.success_rate }}%
        </v-chip>
      </div>

      <v-row dense>
        <v-col
          v-for="item in stats.failure_taxonomy.breakdown"
          :key="item.category"
          cols="12"
          md="6"
        >
          <div class="pa-3 rounded-lg border bg-surface mb-2">
            <div class="d-flex justify-space-between text-body-2 font-weight-medium mb-1">
              <span>{{ item.category }}</span>
              <span class="font-mono font-weight-bold">{{ item.count }} zad. ({{ item.percentage }}%)</span>
            </div>
            <v-progress-linear
              :model-value="item.percentage"
              :color="item.category.includes('Sukces') ? 'success' : 'warning'"
              height="7"
              rounded
            ></v-progress-linear>
          </div>
        </v-col>
      </v-row>
    </v-card>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  stats: { type: Object, default: () => ({}) },
  graphData: { type: Object, default: () => ({}) },
  cascadeSimulation: { type: Array, default: () => [] },
  audit: { type: Object, default: () => ({}) },
  h2Data: { type: Object, default: () => ({}) },
  h3Data: { type: Object, default: () => ({}) },
  benchmarkRunning: { type: Boolean, default: false }
})

defineEmits(['rerun-tasks', 'start-h2', 'start-h3'])

const selectedNodeId = ref(null)
const h2UseSubset10 = ref(false)
const h3UseSubset10 = ref(true)

// Fixed 4-column cognitive pipeline coordinates for crisp SVG layout
const FIXED_COORDS = {
  analyst: { x: 105, y: 145 },
  archivist: { x: 105, y: 295 },
  coder: { x: 310, y: 145 },
  qa_engineer: { x: 310, y: 295 },
  security_auditor: { x: 530, y: 95 },
  fact_checker: { x: 530, y: 215 },
  solver: { x: 530, y: 335 },
  devil: { x: 750, y: 95 },
  critic: { x: 750, y: 215 },
  secretary: { x: 750, y: 335 }
}

const positionedNodes = computed(() => {
  const rawNodes = props.graphData?.nodes || []
  return rawNodes.map((n, idx) => {
    const pos = FIXED_COORDS[n.id] || { x: 120 + (idx % 4) * 200, y: 95 + Math.floor(idx / 4) * 110 }
    return { ...n, x: pos.x, y: pos.y }
  })
})

const nodeCoordMap = computed(() => {
  const m = {}
  for (const n of positionedNodes.value) {
    m[n.id] = n
  }
  return m
})

const renderedEdges = computed(() => {
  const edges = props.graphData?.edges || []
  return edges
    .map(e => {
      const src = nodeCoordMap.value[e.source]
      const dst = nodeCoordMap.value[e.target]
      if (!src || !dst) return null

      const dx = dst.x - src.x
      const dy = dst.y - src.y
      const dist = Math.hypot(dx, dy) || 1

      // Offset start/end towards node rectangle borders
      const startX = src.x + (dx / dist) * 58
      const startY = src.y + (dy / dist) * 26
      const endX = dst.x - (dx / dist) * 62
      const endY = dst.y - (dy / dist) * 28

      // Curve bidirectional edges so A->B and B->A don't overlap
      const curveOffset = e.source < e.target ? 26 : -26
      const normX = -dy / dist
      const normY = dx / dist
      const ctrlX = (startX + endX) / 2 + normX * curveOffset
      const ctrlY = (startY + endY) / 2 + normY * curveOffset

      const isHighlighted = selectedNodeId.value
        ? (e.source === selectedNodeId.value || e.target === selectedNodeId.value)
        : e.probability >= 0.35

      const isDimmed = selectedNodeId.value && e.source !== selectedNodeId.value && e.target !== selectedNodeId.value

      return {
        ...e,
        path: `M ${startX.toFixed(1)} ${startY.toFixed(1)} Q ${ctrlX.toFixed(1)} ${ctrlY.toFixed(1)} ${endX.toFixed(1)} ${endY.toFixed(1)}`,
        strokeWidth: Math.min(4.8, 1.2 + e.probability * 3.6),
        opacity: isDimmed ? 0.12 : (isHighlighted ? 0.92 : 0.45),
        highlighted: isHighlighted,
        showLabel: isHighlighted && !isDimmed && e.count >= 2,
        labelX: (startX + 2 * ctrlX + endX) / 4,
        labelY: (startY + 2 * ctrlY + endY) / 4 - 4
      }
    })
    .filter(Boolean)
})

const selectedNodeObj = computed(() => {
  if (!selectedNodeId.value) return positionedNodes.value[0] || null
  return positionedNodes.value.find(n => n.id === selectedNodeId.value) || null
})

const outgoingForSelected = computed(() => {
  const targetId = selectedNodeObj.value?.id
  if (!targetId) return []
  return (props.graphData?.edges || []).filter(e => e.source === targetId)
})

function toggleNodeSelect(id) {
  selectedNodeId.value = selectedNodeId.value === id ? null : id
}

function isNodeConnected(id) {
  if (!selectedNodeId.value) return true
  if (id === selectedNodeId.value) return true
  return (props.graphData?.edges || []).some(
    e => (e.source === selectedNodeId.value && e.target === id) || (e.target === selectedNodeId.value && e.source === id)
  )
}

function getHypColor(status) {
  if (status === 'confirmed') return 'success'
  if (status === 'partial') return 'warning'
  return 'error'
}

function getHypLabel(status) {
  if (status === 'confirmed') return 'POTWIERDZONA'
  if (status === 'partial') return 'CZĘŚCIOWO POTWIERDZONA'
  return 'ODRZUCONA'
}

function getHeatmapCellStyle(prob) {
  if (!prob || prob <= 0) return {}
  const alpha = Math.min(0.82, 0.12 + prob * 0.7)
  return {
    backgroundColor: `rgba(56, 139, 253, ${alpha.toFixed(2)})`,
    fontWeight: prob >= 0.4 ? '700' : '500'
  }
}
</script>

<style scoped>
.graph-canvas-wrapper {
  --graph-node-bg: rgba(22, 27, 34, 0.92);
}

:deep(.v-theme--light) .graph-canvas-wrapper,
.v-theme--light .graph-canvas-wrapper {
  --graph-node-bg: rgba(255, 255, 255, 0.96);
}

.svg-stage-label {
  fill: currentColor;
  opacity: 0.65;
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.6px;
}

.svg-node-title {
  fill: currentColor;
  font-size: 12.5px;
  font-weight: 700;
}

.svg-node-sub {
  fill: currentColor;
  opacity: 0.75;
  font-size: 10.5px;
  font-family: 'JetBrains Mono', monospace;
}

.svg-edge-label {
  fill: currentColor;
  font-size: 10px;
  font-weight: 700;
  font-family: 'JetBrains Mono', monospace;
}

.pareto-highlight-row {
  background-color: rgba(63, 185, 80, 0.08);
}
</style>
