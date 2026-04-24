<template>
  <div class="settings-page">
    <TopBar
      @search="handleSearch"
      @openIngest="openDrawer('ingest')"
      @openGenerate="openDrawer('generate')"
      @openChat="openDrawer('chat')"
      @openSettings="openDrawer('settings')"
    />
    <div class="main-content">
      <div class="settings-panel">
        <h2>设置</h2>

        <div class="settings-section">
          <h3>API 配置</h3>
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
          <div class="form-actions">
            <button class="btn" @click="testConnection" :disabled="testing">
              {{ testing ? '测试中...' : '测试连接' }}
            </button>
            <span v-if="testResult" :class="['test-result', testResult.ok ? 'success' : 'error']">
              {{ testResult.ok ? `✓ ${testResult.model} (${testResult.latency_ms}ms)` : `✗ ${testResult.error}` }}
            </span>
          </div>
        </div>

        <div class="settings-section">
          <h3>编译设置</h3>
          <div class="form-group checkbox">
            <input type="checkbox" v-model="form.git_auto_commit" id="git_auto_commit" />
            <label for="git_auto_commit">编译后自动 git commit</label>
          </div>
          <div class="form-group">
            <label>最大文件大小 (KB)</label>
            <input v-model.number="form.max_file_size_kb" type="number" min="10" max="500" />
          </div>
        </div>

        <div class="form-actions">
          <button class="btn btn-primary" @click="saveSettings" :disabled="saving">
            {{ saving ? '保存中...' : '保存设置' }}
          </button>
          <span v-if="saveMessage" class="save-message">{{ saveMessage }}</span>
        </div>
      </div>
    </div>
    <StatusBar />

    <!-- Drawers -->
    <IngestDrawer v-if="drawer.ingest" @close="closeDrawer('ingest')" />
    <GenerateDrawer v-if="drawer.generate" @close="closeDrawer('generate')" />
    <SettingsDrawer v-if="drawer.settings" @close="closeDrawer('settings')" />
    <ChatDrawer v-if="drawer.chat" @close="closeDrawer('chat')" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import TopBar from '@/components/TopBar.vue'
import StatusBar from '@/components/StatusBar.vue'
import IngestDrawer from '@/components/IngestDrawer.vue'
import GenerateDrawer from '@/components/GenerateDrawer.vue'
import SettingsDrawer from '@/components/SettingsDrawer.vue'
import ChatDrawer from '@/components/ChatDrawer.vue'
import { useConfigStore } from '@/stores'
import { testConfig, setConfig } from '@/api'

const router = useRouter()
const configStore = useConfigStore()

const form = reactive({
  auth_mode: 'auto',
  api_key: '',
  base_url: '',
  git_auto_commit: false,
  max_file_size_kb: 50,
})

const testing = ref(false)
const saving = ref(false)
const testResult = ref<{ ok: boolean; model?: string; latency_ms?: number; error?: string } | null>(null)
const saveMessage = ref('')

const drawer = ref({
  ingest: false,
  generate: false,
  settings: false,
  chat: false,
})

function openDrawer(name: keyof typeof drawer.value) {
  drawer.value[name] = true
}

function closeDrawer(name: keyof typeof drawer.value) {
  drawer.value[name] = false
}

onMounted(async () => {
  await configStore.load()
  if (configStore.config) {
    form.auth_mode = configStore.config.auth_mode || 'auto'
    form.api_key = configStore.config.api_key || ''
    form.base_url = configStore.config.base_url || ''
    form.git_auto_commit = configStore.config.compile?.git_auto_commit || false
    form.max_file_size_kb = configStore.config.compile?.max_file_size_kb || 50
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
        max_file_size_kb: form.max_file_size_kb,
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

function handleSearch(query: string) {
  router.push({ path: '/search', query: { q: query } })
}
</script>

<style scoped>
.settings-page {
  display: flex;
  flex-direction: column;
  height: 100vh;
}

.main-content {
  flex: 1;
  overflow: auto;
  padding: 24px;
  background: var(--bg1);
}

.settings-panel {
  max-width: 600px;
  margin: 0 auto;
}

.settings-panel h2 {
  margin-bottom: 24px;
}

.settings-section {
  background: var(--bg0);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 20px;
}

.settings-section h3 {
  font-size: 14px;
  color: var(--text2);
  margin-bottom: 16px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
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

.form-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.test-result {
  font-size: 14px;
}

.test-result.success {
  color: var(--success);
}

.test-result.error {
  color: var(--error);
}

.save-message {
  font-size: 14px;
  color: var(--success);
}
</style>
