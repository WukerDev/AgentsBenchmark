<template>
  <div>
    <!-- Control Header: Switch between 35-Task Corpus & Live Thesis Defense Custom Prompt Sandbox -->
    <v-card border elevation="0" class="pa-5 rounded-lg mb-4">
      <div class="d-flex flex-wrap align-center justify-space-between mb-4 ga-2">
        <div>
          <div class="text-h6 font-weight-bold d-flex align-center">
            <v-icon icon="mdi-flask-outline" color="primary" class="mr-2"></v-icon>
            Laboratorium Eksperymentalne &amp; Inspektor Debaty Roju
          </div>
          <div class="text-caption text-medium-emphasis">
            Analizuj przebieg debaty z korpusu 35 zadań lub przetestuj własny problem na żywo podczas obrony pracy magisterskiej
          </div>
        </div>

        <v-btn-toggle v-model="labSourceMode" mandatory density="compact" color="primary" variant="outlined">
          <v-btn value="corpus" prepend-icon="mdi-database-search-outline">
            Korpus Badawczy (35 Zadań)
          </v-btn>
          <v-btn value="custom" prepend-icon="mdi-lightning-bolt-outline">
            Własny Problem na Żywo (Sandbox Obrony)
          </v-btn>
        </v-btn-toggle>
      </div>

      <!-- Mode A: Preset Research Corpus Task Selection -->
      <div v-if="labSourceMode === 'corpus'">
        <v-row align="center" dense>
          <v-col cols="12" md="5">
            <v-autocomplete
              :model-value="selectedTaskId"
              @update:model-value="$emit('update:selectedTaskId', $event)"
              :items="tasks"
              item-title="id"
              item-value="id"
              label="Wybierz lub wyszukaj zadanie badawcze"
              variant="outlined"
              density="comfortable"
              hide-details
              prepend-inner-icon="mdi-magnify"
            >
              <template #item="{ props, item }">
                <v-list-item v-bind="props" :title="item.raw.id">
                  <template #subtitle>
                    {{ item.raw.category }} • Trudność: {{ item.raw.difficulty }} • Narzędzie: {{ item.raw.required_tool }}
                  </template>
                  <template #append>
                    <v-chip v-if="item.raw.is_mock" size="x-small" color="warning" class="mr-1">Mock</v-chip>
                    <v-chip v-else-if="item.raw.completed" size="x-small" color="success">
                      {{ item.raw.score_multi_final }} pkt
                    </v-chip>
                  </template>
                </v-list-item>
              </template>
            </v-autocomplete>
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <v-select
              v-model="experimentMode"
              :items="experimentModes"
              item-title="title"
              item-value="value"
              label="Tryb Porównawczy"
              density="comfortable"
              variant="outlined"
              hide-details
            ></v-select>
          </v-col>

          <v-col v-if="experimentMode === 'ablation'" cols="12" sm="6" md="2">
            <v-select
              v-model="ablationVariant"
              :items="ablationVariants"
              item-title="title"
              item-value="value"
              label="Wariant Ablacji"
              density="comfortable"
              variant="outlined"
              hide-details
            ></v-select>
          </v-col>

          <v-col cols="12" :md="experimentMode === 'ablation' ? 2 : 4" class="d-flex justify-end">
            <v-btn
              color="primary"
              size="large"
              prepend-icon="mdi-play"
              :loading="runningTask"
              @click="triggerCorpusRun"
            >
              Uruchom Eksperyment
            </v-btn>
          </v-col>
        </v-row>

        <!-- Selected Task Details Box -->
        <div v-if="currentTaskDetails" class="mt-4 pt-4 border-t">
          <v-row dense>
            <v-col cols="12" md="8">
              <div class="d-flex align-center justify-space-between mb-1">
                <span class="text-caption text-medium-emphasis text-uppercase font-weight-bold">
                  Treść Problemu Badawczego:
                </span>
                <div class="d-flex ga-1">
                  <v-chip size="x-small" variant="tonal" color="primary">{{ currentTaskDetails.category }}</v-chip>
                  <v-chip size="x-small" :color="getDifficultyColor(currentTaskDetails.difficulty)">
                    {{ currentTaskDetails.difficulty }}
                  </v-chip>
                  <v-chip size="x-small" variant="outlined">tool: {{ currentTaskDetails.required_tool }}</v-chip>
                </div>
              </div>
              <div class="text-body-2 mt-1 font-weight-medium pa-3 rounded bg-surface-variant">
                {{ currentTaskDetails.query }}
              </div>
            </v-col>
            <v-col cols="12" md="4">
              <div class="text-caption text-medium-emphasis text-uppercase font-weight-bold mb-1">
                Wzorzec Obiektywny (Ground Truth):
              </div>
              <div class="text-body-2 mt-1 pa-3 rounded bg-surface-variant text-secondary">
                {{ currentTaskDetails.expected_answer }}
              </div>
            </v-col>
          </v-row>
        </div>
      </div>

      <!-- Mode B: Custom Live Defense Query Sandbox -->
      <div v-else>
        <v-row dense>
          <v-col cols="12" md="8">
            <v-textarea
              v-model="customQuery"
              label="Wpisz dowolne zadanie logiczne, algorytmiczne, kryptograficzne lub fizyczne"
              placeholder="Np. Napisz symulację w Pythonie sprawdzającą prawdopodobieństwo kolizji urodzin (Birthday Paradox) w grupie 23 osób i wyjaśnij wynik..."
              variant="outlined"
              rows="3"
              hide-details
            ></v-textarea>
          </v-col>
          <v-col cols="12" md="4">
            <v-textarea
              v-model="customExpected"
              label="Opcjonalny wzorzec odpowiedzi dla Jury (Ground Truth)"
              placeholder="Np. Prawdopodobieństwo wynosi ok. 50.73% (> 50%)."
              variant="outlined"
              rows="3"
              hide-details
            ></v-textarea>
          </v-col>
        </v-row>
        <v-row align="center" dense class="mt-3">
          <v-col cols="12" sm="4">
            <v-select
              v-model="experimentMode"
              :items="experimentModes"
              item-title="title"
              item-value="value"
              label="Baseline / Tryb Badawczy"
              density="compact"
              variant="outlined"
              hide-details
            ></v-select>
          </v-col>
          <v-col cols="12" sm="4">
            <v-select
              v-model="ablationVariant"
              :items="ablationVariants"
              item-title="title"
              item-value="value"
              label="Konfiguracja Roju (Ablacja)"
              density="compact"
              variant="outlined"
              hide-details
            ></v-select>
          </v-col>
          <v-col cols="12" sm="4" class="d-flex justify-end">
            <v-btn
              color="secondary"
              size="large"
              prepend-icon="mdi-rocket-launch-outline"
              :loading="runningTask"
              :disabled="!customQuery.trim()"
              @click="triggerCustomRun"
            >
              Rozwiąż na Żywo (Solo vs Swarm)
            </v-btn>
          </v-col>
        </v-row>
      </div>
    </v-card>

    <!-- Experiment Result Inspection -->
    <div v-if="taskResult">
      <!-- Turn Evolution & Telemetry Strip -->
      <v-card border elevation="0" class="pa-4 mb-4 rounded-lg bg-surface">
        <div class="d-flex flex-wrap align-center justify-space-between ga-3">
          <!-- Score Progression Stepper -->
          <div class="d-flex flex-wrap align-center ga-2">
            <span class="text-caption font-weight-bold text-uppercase text-medium-emphasis mr-1">
              Progres Jakości:
            </span>
            <v-chip size="small" color="primary" variant="tonal" class="font-weight-bold">
              Solo: {{ taskResult.solo?.score ?? 0 }} pkt
            </v-chip>
            <v-icon icon="mdi-arrow-right" size="16" class="text-disabled"></v-icon>
            <v-chip size="small" variant="outlined">
              Tura 5: {{ taskResult.multi?.score_5 ?? '—' }} pkt
            </v-chip>
            <v-icon icon="mdi-arrow-right" size="16" class="text-disabled"></v-icon>
            <v-chip size="small" variant="outlined">
              Tura 10: {{ taskResult.multi?.score_10 ?? '—' }} pkt
            </v-chip>
            <v-icon icon="mdi-arrow-right" size="16" class="text-disabled"></v-icon>
            <v-chip size="small" color="secondary" variant="elevated" class="font-weight-bold">
              Finał Roju: {{ taskResult.multi?.score_final ?? 0 }} pkt
            </v-chip>
          </div>

          <!-- Diagnostics & Hardware Telemetry -->
          <div class="d-flex flex-wrap align-center ga-2">
            <v-chip
              v-if="taskResult.failure_taxonomy"
              size="small"
              :color="taskResult.failure_taxonomy.includes('Sukces') ? 'success' : 'warning'"
              variant="tonal"
            >
              {{ taskResult.failure_taxonomy }}
            </v-chip>
            <v-chip
              v-if="taskResult.telemetry?.peak_vram_mb"
              size="small"
              color="accent"
              variant="outlined"
              prepend-icon="mdi-memory"
            >
              VRAM: {{ taskResult.telemetry.peak_vram_mb }} MB
            </v-chip>
            <v-chip
              v-if="taskResult.telemetry?.tokens_per_second"
              size="small"
              color="info"
              variant="outlined"
              prepend-icon="mdi-speedometer"
            >
              {{ taskResult.telemetry.tokens_per_second }} tok/s
            </v-chip>
          </div>
        </div>

        <!-- Clickable Agent Trajectory Chain -->
        <div v-if="trajectorySteps.length" class="mt-3 pt-3 border-t d-flex flex-wrap align-center ga-1">
          <span class="text-caption text-medium-emphasis font-weight-bold mr-2">
            Ścieżka Grafu ({{ trajectorySteps.length }} tur):
          </span>
          <template v-for="(stepRole, sIdx) in trajectorySteps" :key="sIdx">
            <v-chip
              size="x-small"
              :color="roleFilter === stepRole ? 'primary' : getAgentColor(stepRole)"
              :variant="roleFilter === stepRole ? 'elevated' : 'tonal'"
              class="font-mono cursor-pointer"
              @click="toggleRoleFilter(stepRole)"
            >
              {{ sIdx + 1 }}. {{ stepRole }}
            </v-chip>
            <v-icon v-if="sIdx < trajectorySteps.length - 1" icon="mdi-chevron-right" size="14" class="text-disabled"></v-icon>
          </template>
          <v-btn
            v-if="roleFilter"
            size="x-small"
            variant="text"
            color="warning"
            class="ml-2"
            @click="roleFilter = null"
          >
            Pokaż wszystkie tury
          </v-btn>
        </div>
      </v-card>

      <!-- Optional Baseline Internal Trajectory Accordion (Reflexion / Best-of-N) -->
      <v-expansion-panels v-if="taskResult.baseline_info" variant="accordion" class="mb-4">
        <v-expansion-panel>
          <v-expansion-panel-title class="font-weight-bold text-body-2">
            <v-icon icon="mdi-layers-triple-outline" color="primary" class="mr-2"></v-icon>
            Szczegóły Wewnętrzne Zaawansowanego Baseline'u:
            {{ taskResult.baseline_info.type === 'reflexion' ? 'Solo Reflexion (Szkic → Samo-krytyka → Korekta)' : `Solo Best-of-${taskResult.baseline_info.n_samples} (Self-Consistency)` }}
          </v-expansion-panel-title>
          <v-expansion-panel-text>
            <div v-if="taskResult.baseline_info.type === 'reflexion'">
              <div class="text-caption font-weight-bold text-uppercase mb-1">1. Pierwotny Szkic (Draft):</div>
              <div class="pa-3 rounded bg-surface-variant font-mono text-caption whitespace-pre-wrap mb-3">
                {{ taskResult.baseline_info.initial_draft }}
              </div>
              <div class="text-caption font-weight-bold text-uppercase mb-1 text-warning">2. Wewnętrzna Samo-Krytyka (Self-Critique):</div>
              <div class="pa-3 rounded bg-surface-variant font-mono text-caption whitespace-pre-wrap">
                {{ taskResult.baseline_info.critique }}
              </div>
            </div>
            <div v-else-if="taskResult.baseline_info.candidates?.length">
              <div
                v-for="cand in taskResult.baseline_info.candidates"
                :key="cand.index"
                class="mb-2 pa-3 rounded bg-surface-variant"
              >
                <div class="text-caption font-weight-bold mb-1">
                  Trajektoria Kandydująca #{{ cand.index }} (T = 0.7, {{ cand.tokens }} tokenów):
                </div>
                <div class="font-mono text-caption whitespace-pre-wrap">{{ cand.answer }}</div>
              </div>
            </div>
          </v-expansion-panel-text>
        </v-expansion-panel>
      </v-expansion-panels>

      <!-- Side-by-Side Solo vs Multi-Agent Swarm Comparison -->
      <v-row class="mb-4">
        <!-- Solo Agent Card -->
        <v-col cols="12" md="5">
          <v-card border elevation="0" class="h-100 rounded-lg d-flex flex-column">
            <v-card-title class="d-flex align-center border-b py-3 px-4 bg-surface-variant">
              <v-icon icon="mdi-account-outline" class="mr-2 text-primary"></v-icon>
              <span class="text-subtitle-1 font-weight-bold">
                {{ taskResult.mode === 'reflexion' ? 'Solo Reflexion' : (taskResult.mode === 'best_of_n' ? 'Solo Best-of-3' : 'Solo Agent (ReAct)') }}
              </span>
              <v-spacer></v-spacer>
              <v-chip color="primary" size="small" class="font-weight-bold">
                Jury: {{ taskResult.solo?.score }} / 100
              </v-chip>
            </v-card-title>
            <v-card-text class="pa-4 flex-grow-1">
              <div class="d-flex flex-wrap ga-3 text-caption text-medium-emphasis mb-3">
                <span>⏱️ Czas: <strong>{{ taskResult.solo?.time }}s</strong></span>
                <span>🔤 Tokeny: <strong>{{ taskResult.solo?.tokens }}</strong></span>
                <span v-if="taskResult.solo?.gt_score != null">
                  🎯 Ground Truth: <strong>{{ taskResult.solo.gt_score }}/100</strong>
                </span>
              </div>
              <div
                class="font-mono text-body-2 whitespace-pre-wrap pa-3 rounded bg-surface-variant overflow-y-auto"
                style="max-height: 500px;"
              >
                {{ taskResult.solo?.final_answer }}
              </div>
            </v-card-text>
          </v-card>
        </v-col>

        <!-- Multi-Agent Swarm Debate Timeline -->
        <v-col cols="12" md="7">
          <v-card border elevation="0" class="h-100 rounded-lg d-flex flex-column">
            <v-card-title class="d-flex align-center border-b py-3 px-4 bg-surface-variant">
              <v-icon icon="mdi-account-group-outline" class="mr-2 text-secondary"></v-icon>
              <span class="text-subtitle-1 font-weight-bold">Multi-Agent Swarm (Debata Kognitywna)</span>
              <v-spacer></v-spacer>
              <v-chip color="secondary" size="small" class="font-weight-bold">
                Jury: {{ taskResult.multi?.score_final }} / 100
              </v-chip>
            </v-card-title>
            <v-card-text class="pa-4 flex-grow-1">
              <div class="d-flex flex-wrap ga-3 text-caption text-medium-emphasis mb-3">
                <span>⏱️ Czas: <strong>{{ taskResult.multi?.time }}s</strong></span>
                <span>🔤 Tokeny: <strong>{{ taskResult.multi?.tokens }}</strong></span>
                <span>🔄 Tury: <strong>{{ trajectorySteps.length || taskResult.multi?.turns?.length || 0 }}</strong></span>
                <span v-if="taskResult.multi?.gt_score != null">
                  🎯 Ground Truth: <strong>{{ taskResult.multi.gt_score }}/100</strong>
                </span>
              </div>

              <div class="debate-container overflow-y-auto pr-1" style="max-height: 500px;">
                <div
                  v-for="(turn, tIdx) in displayedTurns"
                  :key="tIdx"
                  class="mb-3 pa-3 rounded-lg border bg-surface"
                >
                  <div class="d-flex align-center justify-space-between mb-2">
                    <div class="d-flex align-center">
                      <v-icon :icon="getAgentIcon(turn.role)" :color="getAgentColor(turn.role)" class="mr-2" size="20"></v-icon>
                      <span class="font-weight-bold text-caption" :class="'text-' + getAgentColor(turn.role)">
                        Tura {{ turn.turn }}: {{ turn.role }}
                      </span>
                    </div>
                    <v-chip v-if="turn.turn === 5 || turn.turn === 10" size="x-small" color="info" variant="outlined">
                      Snapshot T{{ turn.turn }}
                    </v-chip>
                  </div>
                  <div class="text-body-2 whitespace-pre-wrap ml-1">
                    {{ turn.text }}
                  </div>
                  <div
                    v-if="turn.tool_output"
                    class="mt-2 pa-2 rounded bg-surface-variant text-caption font-mono border"
                  >
                    <div class="font-weight-bold text-warning mb-1">🛠️ Wynik Egzekucji Narzędzia / Sandboksu Python:</div>
                    <pre class="whitespace-pre-wrap ma-0">{{ turn.tool_output }}</pre>
                  </div>
                </div>

                <div v-if="displayedTurns.length === 0" class="text-center pa-6 text-disabled text-body-2">
                  Brak zapisanych tur debaty dla wybranego filtra.
                </div>
              </div>
            </v-card-text>
          </v-card>
        </v-col>
      </v-row>

      <!-- 3-Model LLM Jury Verdict Card -->
      <v-card border elevation="0" class="rounded-lg pa-4 bg-surface-variant">
        <div class="d-flex flex-wrap align-center justify-space-between mb-2 ga-2">
          <div class="d-flex align-center">
            <v-icon icon="mdi-gavel" color="warning" class="mr-2" size="24"></v-icon>
            <span class="text-subtitle-1 font-weight-bold">
              Werdykt Panelu Sędziowskiego (3-Model LLM Jury: Phi-4 • Qwen 2.5 • Mistral-NeMo)
            </span>
          </div>
          <v-chip v-if="taskResult.jury?.std_dev != null" size="small" color="warning" variant="tonal" class="font-mono">
            Rozrzut ocen σ = {{ taskResult.jury.std_dev }} pkt
          </v-chip>
        </div>

        <!-- Per-Judge Breakdown Cards if available -->
        <v-row v-if="parsedJudgeVerdicts.length > 1" dense class="mt-2">
          <v-col
            v-for="(jv, jIdx) in parsedJudgeVerdicts"
            :key="jIdx"
            cols="12"
            md="4"
          >
            <div class="pa-3 rounded-lg border bg-surface h-100">
              <div class="d-flex align-center justify-space-between mb-1">
                <span class="font-mono font-weight-bold text-caption text-primary">{{ jv.judge }}</span>
                <v-chip v-if="jv.scoreMulti != null" size="x-small" color="secondary" variant="tonal">
                  Swarm: {{ jv.scoreMulti }} | Solo: {{ jv.scoreSolo }}
                </v-chip>
              </div>
              <div class="text-caption leading-relaxed">{{ jv.reason }}</div>
            </div>
          </v-col>
        </v-row>
        <div v-else class="text-body-2 mt-1">
          {{ taskResult.jury?.reasons || 'Brak szczegółowego uzasadnienia sędziowskiego.' }}
        </div>
      </v-card>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  tasks: { type: Array, default: () => [] },
  selectedTaskId: { type: String, default: 'task_01_helium' },
  taskResult: { type: Object, default: null },
  runningTask: { type: Boolean, default: false },
  getAgentIcon: { type: Function, required: true },
  getAgentColor: { type: Function, required: true },
  getDifficultyColor: { type: Function, required: true }
})

