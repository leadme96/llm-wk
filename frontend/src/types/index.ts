/** 类型定义 */
export interface GraphNode {
  id: string
  label: string
  type: 'entry' | 'stub' | 'answer'
  description?: string
  link_count: number
  cited_count: number
}

export interface GraphEdge {
  source: string
  target: string
}

export interface GraphData {
  nodes: GraphNode[]
  edges: GraphEdge[]
}

export interface Entry {
  name: string
  label: string
  frontmatter: Record<string, any>
  body_md: string
  body_html: string
  links: string[]
  backlinks: string[]
}

export interface SearchResult {
  title: string
  filename: string
  score: number
  snippet: string
}

export interface Config {
  api_key_set: boolean
  api_key?: string
  model: string
  language: string
  git_auto_commit: boolean
  base_url: string
  auth_mode: string
  compile?: {
    git_auto_commit: boolean
    max_file_size_kb: number
  }
}

export interface AskResponse {
  question: string
  answer_md: string
  answer_html: string
  sources: string[]
  cost_usd: number
  saved: boolean
}

export interface CompileStatus {
  running: boolean
  is_compiling: boolean
  last_run: string | null
  files_pending: number
  cost_total_usd: number
}
