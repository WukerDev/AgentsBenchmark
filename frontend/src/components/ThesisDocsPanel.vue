<template>
  <div>
    <v-card border elevation="0" class="pa-5 rounded-lg mb-4">
      <div class="d-flex flex-wrap align-center justify-space-between mb-4 ga-3">
        <div>
          <div class="text-h6 font-weight-bold d-flex align-center">
            <v-icon icon="mdi-school-outline" color="primary" class="mr-2"></v-icon>
            Materiały Publikacyjne do Pracy Magisterskiej (Rozdział 5, Metodologia i LaTeX)
          </div>
          <div class="text-caption text-medium-emphasis">
            Automatycznie wygenerowane sekcje pracy dyplomowej, gotowe tabele LaTeX oraz kompletna paczka do Overleaf
          </div>
        </div>

        <div class="d-flex flex-wrap align-center ga-2">
          <v-btn
            variant="tonal"
            color="secondary"
            size="small"
            prepend-icon="mdi-folder-zip-outline"
            href="/api/export/download/overleaf_zip"
          >
            Paczka Overleaf (.zip)
          </v-btn>
          <v-btn
            variant="outlined"
            size="small"
            prepend-icon="mdi-content-copy"
            @click="copyActiveContent"
          >
            Kopiuj aktywny tekst
          </v-btn>
          <v-btn
            color="primary"
            size="small"
            prepend-icon="mdi-refresh"
            :loading="generatingReports"
            @click="$emit('regenerate')"
          >
            Przebuduj Raporty
          </v-btn>
        </div>
      </div>

      <!-- Sub-View Selector -->
      <v-btn-toggle
        v-model="docViewMode"
        mandatory
        density="compact"
        color="primary"
        variant="outlined"
        class="mb-4 flex-wrap"
      >
        <v-btn value="chapter_md" prepend-icon="mdi-book-open-page-variant-outline">
          Rozdział 5 (Podgląd)
        </v-btn>
        <v-btn value="chapter_tex" prepend-icon="mdi-file-code-outline">
          Rozdział 5 (Kod LaTeX .tex)
        </v-btn>
        <v-btn value="latex_tables" prepend-icon="mdi-table">
          Tabele LaTeX ({{ latexTables.length }})
        </v-btn>
        <v-btn value="methodology" prepend-icon="mdi-compass-outline">
          Metodologia Magisterska
        </v-btn>
      </v-btn-toggle>

      <!-- View 1: Formatted Chapter 5 Markdown -->
      <v-card v-if="docViewMode === 'chapter_md'" border elevation="0" class="pa-6 rounded-lg bg-surface">
        <div class="academic-prose" v-html="renderAcademicMarkdown(chapterMarkdown)"></div>
      </v-card>

      <!-- View 2: Raw Chapter 5 LaTeX -->
      <v-card v-else-if="docViewMode === 'chapter_tex'" border elevation="0" class="pa-4 rounded-lg bg-surface-variant">
        <div class="d-flex align-center justify-space-between mb-2">
          <span class="text-caption font-mono font-weight-bold text-primary">results/reports/rozdzial_5_dyskusja_wynikow.tex</span>
          <v-btn
            size="x-small"
            variant="tonal"
            color="primary"
            prepend-icon="mdi-download"
            href="/api/export/download/chapter_tex"
          >
            Pobierz .tex
          </v-btn>
        </div>
        <pre class="font-mono text-caption whitespace-pre-wrap pa-3 rounded bg-surface border">{{ chapterLatex }}</pre>
      </v-card>

      <!-- View 3: Individual LaTeX Tables Explorer -->
      <div v-else-if="docViewMode === 'latex_tables'">
        <v-row>
          <v-col
            v-for="tbl in latexTables"
            :key="tbl.filename"
            cols="12"
            lg="6"
          >
            <v-card border elevation="0" class="pa-4 rounded-lg bg-surface-variant h-100 d-flex flex-column">
              <div class="d-flex align-center justify-space-between mb-2">
                <div class="d-flex align-center">
                  <v-icon icon="mdi-table-large" color="primary" size="18" class="mr-2"></v-icon>
                  <span class="font-mono font-weight-bold text-body-2">{{ tbl.filename }}</span>
                </div>
                <v-btn
                  size="x-small"
                  variant="tonal"
                  color="primary"
                  prepend-icon="mdi-content-copy"
                  @click="copyText(tbl.content, `Skopiowano ${tbl.filename}`)"
                >
                  Kopiuj LaTeX
                </v-btn>
              </div>
              <pre
                class="font-mono text-caption whitespace-pre-wrap pa-3 rounded bg-surface border overflow-y-auto flex-grow-1"
                style="max-height: 290px;"
              >{{ tbl.content }}</pre>
            </v-card>
          </v-col>
        </v-row>
        <div v-if="latexTables.length === 0" class="text-center pa-6 text-disabled">
          Brak wygenerowanych tabel LaTeX. Kliknij „Przebuduj Raporty”.
        </div>
      </div>

      <!-- View 4: Formatted Master's Methodology -->
      <v-card v-else border elevation="0" class="pa-6 rounded-lg bg-surface">
        <div class="academic-prose" v-html="renderAcademicMarkdown(methodologyMarkdown)"></div>
      </v-card>
    </v-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  chapterMarkdown: { type: String, default: '' },
  chapterLatex: { type: String, default: '' },
  methodologyMarkdown: { type: String, default: '' },
  latexTables: { type: Array, default: () => [] },
  generatingReports: { type: Boolean, default: false }
})

