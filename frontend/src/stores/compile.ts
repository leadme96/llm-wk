/** 编译状态 Store */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { getCompileStatus, startCompile, getCompileStreamUrl } from '@/api'

export interface CompileMessage {
  type: 'info' | 'success' | 'error'
  message: string
  timestamp: number
}

export const useCompileStore = defineStore('compile', () => {
  const isCompiling = ref(false)
  const messages = ref<CompileMessage[]>([])
  const error = ref<string | null>(null)
  const eventSource = ref<EventSource | null>(null)

  const lastCompileTime = computed(() => {
    const successMsg = [...messages.value].reverse().find(m => m.type === 'success')
    return successMsg?.timestamp || null
  })

  async function loadStatus() {
    try {
      const status = await getCompileStatus()
      isCompiling.value = status.is_compiling
    } catch (e) {
      console.error('Failed to load compile status:', e)
    }
  }

  function connectStream() {
    if (eventSource.value) {
      eventSource.value.close()
    }

    eventSource.value = new EventSource(getCompileStreamUrl())

    eventSource.value.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        addMessage(data.type || 'info', data.message)
      } catch {
        addMessage('info', event.data)
      }
    }

    eventSource.value.onerror = () => {
      error.value = 'SSE 连接失败'
      disconnectStream()
    }
  }

  function disconnectStream() {
    if (eventSource.value) {
      eventSource.value.close()
      eventSource.value = null
    }
  }

  function addMessage(type: CompileMessage['type'], message: string) {
    messages.value.push({
      type,
      message,
      timestamp: Date.now(),
    })
    // Keep last 100 messages
    if (messages.value.length > 100) {
      messages.value = messages.value.slice(-100)
    }
  }

  function clearMessages() {
    messages.value = []
  }

  async function start(mode: string = 'incremental') {
    isCompiling.value = true
    error.value = null
    addMessage('info', `开始${mode === 'full' ? '全量' : '增量'}编译...`)

    try {
      const result = await startCompile(mode)
      if (!result.ok) {
        throw new Error('启动编译失败')
      }
    } catch (e: any) {
      error.value = e.message
      addMessage('error', e.message)
      isCompiling.value = false
    }
  }

  return {
    isCompiling,
    messages,
    error,
    lastCompileTime,
    loadStatus,
    connectStream,
    disconnectStream,
    addMessage,
    clearMessages,
    start,
  }
})
