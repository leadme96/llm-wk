<template>
  <aside class="sidebar">
    <div class="sidebar-header">
      <span class="sidebar-title">{{ title }}</span>
      <button class="sidebar-close" @click="$emit('close')">×</button>
    </div>
    <div class="sidebar-body">
      <div v-if="loading" class="loading-center">
        <div class="spinner"></div>
      </div>

      <!-- Entry View -->
      <template v-else-if="mode === 'entry' && entry">
        <div class="entry-meta">
          <span class="badge" :class="entryType">{{ entryType }}</span>
          <span v-if="entry.frontmatter?.entity_type" class="badge entity-type">{{ entry.frontmatter.entity_type }}</span>
        </div>

        <!-- Confidence Display -->
        <div v-if="confidence" class="confidence-section">
          <div class="confidence-row">
            <span class="confidence-label">置信度</span>
            <span class="confidence-score" :class="confidenceLevel">{{ confidence.base_score.toFixed(2) }}</span>
          </div>
          <div class="confidence-bar">
            <div class="confidence-fill" :style="{ width: (confidence.base_score * 100) + '%', background: confidenceColor }"></div>
          </div>
          <div class="confidence-details">
            <span>来源: {{ sourceTypeLabel }}</span>
            <span>访问: {{ confidence.access_count }}</span>
            <span v-if="confidence.locked" class="locked-badge">已锁定</span>
          </div>
          <div class="confidence-actions">
            <button class="action-btn" @click="handleVerify">验证</button>
            <button class="action-btn" @click="handleToggleLock">{{ confidence.locked ? '解锁' : '锁定' }}</button>
          </div>
        </div>
        <div class="entry-body" v-html="renderedBody" @click="handleWikiLink"></div>
        <div class="links-section" v-if="entry.links.length">
          <h4>链出</h4>
          <div class="link-chips">
            <span
              v-for="link in entry.links"
              :key="link"
              class="link-chip"
              @click="$emit('openEntry', link)"
            >{{ link }}</span>
          </div>
        </div>
        <div class="links-section" v-if="entry.backlinks.length">
          <h4>链入</h4>
          <div class="link-chips">
            <span
              v-for="link in entry.backlinks"
              :key="link"
              class="link-chip"
              @click="$emit('openEntry', link)"
            >{{ link }}</span>
          </div>
        </div>
      </template>

      <!-- Search Results -->
      <template v-else-if="mode === 'search'">
        <div v-if="searchResults.length === 0" class="empty-state">
          未找到匹配条目
        </div>
        <div
          v-for="result in searchResults"
          :key="result.filename"
          class="search-result"
          @click="$emit('openEntry', result.filename.replace('.md', ''))"
        >
          <div class="result-title">{{ result.title }}</div>
          <div class="result-snippet">{{ result.snippet }}</div>
          <div class="result-score">相关度 {{ result.score.toFixed(2) }}</div>
          <span v-if="result.mode" class="search-mode-badge">{{ result.mode }}</span>
        </div>
      </template>

      <!-- Ask Result -->
      <template v-else-if="mode === 'ask'">
        <div v-if="askResult" class="ask-result">
          <div class="answer-question">Q: {{ askResult.question }}</div>
          <div class="entry-body" v-html="renderedAnswer" @click="handleWikiLink"></div>
          <div class="answer-sources" v-if="askResult.sources.length">
            <h4>引用来源</h4>
            <div class="link-chips">
              <span
                v-for="source in askResult.sources"
                :key="source"
                class="link-chip"
                @click="$emit('openEntry', source.replace('.md', ''))"
              >{{ source.replace('answers/', '').replace('.md', '') }}</span>
            </div>
          </div>
          <div class="answer-cost">花费 ${{ askResult.cost_usd.toFixed(5) }}</div>
        </div>
      </template>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { marked } from 'marked'
import { getEntry, search, ask, getConfidence, verifyEntry, lockEntry, unlockEntry } from '@/api'
import type { Entry, SearchResult, AskResponse, ConfidenceInfo } from '@/types'

const props = defineProps<{
  mode: 'entry' | 'search' | 'ask'
  entryName?: string | null
}>()

const emit = defineEmits<{
  close: []
  openEntry: [name: string]
}>()

const loading = ref(false)
const entry = ref<Entry | null>(null)
const searchResults = ref<SearchResult[]>([])
const askResult = ref<AskResponse | null>(null)
const confidence = ref<ConfidenceInfo | null>(null)

const title = computed(() => {
  if (props.mode === 'entry') return entry.value?.name || '加载中...'
  if (props.mode === 'search') return `搜索结果 (${searchResults.value.length})`
  return '知识库问答'
})

const entryType = computed(() => {
  if (!entry.value) return 'entry'
  const tags = entry.value.frontmatter?.tags || []
  if (Array.isArray(tags) && tags.includes('stub')) return 'stub'
  if (entry.value.frontmatter?.source_type === 'answer') return 'answer'
  return 'entry'
})