const emit = defineEmits(['regenerate', 'notify'])

const docViewMode = ref('chapter_md')

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

function formatInline(text) {
  return text
    .replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*]+)\*/g, '<em>$1</em>')
    .replace(/\$([^$]+)\$/g, '<span class="math-expr">$1</span>')
}

function renderAcademicMarkdown(raw) {
  if (!raw) return '<p class="text-disabled">Brak treści dokumentu.</p>'
  const lines = escapeHtml(raw).split(/\r?\n/)
  const html = []
  let inCodeBlock = false
  let inList = false
  let inTable = false

  const closeOpenBlocks = () => {
    if (inList) {
      html.push('</ul>')
      inList = false
    }
    if (inTable) {
      html.push('</tbody></table></div>')
      inTable = false
    }
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const trimmed = line.trim()

    if (trimmed.startsWith('```')) {
      closeOpenBlocks()
      if (!inCodeBlock) {
        html.push('<pre class="code-fence"><code>')
        inCodeBlock = true
      } else {
        html.push('</code></pre>')
        inCodeBlock = false
      }
      continue
    }

    if (inCodeBlock) {
      html.push(line + '\n')
      continue
    }

    if (!trimmed) {
      closeOpenBlocks()
      continue
    }

    if (trimmed === '---') {
      closeOpenBlocks()
      html.push('<hr class="prose-hr" />')
      continue
    }

    if (trimmed.startsWith('# ')) {
      closeOpenBlocks()
      html.push(`<h1 class="prose-h1">${formatInline(trimmed.slice(2))}</h1>`)
      continue
    }
    if (trimmed.startsWith('## ')) {
      closeOpenBlocks()
      html.push(`<h2 class="prose-h2">${formatInline(trimmed.slice(3))}</h2>`)
      continue
    }
    if (trimmed.startsWith('### ')) {
      closeOpenBlocks()
      html.push(`<h3 class="prose-h3">${formatInline(trimmed.slice(4))}</h3>`)
      continue
    }

    if (trimmed.startsWith('&gt; ')) {
      closeOpenBlocks()
      html.push(`<blockquote class="prose-quote">${formatInline(trimmed.slice(5))}</blockquote>`)
      continue
    }

    // Markdown table support
    if (trimmed.startsWith('|') && trimmed.endsWith('|')) {
      if (inList) {
        html.push('</ul>')
        inList = false
      }
      const cells = trimmed.slice(1, -1).split('|').map(c => c.trim())
      if (cells.every(c => /^[:\-]+$/.test(c))) {
        continue
      }
      if (!inTable) {
        html.push('<div class="prose-table-wrap"><table class="prose-table"><thead><tr>')
        cells.forEach(c => html.push(`<th>${formatInline(c)}</th>`))
        html.push('</tr></thead><tbody>')
        inTable = true
      } else {
        html.push('<tr>')
        cells.forEach(c => html.push(`<td>${formatInline(c)}</td>`))
        html.push('</tr>')
      }
      continue
    }

    if (/^(\-|\*|\d+\.)\s+/.test(trimmed)) {
      if (inTable) {
        html.push('</tbody></table></div>')
        inTable = false
      }
      if (!inList) {
        html.push('<ul class="prose-list">')
        inList = true
      }
      const itemText = trimmed.replace(/^(\-|\*|\d+\.)\s+/, '')
      html.push(`<li>${formatInline(itemText)}</li>`)
      continue
    }

    closeOpenBlocks()
    html.push(`<p class="prose-p">${formatInline(trimmed)}</p>`)
  }

  closeOpenBlocks()
  if (inCodeBlock) html.push('</code></pre>')
  return html.join('')
}

