/** 知识图谱 Store */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { GraphData } from '@/types'
import { getGraph } from '@/api'

export const useGraphStore = defineStore('graph', () => {
  const data = ref<GraphData>({ nodes: [], edges: [] })
  const selectedNode = ref<string | null>(null)
  const loading = ref(false)

  const nodeCount = computed(() => data.value.nodes.length)
  const entryCount = computed(() => data.value.nodes.filter(n => n.type === 'entry').length)
  const answerCount = computed(() => data.value.nodes.filter(n => n.type === 'answer').length)

  async function load() {
    loading.value = true
    try {
      data.value = await getGraph()
    } finally {
      loading.value = false
    }
  }

  function selectNode(id: string | null) {
    selectedNode.value = id
  }

  return {
    data,
    selectedNode,
    loading,
    nodeCount,
    entryCount,
    answerCount,
    load,
    selectNode,
  }
})
