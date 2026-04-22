<template>
  <footer class="status-bar">
    <!-- 后台任务状态 -->
    <div v-if="hasTasks" class="task-status" :class="{ compiling: running }">
      <span class="status-dot"></span>
      <span>{{ running ? `编译中 ${completed}/${total}` : `待编译 ${total}` }}</span>
    </div>

    <div class="status-item">
      <span>{{ graphStore.entryCount }} 条目</span>
    </div>
    <div class="status-item">
      <span>{{ graphStore.answerCount }} 个答案</span>
    </div>
  </footer>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useGraphStore } from '@/stores'
import { getCompileStatus } from '@/api'

const graphStore = useGraphStore()

const running = ref(false)
const total = ref(0)
const completed = ref(0)
let eventSource: EventSource | null = null
let pollTimer: ReturnType<typeof setInterval> | null = null

const hasTasks = computed(() => {
  return running.value || total.value > 0
})

async function loadStatus() {
  try {
    const data = await getCompileStatus()
    running.value = data.running
    total.value = data.total
    completed.value = data.completed
  } catch (e) {
    // ignore
  }
}

function connectSSE() {
  if (eventSource) {
    eventSource.close()
  }

  eventSource = new EventSource('/api/compile/stream')

  eventSource.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)

      if (data.type === 'progress') {
        running.value = data.running
        total.value = data.total
        completed.value = data.completed
      } else if (data.type === 'done') {
        running.value = false
        setTimeout(() => {
          total.value = 0
          completed.value = 0
        }, 2000)
        eventSource?.close()
        eventSource = null
        startPolling()
      }
    } catch (e) {
      // ignore
    }
  }

  eventSource.onerror = () => {
    eventSource?.close()
    eventSource = null
  }
}

function startPolling() {
  if (pollTimer) clearInterval(pollTimer)
  pollTimer = setInterval(async () => {
    await loadStatus()
    if (running.value) {
      if (pollTimer) clearInterval(pollTimer)
      connectSSE()
    }
  }, 3000)
}

onMounted(async () => {
  await loadStatus()
  if (running.value) {
    connectSSE()
  } else {
    startPolling()
  }
})

onUnmounted(() => {
  if (eventSource) eventSource.close()
  if (pollTimer) clearInterval(pollTimer)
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

.task-status {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px;
  background: #fffbe6;
  border: 1px solid #ffe58f;
  border-radius: 12px;
  font-size: 11px;
  color: #d48806;
}

.task-status.compiling {
  background: #e6f7ff;
  border-color: #91d5ff;
  color: #1890ff;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #faad14;
}

.task-status.compiling .status-dot {
  background: #1890ff;
  animation: pulse 1.5s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}
</style>