const confidenceLevel = computed(() => {
  if (!confidence.value) return ''
  const score = confidence.value.base_score
  if (score >= 0.8) return 'high'
  if (score >= 0.5) return 'medium'
  return 'low'
})

const confidenceColor = computed(() => {
  if (!confidence.value) return '#888'
  const score = confidence.value.base_score
  if (score >= 0.8) return '#3fb950'
  if (score >= 0.5) return '#f0883e'
  return '#f85149'
})

const sourceTypeLabel = computed(() => {
  if (!confidence.value) return '未知'
  const labels: Record<string, string> = {
    official: '官方',
    paper: '论文',
    blog: '博客',
    forum: '论坛',
    unknown: '未知',
  }
  return labels[confidence.value.source_type] || confidence.value.source_type
})

// 将 markdown 渲染为 HTML
const renderedBody = computed(() => {
  if (!entry.value) return ''
  // 使用 body_md 渲染
  return marked(entry.value.body_md) as string
})

// 渲染答案内容
const renderedAnswer = computed(() => {
  if (!askResult.value) return ''
  return marked(askResult.value.answer_md) as string
})

watch(() => props.entryName, async (name) => {
  if (props.mode === 'entry' && name) {
    loading.value = true
    confidence.value = null
    try {
      entry.value = await getEntry(name)
      // Load confidence info
      try {
        confidence.value = await getConfidence(name)
      } catch {
        confidence.value = null
      }
    } catch (e) {
      entry.value = null
    } finally {
      loading.value = false
    }
  }
}, { immediate: true })

watch(() => props.mode, async (_mode) => {
  // Handle mode changes for search/ask
}, { immediate: true })

async function loadSearch(query: string) {
  loading.value = true
  try {
    const result = await search(query)
    searchResults.value = result.results
  } finally {
    loading.value = false
  }
}

async function loadAsk(question: string) {
  loading.value = true
  try {
    askResult.value = await ask(question, true)
  } finally {
    loading.value = false
  }
}

// 处理 wiki-link 点击
function handleWikiLink(event: MouseEvent) {
  const target = event.target as HTMLElement
  if (target.classList.contains('wiki-link') || target.closest('.wiki-link')) {
    const link = target.closest('.wiki-link') || target
    const entryName = link.getAttribute('data-entry')
    if (entryName) {
      emit('openEntry', entryName)
    }
  }
}

// 置信度操作
async function handleVerify() {
  if (!props.entryName) return
  try {
    const result = await verifyEntry(props.entryName)
    if (confidence.value) {
      confidence.value.verified_count = result.verified_count
    }
  } catch (e) {
    console.error('Verify failed:', e)
  }
}

async function handleToggleLock() {
  if (!props.entryName || !confidence.value) return
  try {
    if (confidence.value.locked) {
      await unlockEntry(props.entryName)
      confidence.value.locked = false
    } else {
      await lockEntry(props.entryName)
      confidence.value.locked = true
    }
  } catch (e) {
    console.error('Toggle lock failed:', e)
  }
}

defineExpose({ loadSearch, loadAsk })
</script>

<style scoped>
.loading-center {
  display: flex;
  justify-content: center;
  padding-top: 24px;
}

.empty-state {
  color: var(--text2);
  padding-top: 12px;
}

.answer-question {
  font-weight: 600;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border);
}

.answer-sources {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
}

.answer-sources h4 {
  font-size: 12px;
  color: var(--text2);
  margin-bottom: 8px;
}

.answer-cost {
  margin-top: 12px;
  font-size: 12px;
  color: var(--text2);
}

.confidence-section {
  padding: 12px 0;
  border-bottom: 1px solid var(--border);
}

.confidence-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.confidence-label {
  font-size: 13px;
  color: var(--text2);
}

.confidence-score {
  font-weight: 600;
  font-size: 16px;
}

.confidence-score.high { color: #3fb950; }
.confidence-score.medium { color: #f0883e; }
.confidence-score.low { color: #f85149; }

.confidence-bar {
  height: 4px;
  background: var(--border);
  border-radius: 2px;
  overflow: hidden;
  margin-bottom: 8px;
}

.confidence-fill {
  height: 100%;
  border-radius: 2px;
  transition: width 0.3s ease;
}

.confidence-details {
  display: flex;
  gap: 12px;
  font-size: 11px;
  color: var(--text2);
  margin-bottom: 8px;
}

.locked-badge {
  background: #f0883e;
  color: #fff;
  padding: 1px 6px;
  border-radius: 4px;
}

.confidence-actions {
  display: flex;
  gap: 8px;
}

.action-btn {
  background: var(--bg1);
  border: 1px solid var(--border);
  padding: 4px 12px;
  border-radius: 4px;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.action-btn:hover {
  background: var(--bg2);
  border-color: var(--text2);
}

.entity-type {
  background: #58a6ff;
  color: #fff;
}

.search-mode-badge {
  font-size: 10px;
  background: var(--border);
  padding: 1px 6px;
  border-radius: 4px;
  margin-left: 8px;
}
</style>