const emit = defineEmits(['update:selectedTaskId', 'run-corpus-task', 'run-custom-query'])

const labSourceMode = ref('corpus')
const experimentMode = ref('full')
const ablationVariant = ref('full_swarm')
const customQuery = ref('')
const customExpected = ref('')
const roleFilter = ref(null)

const experimentModes = [
  { value: 'full', title: 'Solo ReAct vs Swarm (Domyślny)' },
  { value: 'reflexion', title: 'Solo Reflexion (Samo-krytyka)' },
  { value: 'best_of_n', title: 'Solo Best-of-3 (Self-Consistency)' },
  { value: 'ablation', title: 'Badanie Ablacyjne (Ablation Study)' }
]

const ablationVariants = [
  { value: 'full_swarm', title: 'Pełny Rój (10 ról)' },
  { value: 'no_devil', title: "Rój bez Devil's Advocate" },
  { value: 'no_fact_checker', title: 'Rój bez Fact-Checkera i Security' },
  { value: 'no_coder_qa', title: 'Czysty Rozum (Bez Kodu i QA)' },
  { value: 'minimal_triad', title: 'Minimalna Triada (3 Agentów)' }
]

const currentTaskDetails = computed(() => {
  return props.tasks.find(t => t.id === props.selectedTaskId)
})

