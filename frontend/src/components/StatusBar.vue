<template>
  <footer class="status-bar">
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
  pollTimer = setInterval(updateStatus, 8000)
})

onUnmounted(() => {
  clearInterval(pollTimer)
})
</script>
