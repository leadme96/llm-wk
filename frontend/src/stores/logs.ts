/** 日志 Store */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { getLogStreamUrl } from '@/api'

export interface LogEntry {
  level: 'DEBUG' | 'INFO' | 'WARN' | 'ERROR'
  message: string
  timestamp: number
}

export const useLogsStore = defineStore('logs', () => {
  const logs = ref<LogEntry[]>([])
  const level = ref<LogEntry['level'] | 'ALL'>('ALL')
  const autoScroll = ref(true)
  const eventSource = ref<EventSource | null>(null)

  const filteredLogs = computed(() => {
    if (level.value === 'ALL') {
      return logs.value
    }
    return logs.value.filter(log => log.level === level.value)
  })

  function connectStream() {
    if (eventSource.value) {
      eventSource.value.close()
    }

    const url = level.value !== 'ALL' ? getLogStreamUrl(level.value) : getLogStreamUrl()
    eventSource.value = new EventSource(url)

    eventSource.value.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        addLog(data.level || 'INFO', data.message)
      } catch {
        addLog('INFO', event.data)
      }
    }

    eventSource.value.onerror = () => {
      addLog('ERROR', 'SSE 连接失败')
      disconnectStream()
    }
  }

  function disconnectStream() {
    if (eventSource.value) {
      eventSource.value.close()
      eventSource.value = null
    }
  }

  function addLog(level: LogEntry['level'], message: string) {
    logs.value.push({
      level,
      message,
      timestamp: Date.now(),
    })
    // Keep last 500 logs
    if (logs.value.length > 500) {
      logs.value = logs.value.slice(-500)
    }
  }

  function clearLogs() {
    logs.value = []
  }

  function setLevel(newLevel: LogEntry['level'] | 'ALL') {
    level.value = newLevel
    // Reconnect with new level filter
    if (eventSource.value) {
      connectStream()
    }
  }

  return {
    logs,
    level,
    autoScroll,
    filteredLogs,
    connectStream,
    disconnectStream,
    addLog,
    clearLogs,
    setLevel,
  }
})
