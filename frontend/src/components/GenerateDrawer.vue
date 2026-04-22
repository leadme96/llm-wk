<template>
  <div class="drawer-overlay" @click.self="$emit('close')">
    <div class="drawer">
      <div class="drawer-header">
        <h3>生成内容</h3>
        <button class="close-btn" @click="$emit('close')">×</button>
      </div>

      <div class="drawer-body">
        <!-- 后台任务状态 -->
        <div v-if="compileStatus.running" class="task-status running">
          <div class="status-header">
            <span class="status-icon">🔄</span>
            <span>后台编译进行中...</span>
          </div>
          <div class="status-detail">
            <span>待编译: {{ compileStatus.pending }} 个文件</span>
          </div>
        </div>
        <div v-else-if="compileStatus.pending > 0" class="task-status pending">
          <div class="status-header">
            <span class="status-icon">📋</span>
            <span>有 {{ compileStatus.pending }} 个文件待编译</span>
          </div>
          <button class="btn btn-sm" @click="startCompile">开始编译</button>
        </div>

        <div class="form-group">
          <label>主题关键词</label>
          <input
            v-model="topic"
            type="text"
            placeholder="输入主题关键词..."
          />
        </div>

        <div class="form-group">
          <label>生成类型</label>
          <div class="radio-group">
            <label class="radio-item">
              <input type="radio" v-model="genType" value="report" />
              完整报告
            </label>
            <label class="radio-item">
              <input type="radio" v-model="genType" value="slides" />
              Marp 幻灯片
            </label>
            <label class="radio-item">
              <input type="radio" v-model="genType" value="brief" />
              一段话摘要
            </label>
          </div>
        </div>

        <button
          class="btn btn-primary btn-block"
          @click="generate"
          :disabled="!topic || generating"
        >
          {{ generating ? '生成中...' : '生成' }}
        </button>

        <div v-if="result" class="result-section">
          <h4>生成结果</h4>
          <div class="result-content" v-html="resultHtml"></div>
        </div>

        <div class="stub-section">
          <h4>Stub 填充</h4>
          <div v-if="loadingStubs" class="loading-text">加载中...</div>
          <div v-else-if="stubs.length === 0" class="empty-text">暂无待填充的 stub</div>
          <div v-else>
            <div class="stub-list">
              <div v-for="stub in stubs" :key="stub" class="stub-item">
                {{ stub }}
              </div>
            </div>
            <button
              class="btn btn-block"
              @click="fillAllStubs"
              :disabled="fillingStubs"
            >
              {{ fillingStubs ? '填充中...' : `填充全部 (${stubs.length})` }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { marked } from 'marked'

const emit = defineEmits<{
  close: []
}>()

const topic = ref('')
const genType = ref<'report' | 'slides' | 'brief'>('report')
const generating = ref(false)
const result = ref('')
const stubs = ref<string[]>([])
const loadingStubs = ref(false)
const fillingStubs = ref(false)

// 后台任务状态
const compileStatus = ref({
  running: false,
  pending: 0,
  lastRun: null as string | null,
})
let statusInterval: ReturnType<typeof setInterval> | null = null

const resultHtml = computed(() => {
  return marked(result.value) as string
})

onMounted(async () => {
  await loadStubs()
  await checkCompileStatus()
  // 定时检查任务进度（每 5 秒）
  statusInterval = setInterval(checkCompileStatus, 5000)
})

onUnmounted(() => {
  if (statusInterval) {
    clearInterval(statusInterval)
  }
})

async function checkCompileStatus() {
  try {
    const res = await fetch('/api/compile/status')
    const data = await res.json()
    compileStatus.value = {
      running: data.running || false,
      pending: data.files_pending || 0,
      lastRun: data.last_run || null,
    }
  } catch (e) {
    console.error('Failed to check compile status:', e)
  }
}

async function startCompile() {
  try {
    await fetch('/api/compile', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: 'incremental' }),
    })
    // 立即刷新状态
    await checkCompileStatus()
  } catch (e) {
    console.error('Failed to start compile:', e)
  }
}

async function loadStubs() {
  loadingStubs.value = true
  try {
    const res = await fetch('/api/stubs')
    const data = await res.json()
    stubs.value = data.stubs || []
  } catch (e) {
    stubs.value = []
  } finally {
    loadingStubs.value = false
  }
}

async function generate() {
  if (!topic.value.trim()) return

  generating.value = true
  result.value = ''

  try {
    const res = await fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        topic: topic.value,
        type: genType.value,
      }),
    })
    const data = await res.json()
    result.value = data.content || ''
  } catch (e: any) {
    result.value = `生成失败: ${e.message}`
  } finally {
    generating.value = false
  }
}

async function fillAllStubs() {
  fillingStubs.value = true
  try {
    const res = await fetch('/api/stubs/fill', {
      method: 'POST',
    })
    await res.json()
    // Reload stubs
    await loadStubs()
  } catch (e) {
    console.error('Fill stubs failed:', e)
  } finally {
    fillingStubs.value = false
  }
}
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
  width: 400px;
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

.drawer-body {
  flex: 1;
  overflow: auto;
  padding: 20px;
}

.form-group {
  margin-bottom: 16px;
}

.form-group label {
  display: block;
  font-size: 14px;
  margin-bottom: 8px;
  color: var(--text1);
}

.form-group input[type="text"] {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--bg1);
  color: var(--text1);
  font-size: 14px;
}

.radio-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.radio-item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  cursor: pointer;
}

.btn-block {
  width: 100%;
}

.result-section {
  margin-top: 24px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
}

.result-section h4 {
  font-size: 14px;
  margin-bottom: 12px;
}

.result-content {
  padding: 12px;
  background: var(--bg1);
  border-radius: 6px;
  font-size: 14px;
  line-height: 1.6;
}

.stub-section {
  margin-top: 24px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
}

.stub-section h4 {
  font-size: 14px;
  margin-bottom: 12px;
}

.stub-list {
  max-height: 200px;
  overflow-y: auto;
  margin-bottom: 12px;
}

.stub-item {
  padding: 8px 12px;
  background: var(--bg1);
  border-radius: 4px;
  margin-bottom: 4px;
  font-size: 13px;
}

.loading-text,
.empty-text {
  font-size: 14px;
  color: var(--text2);
  text-align: center;
  padding: 12px;
}

.task-status {
  padding: 12px 16px;
  border-radius: 8px;
  margin-bottom: 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.task-status.running {
  background: linear-gradient(135deg, #e6f7ff 0%, #f0f5ff 100%);
  border: 1px solid #91d5ff;
}

.task-status.pending {
  background: #fffbe6;
  border: 1px solid #ffe58f;
}

.status-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 500;
}

.status-icon {
  font-size: 16px;
}

.status-detail {
  font-size: 12px;
  color: var(--text2);
  margin-top: 4px;
}

.btn-sm {
  padding: 4px 12px;
  font-size: 12px;
}
</style>
