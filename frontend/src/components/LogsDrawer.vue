<template>
  <div class="drawer-overlay" @click.self="$emit('close')">
    <div class="drawer">
      <div class="drawer-header">
        <h3>系统日志</h3>
        <button class="close-btn" @click="$emit('close')">×</button>
      </div>

      <div class="drawer-toolbar">
        <div class="level-tabs">
          <button
            v-for="lvl in levels"
            :key="lvl"
            :class="['level-tab', { active: currentLevel === lvl }]"
            @click="setLevel(lvl)"
          >
            {{ lvl }}
          </button>
        </div>
        <label class="auto-scroll">
          <input type="checkbox" v-model="autoScroll" />
          自动滚动
        </label>
      </div>

      <div class="drawer-body">
        <div ref="logContainer" class="log-container">
          <div
            v-for="(log, i) in filteredLogs"
            :key="i"
            :class="['log-line', log.level.toLowerCase()]"
          >
            <span class="log-time">{{ formatTime(log.timestamp) }}</span>
            <span class="log-level">[{{ log.level }}]</span>
            <span class="log-msg">{{ log.message }}</span>
          </div>
          <div v-if="filteredLogs.length === 0" class="empty-logs">
            暂无日志
          </div>
        </div>

        <div class="drawer-footer">
          <button class="btn" @click="clearLogs">清空日志</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { useLogsStore } from '@/stores'

const emit = defineEmits<{
  close: []
}>()

const logsStore = useLogsStore()
const logContainer = ref<HTMLElement | null>(null)

const levels = ['ALL', 'DEBUG', 'INFO', 'WARN', 'ERROR'] as const
const currentLevel = ref<'ALL' | 'DEBUG' | 'INFO' | 'WARN' | 'ERROR'>('ALL')
const autoScroll = ref(true)

const filteredLogs = computed(() => {
  if (currentLevel.value === 'ALL') {
    return logsStore.logs
  }
  return logsStore.logs.filter(log => log.level === currentLevel.value)
})

function formatTime(ts: number) {
  return new Date(ts).toLocaleTimeString()
}

function setLevel(level: typeof currentLevel.value) {
  currentLevel.value = level
}

function clearLogs() {
  logsStore.clearLogs()
}

// Auto scroll to bottom
watch(() => filteredLogs.value.length, async () => {
  if (autoScroll.value && logContainer.value) {
    await nextTick()
    logContainer.value.scrollTop = logContainer.value.scrollHeight
  }
})

onMounted(() => {
  logsStore.connectStream()
})

onUnmounted(() => {
  logsStore.disconnectStream()
})
</script>

<style scoped>
.drawer-overlay {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  left: 0;
  background: rgba(0, 0, 0, 0.3);
  display: flex;
  justify-content: flex-end;
  z-index: 100;
}

.drawer {
  width: 500px;
  background: var(--bg0);
  border-left: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  animation: slideIn 0.2s ease-out;
}

@keyframes slideIn {
  from { transform: translateX(100%); }
  to { transform: translateX(0); }
}

.drawer-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid var(--border);
}

.drawer-header h3 {
  margin: 0;
  font-size: 16px;
}

.close-btn {
  background: none;
  border: none;
  font-size: 24px;
  color: var(--text2);
  cursor: pointer;
  line-height: 1;
}

.drawer-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border);
  background: var(--bg1);
}

.level-tabs {
  display: flex;
  gap: 4px;
}

.level-tab {
  padding: 4px 10px;
  font-size: 12px;
  border: none;
  border-radius: 4px;
  background: var(--bg0);
  color: var(--text2);
  cursor: pointer;
}

.level-tab.active {
  background: var(--accent);
  color: white;
}

.auto-scroll {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text2);
}

.drawer-body {
  flex: 1;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.log-container {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
  font-family: monospace;
  font-size: 12px;
  background: var(--bg1);
}

.log-line {
  padding: 4px 0;
  display: flex;
  gap: 8px;
}

.log-time {
  color: var(--text3);
  flex-shrink: 0;
}

.log-level {
  flex-shrink: 0;
  width: 60px;
}

.log-line.debug .log-level { color: var(--text3); }
.log-line.info .log-level { color: var(--accent); }
.log-line.warn .log-level { color: var(--warning); }
.log-line.error .log-level { color: var(--error); }

.log-msg {
  flex: 1;
  word-break: break-all;
}

.empty-logs {
  text-align: center;
  color: var(--text3);
  padding: 24px;
}

.drawer-footer {
  padding: 12px 16px;
  border-top: 1px solid var(--border);
}
</style>
