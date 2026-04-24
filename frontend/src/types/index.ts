/** 类型定义 */
export interface GraphNode {
  id: string
  label: string
  type: 'entry' | 'stub' | 'answer'
  entity_type?: string
  description?: string
  link_count: number
  cited_count: number
}

export interface GraphEdge {
  source: string
  target: string
  relation_type?: string
  is_directed?: boolean
}

export interface GraphData {
  nodes: GraphNode[]
  edges: GraphEdge[]
}

export interface ConfidenceInfo {
  base_score: number
  source_type: string
  verified_count: number
  access_count: number
  last_accessed: string | null
  decay_factor: number
  locked: boolean
}

export interface Entry {
  name: string
  label: string
  frontmatter: Record<string, any>
  body_md: string
  body_html: string
  links: string[]
  backlinks: string[]
  confidence?: ConfidenceInfo
  entity_type?: string
}

export interface SearchResult {
  title: string
  filename: string
  score: number
  snippet: string
  id?: string
  mode?: string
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
  files_pending: number
  total: number
  completed: number
}

export interface ChatResponse {
  reply: string
  sources: string[]
  cost_usd: number
  tokens: { input: number; output: number }
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface MemoryStats {
  working: { count: number }
  episodic: { count: number }
  core: { count: number }
  tier1: { count: number }
  tier2: { count: number }
  tier3: { count: number }
}
