/** API 客户端 */
import axios from 'axios'
import type { GraphData, Entry, SearchResult, Config, AskResponse, CompileStatus, ChatResponse, ChatMessage, MemoryStats, ConfidenceInfo } from '@/types'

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

export async function getConfidence(name: string): Promise<ConfidenceInfo> {
  const { data } = await api.get(`/entry/${encodeURIComponent(name)}/confidence`)
  return data
}

export async function verifyEntry(name: string): Promise<{ verified_count: number }> {
  const { data } = await api.post(`/entry/${encodeURIComponent(name)}/verify`)
  return data
}

export async function search(query: string, top: number = 8, mode: string = 'bm25'): Promise<{ results: SearchResult[] }> {
  const { data } = await api.get('/search', { params: { q: query, top, mode } })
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

export async function startCompile(mode: string = 'incremental', files?: string[]): Promise<{ ok: boolean }> {
  const { data } = await api.post('/compile', { mode, files })
  return data
}

export async function getPendingFiles(): Promise<{ files: Array<{ path: string; name: string; dir: string }> }> {
  const { data } = await api.get('/compile/pending')
  return data
}

export function getCompileStreamUrl(): string {
  return '/api/compile/stream'
}

export async function chat(message: string, history: ChatMessage[] = []): Promise<ChatResponse> {
  const { data } = await api.post('/chat', { message, history })
  return data
}

export function chatStreamUrl(): string {
  return '/api/chat/stream'
}

export async function getMemoryStats(): Promise<MemoryStats> {
  const { data } = await api.get('/memory/stats')
  return data
}

export async function lockEntry(name: string): Promise<{ layer: string }> {
  const { data } = await api.post(`/memory/lock/${encodeURIComponent(name)}`)
  return data
}

export async function unlockEntry(name: string): Promise<{ layer: string }> {
  const { data } = await api.post(`/memory/unlock/${encodeURIComponent(name)}`)
  return data
}
