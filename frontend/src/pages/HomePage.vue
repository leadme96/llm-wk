<template>
  <div class="home-page">
    <TopBar
      @search="handleSearch"
      @openIngest="openDrawer('ingest')"
      @openGenerate="openDrawer('generate')"
      @openChat="openDrawer('chat')"
      @openSettings="openDrawer('settings')"
    />
    <div class="main-content">
      <GraphView @nodeClick="openEntry" />
      <Sidebar
        v-if="sidebarOpen"
        ref="sidebarRef"
        :mode="sidebarMode"
        :entry-name="selectedEntry"
        @close="closeSidebar"
        @openEntry="openEntry"
      />
    </div>
    <StatusBar />

    <!-- Drawers -->
    <IngestDrawer v-if="drawer.ingest" @close="closeDrawer('ingest')" />
    <GenerateDrawer v-if="drawer.generate" @close="closeDrawer('generate')" />
    <SettingsDrawer v-if="drawer.settings" @close="closeDrawer('settings')" />
    <ChatDrawer v-if="drawer.chat" @close="closeDrawer('chat')" />
    <SetupOverlay v-if="showSetup" @done="showSetup = false" />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import TopBar from '@/components/TopBar.vue'
import GraphView from '@/components/GraphView.vue'
import Sidebar from '@/components/Sidebar.vue'
import StatusBar from '@/components/StatusBar.vue'
import IngestDrawer from '@/components/IngestDrawer.vue'
import GenerateDrawer from '@/components/GenerateDrawer.vue'
import SettingsDrawer from '@/components/SettingsDrawer.vue'
import ChatDrawer from '@/components/ChatDrawer.vue'
import SetupOverlay from '@/components/SetupOverlay.vue'
import { useGraphStore, useConfigStore } from '@/stores'

const router = useRouter()
const graphStore = useGraphStore()
const configStore = useConfigStore()

const sidebarOpen = ref(false)
const sidebarMode = ref<'entry' | 'search' | 'ask'>('entry')
const selectedEntry = ref<string | null>(null)
const sidebarRef = ref<InstanceType<typeof Sidebar> | null>(null)
const showSetup = ref(false)

const drawer = ref({
  ingest: false,
  generate: false,
  settings: false,
  chat: false,
})

function openDrawer(name: keyof typeof drawer.value) {
  closeSidebar()
  drawer.value[name] = true
}

function closeDrawer(name: keyof typeof drawer.value) {
  drawer.value[name] = false
}

onMounted(async () => {
  await configStore.load()
  await graphStore.load()

  // Show setup if no API key configured
  if (!configStore.hasApiKey) {
    showSetup.value = true
  }
})

async function handleSearch(query: string) {
  if (!query.trim()) {
    closeSidebar()
    return
  }

  const isQuestion = query.length > 15

  if (isQuestion) {
    sidebarMode.value = 'ask'
    sidebarOpen.value = true
    // Wait for sidebar to mount then load ask
    setTimeout(() => {
      sidebarRef.value?.loadAsk(query)
    }, 50)
  } else {
    sidebarMode.value = 'search'
    sidebarOpen.value = true
    // Wait for sidebar to mount then load search
    setTimeout(() => {
      sidebarRef.value?.loadSearch(query)
    }, 50)
  }
}

function openEntry(name: string) {
  router.push(`/entry/${encodeURIComponent(name)}`)
}

function closeSidebar() {
  sidebarOpen.value = false
  selectedEntry.value = null
  graphStore.selectNode(null)
}
</script>

<style scoped>
.home-page {
  display: flex;
  flex-direction: column;
  height: 100vh;
}

.main-content {
  display: flex;
  flex: 1;
  overflow: hidden;
}
</style>
