<template>
  <div class="drawer-overlay" @click.self="$emit('close')">
    <div class="drawer">
      <div class="drawer-header">
        <h3>设置</h3>
        <button class="close-btn" @click="$emit('close')">×</button>
      </div>

      <div class="drawer-body">
        <div class="settings-section">
          <h4>API 配置</h4>
          <div class="form-group">
            <label>认证模式</label>
            <select v-model="form.auth_mode">
              <option value="auto">自动检测</option>
              <option value="local">本地 API Key</option>
              <option value="cc">Claude Code</option>
            </select>
          </div>
          <div class="form-group">
            <label>API Key</label>
            <input
              v-model="form.api_key"
              type="password"
              placeholder="留空使用 Claude Code 认证"
            />
          </div>
          <div class="form-group">
            <label>Base URL</label>
            <input
              v-model="form.base_url"
              type="text"
              placeholder="自定义 API 端点"
            />
          </div>
          <button class="btn btn-block" @click="testConnection" :disabled="testing">
            {{ testing ? '测试中...' : '测试连接' }}
          </button>
          <div v-if="testResult" :class="['test-result', testResult.ok ? 'success' : 'error']">
            {{ testResult.ok ? `✓ ${testResult.model} (${testResult.latency_ms}ms)` : `✗ ${testResult.error}` }}
          </div>
        </div>

        <div class="settings-section">
          <h4>编译设置</h4>
          <div class="form-group checkbox">
            <input type="checkbox" v-model="form.git_auto_commit" id="git_auto_commit" />
            <label for="git_auto_commit">编译后自动 git commit</label>
          </div>
        </div>

        <div class="settings-section">
          <h4>记忆设置</h4>
          <div class="form-group">
            <label>冷静期（天）</label>
            <input
              v-model.number="form.memory_cooldown_days"
              type="number"
              min="1"
              max="30"
              placeholder="7"
            />
          </div>
          <div class="form-group">
            <label>归档阈值</label>
            <input
              v-model.number="form.archive_threshold"
              type="number"
              min="0"
              max="1"
              step="0.05"
              placeholder="0.1"
            />
          </div>
          <div class="form-group">
            <label>半衰期（小时）</label>
            <input
              v-model.number="form.half_life_hours"
              type="number"
              min="24"
              max="2160"
              placeholder="720"
            />
          </div>
          <p class="hint">半衰期越长，知识衰减越慢</p>
        </div>

        <button class="btn btn-primary btn-block" @click="saveSettings" :disabled="saving">
          {{ saving ? '保存中...' : '保存设置' }}
        </button>
        <div v-if="saveMessage" class="save-message">{{ saveMessage }}</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, onMounted } from 'vue'
import { useConfigStore } from '@/stores'
import { testConfig, setConfig } from '@/api'

const emit = defineEmits<{
  close: []
}>()

const configStore = useConfigStore()

const form = reactive({
  auth_mode: 'auto',
  api_key: '',
  base_url: '',
  git_auto_commit: false,
  memory_cooldown_days: 7,
  archive_threshold: 0.1,
  half_life_hours: 720,
})

const testing = ref(false)
const saving = ref(false)
const testResult = ref<{ ok: boolean; model?: string; latency_ms?: number; error?: string } | null>(null)
const saveMessage = ref('')

onMounted(async () => {
  if (configStore.config) {
    form.auth_mode = configStore.config.auth_mode || 'auto'
    form.api_key = configStore.config.api_key || ''
    form.base_url = configStore.config.base_url || ''
    form.git_auto_commit = configStore.config.git_auto_commit || false
  }
})

async function testConnection() {
  testing.value = true
  testResult.value = null
  try {
    testResult.value = await testConfig()
  } catch (e: any) {
    testResult.value = { ok: false, error: e.message }
  } finally {
    testing.value = false
  }
}

async function saveSettings() {
  saving.value = true
  saveMessage.value = ''
  try {
    await setConfig({
      auth_mode: form.auth_mode,
      api_key: form.api_key || undefined,
      base_url: form.base_url || undefined,
      compile: {
        git_auto_commit: form.git_auto_commit,
        max_file_size_kb: 50,
      },
    })
    saveMessage.value = '已保存'
    setTimeout(() => { saveMessage.value = '' }, 2000)
  } catch (e: any) {
    saveMessage.value = `保存失败: ${e.message}`
  } finally {
    saving.value = false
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
  width: 360px;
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

.settings-section {
  margin-bottom: 24px;
}

.settings-section h4 {
  font-size: 12px;
  color: var(--text2);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 16px;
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

.form-group input,
.form-group select {
  width: 100%;
  padding: 10px 12px;
  font-size: 14px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--bg1);
  color: var(--text1);
}

.form-group.checkbox {
  display: flex;
  align-items: center;
  gap: 8px;
}

.form-group.checkbox input {
  width: auto;
}

.form-group.checkbox label {
  margin: 0;
}

.btn-block {
  width: 100%;
  margin-top: 8px;
}

.test-result {
  margin-top: 12px;
  font-size: 14px;
  text-align: center;
}

.test-result.success {
  color: var(--success);
}

.test-result.error {
  color: var(--error);
}

.save-message {
  margin-top: 12px;
  font-size: 14px;
  text-align: center;
  color: var(--success);
}

.hint {
  font-size: 11px;
  color: var(--text2);
  margin: -8px 0 16px;
}
</style>