const trajectorySteps = computed(() => {
  const pathStr = props.taskResult?.multi?.agent_path
  if (pathStr && pathStr !== 'ERROR') {
    return pathStr.split('->').map(s => s.trim()).filter(Boolean)
  }
  const turns = props.taskResult?.multi?.turns || []
  return turns.map(t => t.role)
})

const displayedTurns = computed(() => {
  const turns = props.taskResult?.multi?.turns || []
  if (!roleFilter.value) return turns
  const rf = roleFilter.value.toLowerCase()
  return turns.filter(t => t.role?.toLowerCase().includes(rf))
})

const parsedJudgeVerdicts = computed(() => {
  const ind = props.taskResult?.jury?.individual_scores
  if (Array.isArray(ind) && ind.length > 0) {
    return ind.map(item => ({
      judge: item.judge,
      scoreSolo: item.score_solo,
      scoreMulti: item.score_multi_final,
      reason: item.reason
    }))
  }
  const raw = props.taskResult?.jury?.reasons || ''
  if (!raw.includes(' | ')) return []
  return raw.split(' | ').map(part => {
    const m = part.match(/^\[([^\]]+)\]:\s*(.*)$/s)
    if (m) {
      return { judge: m[1], scoreSolo: null, scoreMulti: null, reason: m[2] }
    }
    return { judge: 'Sędzia LLM', scoreSolo: null, scoreMulti: null, reason: part }
  })
})

function toggleRoleFilter(role) {
  roleFilter.value = roleFilter.value === role ? null : role
}

function triggerCorpusRun() {
  roleFilter.value = null
  emit('run-corpus-task', {
    task_id: props.selectedTaskId,
    mode: experimentMode.value,
    ablation_variant: experimentMode.value === 'ablation' ? ablationVariant.value : 'full_swarm'
  })
}

function triggerCustomRun() {
  roleFilter.value = null
  emit('run-custom-query', {
    query: customQuery.value,
    expected_answer: customExpected.value,
    mode: experimentMode.value,
    ablation_variant: ablationVariant.value
  })
}
</script>
