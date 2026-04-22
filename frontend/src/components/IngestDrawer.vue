<template>
  <div class="drawer-overlay" @click.self="$emit('close')">
    <div class="drawer">
      <div class="drawer-header">
        <h3>添加内容</h3>
        <button class="close-btn" @click="$emit('close')">×</button>
      </div>

      <div class="drawer-tabs">
        <button
          v-for="tab in tabs"
          :key="tab.id"
          :class="['tab', { active: activeTab === tab.id }]"
          @click="activeTab = tab.id"
        >
          {{ tab.label }}
        </button>
      </div>

      <div class="drawer-body">
        <!-- URL Tab -->
        <div v-if="activeTab === 'url'" class="tab-content">
          <textarea
            v-model="urls"
            placeholder="输入网页 URL（每行一个）..."
            rows="5"
          ></textarea>
          <button class="btn btn-primary" @click="fetchUrls" :disabled="loading">
            {{ loading ? '抓取中...' : '抓取并编译' }}
          </button>
        </div>

        <!-- Video Tab -->
        <div v-if="activeTab === 'video'" class="tab-content">
          <input
            v-model="videoUrl"
            type="text"
            placeholder="视频 URL（支持 B站/YouTube）"
          />
          <div class="form-row">
            <label>字幕语言</label>
            <select v-model="subtitleLang">
              <option value="zh">中文</option>
              <option value="en">英文</option>
              <option value="auto">自动</option>
            </select>
          </div>
          <p class="hint">视频字幕提取功能需要安装 yt-dlp 和 Whisper</p>
          <button class="btn btn-primary" @click="fetchVideo" :disabled="loading">
            {{ loading ? '提取中...' : '提取字幕' }}
          </button>
        </div>

        <!-- PDF Tab -->
        <div v-if="activeTab === 'pdf'" class="tab-content">
          <div
            class="drop-zone"
            :class="{ dragging: isDragging }"
            @dragover.prevent="isDragging = true"
            @dragleave="isDragging = false"
            @drop.prevent="handleDrop"
            @click="selectFiles"
          >
            <div class="drop-icon">📄</div>
            <div class="drop-text">拖拽 PDF 文件到这里，或点击选择</div>
            <div v-if="selectedFile" class="selected-file">{{ selectedFile.name }}</div>
          </div>
          <button
            class="btn btn-primary"
            @click="uploadPdf"
            :disabled="!selectedFile || uploading"
          >
            {{ uploading ? `上传中 ${progress}%` : '上传并编译' }}
          </button>
        </div>

        <!-- Compile Log -->
        <div v-if="compileLog.length" class="compile-log">
          <div
            v-for="(log, i) in compileLog"
            :key="i"
            :class="['log-item', log.type]"
          >
            {{ log.message }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useFileUpload } from '@/composables'

const emit = defineEmits<{
  close: []
}>()

const tabs = [
  { id: 'url', label: '网页URL' },
  { id: 'video', label: '视频字幕' },
  { id: 'pdf', label: '上传PDF' },
]

const activeTab = ref('url')
const loading = ref(false)
const compileLog = ref<{ type: string; message: string }[]>([])

// URL state
const urls = ref('')

// Video state
const videoUrl = ref('')
const subtitleLang = ref('auto')

// PDF state
const selectedFile = ref<File | null>(null)
const isDragging = ref(false)
const { isUploading: uploading, progress, upload } = useFileUpload('/api/pdf/upload', {
  accept: '.pdf',
  maxSizeMB: 50,
})

async function fetchUrls() {
  const urlList = urls.value.split('\n').map(u => u.trim()).filter(Boolean)
  if (!urlList.length) return

  loading.value = true
  compileLog.value = []

  for (const url of urlList) {
    compileLog.value.push({ type: 'info', message: `抓取 ${url}...` })
    // TODO: Implement URL fetch API
    compileLog.value.push({ type: 'success', message: `完成` })
  }

  loading.value = false
}

async function fetchVideo() {
  if (!videoUrl.value.trim()) return

  loading.value = true
  compileLog.value = [{ type: 'info', message: '提取视频字幕...' }]

  // TODO: Implement video subtitle extraction
  compileLog.value.push({ type: 'error', message: '视频字幕提取功能暂未实现' })

  loading.value = false
}

function selectFiles() {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.pdf'
  input.onchange = () => {
    selectedFile.value = input.files?.[0] || null
  }
  input.click()
}

function handleDrop(e: DragEvent) {
  isDragging.value = false
  const file = e.dataTransfer?.files?.[0]
  if (file && file.type === 'application/pdf') {
    selectedFile.value = file
  }
}

async function uploadPdf() {
  if (!selectedFile.value) return

  compileLog.value = [{ type: 'info', message: '上传 PDF...' }]

  const result = await upload(selectedFile.value)

  if (result.success) {
    compileLog.value.push({ type: 'success', message: `上传成功: ${result.filename}` })
    compileLog.value.push({ type: 'info', message: '编译中...' })
    // TODO: Trigger compile
  } else {
    compileLog.value.push({ type: 'error', message: result.error || '上传失败' })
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

.drawer-tabs {
  display: flex;
  border-bottom: 1px solid var(--border);
}

.tab {
  flex: 1;
  padding: 12px;
  background: none;
  border: none;
  border-bottom: 2px solid transparent;
  cursor: pointer;
  color: var(--text2);
  font-size: 14px;
}

.tab.active {
  color: var(--accent);
  border-bottom-color: var(--accent);
}

.drawer-body {
  flex: 1;
  overflow: auto;
  padding: 20px;
}

.tab-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

textarea,
input[type="text"],
select {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--bg1);
  color: var(--text1);
  font-size: 14px;
}

textarea {
  resize: vertical;
}

.form-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.form-row label {
  font-size: 14px;
  color: var(--text2);
}

.form-row select {
  width: auto;
}

.hint {
  font-size: 12px;
  color: var(--text3);
}

.drop-zone {
  border: 2px dashed var(--border);
  border-radius: 8px;
  padding: 32px;
  text-align: center;
  cursor: pointer;
  transition: all 0.2s;
}

.drop-zone:hover,
.drop-zone.dragging {
  border-color: var(--accent);
  background: var(--bg1);
}

.drop-icon {
  font-size: 32px;
  margin-bottom: 8px;
}

.drop-text {
  font-size: 14px;
  color: var(--text2);
}

.selected-file {
  margin-top: 12px;
  font-size: 14px;
  color: var(--accent);
}

.compile-log {
  margin-top: 20px;
  padding: 12px;
  background: var(--bg1);
  border-radius: 6px;
  font-size: 13px;
  font-family: monospace;
}

.log-item {
  padding: 4px 0;
}

.log-item.info { color: var(--text2); }
.log-item.success { color: var(--success); }
.log-item.error { color: var(--error); }
</style>
