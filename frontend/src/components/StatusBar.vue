<template>
  <footer class="status-bar">
    <!-- 编译中状态 -->
    <div v-if="status?.running" class="status-item compiling">
      <span class="compile-indicator"></span>
      <span>编译中...</span>
    </div>
    <div class="status-item">
      <span>{{ graphStore.entryCount }} 条目</span>
    </div>
    <div class="status-item">
      <span>{{ graphStore.answerCount }} 个答案</span>
    </div>
    <div class="status-item">
      <span>{{ pendingText }}</span>
    </div>
    <div class="status-item" v-if="status?.last_run">
      <span>上次编译 {{ timeAgo(status.last_run) }}</span>
    </div>
    <div class="status-item" v-if="status?.cost_total_usd">
      <span>累计 ${{ status.cost_total_usd.toFixed(4) }}</span>
    </div>
  </footer>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useGraphStore } from '@/stores'
import { getCompileStatus } from '@/api'
import type { CompileStatus } from '@/types'

const graphStore = useGraphStore()
const status = ref<CompileStatus | null>(null)
let pollTimer: ReturnType<typeof setInterval>

const pendingText = computed(() => {
  if (!status.value) return ''
  return status.value.files_pending > 0
    ? `待编译 ${status.value.files_pending}`
    : '已同步'
})

function timeAgo(isoStr: string): string {
  const diff = Math.floor((Date.now() - new Date(isoStr).getTime()) / 1000)
  if (diff < 60) return `${diff}秒前`
  if (diff < 3600) return `${Math.floor(diff / 60)}分钟前`
  return `${Math.floor(diff / 3600)}小时前`
}

async function updateStatus() {
  try {
    status.value = await getCompileStatus()
  } catch (e) {
    // ignore
  }
}

onMounted(() => {
  updateStatus()
  // 编译中时更频繁刷新
  pollTimer = setInterval(() => {
    updateStatus()
  }, 3000)
})

onUnmounted(() => {
  clearInterval(pollTimer)
})
</script>

<style scoped>
.status-bar {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 6px 16px;
  background: var(--bg-secondary, #fff);
  border-top: 1px solid var(--border, #e8e8e8);
  font-size: 12px;
  color: var(--text2, #888);
}

.status-item {
  display: flex;
  align-items: center;
  gap: 4px;
}

.status-item.compiling {
  color: var(--accent, #1890ff);
  font-weight: 500;
}

.compile-indicator {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--accent, #1890ff);
  animation: pulse 1.5s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}
</style>
