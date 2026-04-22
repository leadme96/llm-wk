<template>
  <footer class="status-bar">
    <!-- 后台任务进度 -->
    <div v-if="hasTasks" class="task-queue">
      <div class="progress-bar">
        <div
          class="progress-fill"
          :class="{ animating: running }"
          :style="{ width: progressPercent + '%' }"
        ></div>
      </div>
      <span class="progress-text">
        {{ running ? '编译中' : '待编译' }} {{ completed }}/{{ total }}
      </span>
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

const progressPercent = computed(() => {
  if (total.value === 0) return 0
  return Math.round((completed.value / total.value) * 100)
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
        // 编译完成，延迟清除
        setTimeout(() => {
          total.value = 0
          completed.value = 0
        }, 2000)
        eventSource?.close()
        eventSource = null
        // 恢复轮询
        startPolling()
      }
    } catch (e) {
      // ignore parse errors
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
    // 检测到编译开始，切换到 SSE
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

.task-queue {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  max-width: 280px;
}

.progress-bar {
  flex: 1;
  height: 8px;
  background: var(--bg1, #f0f0f0);
  border-radius: 4px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: var(--accent, #1890ff);
  border-radius: 4px;
  transition: width 0.4s ease;
  min-width: 0;
}

.progress-fill.animating {
  background: linear-gradient(
    90deg,
    var(--accent, #1890ff) 0%,
    #69c0ff 50%,
    var(--accent, #1890ff) 100%
  );
  background-size: 200% 100%;
  animation: shimmer 2s infinite;
}

@keyframes shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

.progress-text {
  font-size: 11px;
  color: var(--text2, #888);
  white-space: nowrap;
}
</style>
