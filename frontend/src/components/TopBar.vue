<template>
  <header class="top-bar">
    <div class="logo" @click="goHome">
      <span class="logo-icon">🧠</span>
      <span class="logo-text">LLM Wiki</span>
    </div>
    <div class="search-box">
      <input
        type="text"
        placeholder="搜索条目或提问..."
        v-model="searchQuery"
        @keydown.enter="doSearch"
        @input="debouncedSearch"
      />
    </div>
    <div class="actions">
      <button class="btn btn-icon" @click="clearSearchAndEmit('openIngest')" title="添加内容">+</button>
      <button class="btn btn-icon" @click="clearSearchAndEmit('openGenerate')" title="生成内容">⚡</button>
      <button class="btn btn-icon" @click="clearSearchAndEmit('openChat')" title="对话">💬</button>
      <button class="btn btn-icon" @click="clearSearchAndEmit('openSettings')" title="设置">⚙</button>
    </div>
  </header>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'

const emit = defineEmits<{
  search: [query: string]
  openIngest: []
  openGenerate: []
  openChat: []
  openSettings: []
}>()

const router = useRouter()
const searchQuery = ref('')
let searchTimer: ReturnType<typeof setTimeout>

function debouncedSearch() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    if (searchQuery.value.trim()) {
      emit('search', searchQuery.value.trim())
    }
  }, 350)
}

function doSearch() {
  clearTimeout(searchTimer)
  if (searchQuery.value.trim()) {
    emit('search', searchQuery.value.trim())
  }
}

function goHome() {
  router.push('/')
}

function clearSearchAndEmit(event: 'openIngest' | 'openGenerate' | 'openChat' | 'openSettings') {
  clearTimeout(searchTimer)
  searchQuery.value = ''
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  emit(event as any)
}
</script>

<style scoped>
.top-bar {
  display: flex;
  align-items: center;
  height: 56px;
  padding: 0 20px;
  background: var(--bg0);
  border-bottom: 1px solid var(--border);
}

.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
}

.logo-icon {
  font-size: 24px;
}

.logo-text {
  font-size: 16px;
  font-weight: 600;
}

.search-box {
  flex: 1;
  max-width: 500px;
  margin: 0 24px;
}

.search-box input {
  width: 100%;
  padding: 10px 16px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--bg1);
  color: var(--text1);
  font-size: 14px;
}

.search-box input::placeholder {
  color: var(--text3);
}

.actions {
  display: flex;
  gap: 8px;
}

.btn-icon {
  width: 36px;
  height: 36px;
  padding: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
}
</style>
