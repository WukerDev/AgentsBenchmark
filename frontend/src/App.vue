<template>
  <v-app :theme="theme">
    <!-- Top Navigation Bar -->
    <v-app-bar flat border density="comfortable" color="surface">
      <v-app-bar-title class="d-flex align-center font-weight-bold">
        <v-icon icon="mdi-robot-outline" color="primary" class="mr-2"></v-icon>
        <span>AiAgents Benchmark</span>
        <v-chip size="x-small" color="primary" variant="tonal" class="ml-2 font-weight-bold d-none d-sm-inline-flex">
          v3.0 Magisterium
        </v-chip>
        <span class="text-caption text-medium-emphasis ml-2 d-none d-lg-inline">
          Praca Magisterska • Solo ReAct vs Multi-Agent Swarm
        </span>
      </v-app-bar-title>

      <v-spacer></v-spacer>

      <!-- Hardware & Ollama Status Chips -->
      <v-chip
        size="small"
        :color="status.ollama_online ? 'success' : 'error'"
        variant="tonal"
        class="mr-2"
        prepend-icon="mdi-server"
      >
        Ollama: {{ status.ollama_online ? 'Online' : 'Offline' }}
      </v-chip>

      <v-chip
        size="small"
        color="accent"
        variant="tonal"
        class="mr-2 d-none d-md-flex"
        prepend-icon="mdi-expansion-card"
        :title="status.gpu_telemetry ? `VRAM: ${status.gpu_telemetry.used_vram_mb}/${status.gpu_telemetry.total_vram_mb} MB | Util: ${status.gpu_telemetry.utilization_pct}% | Temp: ${status.gpu_telemetry.temperature_c}°C` : ''"
      >
        RTX 5080: {{ status.gpu_telemetry?.used_vram_mb || 0 }} / {{ status.gpu_telemetry?.total_vram_mb || 16303 }} MB
        <span v-if="status.gpu_telemetry?.temperature_c" class="ml-1">({{ status.gpu_telemetry.temperature_c }}°C)</span>
      </v-chip>

      <!-- Direct Academic Export Menu -->
      <v-menu>
        <template #activator="{ props }">
          <v-btn
            v-bind="props"
            size="small"
            variant="tonal"
            color="secondary"
            prepend-icon="mdi-export-variant"
            class="mr-2 d-none d-sm-flex"
          >
            Eksport Badań
          </v-btn>
        </template>
        <v-list density="compact">
          <v-list-item
            prepend-icon="mdi-folder-zip-outline"
            title="Paczka Overleaf (.zip: LaTeX + Wykresy)"
            href="/api/export/download/overleaf_zip"
          ></v-list-item>
          <v-list-item
            prepend-icon="mdi-microsoft-excel"
            title="Arkusz Wyników Excel (.xlsx)"
            href="/api/export/download/excel"
          ></v-list-item>
          <v-list-item
            prepend-icon="mdi-file-delimited-outline"
            title="Surowe Dane Pomiarowe (.csv)"
            href="/api/export/download/csv"
          ></v-list-item>
          <v-list-item
            prepend-icon="mdi-database-outline"
            title="Plik Checkpointu (.jsonl)"
            href="/api/export/download/checkpoint"
          ></v-list-item>
        </v-list>
      </v-menu>

      <!-- Ollama Models Dialog Button -->
      <v-btn
        size="small"
        variant="tonal"
        color="primary"
        prepend-icon="mdi-download"
        class="mr-2"
        @click="openModelDialog"
      >
        Modele Ollama
      </v-btn>

      <!-- Provider Select -->
      <div style="width: 136px;" class="mr-2 d-none d-sm-block">
        <v-select
          v-model="selectedProvider"
          :items="providers"
          density="compact"
          variant="outlined"
          hide-details
          label="Dostawca"
        ></v-select>
      </div>

      <!-- Theme Switch -->
      <v-btn
        icon
        variant="text"
        size="small"
        @click="toggleTheme"
        :title="theme === 'dark' ? 'Tryb jasny' : 'Tryb ciemny'"
      >
        <v-icon>{{ theme === 'dark' ? 'mdi-weather-sunny' : 'mdi-weather-night' }}</v-icon>
      </v-btn>
    </v-app-bar>

    <!-- Main Content with 6 Academic Tabs -->
    <v-main>
      <v-container fluid class="pa-4 pa-md-6">
        <v-tabs v-model="activeTab" color="primary" class="mb-4" align-tabs="start" show-arrows>
          <v-tab value="dashboard" prepend-icon="mdi-view-dashboard-outline">
            Centrum Sterowania
          </v-tab>
          <v-tab value="lab" prepend-icon="mdi-flask-outline">
            Laboratorium &amp; Debata
          </v-tab>
          <v-tab value="analytics" prepend-icon="mdi-graph-outline">
            Analityka &amp; Graf Roju
          </v-tab>
          <v-tab value="agents" prepend-icon="mdi-account-group-outline">
            Konfiguracja Agentów (10 Ról)
          </v-tab>
          <v-tab value="results" prepend-icon="mdi-chart-line">
            Wyniki &amp; Wykresy (300 DPI)
          </v-tab>
          <v-tab value="thesis" prepend-icon="mdi-school-outline">
            Praca Magisterska (LaTeX)
          </v-tab>
        </v-tabs>

        <v-window v-model="activeTab">
          <!-- TAB 1: CENTRUM STEROWANIA -->
          <v-window-item value="dashboard">
            <!-- KPI Summary Cards -->
            <v-row class="mb-2">
              <v-col cols="12" sm="6" md="3">
                <v-card border elevation="0" class="pa-4 rounded-lg h-100">
                  <div class="d-flex align-center justify-space-between">
                    <span class="text-caption text-medium-emphasis">Postęp Korpusu Badawczego</span>
                    <v-icon icon="mdi-check-all" color="primary" size="18"></v-icon>
                  </div>
                  <div class="text-h5 font-weight-bold mt-1 text-primary">
                    {{ status.completed_count }} / {{ status.total_count }}
                    <span class="text-caption text-medium-emphasis font-weight-regular">
                      ({{ Math.round((status.completed_count / Math.max(status.total_count, 1)) * 100) }}%)
                    </span>
                  </div>
                  <v-progress-linear
                    :model-value="(status.completed_count / Math.max(status.total_count, 1)) * 100"
                    color="primary"
                    height="6"
                    rounded
                    class="mt-2"
                  ></v-progress-linear>
                  <div class="text-caption text-medium-emphasis mt-2" v-if="stats.multi_wins != null">
                    Bilans Roju: <strong class="text-secondary">{{ stats.multi_wins }}W</strong> /
                    <strong>{{ stats.ties }}R</strong> /
                    <strong class="text-error">{{ stats.multi_losses }}P</strong>
                    ({{ stats.multi_win_rate }}% wygranych)
                  </div>
                </v-card>
              </v-col>

              <v-col cols="12" sm="6" md="3">
                <v-card border elevation="0" class="pa-4 rounded-lg h-100">
                  <div class="d-flex align-center justify-space-between">
                    <span class="text-caption text-medium-emphasis">Średni Wynik Solo vs Swarm</span>
                    <v-icon icon="mdi-trophy-outline" color="secondary" size="18"></v-icon>
                  </div>
                  <div class="text-h5 font-weight-bold mt-1">
                    <span class="text-medium-emphasis">{{ stats.solo_mean || 0 }}</span>
                    <span class="mx-2 text-disabled">vs</span>
                    <span class="text-secondary">{{ stats.multi_mean || 0 }} pkt</span>
                  </div>
                  <div class="text-caption mt-1 font-weight-medium" :class="(stats.score_delta || 0) >= 0 ? 'text-secondary' : 'text-error'">
                    Przyrost Δ: {{ (stats.score_delta || 0) > 0 ? '+' : '' }}{{ stats.score_delta || 0 }} pkt
                    <span v-if="stats.delta_bootstrap_ci" class="text-medium-emphasis font-mono">
                      (95% CI: [+{{ stats.delta_bootstrap_ci.ci_lower }}, +{{ stats.delta_bootstrap_ci.ci_upper }}])
                    </span>
                  </div>
                </v-card>
              </v-col>

              <v-col cols="12" sm="6" md="3">
                <v-card border elevation="0" class="pa-4 rounded-lg h-100">
                  <div class="d-flex align-center justify-space-between">
                    <span class="text-caption text-medium-emphasis">Istotność (Wilcoxon &amp; Cliff's δ)</span>
                    <v-icon icon="mdi-sigma" color="accent" size="18"></v-icon>
                  </div>
                  <div class="text-h5 font-weight-bold mt-1 text-accent d-flex align-center">
                    p {{ stats.wilcoxon_pvalue != null ? (stats.wilcoxon_pvalue < 0.001 ? '< 0.001' : '= ' + stats.wilcoxon_pvalue) : 'N/A' }}
                    <v-chip
                      v-if="stats.wilcoxon_pvalue != null && stats.wilcoxon_pvalue < 0.05"
                      size="x-small"
                      color="success"
                      class="ml-2 font-weight-bold"
                    >
                      Istotny (p &lt; 0.05)
                    </v-chip>
                  </div>
                  <div class="text-caption text-medium-emphasis mt-1">
                    Cliff's δ = <strong>{{ stats.cliffs_delta ?? 'N/A' }}</strong> • Cohen's d = <strong>{{ stats.cohens_d ?? 'N/A' }}</strong>
                  </div>
                </v-card>
              </v-col>

              <v-col cols="12" sm="6" md="3">
                <v-card border elevation="0" class="pa-4 rounded-lg h-100">
                  <div class="d-flex align-center justify-space-between">
                    <span class="text-caption text-medium-emphasis">Status Silnika Badawczego</span>
                    <v-icon icon="mdi-cpu-64-bit" :color="status.benchmark_running ? 'warning' : 'success'" size="18"></v-icon>
                  </div>
                  <div class="text-h5 font-weight-bold mt-1 d-flex align-center">
                    <v-badge
                      inline
                      dot
                      :color="status.benchmark_running ? 'warning' : 'success'"
                      class="mr-2"
                    ></v-badge>
                    {{ status.benchmark_running ? 'W Toku' : 'Gotowy' }}
                  </div>
                  <div class="text-caption text-truncate text-medium-emphasis mt-1" :title="status.current_step">
                    {{ status.current_step || 'Oczekiwanie na dyspozycję' }}
                  </div>
                  <v-progress-linear
                    v-if="status.benchmark_running"
                    :model-value="status.progress_percent || 0"
                    indeterminate
                    color="warning"
                    height="4"
                    rounded
                    class="mt-2"
                  ></v-progress-linear>
                </v-card>
              </v-col>
            </v-row>

            <!-- Control Box & Live Terminal -->
            <v-row>
              <v-col cols="12" md="8">
                <v-card border elevation="0" class="pa-5 rounded-lg mb-4">
                  <div class="d-flex align-center justify-space-between mb-4">
                    <div class="d-flex align-center">
                      <v-icon icon="mdi-play-circle-outline" color="primary" class="mr-2" size="28"></v-icon>
                      <div>
                        <div class="text-h6 font-weight-bold">Sterowanie Badaniem Masowym i Ablacyjnym</div>
                        <div class="text-caption text-medium-emphasis">
                          Uruchom pełną ewaluację dla wybranej kategorii, poziomu trudności, baseline'u lub wariantu ablacji
                        </div>
                      </div>
                    </div>
                    <v-chip size="small" variant="tonal" color="primary">
                      Do wykonania: {{ matchingTasksCount }} zadań
                    </v-chip>
                  </div>

                  <v-row dense>
                    <v-col cols="12" sm="6" md="3">
                      <v-select
                        v-model="filterCategory"
                        :items="['Wszystkie kategorie', ...categories]"
                        label="Kategoria zadań"
                        variant="outlined"
                        density="comfortable"
                        hide-details
                      ></v-select>
                    </v-col>
                    <v-col cols="12" sm="6" md="3">
                      <v-select
                        v-model="filterDifficulty"
                        :items="['Wszystkie trudności', 'easy', 'medium', 'hard']"
                        label="Poziom trudności"
                        variant="outlined"
                        density="comfortable"
                        hide-details
                      ></v-select>
                    </v-col>
                    <v-col cols="12" sm="6" md="3">
                      <v-select
                        v-model="batchBaselineMode"
                        :items="batchBaselines"
                        item-title="title"
                        item-value="value"
                        label="Baseline jednoagentowy"
                        variant="outlined"
                        density="comfortable"
                        hide-details
                      ></v-select>
                    </v-col>
                    <v-col cols="12" sm="6" md="3">
                      <v-select
                        v-model="batchAblationVariant"
                        :items="ablationVariants"
                        item-title="title"
                        item-value="value"
                        label="Wariant Roju (Ablacja)"
                        variant="outlined"
                        density="comfortable"
                        hide-details
                      ></v-select>
                    </v-col>

                    <v-col cols="12" sm="6" class="mt-2">
                      <v-switch
                        v-model="resumeCheckpoint"
                        color="primary"
                        label="Wznawiaj od checkpointu (pomiń ukończone)"
                        hide-details
                        density="compact"
                      ></v-switch>
                    </v-col>
                    <v-col cols="12" sm="6" class="mt-2">
                      <v-switch
                        v-model="dryRun"
                        color="warning"
                        label="Tryb testowy potoku (izolowany checkpoint_dry_run.jsonl)"
                        hide-details
                        density="compact"
                      ></v-switch>
                    </v-col>
                  </v-row>

                  <v-divider class="my-4"></v-divider>

                  <div class="d-flex flex-wrap ga-3">
                    <v-btn
                      v-if="!status.benchmark_running"
                      color="primary"
                      size="large"
                      prepend-icon="mdi-play"
                      elevation="2"
                      :loading="startingBenchmark"
                      @click="startBenchmark()"
                    >
                      Uruchom Badanie Masowe
                    </v-btn>

                    <v-btn
                      v-if="!status.benchmark_running"
                      color="secondary"
                      size="large"
                      prepend-icon="mdi-rocket-launch"
                      elevation="2"
                      :loading="startingFullSuite"
                      @click="startFullMasterSuite"
                    >
                      Pełny Pakiet Magisterski (H₁–H₄)
                    </v-btn>

                    <v-btn
                      v-else
                      color="error"
                      size="large"
                      prepend-icon="mdi-stop"
                      elevation="2"
                      @click="stopBenchmark"
                    >
                      Zatrzymaj Bezpiecznie
                    </v-btn>

                    <v-btn
                      variant="outlined"
                      size="large"
                      prepend-icon="mdi-refresh"
                      @click="fetchData"
                    >
                      Odśwież Dane
                    </v-btn>
                  </div>
                </v-card>

                <!-- Live Log Terminal Stream -->
                <v-card border elevation="0" class="rounded-lg bg-surface-variant">
                  <v-card-title class="d-flex align-center text-subtitle-1 py-3 px-4 border-b">
                    <v-icon icon="mdi-console-line" class="mr-2 text-primary" size="20"></v-icon>
                    Konsola Zdarzeń Badania (SSE Live Stream)
                    <v-spacer></v-spacer>
                    <v-btn
                      variant="text"
                      size="x-small"
                      icon="mdi-delete-sweep"
                      title="Wyczyść logi konsoli"
                      @click="liveLogs = []"
                    ></v-btn>
                  </v-card-title>
                  <div
                    class="pa-4 font-mono text-caption overflow-y-auto"
                    style="max-height: 285px; min-height: 185px; font-family: 'JetBrains Mono', monospace;"
                  >
                    <div v-if="liveLogs.length === 0" class="text-disabled">
                      Brak nowych zdarzeń. Uruchom zadanie lub serię badawczą, aby śledzić komunikaty agentów w czasie rzeczywistym.
                    </div>
                    <div v-for="(log, idx) in liveLogs" :key="idx" class="mb-1">
                      <span class="text-disabled">[{{ log.time }}]</span>
                      <v-chip size="x-small" :color="getLogColor(log.type)" class="mx-1" variant="tonal">
                        {{ log.type.toUpperCase() }}
                      </v-chip>
                      <span>{{ log.text }}</span>
                    </div>
                  </div>
                </v-card>
              </v-col>

              <!-- Right Sidebar: GPU Telemetry, Ollama Models & Quick Navigation -->
              <v-col cols="12" md="4">
                <!-- RTX 5080 VRAM Budget Card -->
                <v-card border elevation="0" class="pa-4 rounded-lg mb-4">
                  <div class="d-flex align-center justify-space-between mb-2">
                    <div class="text-subtitle-1 font-weight-bold d-flex align-center">
                      <v-icon icon="mdi-expansion-card" color="accent" class="mr-2"></v-icon>
                      Telemetria GPU (Hipoteza H₄)
                    </div>
                    <v-chip size="x-small" :color="status.gpu_telemetry?.available ? 'success' : 'info'" variant="tonal">
                      {{ status.gpu_telemetry?.available ? 'Aktywne GPU' : 'Profil RTX 5080' }}
                    </v-chip>
                  </div>
                  <div class="text-caption text-medium-emphasis mb-2">
                    {{ status.gpu_device || 'NVIDIA GeForce RTX 5080 (16 GB GDDR7)' }}
                  </div>
                  <div class="d-flex justify-space-between text-caption font-mono mb-1">
                    <span>Pamięć VRAM:</span>
                    <strong>{{ status.gpu_telemetry?.used_vram_mb || 0 }} / {{ status.gpu_telemetry?.total_vram_mb || 16303 }} MB</strong>
                  </div>
                  <v-progress-linear
                    :model-value="((status.gpu_telemetry?.used_vram_mb || 0) / Math.max(status.gpu_telemetry?.total_vram_mb || 16303, 1)) * 100"
                    color="accent"
                    height="8"
                    rounded
                    class="mb-2"
                  ></v-progress-linear>
                  <div class="d-flex justify-space-between text-caption text-medium-emphasis">
                    <span>Obciążenie rdzeni: <strong>{{ status.gpu_telemetry?.utilization_pct || 0 }}%</strong></span>
                    <span>Temp: <strong>{{ status.gpu_telemetry?.temperature_c || 0 }}°C</strong></span>
                  </div>
                </v-card>

                <v-card border elevation="0" class="pa-4 rounded-lg mb-4">
                  <div class="text-subtitle-1 font-weight-bold mb-2 d-flex align-center justify-space-between">
                    <div class="d-flex align-center">
                      <v-icon icon="mdi-memory" color="primary" class="mr-2"></v-icon>
                      Modele Lokalne Ollama
                    </div>
                    <v-chip size="x-small" variant="tonal" color="primary">
                      {{ status.ollama_models?.length || 0 }}
                    </v-chip>
                  </div>
                  <v-list v-if="status.ollama_models?.length" density="compact" class="bg-transparent pa-0" style="max-height: 170px; overflow-y: auto;">
                    <v-list-item
                      v-for="model in status.ollama_models"
                      :key="model"
                      class="px-0 py-0"
                    >
                      <template #prepend>
                        <v-icon icon="mdi-checkbox-marked-circle-outline" color="success" size="16" class="mr-2"></v-icon>
                      </template>
                      <v-list-item-title class="font-mono text-caption">{{ model }}</v-list-item-title>
                    </v-list-item>
                  </v-list>
                  <div v-else class="text-caption text-medium-emphasis py-2">
                    Serwer Ollama jest offline lub brak zainstalowanych wag. Kliknij „Modele Ollama”, aby pobrać rekomendowane modele 14B.
                  </div>
                </v-card>

                <v-card border elevation="0" class="pa-4 rounded-lg">
                  <div class="text-subtitle-1 font-weight-bold mb-2 d-flex align-center">
                    <v-icon icon="mdi-rocket-outline" color="secondary" class="mr-2"></v-icon>
                    Narzędzia Magisterskie
                  </div>
                  <v-btn
                    block
                    variant="tonal"
                    color="primary"
                    class="mb-2"
                    prepend-icon="mdi-file-document-refresh-outline"
                    :loading="generatingReports"
                    @click="generateReports"
                  >
                    Przebuduj LaTeX, Excel i Wykresy
                  </v-btn>
                  <v-btn
                    block
                    variant="tonal"
                    color="secondary"
                    class="mb-2"
                    prepend-icon="mdi-graph-outline"
                    @click="activeTab = 'analytics'"
                  >
                    Graf Roju G=(V,E) &amp; Kaskada
                  </v-btn>
                  <v-btn
                    block
                    variant="outlined"
                    class="mb-2"
                    prepend-icon="mdi-folder-zip-outline"
                    href="/api/export/download/overleaf_zip"
                  >
                    Pobierz Paczkę Overleaf (.zip)
                  </v-btn>
                  <v-btn
                    block
                    variant="outlined"
                    prepend-icon="mdi-school-outline"
                    @click="activeTab = 'thesis'"
                  >
                    Rozdział 5 i Tabele LaTeX
                  </v-btn>
                </v-card>
              </v-col>
            </v-row>
          </v-window-item>

          <!-- TAB 2: LABORATORIUM ZADANIA & SANDBOX OBRONY -->
          <v-window-item value="lab">
            <TaskLabPanel
              v-model:selectedTaskId="selectedTaskId"
              :tasks="tasks"
              :taskResult="singleTaskResult"
              :runningTask="runningSingleTask"
              :getAgentIcon="getAgentIcon"
              :getAgentColor="getAgentColor"
              :getDifficultyColor="getDifficultyColor"
              @run-corpus-task="runSingleTask"
              @run-custom-query="runCustomSandboxQuery"
            />
          </v-window-item>

          <!-- TAB 3: ANALITYKA BADAWCZA & GRAF ROJU G=(V,E) -->
          <v-window-item value="analytics">
            <SwarmGraphPanel
              :stats="stats"
              :graphData="graphAnalytics"
              :cascadeSimulation="cascadeSimulation"
              :audit="researchAudit"
              :h2Data="h2Summary"
              :h3Data="h3Summary"
              :benchmarkRunning="status.benchmark_running"
              @rerun-tasks="rerunSpecificTasks"
              @start-h2="startH2Study"
              @start-h3="startH3Study"
            />
          </v-window-item>

          <!-- TAB 4: KONFIGURACJA AGENTÓW I MODELI -->
          <v-window-item value="agents">
            <v-card border elevation="0" class="pa-5 rounded-lg mb-4">
              <div class="d-flex flex-wrap align-center justify-space-between mb-4 ga-3">
                <div>
                  <div class="text-h6 font-weight-bold">Matryca Ról Kognitywnych i Przypisanie Modeli LLM</div>
                  <div class="text-caption text-medium-emphasis">
                    Dostosuj modele pod budżet 16 GB VRAM (RTX 5080), podejrzyj aktywne role w wariantach ablacyjnych i edytuj prompty systemowe
                  </div>
                </div>
                <div class="d-flex flex-wrap ga-2">
                  <v-btn
                    color="secondary"
                    variant="tonal"
                    prepend-icon="mdi-download"
                    @click="openModelDialog"
                  >
                    Pobierz model Ollama
                  </v-btn>
                  <v-btn
                    color="primary"
                    prepend-icon="mdi-content-save-outline"
                    :loading="savingAgents"
                    @click="saveAgentsConfig"
                  >
                    Zapisz Konfigurację
                  </v-btn>
                </div>
              </div>

              <!-- Search & Ablation Preview Bar -->
              <v-row dense align="center" class="mb-4">
                <v-col cols="12" md="5">
                  <v-text-field
                    v-model="agentSearch"
                    prepend-inner-icon="mdi-magnify"
                    label="Filtruj agenta po roli, ID lub modelu..."
                    density="compact"
                    variant="outlined"
                    hide-details
                    clearable
                  ></v-text-field>
                </v-col>
                <v-col cols="12" md="7">
                  <div class="d-flex flex-wrap align-center ga-2">
                    <span class="text-caption text-medium-emphasis font-weight-bold">Podgląd Wariantu Ablacji:</span>
                    <v-chip
                      v-for="av in ablationVariants"
                      :key="av.value"
                      size="small"
                      :color="previewAblationKey === av.value ? 'primary' : 'default'"
                      :variant="previewAblationKey === av.value ? 'elevated' : 'tonal'"
                      class="cursor-pointer"
                      @click="previewAblationKey = av.value"
                    >
                      {{ av.title }}
                    </v-chip>
                  </div>
                </v-col>
              </v-row>

              <v-row>
                <v-col
                  v-for="agent in filteredAgentsList"
                  :key="agent.id"
                  cols="12"
                  md="6"
                  lg="4"
                >
                  <v-card
                    border
                    elevation="0"
                    class="pa-4 rounded-lg h-100 bg-surface"
                    :style="isAgentExcludedInPreview(agent.id) ? 'opacity: 0.48;' : ''"
                  >
                    <div class="d-flex align-center justify-space-between mb-2">
                      <div class="d-flex align-center">
                        <v-icon :icon="getAgentIcon(agent.role)" :color="getAgentColor(agent.role)" class="mr-2" size="24"></v-icon>
                        <div>
                          <div class="font-weight-bold text-subtitle-2">{{ agent.role }}</div>
                          <div class="text-caption text-disabled font-mono">id: {{ agent.id }}</div>
                        </div>
                      </div>
                      <v-chip
                        size="x-small"
                        :color="isAgentExcludedInPreview(agent.id) ? 'error' : 'success'"
                        variant="tonal"
                      >
                        {{ isAgentExcludedInPreview(agent.id) ? 'Wyłączony w ablacji' : 'Aktywny' }}
                      </v-chip>
                    </div>

                    <v-combobox
                      v-model="agent.model"
                      :items="modelSuggestions"
                      label="Model LLM (Ollama / API)"
                      density="compact"
                      variant="outlined"
                      class="mt-2 mb-2 font-mono"
                      hide-details
                    ></v-combobox>

                    <v-textarea
                      v-model="agent.system_prompt"
                      label="Prompt Systemowy"
                      density="compact"
                      variant="outlined"
                      rows="4"
                      hide-details
                      class="text-caption"
                    ></v-textarea>
                  </v-card>
                </v-col>
              </v-row>
            </v-card>
          </v-window-item>

          <!-- TAB 5: WYNIKI & WYKRESY (300 DPI) -->
          <v-window-item value="results">
            <!-- Results Data Table -->
            <v-card border elevation="0" class="pa-4 rounded-lg mb-6">
              <div class="d-flex flex-wrap align-center justify-space-between mb-4 ga-3">
                <div>
                  <div class="text-h6 font-weight-bold">Szczegółowa Tabela Pomiarowa ({{ filteredTableResults.length }} / {{ resultsList.length }})</div>
                  <div class="text-caption text-medium-emphasis">
                    Kliknij „Zbadaj” przy dowolnym wierszu, aby otworzyć pełny zapis debaty agentów w Laboratorium
                  </div>
                </div>
                <div class="d-flex flex-wrap ga-2">
                  <v-btn
                    size="small"
                    variant="tonal"
                    color="secondary"
                    prepend-icon="mdi-microsoft-excel"
                    href="/api/export/download/excel"
                  >
                    Pobierz Excel (.xlsx)
                  </v-btn>
                  <v-btn
                    size="small"
                    variant="outlined"
                    prepend-icon="mdi-file-delimited-outline"
                    href="/api/export/download/csv"
                  >
                    Eksport CSV
                  </v-btn>
                </div>
              </div>

              <!-- Multi-Filter Controls -->
              <v-row dense class="mb-3">
                <v-col cols="12" sm="6" md="3">
                  <v-text-field
                    v-model="tableSearch"
                    prepend-inner-icon="mdi-magnify"
                    label="Szukaj zadania lub kategorii..."
                    density="compact"
                    variant="outlined"
                    hide-details
                    clearable
                  ></v-text-field>
                </v-col>
                <v-col cols="12" sm="6" md="3">
                  <v-select
                    v-model="tableCategoryFilter"
                    :items="['Wszystkie', ...categories]"
                    label="Kategoria"
                    density="compact"
                    variant="outlined"
                    hide-details
                  ></v-select>
                </v-col>
                <v-col cols="12" sm="6" md="3">
                  <v-select
                    v-model="tableDifficultyFilter"
                    :items="['Wszystkie', 'easy', 'medium', 'hard']"
                    label="Trudność"
                    density="compact"
                    variant="outlined"
                    hide-details
                  ></v-select>
                </v-col>
                <v-col cols="12" sm="6" md="3">
                  <v-select
                    v-model="tableWinnerFilter"
                    :items="winnerFilterOptions"
                    item-title="title"
                    item-value="value"
                    label="Rezultat porównania"
                    density="compact"
                    variant="outlined"
                    hide-details
                  ></v-select>
                </v-col>
              </v-row>

              <v-table density="comfortable" hover>
                <thead>
                  <tr>
                    <th class="text-left cursor-pointer" @click="setSort('task_id')">ID Zadania</th>
                    <th class="text-left">Kategoria</th>
                    <th class="text-left">Trudność</th>
                    <th class="text-center cursor-pointer" @click="setSort('score_solo')">Solo Score</th>
                    <th class="text-center cursor-pointer" @click="setSort('score_multi_final')">Swarm (Finał)</th>
                    <th class="text-center cursor-pointer" @click="setSort('debate_gain')">Zysk Debaty</th>
                    <th class="text-center">Tury / Czas</th>
                    <th class="text-right cursor-pointer" @click="setSort('multi_cost_usd')">Koszt USD</th>
                    <th class="text-center">Inspekcja</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in filteredTableResults" :key="row.task_id">
                    <td class="font-mono text-body-2 font-weight-medium">
                      {{ row.task_id }}
                      <v-chip
                        v-if="row.jury_reason?.includes('[Mock Jury]')"
                        size="x-small"
                        color="warning"
                        class="ml-1"
                      >
                        Mock
                      </v-chip>
                    </td>
                    <td>
                      <v-chip size="x-small" variant="tonal">{{ row.category }}</v-chip>
                    </td>
                    <td>
                      <v-chip size="x-small" :color="getDifficultyColor(row.difficulty)">
                        {{ row.difficulty }}
                      </v-chip>
                    </td>
                    <td class="text-center font-weight-bold">{{ row.score_solo }}</td>
                    <td class="text-center font-weight-bold text-secondary">{{ row.score_multi_final }}</td>
                    <td class="text-center font-weight-medium" :class="row.debate_gain >= 0 ? 'text-secondary' : 'text-error'">
                      {{ row.debate_gain > 0 ? '+' : '' }}{{ row.debate_gain }}
                    </td>
                    <td class="text-center text-caption font-mono">
                      {{ row.multi_turns || '—' }}t • {{ row.multi_time }}s
                    </td>
                    <td class="text-right font-mono text-caption">${{ row.multi_cost_usd?.toFixed(4) }}</td>
                    <td class="text-center">
                      <v-btn
                        size="x-small"
                        variant="tonal"
                        color="primary"
                        prepend-icon="mdi-eye-outline"
                        @click="inspectTaskInLab(row.task_id)"
                      >
                        Zbadaj
                      </v-btn>
                    </td>
                  </tr>
                  <tr v-if="filteredTableResults.length === 0">
                    <td colspan="9" class="text-center pa-6 text-disabled">
                      Brak rekordów spełniających wybrane kryteria filtrowania.
                    </td>
                  </tr>
                </tbody>
              </v-table>
            </v-card>

            <!-- Publication Figures (300 DPI) Gallery -->
            <v-card border elevation="0" class="pa-4 rounded-lg">
              <div class="d-flex flex-wrap align-center justify-space-between mb-4 ga-2">
                <div>
                  <div class="text-h6 font-weight-bold">Galeria Wykresów Publikacyjnych do Pracy Magisterskiej (300 DPI)</div>
                  <div class="text-caption text-medium-emphasis">
                    Kliknij dowolny wykres, aby powiększyć go w pełnej rozdzielczości lub pobrać plik PNG do rozdziału empirycznego
                  </div>
                </div>
                <v-btn
                  size="small"
                  variant="tonal"
                  color="primary"
                  prepend-icon="mdi-refresh"
                  :loading="generatingReports"
                  @click="generateReports"
                >
                  Odśwież Wykresy 300 DPI
                </v-btn>
              </div>

              <v-row>
                <v-col
                  v-for="fig in figuresList"
                  :key="fig"
                  cols="12"
                  md="6"
                >
                  <v-card border elevation="0" class="pa-3 rounded-lg bg-surface h-100 d-flex flex-column justify-space-between">
                    <div>
                      <div class="d-flex align-center justify-space-between px-1 mb-1">
                        <div class="text-subtitle-2 font-weight-bold">{{ getFigureMeta(fig).title }}</div>
                        <v-btn
                          icon="mdi-download"
                          size="x-small"
                          variant="text"
                          :href="'/api/figures/' + fig"
                          :download="fig"
                          title="Pobierz PNG 300 DPI"
                        ></v-btn>
                      </div>
                      <div class="text-caption text-medium-emphasis px-1 mb-2">
                        {{ getFigureMeta(fig).subtitle }}
                      </div>
                    </div>
                    <div class="figure-container rounded pa-2 bg-surface-variant">
                      <v-img
                        :src="'/api/figures/' + fig + '?t=' + figuresCacheBuster"
                        contain
                        max-height="420"
                        class="rounded cursor-pointer"
                        @click="openLightbox(fig)"
                      ></v-img>
                    </div>
                  </v-card>
                </v-col>
              </v-row>
            </v-card>
          </v-window-item>

          <!-- TAB 6: PRACA MAGISTERSKA (ROZDZIAŁ 5, METODOLOGIA & LATEX) -->
          <v-window-item value="thesis">
            <ThesisDocsPanel
              :chapterMarkdown="thesisChapterText"
              :chapterLatex="thesisChapterLatex"
              :methodologyMarkdown="thesisMethodologyText"
              :latexTables="latexTablesList"
              :generatingReports="generatingReports"
              @regenerate="generateReports"
              @notify="({ text, color }) => showToast(text, color)"
            />
          </v-window-item>
        </v-window>
      </v-container>
    </v-main>

    <!-- Full-Resolution Figure Lightbox Dialog -->
    <v-dialog v-model="lightbox.show" max-width="1150px">
      <v-card border class="rounded-lg bg-surface">
        <v-card-title class="d-flex align-center justify-space-between py-3 px-4 border-b">
          <div>
            <div class="font-weight-bold text-subtitle-1">{{ getFigureMeta(lightbox.filename).title }}</div>
            <div class="text-caption text-medium-emphasis font-mono">{{ lightbox.filename }} (300 DPI Publication Ready)</div>
          </div>
          <div class="d-flex ga-2">
            <v-btn
              size="small"
              variant="tonal"
              color="primary"
              prepend-icon="mdi-download"
              :href="'/api/figures/' + lightbox.filename"
              :download="lightbox.filename"
            >
              Pobierz PNG
            </v-btn>
            <v-btn icon="mdi-close" variant="text" size="small" @click="lightbox.show = false"></v-btn>
          </div>
        </v-card-title>
        <v-card-text class="pa-4 bg-surface-variant">
          <v-img
            v-if="lightbox.filename"
            :src="'/api/figures/' + lightbox.filename + '?t=' + figuresCacheBuster"
            contain
            max-height="78vh"
          ></v-img>
        </v-card-text>
      </v-card>
    </v-dialog>

    <!-- Ollama Models Dialog -->
    <v-dialog v-model="modelDialog" max-width="720px">
      <v-card border elevation="0" class="rounded-lg bg-surface">
        <v-card-title class="d-flex align-center justify-space-between pa-4 border-b">
          <div class="d-flex align-center font-weight-bold">
            <v-icon icon="mdi-server-network" color="primary" class="mr-2"></v-icon>
            Zarządzanie Modelami Ollama (Lokalne LLM — RTX 5080)
          </div>
          <v-btn icon="mdi-close" variant="text" size="small" @click="modelDialog = false"></v-btn>
        </v-card-title>

        <v-card-text class="pa-4">
          <div class="text-subtitle-2 font-weight-bold mb-2">Pobierz nowy model do lokalnej Ollamy</div>
          <div class="text-caption text-medium-emphasis mb-3">
            Wpisz tag modelu z biblioteki ollama.com (np.
            <code class="px-1 py-0.5 rounded bg-surface-variant font-mono">phi4:latest</code>,
            <code class="px-1 py-0.5 rounded bg-surface-variant font-mono">deepseek-r1:14b</code>,
            <code class="px-1 py-0.5 rounded bg-surface-variant font-mono">qwen2.5-coder:14b</code>).
          </div>

          <v-row dense class="align-center mb-2">
            <v-col cols="12" sm="8">
              <v-text-field
                v-model="modelToPull"
                placeholder="np. phi4:latest lub mistral-nemo:12b"
                density="compact"
                variant="outlined"
                hide-details
                prepend-inner-icon="mdi-tag-outline"
                @keyup.enter="pullModel(modelToPull)"
              ></v-text-field>
            </v-col>
            <v-col cols="12" sm="4">
              <v-btn
                block
                color="primary"
                prepend-icon="mdi-download"
                :loading="pullingModel"
                :disabled="!modelToPull"
                @click="pullModel(modelToPull)"
              >
                Pobierz model
              </v-btn>
            </v-col>
          </v-row>

          <v-alert
            v-if="pullStatus"
            :type="pullStatus.type"
            density="compact"
            variant="tonal"
            class="mb-4 mt-2"
          >
            {{ pullStatus.message }}
          </v-alert>

          <v-divider class="my-4"></v-divider>

          <div class="d-flex align-center justify-space-between mb-3">
            <div class="text-subtitle-2 font-weight-bold">
              Rekomendowane modele dla architektury Roju (RTX 5080 16 GB)
            </div>
            <v-btn
              variant="text"
              size="small"
              icon="mdi-refresh"
              :loading="loadingOllamaModels"
              @click="fetchOllamaModels"
              title="Odśwież listę modeli"
            ></v-btn>
          </div>

          <v-list density="compact" lines="two" class="bg-surface-variant rounded-lg pa-1 mb-4">
            <v-list-item
              v-for="m in recommendedModels"
              :key="m.name"
              class="rounded mb-1"
            >
              <template #prepend>
                <v-icon
                  :icon="isModelInstalled(m.name) ? 'mdi-check-circle' : 'mdi-download-outline'"
                  :color="isModelInstalled(m.name) ? 'success' : 'medium-emphasis'"
                  class="mr-2"
                ></v-icon>
              </template>
              <v-list-item-title class="font-weight-bold font-mono text-body-2">
                {{ m.name }}
                <v-chip size="x-small" color="primary" variant="outlined" class="ml-2 font-sans font-weight-regular">
                  {{ m.size }}
                </v-chip>
              </v-list-item-title>
              <v-list-item-subtitle class="text-caption">
                {{ m.desc }} • <span class="text-medium-emphasis">Rola: {{ m.role }}</span>
              </v-list-item-subtitle>
              <template #append>
                <v-chip
                  v-if="isModelInstalled(m.name)"
                  size="small"
                  color="success"
                  variant="tonal"
                >
                  Zainstalowany
                </v-chip>
                <v-btn
                  v-else
                  size="small"
                  color="primary"
                  variant="tonal"
                  prepend-icon="mdi-download"
                  :loading="pullingModel && currentPullingName === m.name"
                  @click="pullModel(m.name)"
                >
                  Pobierz
                </v-btn>
              </template>
            </v-list-item>
          </v-list>

          <div class="text-subtitle-2 font-weight-bold mb-2">
            Zainstalowane modele w lokalnej Ollamie ({{ installedModels.length }})
          </div>
          <div class="d-flex flex-wrap ga-2">
            <v-chip
              v-for="name in installedModels"
              :key="name"
              size="small"
              color="accent"
              variant="tonal"
              class="font-mono"
            >
              <v-icon start icon="mdi-robot"></v-icon>
              {{ name }}
            </v-chip>
            <div v-if="installedModels.length === 0" class="text-caption text-medium-emphasis">
              Brak wykrytych modeli lub Ollama jest offline.
            </div>
          </div>
        </v-card-text>

        <v-card-actions class="pa-4 border-t justify-end">
          <v-btn variant="text" @click="modelDialog = false">Zamknij</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Global Snackbar -->
    <v-snackbar v-model="snackbar.show" :color="snackbar.color" timeout="3200" location="bottom right">
      {{ snackbar.text }}
    </v-snackbar>
  </v-app>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import axios from 'axios'
import SwarmGraphPanel from './components/SwarmGraphPanel.vue'
import TaskLabPanel from './components/TaskLabPanel.vue'
import ThesisDocsPanel from './components/ThesisDocsPanel.vue'

const savedTheme = typeof window !== 'undefined' ? localStorage.getItem('benchmark_theme') : null
const theme = ref(savedTheme === 'light' ? 'light' : 'dark')

const activeTab = ref('dashboard')
const selectedProvider = ref('ollama')
const providers = ['ollama', 'groq', 'openai', 'openrouter']

// Ollama Dialog State
const modelDialog = ref(false)
const modelToPull = ref('')
const pullingModel = ref(false)
const currentPullingName = ref('')
const pullStatus = ref(null)
const loadingOllamaModels = ref(false)
const installedModels = ref([])
const recommendedModels = ref([
  { name: 'phi4:latest', desc: 'Microsoft Phi-4 (14B) - Logika i wnioskowanie naukowe', role: 'Solver / Jury', size: '9.1 GB' },
  { name: 'deepseek-r1:14b', desc: 'DeepSeek-R1 (14B) - Rozumowanie łańcuchowe (CoT)', role: "Devil's Advocate", size: '9.0 GB' },
  { name: 'qwen2.5-coder:14b', desc: 'Qwen 2.5 Coder (14B) - Kod i debugowanie', role: 'Coder / QA Engineer', size: '9.0 GB' },
  { name: 'mistral-nemo:12b', desc: 'Mistral-NeMo (12B) - Wyszukiwanie i sędzia LLM', role: 'Archivist / Jury', size: '7.1 GB' },
  { name: 'qwen2.5:14b', desc: 'Qwen 2.5 (14B) - Moderacja dyskusji', role: 'Orchestrator / Critic', size: '9.0 GB' },
  { name: 'llama3.1:8b', desc: 'Meta Llama 3.1 (8B) - Synteza końcowa', role: 'Secretary', size: '4.7 GB' },
  { name: 'gemma2:9b', desc: 'Google Gemma 2 (9B) - Ekstrakcja faktów', role: 'Analyst', size: '5.4 GB' }
])

// Core App Data
const status = ref({
  benchmark_running: false,
  completed_count: 0,
  total_count: 35,
  current_step: '',
  progress_percent: 0,
  ollama_online: false,
  ollama_models: []
})

const stats = ref({})
const tasks = ref([])
const agentsList = ref([])
const ablationCatalog = ref({})
const figuresList = ref([])
const figuresCacheBuster = ref(Date.now())
const resultsList = ref([])
const graphAnalytics = ref({})
const cascadeSimulation = ref([])
const researchAudit = ref({})
const h2Summary = ref({})
const h3Summary = ref({})

const thesisChapterText = ref('')
const thesisChapterLatex = ref('')
const thesisMethodologyText = ref('')
const latexTablesList = ref([])

const liveLogs = ref([
  { time: new Date().toLocaleTimeString(), type: 'info', text: 'Platforma Badawcza v3.0 gotowa (Solo ReAct vs Multi-Agent Swarm • RTX 5080)' }
])

// Batch Execution Controls
const filterCategory = ref('Wszystkie kategorie')
const filterDifficulty = ref('Wszystkie trudności')
const batchBaselineMode = ref('solo')
const batchAblationVariant = ref('full_swarm')
const resumeCheckpoint = ref(true)
const dryRun = ref(false)

const batchBaselines = [
  { value: 'solo', title: 'Solo ReAct (Kanoniczny)' },
  { value: 'reflexion', title: 'Solo Reflexion (Samo-krytyka)' },
  { value: 'best_of_n', title: 'Solo Best-of-3 (Self-Consistency)' }
]

const ablationVariants = [
  { value: 'full_swarm', title: 'Pełny Rój (10 ról)' },
  { value: 'no_devil', title: "Bez Devil's Advocate" },
  { value: 'no_fact_checker', title: 'Bez Fact-Checkera i Security' },
  { value: 'no_coder_qa', title: 'Czysty Rozum (Bez Kodu)' },
  { value: 'minimal_triad', title: 'Minimalna Triada (3 Agentów)' }
]

// Task Lab & Agents Tab State
const selectedTaskId = ref('task_01_helium')
const singleTaskResult = ref(null)
const agentSearch = ref('')
const previewAblationKey = ref('full_swarm')

// Results Table Filters & Sorting
const tableSearch = ref('')
const tableCategoryFilter = ref('Wszystkie')
const tableDifficultyFilter = ref('Wszystkie')
const tableWinnerFilter = ref('all')
const sortKey = ref('task_id')
const sortAsc = ref(true)

const winnerFilterOptions = [
  { value: 'all', title: 'Wszystkie wyniki' },
  { value: 'swarm_win', title: 'Zwycięstwo Multi-Agent Swarm' },
  { value: 'tie', title: 'Remis (Solo == Swarm)' },
  { value: 'solo_win', title: 'Przewaga Solo ReAct' },
  { value: 'mock_only', title: 'Rekordy testowe (Mock)' }
]

const lightbox = ref({ show: false, filename: '' })

const startingBenchmark = ref(false)
const startingFullSuite = ref(false)
const runningSingleTask = ref(false)
const savingAgents = ref(false)
const generatingReports = ref(false)
const snackbar = ref({ show: false, text: '', color: 'success' })

let eventSource = null

const FIGURE_METADATA = {
  'dashboard_porownawczy.png': {
    title: '1. Dashboard Porównawczy (4-Panelowy)',
    subtitle: 'Zestawienie średniej punktacji, latencji inferencji vs narzędzi, kosztu USD oraz efektywności tokenowej.'
  },
  'trudnosc_skalowanie.png': {
    title: '2. Skalowanie Wg Poziomu Trudności (Weryfikacja H₁)',
    subtitle: 'Porównanie Solo ReAct i Multi-Agent Swarm dla zadań łatwych (easy), średnich (medium) oraz trudnych (hard).'
  },
  'ewolucja_tur.png': {
    title: '3. Dynamika Jakości i Samo-Korekta w Czasie Dyskusji',
    subtitle: 'Ewolucja wyniku punktowego w punktach kontrolnych: Solo ReAct → Tura 5 → Tura 10 → Synteza Finałowa.'
  },
  'kategorie_porownanie.png': {
    title: '4. Skuteczność Domenowa Wg Kategorii Zadań',
    subtitle: 'Rozkład wyników w podziale na algorytmikę, kryptografię, fizykę, OSINT, RAG oraz bezpieczeństwo aplikacji.'
  },
  'pareto_koszt_wynik.png': {
    title: '5. Granica Koszt-Efekt (Krzywa Pareto)',
    subtitle: 'Rozrzut kosztu tokenowego (USD) względem jakości merytorycznej dla wszystkich zadań i centroidów architektur.'
  },
  'radar_kompetencji.png': {
    title: '6. Wykres Radarowy Kompetencji Kognitywnych',
    subtitle: 'Wielowymiarowy profil przewagi zespołu wieloagentowego nad pojedynczym agentem w poszczególnych domenach.'
  },
  'macierz_przejsc_roju.png': {
    title: '7. Empiryczna Macierz Przejść Markowa G = (V, E)',
    subtitle: 'Mapa ciepła prawdopodobieństw przekazywania wątku P(v_{t+1} | v_t) pomiędzy wyspecjalizowanymi rolami roju.'
  },
  'rozklad_wynikow_i_kaskada.png': {
    title: '8. Rozkład Wyników i Symulacja Architektury Kaskadowej',
    subtitle: 'Porównanie rozrzutu międzyzadaniowego (Boxplot) oraz krzywej kompromisu hybrydowych routerów kaskadowych.'
  },
  'hipoteza_h2_baselines.png': {
    title: '9. Weryfikacja Hipotezy H₂: Solo ReAct vs Reflexion vs Best-of-3 vs Swarm',
    subtitle: 'Porównanie skuteczności roju wieloagentowego z zaawansowanymi baseline\'ami jednoagentowymi przy zwiększonym budżecie tokenów.'
  },
  'hipoteza_h3_ablacja.png': {
    title: '10. Weryfikacja Hipotezy H₃: Badanie Ablacyjne Ról Kognitywnych',
    subtitle: 'Wpływ systematycznego wyłączania ról weryfikacyjnych i programistycznych na średni wynik i halucynacje.'
  }
}

function getFigureMeta(filename) {
  return FIGURE_METADATA[filename] || {
    title: filename,
    subtitle: 'Wykres publikacyjny wygenerowany w rozdzielczości 300 DPI.'
  }
}

function showToast(text, color = 'success') {
  snackbar.value = { show: true, text, color }
}

function toggleTheme() {
  theme.value = theme.value === 'dark' ? 'light' : 'dark'
  try {
    localStorage.setItem('benchmark_theme', theme.value)
  } catch (e) {}
}

function isModelInstalled(name) {
  const norm = (n) => (n.includes(':') ? n : `${n}:latest`)
  return installedModels.value.some(m => norm(m) === norm(name) || m.startsWith(name))
}

const modelSuggestions = computed(() => {
  const set = new Set([
    ...installedModels.value,
    ...recommendedModels.value.map(m => m.name)
  ])
  return Array.from(set)
})

const categories = computed(() => {
  return [...new Set(tasks.value.map(t => t.category).filter(Boolean))].sort()
})

const matchingTasksCount = computed(() => {
  return tasks.value.filter(t => {
    if (filterCategory.value !== 'Wszystkie kategorie' && t.category !== filterCategory.value) return false
    if (filterDifficulty.value !== 'Wszystkie trudności' && t.difficulty !== filterDifficulty.value) return false
    if (resumeCheckpoint.value && !dryRun.value && batchAblationVariant.value === 'full_swarm' && t.completed) return false
    return true
  }).length
})

const filteredAgentsList = computed(() => {
  if (!agentSearch.value) return agentsList.value
  const q = agentSearch.value.toLowerCase()
  return agentsList.value.filter(a =>
    a.id?.toLowerCase().includes(q) ||
    a.role?.toLowerCase().includes(q) ||
    a.model?.toLowerCase().includes(q)
  )
})

function isAgentExcludedInPreview(agentId) {
  const variant = ablationCatalog.value?.[previewAblationKey.value]
  if (!variant || !Array.isArray(variant.excluded_roles)) return false
  return variant.excluded_roles.includes(agentId)
}

function setSort(key) {
  if (sortKey.value === key) {
    sortAsc.value = !sortAsc.value
  } else {
    sortKey.value = key
    sortAsc.value = key === 'task_id'
  }
}

const filteredTableResults = computed(() => {
  const q = (tableSearch.value || '').toLowerCase()
  const filtered = resultsList.value.filter(r => {
    if (q && !(r.task_id?.toLowerCase().includes(q) || r.category?.toLowerCase().includes(q))) return false
    if (tableCategoryFilter.value !== 'Wszystkie' && r.category !== tableCategoryFilter.value) return false
    if (tableDifficultyFilter.value !== 'Wszystkie' && r.difficulty !== tableDifficultyFilter.value) return false
    if (tableWinnerFilter.value === 'swarm_win' && !(r.score_multi_final > r.score_solo)) return false
    if (tableWinnerFilter.value === 'tie' && !(r.score_multi_final === r.score_solo)) return false
    if (tableWinnerFilter.value === 'solo_win' && !(r.score_solo > r.score_multi_final)) return false
    if (tableWinnerFilter.value === 'mock_only' && !r.jury_reason?.includes('[Mock Jury]')) return false
    return true
  })

  return [...filtered].sort((a, b) => {
    const va = a[sortKey.value] ?? ''
    const vb = b[sortKey.value] ?? ''
    if (typeof va === 'number' && typeof vb === 'number') {
      return sortAsc.value ? va - vb : vb - va
    }
    return sortAsc.value
      ? String(va).localeCompare(String(vb))
      : String(vb).localeCompare(String(va))
  })
})

function getDifficultyColor(diff) {
  if (diff === 'easy') return 'success'
  if (diff === 'medium') return 'warning'
  if (diff === 'hard') return 'error'
  return 'default'
}

function getLogColor(type) {
  if (type === 'error') return 'error'
  if (type === 'stopped') return 'warning'
  if (type === 'task_start' || type === 'task') return 'primary'
  if (type === 'task_completed' || type === 'completed') return 'success'
  if (type === 'turn') return 'accent'
  return 'info'
}

function getAgentIcon(role) {
  const r = String(role || '').toLowerCase()
  if (r.includes('orchestrator') || r.includes('manager')) return 'mdi-brain'
  if (r.includes('analyst')) return 'mdi-magnify'
  if (r.includes('archivist')) return 'mdi-database'
  if (r.includes('coder') || r.includes('developer')) return 'mdi-code-braces'
  if (r.includes('qa') || r.includes('debugger')) return 'mdi-bug-check'
  if (r.includes('security')) return 'mdi-shield-check'
  if (r.includes('fact')) return 'mdi-scale-balance'
  if (r.includes('solver') || r.includes('logician')) return 'mdi-lightbulb-on'
  if (r.includes('devil')) return 'mdi-emoticon-devil'
  if (r.includes('critic') || r.includes('reviewer')) return 'mdi-check-decagram'
  if (r.includes('secretary')) return 'mdi-text-box-check'
  return 'mdi-account'
}

function getAgentColor(role) {
  const r = String(role || '').toLowerCase()
  if (r.includes('coder') || r.includes('developer') || r.includes('qa')) return 'success'
  if (r.includes('devil')) return 'error'
  if (r.includes('solver') || r.includes('logician') || r.includes('critic')) return 'warning'
  if (r.includes('security') || r.includes('fact')) return 'accent'
  return 'primary'
}

async function fetchOllamaModels() {
  loadingOllamaModels.value = true
  try {
    const res = await axios.get('/api/ollama/models')
    if (res.data) {
      installedModels.value = res.data.installed || []
      if (res.data.recommended?.length) {
        recommendedModels.value = res.data.recommended
      }
    }
  } catch (err) {
    console.error('Błąd pobierania modeli Ollama:', err)
  } finally {
    loadingOllamaModels.value = false
  }
}

function openModelDialog() {
  modelDialog.value = true
  pullStatus.value = null
  fetchOllamaModels()
}

function openLightbox(figName) {
  lightbox.value = { show: true, filename: figName }
}

function inspectTaskInLab(taskId) {
  selectedTaskId.value = taskId
  activeTab.value = 'lab'
}

async function pullModel(name) {
  if (!name) return
  pullingModel.value = true
  currentPullingName.value = name
  pullStatus.value = {
    type: 'info',
    message: `Rozpoczęto pobieranie modelu '${name}' do lokalnej Ollamy. To może potrwać kilka minut...`
  }
  try {
    const res = await axios.post('/api/ollama/pull', { model: name })
    pullStatus.value = {
      type: 'success',
      message: res.data.message || `Model '${name}' został pomyślnie pobrany!`
    }
    showToast(`Pobrano model ${name}!`, 'success')
    await fetchOllamaModels()
    await fetchData()
  } catch (err) {
    pullStatus.value = {
      type: 'error',
      message: err.response?.data?.detail || `Błąd podczas pobierania modelu '${name}'`
    }
    showToast(`Błąd pobierania ${name}`, 'error')
  } finally {
    pullingModel.value = false
    currentPullingName.value = ''
  }
}

async function fetchData() {
  try {
    const [
      statusRes,
      tasksRes,
      agentsRes,
      resultsRes,
      figuresRes,
      chapterRes,
      ablationRes,
      graphRes,
      insightsRes,
      chapterTexRes,
      tablesTexRes,
      methRes,
      h2h3Res
    ] = await Promise.all([
      axios.get('/api/status'),
      axios.get('/api/tasks'),
      axios.get('/api/agents'),
      axios.get('/api/results'),
      axios.get('/api/figures'),
      axios.get('/api/reports/chapter'),
      axios.get('/api/ablation/variants'),
      axios.get('/api/analytics/graph'),
      axios.get('/api/analytics/insights'),
      axios.get('/api/reports/chapter-latex'),
      axios.get('/api/reports/latex-tables'),
      axios.get('/api/reports/thesis-methodology'),
      axios.get('/api/experiments/h2-h3')
    ])

    status.value = statusRes.data
    tasks.value = tasksRes.data
    agentsList.value = agentsRes.data
    resultsList.value = resultsRes.data.records || []
    stats.value = resultsRes.data.statistics || {}
    figuresList.value = figuresRes.data || []
    figuresCacheBuster.value = Date.now()
    thesisChapterText.value = chapterRes.data.content || ''
    ablationCatalog.value = ablationRes.data || {}
    graphAnalytics.value = graphRes.data || {}
    cascadeSimulation.value = insightsRes.data?.cascade_simulation || []
    researchAudit.value = insightsRes.data?.audit || {}
    thesisChapterLatex.value = chapterTexRes.data?.content || ''
    latexTablesList.value = tablesTexRes.data || []
    thesisMethodologyText.value = methRes.data?.content || ''
    h2Summary.value = h2h3Res.data?.h2_baselines || {}
    h3Summary.value = h2h3Res.data?.h3_ablation || {}

    await fetchOllamaModels()
    if (!singleTaskResult.value && selectedTaskId.value) {
      await loadTaskResult(selectedTaskId.value)
    }
  } catch (err) {
    console.error('Błąd pobierania danych:', err)
  }
}

async function loadTaskResult(taskId) {
  try {
    const res = await axios.get(`/api/interactive/task/${taskId}`)
    if (res.data) {
      singleTaskResult.value = res.data
    }
  } catch (err) {}
}

watch(selectedTaskId, (newVal) => {
  if (newVal) {
    loadTaskResult(newVal)
  }
})

function initSSE() {
  if (eventSource) eventSource.close()
  eventSource = new EventSource('/api/benchmark/stream')
  eventSource.onmessage = (e) => {
    try {
      const msg = JSON.parse(e.data)
      const now = new Date().toLocaleTimeString()
      if (msg.type === 'init' || msg.type === 'status') {
        status.value.benchmark_running = msg.data.running
        status.value.current_step = msg.data.step
        if (msg.data.percent != null) status.value.progress_percent = msg.data.percent
      } else if (msg.type === 'task_start') {
        status.value.current_task = msg.data.task_id
        status.value.progress_percent = msg.data.percent || 0
        liveLogs.value.unshift({
          time: now,
          type: 'task_start',
          text: `Rozpoczęto zadanie [${msg.data.index}/${msg.data.total}]: ${msg.data.task_id} (${msg.data.category})`
        })
      } else if (msg.type === 'step') {
        status.value.current_step = msg.data.step
      } else if (msg.type === 'turn') {
        liveLogs.value.unshift({
          time: now,
          type: 'turn',
          text: `[${msg.data.task_id}] Tura ${msg.data.turn}: głos zabrał ${msg.data.role}`
        })
      } else if (msg.type === 'task_completed') {
        status.value.progress_percent = msg.data.percent || status.value.progress_percent
        liveLogs.value.unshift({
          time: now,
          type: 'task_completed',
          text: `Ukończono ${msg.data.task_id} | Solo: ${msg.data.score_solo} pkt vs Swarm: ${msg.data.score_multi} pkt`
        })
        fetchData()
      } else if (msg.type === 'completed') {
        status.value.benchmark_running = false
        status.value.progress_percent = 100
        liveLogs.value.unshift({ time: now, type: 'completed', text: 'Zakończono pełną serię badania!' })
        fetchData()
      } else if (msg.type === 'stopped') {
        status.value.benchmark_running = false
        liveLogs.value.unshift({ time: now, type: 'stopped', text: msg.data.message || 'Zatrzymano badanie.' })
        fetchData()
      } else if (msg.type === 'error') {
        liveLogs.value.unshift({ time: now, type: 'error', text: `Błąd: ${msg.data.error}` })
      }
      if (liveLogs.value.length > 150) {
        liveLogs.value = liveLogs.value.slice(0, 150)
      }
    } catch (err) {}
  }
}

async function startBenchmark(explicitTasks = null, forceNoResume = false) {
  startingBenchmark.value = true
  try {
    const cat = filterCategory.value !== 'Wszystkie kategorie' ? filterCategory.value : null
    const diff = filterDifficulty.value !== 'Wszystkie trudności' ? filterDifficulty.value : null
    await axios.post('/api/benchmark/start', {
      provider: selectedProvider.value,
      category: explicitTasks ? null : cat,
      difficulty: explicitTasks ? null : diff,
      tasks: explicitTasks,
      resume: forceNoResume ? false : resumeCheckpoint.value,
      dry_run: dryRun.value,
      baseline_mode: batchBaselineMode.value,
      ablation_variant: batchAblationVariant.value
    })
    showToast('Uruchomiono badanie w tle!', 'primary')
    activeTab.value = 'dashboard'
    fetchData()
  } catch (err) {
    showToast(err.response?.data?.detail || 'Błąd startu badania', 'error')
  } finally {
    startingBenchmark.value = false
  }
}

function rerunSpecificTasks(taskIds) {
  if (!Array.isArray(taskIds) || !taskIds.length) return
  dryRun.value = false
  startBenchmark(taskIds, true)
}

async function startH2Study(opts = {}) {
  try {
    await axios.post('/api/experiments/h2/start', {
      provider: selectedProvider.value,
      use_subset_10: Boolean(opts.use_subset_10),
      resume: resumeCheckpoint.value,
      dry_run: dryRun.value
    })
    showToast('Uruchomiono szybki potok Hipotezy H₂ (Reflexion + Best-of-3)!', 'primary')
    activeTab.value = 'dashboard'
    fetchData()
  } catch (err) {
    showToast(err.response?.data?.detail || 'Błąd uruchamiania potoku H₂', 'error')
  }
}

async function startH3Study(opts = {}) {
  try {
    await axios.post('/api/experiments/h3/start', {
      provider: selectedProvider.value,
      use_subset_10: opts.use_subset_10 !== false,
      resume: resumeCheckpoint.value,
      dry_run: dryRun.value
    })
    showToast('Uruchomiono potok Badania Ablacyjnego Hipotezy H₃!', 'warning')
    activeTab.value = 'dashboard'
    fetchData()
  } catch (err) {
    showToast(err.response?.data?.detail || 'Błąd uruchamiania ablacji H₃', 'error')
  }
}

async function startFullMasterSuite() {
  startingFullSuite.value = true
  try {
    await axios.post('/api/experiments/run-all', {
      provider: selectedProvider.value,
      resume: resumeCheckpoint.value,
      dry_run: dryRun.value,
      h2_subset_10: false,
      h3_subset_10: true
    })
    showToast('Uruchomiono Pełny Pakiet Magisterski (H₁ + H₂ + H₃ + Raporty Overleaf)!', 'success')
    fetchData()
  } catch (err) {
    showToast(err.response?.data?.detail || 'Błąd uruchamiania pełnego pakietu', 'error')
  } finally {
    startingFullSuite.value = false
  }
}

async function stopBenchmark() {
  try {
    await axios.post('/api/benchmark/stop')
    showToast('Wysłano sygnał bezpiecznego zatrzymania', 'warning')
    fetchData()
  } catch (err) {
    showToast('Błąd zatrzymywania', 'error')
  }
}

async function runSingleTask(payload) {
  runningSingleTask.value = true
  try {
    const res = await axios.post('/api/interactive/run-task', {
      task_id: payload.task_id,
      provider: selectedProvider.value,
      mode: payload.mode,
      ablation_variant: payload.ablation_variant
    })
    singleTaskResult.value = res.data
    showToast(`Ukończono eksperyment dla ${payload.task_id}!`, 'success')
    fetchData()
  } catch (err) {
    showToast(err.response?.data?.detail || 'Błąd wykonywania zadania', 'error')
  } finally {
    runningSingleTask.value = false
  }
}

async function runCustomSandboxQuery(payload) {
  runningSingleTask.value = true
  try {
    const res = await axios.post('/api/interactive/custom-query', {
      query: payload.query,
      expected_answer: payload.expected_answer,
      provider: selectedProvider.value,
      mode: payload.mode,
      ablation_variant: payload.ablation_variant
    })
    singleTaskResult.value = res.data
    showToast('Ukończono eksperyment dla własnego problemu na żywo!', 'success')
  } catch (err) {
    showToast(err.response?.data?.detail || 'Błąd wykonywania zapytania', 'error')
  } finally {
    runningSingleTask.value = false
  }
}

async function saveAgentsConfig() {
  savingAgents.value = true
  try {
    await axios.put('/api/agents', agentsList.value)
    showToast('Zapisano pomyślnie konfigurację agentów!', 'success')
  } catch (err) {
    showToast('Błąd zapisu agentów', 'error')
  } finally {
    savingAgents.value = false
  }
}

async function generateReports() {
  generatingReports.value = true
  try {
    await axios.post('/api/reports/generate')
    showToast('Zaktualizowano Rozdział 5, 8 tabel LaTeX, Excel oraz 8 wykresów 300 DPI!', 'success')
    await fetchData()
  } catch (err) {
    showToast(err.response?.data?.detail || 'Błąd generowania raportów', 'error')
  } finally {
    generatingReports.value = false
  }
}

onMounted(() => {
  fetchData()
  initSSE()
})

onUnmounted(() => {
  if (eventSource) eventSource.close()
})
</script>

<style>
.v-application {
  font-family: 'Inter', system-ui, -apple-system, sans-serif;
  color: rgb(var(--v-theme-on-surface)) !important;
}

.bg-surface-variant {
  color: rgb(var(--v-theme-on-surface-variant)) !important;
}

.bg-surface {
  color: rgb(var(--v-theme-on-surface)) !important;
}

pre, code, .font-mono {
  font-family: 'JetBrains Mono', monospace;
  color: inherit !important;
}

.debate-container {
  scrollbar-width: thin;
}

.whitespace-pre-wrap {
  white-space: pre-wrap;
  word-break: break-word;
}

.cursor-pointer {
  cursor: pointer;
}

.figure-container {
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background-color: rgba(255, 255, 255, 0.04);
}
</style>
