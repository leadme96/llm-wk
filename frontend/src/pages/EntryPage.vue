<template>
  <div class="entry-page">
    <TopBar
      @search="handleSearch"
      @openIngest="openDrawer('ingest')"
      @openGenerate="openDrawer('generate')"
      @openSettings="openDrawer('settings')"
      @openLogs="openDrawer('logs')"
    />
    <div class="main-content">
      <div class="graph-placeholder">
        <button class="btn" @click="goHome">← 返回图谱</button>
      </div>
      <Sidebar
        v-if="entryLoaded"
        ref="sidebarRef"
        mode="entry"
        :entry-name="name"
        @close="goHome"
        @openEntry="openEntry"
      />
    </div>
    <StatusBar />

    <!-- Drawers -->
    <IngestDrawer v-if="drawer.ingest" @close="closeDrawer('ingest')" />
    <GenerateDrawer v-if="drawer.generate" @close="closeDrawer('generate')" />
    <SettingsDrawer v-if="drawer.settings" @close="closeDrawer('settings')" />
    <LogsDrawer v-if="drawer.logs" @close="closeDrawer('logs')" />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import TopBar from '@/components/TopBar.vue'
import Sidebar from '@/components/Sidebar.vue'
import StatusBar from '@/components/StatusBar.vue'
import IngestDrawer from '@/components/IngestDrawer.vue'
import GenerateDrawer from '@/components/GenerateDrawer.vue'
import SettingsDrawer from '@/components/SettingsDrawer.vue'
import LogsDrawer from '@/components/LogsDrawer.vue'
import { useGraphStore } from '@/stores'

const props = defineProps<{
  name: string
}>()

const router = useRouter()
const graphStore = useGraphStore()

const entryLoaded = ref(true)
const sidebarRef = ref<InstanceType<typeof Sidebar> | null>(null)

const drawer = ref({
  ingest: false,
  generate: false,
  settings: false,
  logs: false,
})

function openDrawer(name: keyof typeof drawer.value) {
  drawer.value[name] = true
}

function closeDrawer(name: keyof typeof drawer.value) {
  drawer.value[name] = false
}

onMounted(() => {
  graphStore.selectNode(props.name)
})

function goHome() {
  router.push('/')
}

function openEntry(entryName: string) {
  router.push(`/entry/${encodeURIComponent(entryName)}`)
}

function handleSearch(query: string) {
  router.push({ path: '/search', query: { q: query } })
}
</script>

<style scoped>
.entry-page {
  display: flex;
  flex-direction: column;
  height: 100vh;
}

.main-content {
  display: flex;
  flex: 1;
  overflow: hidden;
}

.graph-placeholder {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg1);
}
</style>
