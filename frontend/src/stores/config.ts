import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { Config } from '@/types'
import { getConfig, setConfig as apiSetConfig, testConfig as apiTestConfig } from '@/api'

export const useConfigStore = defineStore('config', () => {
  const config = ref<Config>({
    api_key_set: false,
    model: '',
    language: 'zh',
    git_auto_commit: false,
    base_url: '',
    auth_mode: 'auto',
  })
  const loading = ref(false)

  const hasApiKey = computed(() => config.value.api_key_set)

  async function load() {
    loading.value = true
    try {
      config.value = await getConfig()
    } finally {
      loading.value = false
    }
  }

  async function save(updates: Partial<Config>) {
    await apiSetConfig(updates)
    Object.assign(config.value, updates)
  }

  async function test(): Promise<{ ok: boolean; model?: string; latency_ms?: number; error?: string }> {
    return apiTestConfig()
  }

  return { config, loading, hasApiKey, load, save, test }
})