async function copyText(txt, msg = 'Skopiowano do schowka!') {
  try {
    await navigator.clipboard.writeText(txt || '')
    emit('notify', { text: msg, color: 'success' })
  } catch (e) {
    emit('notify', { text: 'Nie udało się skopiować do schowka', color: 'error' })
  }
}

function copyActiveContent() {
  if (docViewMode.value === 'chapter_tex') {
    copyText(props.chapterLatex, 'Skopiowano kod LaTeX Rozdziału 5!')
  } else if (docViewMode.value === 'methodology') {
    copyText(props.methodologyMarkdown, 'Skopiowano tekst Metodologii Magisterskiej!')
  } else if (docViewMode.value === 'latex_tables') {
    const all = props.latexTables.map(t => `% --- ${t.filename} ---\n${t.content}`).join('\n\n')
    copyText(all, 'Skopiowano wszystkie tabele LaTeX!')
  } else {
    copyText(props.chapterMarkdown, 'Skopiowano Rozdział 5 (Markdown)!')
  }
}
</script>

<style scoped>
.academic-prose :deep(.prose-h1) {
  font-size: 1.55rem;
  font-weight: 800;
  margin-bottom: 1rem;
  color: rgb(var(--v-theme-primary));
}

.academic-prose :deep(.prose-h2) {
  font-size: 1.2rem;
  font-weight: 700;
  margin-top: 1.4rem;
  margin-bottom: 0.6rem;
}

.academic-prose :deep(.prose-h3) {
  font-size: 1.02rem;
  font-weight: 700;
  margin-top: 1rem;
  margin-bottom: 0.4rem;
}

.academic-prose :deep(.prose-p) {
  font-size: 0.94rem;
  line-height: 1.7;
  margin-bottom: 0.75rem;
}

.academic-prose :deep(.prose-list) {
  padding-left: 1.35rem;
  margin-bottom: 0.9rem;
}

.academic-prose :deep(.prose-list li) {
  font-size: 0.93rem;
  line-height: 1.65;
  margin-bottom: 0.3rem;
}

.academic-prose :deep(.prose-hr) {
  border: none;
  border-top: 1px solid rgba(139, 148, 158, 0.25);
  margin: 1.25rem 0;
}

.academic-prose :deep(.prose-quote) {
  border-left: 3px solid rgb(var(--v-theme-primary));
  padding: 0.6rem 1rem;
  margin: 0.85rem 0;
  background: rgba(88, 166, 255, 0.08);
  border-radius: 0 8px 8px 0;
  font-style: italic;
}

.academic-prose :deep(.inline-code) {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.84rem;
  padding: 0.12rem 0.4rem;
  border-radius: 4px;
  background: rgba(139, 148, 158, 0.18);
}

.academic-prose :deep(.math-expr) {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.88rem;
  color: rgb(var(--v-theme-accent));
}

.academic-prose :deep(.code-fence) {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.82rem;
  padding: 0.85rem 1rem;
  border-radius: 8px;
  background: rgba(139, 148, 158, 0.14);
  overflow-x: auto;
  margin: 0.85rem 0;
}

.academic-prose :deep(.prose-table-wrap) {
  overflow-x: auto;
  margin: 1rem 0;
}

.academic-prose :deep(.prose-table) {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.86rem;
}

.academic-prose :deep(.prose-table th),
.academic-prose :deep(.prose-table td) {
  border: 1px solid rgba(139, 148, 158, 0.28);
  padding: 0.5rem 0.75rem;
  text-align: left;
}

.academic-prose :deep(.prose-table th) {
  background: rgba(88, 166, 255, 0.1);
  font-weight: 700;
}
</style>
