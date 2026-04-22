<template>
  <div class="graph-container" ref="containerRef">
    <svg></svg>
    <div class="empty-hint" v-if="graphStore.nodeCount === 0 && !graphStore.loading">
      <h2>知识库为空</h2>
      <p>请先添加内容并编译</p>
    </div>
    <div class="loading-overlay" v-if="graphStore.loading">
      <div class="spinner"></div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch, onUnmounted } from 'vue'
import { useGraphStore } from '@/stores'
import { useGraph } from '@/composables'
import type { GraphNode } from '@/types'

const emit = defineEmits<{
  nodeClick: [name: string]
}>()

const graphStore = useGraphStore()
const containerRef = ref<HTMLDivElement | null>(null)
const { render } = useGraph(containerRef as any)

function handleNodeClick(node: GraphNode) {
  graphStore.selectNode(node.id)
  emit('nodeClick', node.id)
}

function renderGraph() {
  if (containerRef.value && graphStore.data.nodes.length > 0) {
    render(graphStore.data, handleNodeClick)
  }
}

onMounted(() => {
  renderGraph()
})

watch(() => graphStore.data, renderGraph, { deep: true })

// Handle resize
let resizeObserver: ResizeObserver | null = null
onMounted(() => {
  if (containerRef.value) {
    resizeObserver = new ResizeObserver(() => {
      renderGraph()
    })
    resizeObserver.observe(containerRef.value)
  }
})

onUnmounted(() => {
  resizeObserver?.disconnect()
})
</script>

<style scoped>
.loading-overlay {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
}
</style>
