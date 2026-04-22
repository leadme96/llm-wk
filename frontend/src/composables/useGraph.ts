import { ref, type Ref } from 'vue'
import type { GraphData, GraphNode } from '@/types'
import * as d3 from 'd3'

// D3 simulation node extends GraphNode with position properties
interface SimNode extends GraphNode, d3.SimulationNodeDatum {}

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

    // 颜色映射
    const colorOf = (node: GraphNode) => {
      if (node.type === 'answer') return '#3fb950'
      if (node.type === 'stub') return '#484f58'
      return '#58a6ff'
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

    // 边
    const link = g.append('g')
      .attr('stroke', '#30363d')
      .attr('stroke-width', 1.2)
      .selectAll('line')
      .data(links)
      .join('line')
      .attr('stroke-opacity', 0.6)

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

  return { render, simulation }
}
