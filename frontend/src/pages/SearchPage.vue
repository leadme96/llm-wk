<template>
  <div class="search-page">
    <TopBar
      @search="handleSearch"
      @openIngest="openDrawer('ingest')"
      @openGenerate="openDrawer('generate')"
      @openChat="openDrawer('chat')"
      @openSettings="openDrawer('settings')"
    />
    <div class="main-content">
      <div class="search-panel">
        <div class="search-input-wrapper">
          <input
            v-model="query"
            type="text"
            placeholder="搜索条目..."
            class="search-input"
            @keydown.enter="doSearch"
          />
          <div class="mode-switcher">
            <button
              v-for="m in searchModes"
              :key="m.value"
              class="mode-btn"
              :class="{ active: searchMode === m.value }"
              @click="searchMode = m.value"
            >{{ m.label }}</button>
          </div>
          <button class="btn btn-primary" @click="doSearch">搜索</button>
        </div>

        <div v-if="loading" class="loading-center">
          <div class="spinner"></div>
        </div>

        <div v-else-if="results.length" class="results-list">
          <div
            v-for="result in results"
            :key="result.filename"
            class="result-card"
            @click="openEntry(result.filename.replace('.md', ''))"
          >
            <div class="result-title">{{ result.title }}</div>
            <div class="result-snippet">{{ result.snippet }}</div>
            <div class="result-meta">
              <span class="result-score">相关度: {{ result.score.toFixed(2) }}</span>
              <span v-if="result.mode" class="search-mode-badge">{{ result.mode }}</span>
            </div>
          </div>
        </div>

        <div v-else-if="query && !loading" class="empty-state">
          未找到匹配条目
        </div>
      </div>
    </div>
    <StatusBar />

    <!-- Drawers -->
    <IngestDrawer v-if="drawer.ingest" @close="closeDrawer('ingest')" />
    <GenerateDrawer v-if="drawer.generate" @close="closeDrawer('generate')" />
    <SettingsDrawer v-if="drawer.settings" @close="closeDrawer('settings')" />
    <ChatDrawer v-if="drawer.chat" @close="closeDrawer('chat')" />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import TopBar from '@/components/TopBar.vue'
import StatusBar from '@/components/StatusBar.vue'
import IngestDrawer from '@/components/IngestDrawer.vue'
import GenerateDrawer from '@/components/GenerateDrawer.vue'
import SettingsDrawer from '@/components/SettingsDrawer.vue'
import ChatDrawer from '@/components/ChatDrawer.vue'
import { search } from '@/api'
import type { SearchResult } from '@/types'

const router = useRouter()
const route = useRoute()

const query = ref('')
const results = ref<SearchResult[]>([])
const loading = ref(false)
const searchMode = ref<string>('bm25')

const searchModes = [
  { value: 'bm25', label: '关键词' },
  { value: 'vector', label: '语义' },
  { value: 'hybrid', label: '混合' },
]

const drawer = ref({
  ingest: false,
  generate: false,
  settings: false,
  chat: false,
})

function openDrawer(name: keyof typeof drawer.value) {
  drawer.value[name] = true
}

function closeDrawer(name: keyof typeof drawer.value) {
  drawer.value[name] = false
}

onMounted(async () => {
  if (route.query.q) {
    query.value = route.query.q as string
    await doSearch()
  }
})

async function doSearch() {
  if (!query.value.trim()) return

  loading.value = true
  try {
    const res = await search(query.value.trim(), 8, searchMode.value)
    results.value = res.results.map(r => ({ ...r, mode: searchMode.value }))
  } finally {
    loading.value = false
  }
}

function handleSearch(q: string) {
  query.value = q
  doSearch()
}

function openEntry(name: string) {
  router.push(`/entry/${encodeURIComponent(name)}`)
}
</script>

<style scoped>
.search-page {
  display: flex;
  flex-direction: column;
  height: 100vh;
}

.main-content {
  flex: 1;
  overflow: auto;
  padding: 24px;
  background: var(--bg1);
}

.search-panel {
  max-width: 800px;
  margin: 0 auto;
}

.search-input-wrapper {
  display: flex;
  gap: 12px;
  margin-bottom: 24px;
  align-items: center;
}

.mode-switcher {
  display: flex;
  border: 1px solid var(--border);
  border-radius: 6px;
  overflow: hidden;
}

.mode-btn {
  padding: 8px 16px;
  background: var(--bg0);
  border: none;
  border-right: 1px solid var(--border);
  font-size: 13px;
  color: var(--text2);
  cursor: pointer;
  transition: all 0.2s;
}

.mode-btn:last-child {
  border-right: none;
}

.mode-btn:hover {
  background: var(--bg1);
}

.mode-btn.active {
  background: var(--accent);
  color: #fff;
}

.search-mode-badge {
  font-size: 10px;
  background: var(--border);
  padding: 2px 8px;
  border-radius: 4px;
  margin-left: 8px;
}

.search-input {
  flex: 1;
  padding: 12px 16px;
  font-size: 16px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--bg0);
  color: var(--text1);
}

.results-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.result-card {
  padding: 16px;
  background: var(--bg0);
  border: 1px solid var(--border);
  border-radius: 8px;
  cursor: pointer;
  transition: border-color 0.2s;
}

.result-card:hover {
  border-color: var(--accent);
}

.result-title {
  font-size: 18px;
  font-weight: 600;
  margin-bottom: 8px;
}

.result-snippet {
  color: var(--text2);
  font-size: 14px;
  margin-bottom: 8px;
}

.result-meta {
  font-size: 12px;
  color: var(--text3);
}

.empty-state {
  text-align: center;
  color: var(--text2);
  padding: 48px;
}

.loading-center {
  display: flex;
  justify-content: center;
  padding: 48px;
}
</style>
