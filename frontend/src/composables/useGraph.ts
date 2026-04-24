import { ref, type Ref } from 'vue'
import type { GraphData, GraphNode } from '@/types'
import * as d3 from 'd3'

// D3 simulation node extends GraphNode with position properties
interface SimNode extends GraphNode, d3.SimulationNodeDatum {}

// 实体类型颜色映射
const ENTITY_COLORS: Record<string, string> = {
  concept: '#58a6ff',
  technology: '#79c0ff',
  pattern: '#d2a8ff',
  standard: '#ffa657',
  medical_device: '#f778ba',
  medical_standard: '#ff7b72',
  diagnosis_term: '#ffa198',
  framework: '#7ee787',
  api: '#a5d6ff',
  workflow: '#bbd7e1',
  contract_type: '#ffc680',
  system: '#9ecbff',
  methodology: '#d8b9ff',
  question: '#e3b341',
}

// 关系类型样式映射
const RELATION_STYLES: Record<string, { dash: string; color: string }> = {
  depends_on: { dash: '', color: '#3498db' },
  causes: { dash: '', color: '#e74c3c' },
  prevents: { dash: '', color: '#2ecc71' },
  part_of: { dash: '4,4', color: '#9b59b6' },
  implements: { dash: '', color: '#1abc9c' },
  specializes: { dash: '4,2', color: '#e67e22' },
  uses: { dash: '', color: '#3498db' },
  diagnoses: { dash: '', color: '#e74c3c' },
  compliant_with: { dash: '4,4', color: '#2ecc71' },
  relates_to: { dash: '5,5', color: '#8b949e' },
  contradicts: { dash: '2,4', color: '#f85149' },
  conflicts_with: { dash: '2,4', color: '#f85149' },
}

export function useGraph(containerRef: Ref<HTMLDivElement | null>) {
  const simulation = ref<d3.Simulation<SimNode, d3.SimulationLinkDatum<SimNode>> | null>(null)

  function render(data: GraphData, onNodeClick: (node: GraphNode) => void) {
    if (!containerRef.value) return

    const container = containerRef.value
    const W = container.clientWidth
    const H = container.clientHeight

    const svg = d3.select(container).select('svg')
    svg.selectAll('*').remove()
    svg.attr('width', W).attr('height', H)

    // Create mutable copies with simulation properties
    const nodes: SimNode[] = data.nodes.map(n => ({ ...n }))
    const links: d3.SimulationLinkDatum<SimNode>[] = data.edges.map(e => ({ ...e }))

    // 颜色映射：优先使用 entity_type，否则按 type
    const colorOf = (node: GraphNode) => {
      if (node.entity_type && ENTITY_COLORS[node.entity_type]) {
        return ENTITY_COLORS[node.entity_type]
      }
      if (node.type === 'answer') return '#3fb950'
      if (node.type === 'stub') return '#484f58'
      return '#58a6ff'
    }

    // 边样式
    const edgeStyle = (edge: any) => {
      const relType = edge.relation_type || ''
      return RELATION_STYLES[relType] || { dash: '5,5', color: '#30363d' }
    }

    // 节点大小
    const sizeOf = (node: GraphNode) => {
      const base = 7
      const bonus = Math.min((node.cited_count || 0) + (node.link_count || 0), 20)
      return base + bonus * 0.6
    }

    const g = svg.append('g')

    // 缩放
    svg.call(d3.zoom<SVGSVGElement, unknown>().scaleExtent([0.2, 4]).on('zoom', e => g.attr('transform', e.transform)) as any)

    // 定义箭头标记
    const defs = svg.append('defs')

    // 为每种关系颜色创建箭头
    const arrowColors = new Set(Object.values(RELATION_STYLES).map(s => s.color))
    arrowColors.add('#30363d')
    arrowColors.forEach(color => {
      defs.append('marker')
        .attr('id', `arrow-${color.replace('#', '')}`)
        .attr('viewBox', '0 -5 10 10')
        .attr('refX', 20)
        .attr('refY', 0)
        .attr('markerWidth', 6)
        .attr('markerHeight', 6)
        .attr('orient', 'auto')
        .append('path')
        .attr('d', 'M0,-5L10,0L0,5')
        .attr('fill', color)
    })

    // 边
    const link = g.append('g')
      .attr('stroke-width', 1.2)
      .selectAll('line')
      .data(links)
      .join('line')
      .attr('stroke', d => edgeStyle(d).color)
      .attr('stroke-dasharray', d => edgeStyle(d).dash)
      .attr('stroke-opacity', 0.6)
      .each(function(d: any) {
        const style = edgeStyle(d)
        if (style.dash === '' && d.is_directed !== false) {
          d3.select(this).attr('marker-end', `url(#arrow-${style.color.replace('#', '')})`)
        }
      })

    // 节点
    const node = g.append('g')
      .selectAll('g')
      .data(nodes)
      .join('g')
      .attr('cursor', 'pointer')
      .call(d3.drag<SVGGElement, SimNode>()
        .on('start', (e, d) => {
          if (!e.active) simulation.value?.alphaTarget(0.3).restart()
          d.fx = d.x
          d.fy = d.y
        })
        .on('drag', (e, d) => {
          d.fx = e.x
          d.fy = e.y
        })
        .on('end', (e, d) => {
          if (!e.active) simulation.value?.alphaTarget(0)
          d.fx = null
          d.fy = null
        }) as any)
      .on('click', (_, d) => onNodeClick(d))

    node.append('circle')
      .attr('r', d => sizeOf(d))
      .attr('fill', d => colorOf(d))
      .attr('fill-opacity', 0.85)
      .attr('stroke', '#161b22')
      .attr('stroke-width', 1.5)

    node.append('text')
      .text(d => d.label.length > 10 ? d.label.slice(0, 9) + '…' : d.label)
      .attr('x', d => sizeOf(d) + 4)
      .attr('y', 4)
      .attr('fill', '#8b949e')
      .attr('font-size', 11)
      .attr('pointer-events', 'none')

    // Tooltip for entity type
    node.append('title')
      .text(d => {
        const parts = [d.label]
        if (d.entity_type) parts.push(`类型: ${d.entity_type}`)
        return parts.join('\n')
      })

    // 力模拟
    simulation.value = d3.forceSimulation(nodes)
      .force('link', d3.forceLink<SimNode, d3.SimulationLinkDatum<SimNode>>(links).id(d => d.id).distance(80).strength(0.4))
      .force('charge', d3.forceManyBody().strength(-180))
      .force('center', d3.forceCenter(W / 2, H / 2))
      .force('collision', d3.forceCollide<SimNode>().radius(d => sizeOf(d) + 8))
      .on('tick', () => {
        link.attr('x1', d => (d.source as SimNode).x!)
            .attr('y1', d => (d.source as SimNode).y!)
            .attr('x2', d => (d.target as SimNode).x!)
            .attr('y2', d => (d.target as SimNode).y!)
        node.attr('transform', d => `translate(${d.x},${d.y})`)
      })

    return { node }
  }

  return { render, simulation, ENTITY_COLORS, RELATION_STYLES }
}
