<template>
  <footer class="status-bar">
    <!-- 后台任务状态 -->
    <div v-if="hasTasks" class="task-status" :class="{ compiling: running }" @click="handleTaskClick">
      <span class="status-dot"></span>
      <span>{{ running ? `编译中 ${completed}/${total}` : `待编译 ${filesPending}` }}</span>
    </div>

    <div class="status-item">
      <span>{{ graphStore.entryCount }} 条目</span>
    </div>
    <div class="status-item">
      <span>{{ graphStore.answerCount }} 个答案</span>
    </div>

    <!-- Memory Stats -->
    <div class="status-divider"></div>
    <div class="memory-stats" v-if="memoryStats">
      <div class="status-item tier-core" v-if="memoryStats.core.count > 0">
        <span class="tier-label">核心</span>
        <span class="tier-count">{{ memoryStats.core.count }}</span>
      </div>
      <div class="status-item tier-1" v-if="memoryStats.tier1.count > 0">
        <span class="tier-label">T1</span>
        <span class="tier-count">{{ memoryStats.tier1.count }}</span>
      </div>
      <div class="status-item tier-2" v-if="memoryStats.tier2.count > 0">
        <span class="tier-label">T2</span>
        <span class="tier-count">{{ memoryStats.tier2.count }}</span>
      </div>
      <div class="status-item tier-3" v-if="memoryStats.tier3.count > 0">
        <span class="tier-label">T3</span>
        <span class="tier-count">{{ memoryStats.tier3.count }}</span>
      </div>
    </div>

    <!-- 待编译文件弹窗 -->
    <Teleport to="body">
      <div v-if="showPopover" class="pending-popover-overlay" @click="showPopover = false">
        <div class="pending-popover" @click.stop>
          <div class="popover-header">
            <span>待编译文件 ({{ pendingFiles.length }})</span>
            <button class="close-btn" @click="showPopover = false">×</button>
          </div>
          <div class="popover-body">
            <div v-if="loadingFiles" class="loading">加载中...</div>
            <div v-else-if="pendingFiles.length === 0" class="empty">暂无待编译文件</div>
            <div v-else class="file-list">
              <label v-for="file in pendingFiles" :key="file.path" class="file-item">
                <input type="checkbox" v-model="selectedFiles" :value="file.path" />
                <span class="file-name">{{ file.name }}</span>
                <span class="file-dir">{{ file.dir }}</span>
              </label>
            </div>
          </div>
          <div class="popover-footer">
            <label class="select-all">
              <input type="checkbox" :checked="isAllSelected" @change="toggleSelectAll" />
              <span>全选</span>
            </label>
            <button
              class="compile-btn"
              :disabled="selectedFiles.length === 0 || running"
              @click="compileSelected"
            >
              编译选中 ({{ selectedFiles.length }})
            </button>
          </div>
        </div>
      </div>
    </Teleport>
  </footer>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useGraphStore } from '@/stores'
import { getCompileStatus, getPendingFiles, startCompile, getMemoryStats } from '@/api'
import type { MemoryStats } from '@/types'

const graphStore = useGraphStore()

const running = ref(false)
const total = ref(0)
const completed = ref(0)
let eventSource: EventSource | null = null
let pollTimer: ReturnType<typeof setInterval> | null = null

// 待编译文件弹窗状态
const showPopover = ref(false)
const loadingFiles = ref(false)
const pendingFiles = ref<Array<{ path: string; name: string; dir: string }>>([])
const selectedFiles = ref<string[]>([])

const filesPending = ref(0)

// Memory stats
const memoryStats = ref<MemoryStats | null>(null)

const hasTasks = computed(() => {
  return running.value || filesPending.value > 0
})

const isAllSelected = computed(() => {
  return pendingFiles.value.length > 0 && selectedFiles.value.length === pendingFiles.value.length
})

async function loadStatus() {
  try {
    const data = await getCompileStatus()
    running.value = data.running
    filesPending.value = data.files_pending
    total.value = data.total
    completed.value = data.completed
  } catch (e) {
    // ignore
  }
}

async function loadMemoryStats() {
  try {
    memoryStats.value = await getMemoryStats()
  } catch (e) {
    // ignore
  }
}

