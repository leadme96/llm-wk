/** SSE 连接封装 */
import { ref, onUnmounted, type Ref } from 'vue'

export interface SSEOptions {
  onMessage?: (data: any) => void
  onError?: (error: Event) => void
  onOpen?: () => void
}

export function useSSE(url: string | Ref<string>, options: SSEOptions = {}) {
  const isConnected = ref(false)
  const error = ref<string | null>(null)
  let eventSource: EventSource | null = null

  function connect() {
    disconnect()

    const targetUrl = typeof url === 'string' ? url : url.value
    eventSource = new EventSource(targetUrl)

    eventSource.onopen = () => {
      isConnected.value = true
      error.value = null
      options.onOpen?.()
    }

    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        options.onMessage?.(data)
      } catch {
        options.onMessage?.(event.data)
      }
    }

    eventSource.onerror = (e) => {
      error.value = 'SSE 连接错误'
      options.onError?.(e)
    }
  }

  function disconnect() {
    if (eventSource) {
      eventSource.close()
      eventSource = null
    }
    isConnected.value = false
  }

  onUnmounted(() => {
    disconnect()
  })

  return {
    isConnected,
    error,
    connect,
    disconnect,
  }
}
