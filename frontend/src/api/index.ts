/** API 客户端 */
import axios from 'axios'
import type { GraphData, Entry, SearchResult, Config, AskResponse, CompileStatus } from '@/types'

const api = axios.create({
  baseURL: '/api',
  timeout: 60000,
})

export async function getConfig(): Promise<Config> {
  const { data } = await api.get('/config')
  return data
}

export async function setConfig(body: Partial<Config>): Promise<{ ok: boolean }> {
  const { data } = await api.post('/config', body)
  return data
}

export async function testConfig(): Promise<{ ok: boolean; model?: string; latency_ms?: number; error?: string }> {
  const { data } = await api.post('/config/test')
  return data
}

export async function getGraph(): Promise<GraphData> {
  const { data } = await api.get('/wiki/graph')
  return data
}

export async function getEntry(name: string): Promise<Entry> {
  const { data } = await api.get(`/wiki/entry/${encodeURIComponent(name)}`)
  return data
}

export async function search(query: string, top: number = 8): Promise<{ results: SearchResult[] }> {
  const { data } = await api.get('/search', { params: { q: query, top } })
  return data
}

export async function ask(question: string, save: boolean = true): Promise<AskResponse> {
  const { data } = await api.post('/ask', { question, save })
  return data
}

export async function getCompileStatus(): Promise<CompileStatus> {
  const { data } = await api.get('/compile/status')
  return data
}

export async function startCompile(mode: string = 'incremental'): Promise<{ ok: boolean }> {
  const { data } = await api.post('/compile', { mode })
  return data
}

export function getCompileStreamUrl(): string {
  return '/api/compile/stream'
}

export function getLogStreamUrl(level?: string): string {
  return level ? `/api/logs/stream?level=${level}` : '/api/logs/stream'
}
