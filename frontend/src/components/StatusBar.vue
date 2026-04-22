<template>
  <footer class="status-bar">
    <!-- 后台任务队列 -->
    <div v-if="hasTasks" class="task-queue">
      <div class="task-progress">
        <div class="progress-bar">
          <div
            class="progress-fill"
            :style="{ width: progressPercent + '%' }"
          ></div>
        </div>
        <span class="progress-text">
          {{ status?.running ? '编译中' : '待编译' }} {{ status?.completed }}/{{ status?.total }}
        </span>
      </div>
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
import type { CompileStatus } from '@/types'

const graphStore = useGraphStore()
const status = ref<CompileStatus | null>(null)
let pollTimer: ReturnType<typeof setInterval>

const hasTasks = computed(() => {
  if (!status.value) return false
  return status.value.files_pending > 0 || status.value.running
})

const progressPercent = computed(() => {
  if (!status.value || status.value.total === 0) return 0
  return Math.round((status.value.completed / status.value.total) * 100)
})

async function updateStatus() {
  try {
    status.value = await getCompileStatus()
  } catch (e) {
    // ignore
  }
}

onMounted(() => {
  updateStatus()
  pollTimer = setInterval(updateStatus, 2000)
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

.task-queue {
  flex: 1;
  max-width: 300px;
}

.task-progress {
  display: flex;
  align-items: center;
  gap: 8px;
}

.progress-bar {
  flex: 1;
  height: 6px;
  background: var(--bg1, #f0f0f0);
  border-radius: 3px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: var(--accent, #1890ff);
  border-radius: 3px;
  transition: width 0.3s ease;
}

.progress-text {
  font-size: 11px;
  color: var(--text2, #888);
  white-space: nowrap;
}
</style>
