<template>
  <div class="overlay">
    <div class="setup-card">
      <h2>欢迎使用 LLM 知识库</h2>
      <p class="hint">请输入你的 Anthropic API Key，密钥仅保存在本地 config.yaml</p>

      <div class="form-group">
        <label>API Key</label>
        <input
          v-model="apiKey"
          type="password"
          placeholder="sk-ant-..."
        />
      </div>

      <div class="form-group">
        <label>Base URL (可选)</label>
        <input
          v-model="baseUrl"
          type="text"
          placeholder="自定义 API 端点"
        />
      </div>

      <button class="btn btn-primary btn-block" @click="testAndSave" :disabled="testing">
        {{ testing ? '测试中...' : '测试连接' }}
      </button>

      <div v-if="result" :class="['result', result.ok ? 'success' : 'error']">
        {{ result.ok ? `✓ 连接成功 (${result.model}, ${result.latency_ms}ms)` : `✗ ${result.error}` }}
      </div>

      <button class="btn btn-link" @click="skipSetup">跳过配置</button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useConfigStore } from '@/stores'

const emit = defineEmits<{
  done: []
}>()

const configStore = useConfigStore()

const apiKey = ref('')
const baseUrl = ref('')
const testing = ref(false)
const result = ref<{ ok: boolean; model?: string; latency_ms?: number; error?: string } | null>(null)

async function testAndSave() {
  testing.value = true
  result.value = null

  try {
    // Save config first
    await configStore.save({
      api_key: apiKey.value || undefined,
      base_url: baseUrl.value || undefined,
    })

    // Test connection
    const testResult = await configStore.test()
    result.value = testResult

    if (testResult.ok) {
      setTimeout(() => {
        emit('done')
      }, 1000)
    }
  } catch (e: any) {
    result.value = { ok: false, error: e.message }
  } finally {
    testing.value = false
  }
}

function skipSetup() {
  emit('done')
}
</script>

<style scoped>
.overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 200;
}

.setup-card {
  width: 400px;
  background: var(--bg0);
  border-radius: 12px;
  padding: 32px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.2);
}

.setup-card h2 {
  margin: 0 0 8px 0;
  font-size: 20px;
  text-align: center;
}

.hint {
  text-align: center;
  color: var(--text2);
  font-size: 14px;
  margin-bottom: 24px;
}

.form-group {
  margin-bottom: 16px;
}

.form-group label {
  display: block;
  font-size: 14px;
  margin-bottom: 6px;
  color: var(--text1);
}

.form-group input {
  width: 100%;
  padding: 12px;
  font-size: 14px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--bg1);
  color: var(--text1);
}

.btn-block {
  width: 100%;
  margin-top: 8px;
}

.result {
  margin-top: 16px;
  padding: 12px;
  text-align: center;
  border-radius: 6px;
  font-size: 14px;
}

.result.success {
  background: rgba(34, 197, 94, 0.1);
  color: var(--success);
}

.result.error {
  background: rgba(239, 68, 68, 0.1);
  color: var(--error);
}

.btn-link {
  display: block;
  width: 100%;
  margin-top: 16px;
  background: none;
  border: none;
  color: var(--text2);
  font-size: 14px;
  cursor: pointer;
  text-align: center;
}

.btn-link:hover {
  color: var(--text1);
}
</style>