async function handleTaskClick() {
  if (running.value) return // 编译中不可点击
  showPopover.value = true
  await loadPendingFiles()
}

async function loadPendingFiles() {
  loadingFiles.value = true
  try {
    const data = await getPendingFiles()
    pendingFiles.value = data.files || []
    selectedFiles.value = []
  } catch (e) {
    pendingFiles.value = []
  } finally {
    loadingFiles.value = false
  }
}

function toggleSelectAll() {
  if (isAllSelected.value) {
    selectedFiles.value = []
  } else {
    selectedFiles.value = pendingFiles.value.map(f => f.path)
  }
}

async function compileSelected() {
  if (selectedFiles.value.length === 0 || running.value) return

  showPopover.value = false

  try {
    await startCompile('incremental', selectedFiles.value)
    selectedFiles.value = []
    // 立即连接 SSE 获取进度
    connectSSE()
  } catch (e) {
    console.error('启动编译失败:', e)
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
  await loadMemoryStats()
  if (running.value) {
    connectSSE()
  } else {
    startPolling()
  }
  // Poll memory stats every 30s
  setInterval(loadMemoryStats, 30000)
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
  cursor: pointer;
  transition: all 0.2s;
}

.task-status:hover {
  background: #fff1b8;
}

.task-status.compiling {
  background: #e6f7ff;
  border-color: #91d5ff;
  color: #1890ff;
  cursor: default;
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

/* Popover styles */
.pending-popover-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.pending-popover {
  background: #fff;
  border-radius: 12px;
  width: 90%;
  max-width: 480px;
  max-height: 70vh;
  display: flex;
  flex-direction: column;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
}

.popover-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  border-bottom: 1px solid #f0f0f0;
  font-weight: 500;
  font-size: 14px;
}

.close-btn {
  background: none;
  border: none;
  font-size: 20px;
  cursor: pointer;
  color: #999;
  padding: 0;
  line-height: 1;
}

.close-btn:hover {
  color: #333;
}

.popover-body {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
  min-height: 100px;
}

.loading, .empty {
  text-align: center;
  padding: 24px;
  color: #999;
}

.file-list {
  display: flex;
  flex-direction: column;
}

.file-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  cursor: pointer;
  transition: background 0.2s;
}

.file-item:hover {
  background: #f5f5f5;
}

.file-item input[type="checkbox"] {
  width: 16px;
  height: 16px;
  cursor: pointer;
}

.file-name {
  flex: 1;
  font-size: 13px;
  color: #333;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-dir {
  font-size: 11px;
  color: #999;
  background: #f5f5f5;
  padding: 2px 6px;
  border-radius: 4px;
}

.popover-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  border-top: 1px solid #f0f0f0;
  background: #fafafa;
}

.select-all {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #666;
  cursor: pointer;
}

.select-all input[type="checkbox"] {
  width: 14px;
  height: 14px;
  cursor: pointer;
}

.compile-btn {
  background: #1890ff;
  color: #fff;
  border: none;
  padding: 6px 16px;
  border-radius: 6px;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.compile-btn:hover:not(:disabled) {
  background: #40a9ff;
}

.compile-btn:disabled {
  background: #d9d9d9;
  cursor: not-allowed;
}

.status-divider {
  width: 1px;
  height: 16px;
  background: var(--border, #e8e8e8);
  margin: 0 8px;
}

.memory-stats {
  display: flex;
  align-items: center;
  gap: 8px;
}

.tier-label {
  font-size: 10px;
  font-weight: 500;
  margin-right: 2px;
}

.tier-count {
  font-size: 12px;
}

.status-item.tier-core .tier-label { color: #3fb950; }
.status-item.tier-core .tier-count { color: #3fb950; }

.status-item.tier-1 .tier-label { color: #58a6ff; }
.status-item.tier-1 .tier-count { color: #58a6ff; }

.status-item.tier-2 .tier-label { color: #f0883e; }
.status-item.tier-2 .tier-count { color: #f0883e; }

.status-item.tier-3 .tier-label { color: #8b949e; }
.status-item.tier-3 .tier-count { color: #8b949e; }
</style>
