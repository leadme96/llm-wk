<template>
  <div class="drawer-overlay" @click.self="$emit('close')">
    <div class="drawer chat-drawer">
      <!-- Header -->
      <div class="drawer-header">
        <div class="header-left">
          <button class="icon-btn" @click="showSidebar = !showSidebar" title="会话列表">
            <span>☰</span>
          </button>
          <h3>{{ currentSession?.title || '新对话' }}</h3>
        </div>
        <div class="header-right">
          <button class="icon-btn" @click="newSession" title="新对话" :disabled="streaming">
            <span>✨</span>
          </button>
          <button class="close-btn" @click="$emit('close')">×</button>
        </div>
      </div>

      <div class="drawer-body">
        <!-- 会话列表侧边栏 -->
        <div v-if="showSidebar" class="sessions-sidebar">
          <div class="sidebar-header">
            <span>历史会话</span>
          </div>
          <div class="sessions-list">
            <div
              v-for="session in sessions"
              :key="session.id"
              :class="['session-item', { active: session.id === currentSessionId }]"
              @click="switchSession(session.id)"
            >
              <div class="session-title">{{ session.title }}</div>
              <div class="session-meta">{{ formatDate(session.updatedAt) }}</div>
            </div>
            <div v-if="sessions.length === 0" class="no-sessions">
              暂无历史会话
            </div>
          </div>
          <div class="sidebar-footer">
            <button class="btn btn-block" @click="newSession">新建对话</button>
          </div>
        </div>

        <!-- 消息区域 -->
        <div class="chat-messages" ref="messagesRef">
          <div v-if="messages.length === 0" class="empty-hint">
            <div class="empty-icon">💬</div>
            <div>开始新对话，问我任何问题</div>
          </div>
          <div
            v-for="(msg, i) in messages"
            :key="i"
            :class="['chat-bubble', msg.role]"
          >
            <!-- 思考过程（仅 assistant 消息） -->
            <div v-if="msg.role === 'assistant' && msg.thinking" class="thinking-block">
              <div class="thinking-header" @click="toggleThinking(i)">
                <span class="thinking-icon">{{ thinkingExpanded[i] === false ? '▶' : '▼' }}</span>
                <span class="thinking-label">思考过程</span>
              </div>
              <div v-show="thinkingExpanded[i] !== false" class="thinking-content" :ref="(el: any) => thinkingRefs[i] = el">
                {{ msg.thinking }}
              </div>
            </div>
            <!-- 回复内容 -->
            <div class="bubble-content" v-html="renderMarkdown(msg.content)"></div>
            <!-- 流式光标 -->
            <span v-if="msg.role === 'assistant' && i === messages.length - 1 && streaming" class="cursor">▊</span>
          </div>
          <div v-if="waiting" class="chat-bubble assistant">
            <div class="bubble-content typing">
              <span class="dot-pulse">思考中</span>
              <span class="dots"><span>.</span><span>.</span><span>.</span></span>
            </div>
          </div>
        </div>
      </div>

      <!-- 输入区 -->
      <div class="chat-input">
        <textarea
          v-model="input"
          placeholder="输入问题..."
          rows="1"
          @keydown.enter.exact.prevent="send"
          @input="autoResize"
          ref="inputRef"
          :disabled="streaming"
        ></textarea>
        <button class="btn btn-primary send-btn" @click="send" :disabled="streaming || !input.trim()">
          {{ streaming ? '生成中...' : '发送' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick, reactive, computed, onMounted } from 'vue'
import { chatStreamUrl } from '@/api'
import type { ChatMessage } from '@/types'

interface StreamMessage extends ChatMessage {
  thinking?: string
}

interface ChatSession {
  id: string
  title: string
  messages: StreamMessage[]
  createdAt: number
  updatedAt: number
}

const STORAGE_KEY = 'llm-wk-chat-sessions'

const emit = defineEmits<{
  close: []
}>()

// 会话状态
const sessions = ref<ChatSession[]>([])
const currentSessionId = ref<string>('')
const showSidebar = ref(false)
const thinkingExpanded = reactive<Record<string, boolean>>({})
const thinkingRefs = reactive<Record<string, HTMLElement | null>>({})

// 当前会话
const currentSession = computed(() =>
  sessions.value.find(s => s.id === currentSessionId.value)
)

// 当前消息
const messages = computed(() => currentSession.value?.messages || [])

// UI 状态
const input = ref('')
const streaming = ref(false)
const waiting = ref(false)
const messagesRef = ref<HTMLElement | null>(null)
const inputRef = ref<HTMLTextAreaElement | null>(null)

// 从 localStorage 加载
function loadSessions() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const data = JSON.parse(raw)
      sessions.value = data.sessions || []
      currentSessionId.value = data.currentId || ''
    }
  } catch {
    sessions.value = []
  }
  // 如果没有当前会话，创建新的
  if (!currentSessionId.value) {
    newSession()
  }
}

// 保存到 localStorage
function saveSessions() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({
      sessions: sessions.value,
      currentId: currentSessionId.value,
    }))
  } catch {
    // ignore
  }
}

// 生成会话 ID
function generateId(): string {
  return Date.now().toString(36) + Math.random().toString(36).slice(2)
}

// 新建会话
function newSession() {
  const session: ChatSession = {
    id: generateId(),
    title: '新对话',
    messages: [],
    createdAt: Date.now(),
    updatedAt: Date.now(),
  }
  sessions.value.unshift(session)
  currentSessionId.value = session.id
  showSidebar.value = false
  saveSessions()

  // 清空折叠状态
  Object.keys(thinkingExpanded).forEach(k => delete thinkingExpanded[k])
}

// 切换会话
function switchSession(id: string) {
  currentSessionId.value = id
  showSidebar.value = false

  // 清空折叠状态
  Object.keys(thinkingExpanded).forEach(k => delete thinkingExpanded[k])

  nextTick(() => scrollToBottom())
}

// 更新会话标题
function updateSessionTitle() {
  const session = currentSession.value
  if (!session) return

  // 从第一条用户消息生成标题
  const firstUserMsg = session.messages.find(m => m.role === 'user')
  if (firstUserMsg && session.title === '新对话') {
    const title = firstUserMsg.content.slice(0, 30)
    session.title = title.length < firstUserMsg.content.length ? title + '...' : title
  }
  session.updatedAt = Date.now()
  saveSessions()
}

function toggleThinking(index: number) {
  const key = String(index)
  thinkingExpanded[key] = !thinkingExpanded[key]
}

function renderMarkdown(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>')
}

function autoResize() {
  const el = inputRef.value
  if (el) {
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 120) + 'px'
  }
}

async function scrollToBottom() {
  await nextTick()
  if (messagesRef.value) {
    messagesRef.value.scrollTop = messagesRef.value.scrollHeight
  }
  // 滚动思考内容到底部
  const lastIndex = String(messages.value.length - 1)
  const thinkingEl = thinkingRefs[lastIndex]
  if (thinkingEl) {
    thinkingEl.scrollTop = thinkingEl.scrollHeight
  }
}

function formatDate(ts: number): string {
  const d = new Date(ts)
  const now = new Date()
  const isToday = d.toDateString() === now.toDateString()
  if (isToday) {
    return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  }
  return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
}

async function send() {
  const text = input.value.trim()
  if (!text || streaming.value) return

  const session = currentSession.value
  if (!session) return

  session.messages.push({ role: 'user', content: text })
  input.value = ''
  if (inputRef.value) {
    inputRef.value.style.height = 'auto'
  }
  streaming.value = true
  waiting.value = true
  await scrollToBottom()

  // 更新标题
  updateSessionTitle()

  // 准备历史（不含当前消息）
  const history = session.messages.slice(0, -1)

  try {
    const response = await fetch(chatStreamUrl(), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text, history }),
    })

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }

    const reader = response.body?.getReader()
    if (!reader) throw new Error('No reader')

    const decoder = new TextDecoder()
    let buffer = ''

    // 添加占位消息
    session.messages.push({ role: 'assistant', content: '', thinking: '' })
    waiting.value = false

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const jsonStr = line.slice(6)
        try {
          const event = JSON.parse(jsonStr)
          const lastMsg = session.messages[session.messages.length - 1]

          if (event.type === 'thinking') {
            lastMsg.thinking = (lastMsg.thinking || '') + event.text
          } else if (event.type === 'text') {
            lastMsg.content += event.text
          } else if (event.type === 'done') {
            session.updatedAt = Date.now()
            saveSessions()
          }

          await scrollToBottom()
        } catch {
          // parse error, ignore
        }
      }
    }
  } catch (e: any) {
    if (waiting.value) {
      session.messages.push({ role: 'assistant', content: `出错了: ${e.message || '请求失败'}` })
    } else if (session.messages.length > 0) {
      const lastMsg = session.messages[session.messages.length - 1]
      if (lastMsg.role === 'assistant' && !lastMsg.content) {
        lastMsg.content = `出错了: ${e.message || '请求失败'}`
      }
    }
    waiting.value = false
  } finally {
    streaming.value = false
    saveSessions()
    await scrollToBottom()
  }
}

// 初始化
onMounted(() => {
  loadSessions()
})
</script>

<style scoped>
.drawer-overlay {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  left: 0;
  background: rgba(0, 0, 0, 0.3);
  display: flex;
  justify-content: flex-end;
  z-index: 100;
}

.drawer {
  width: 480px;
  max-width: 100vw;
  background: var(--bg0);
  border-left: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  animation: slideIn 0.2s ease-out;
}

@keyframes slideIn {
  from { transform: translateX(100%); }
  to { transform: translateX(0); }
}

.drawer-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border);
}

.header-left, .header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.drawer-header h3 {
  margin: 0;
  font-size: 15px;
  font-weight: 500;
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.icon-btn {
  background: none;
  border: none;
  font-size: 18px;
  color: var(--text2);
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.icon-btn:hover {
  background: var(--bg1);
}

.icon-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.close-btn {
  background: none;
  border: none;
  font-size: 22px;
  color: var(--text2);
  cursor: pointer;
  padding: 4px;
}

.drawer-body {
  flex: 1;
  display: flex;
  overflow: hidden;
}

.sessions-sidebar {
  width: 200px;
  background: var(--bg1);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
}

.sidebar-header {
  padding: 12px 16px;
  font-size: 12px;
  color: var(--text3);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  border-bottom: 1px solid var(--border);
}

.sessions-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
}

.session-item {
  padding: 10px 12px;
  border-radius: 8px;
  cursor: pointer;
  margin-bottom: 4px;
}

.session-item:hover {
  background: var(--bg0);
}

.session-item.active {
  background: var(--accent);
  color: #fff;
}

.session-title {
  font-size: 14px;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.session-meta {
  font-size: 11px;
  opacity: 0.6;
  margin-top: 4px;
}

.no-sessions {
  text-align: center;
  color: var(--text3);
  padding: 20px;
  font-size: 13px;
}

.sidebar-footer {
  padding: 12px;
  border-top: 1px solid var(--border);
}

.chat-messages {
  flex: 1;
  overflow: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.empty-hint {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: var(--text3);
  font-size: 14px;
  gap: 12px;
}

.empty-icon {
  font-size: 48px;
  opacity: 0.3;
}

.chat-bubble {
  max-width: 85%;
  padding: 10px 14px;
  border-radius: 12px;
  font-size: 14px;
  line-height: 1.6;
  word-break: break-word;
}

.chat-bubble.user {
  align-self: flex-end;
  background: var(--accent);
  color: #fff;
  border-bottom-right-radius: 4px;
}

.chat-bubble.assistant {
  align-self: flex-start;
  background: var(--bg1);
  color: var(--text1);
  border: 1px solid var(--border);
  border-bottom-left-radius: 4px;
}

.thinking-block {
  margin-bottom: 10px;
  border-left: 3px solid var(--accent);
  padding-left: 10px;
}

.thinking-header {
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text2);
  user-select: none;
}

.thinking-icon {
  font-size: 10px;
}

.thinking-label {
  font-weight: 500;
}

.thinking-content {
  margin-top: 8px;
  font-size: 13px;
  color: var(--text3);
  white-space: pre-wrap;
  max-height: 300px;
  overflow-y: auto;
}

.bubble-content :deep(code) {
  background: rgba(0, 0, 0, 0.15);
  padding: 2px 5px;
  border-radius: 3px;
  font-size: 13px;
}

.chat-bubble.user .bubble-content :deep(code) {
  background: rgba(255, 255, 255, 0.2);
}

.typing {
  color: var(--text3);
  font-style: italic;
}

.dot-pulse {
  animation: pulse 1.5s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

.dots span {
  animation: dotBlink 1.4s infinite;
  animation-fill-mode: both;
}

.dots span:nth-child(2) { animation-delay: 0.2s; }
.dots span:nth-child(3) { animation-delay: 0.4s; }

@keyframes dotBlink {
  0%, 80%, 100% { opacity: 0; }
  40% { opacity: 1; }
}

.cursor {
  display: inline-block;
  animation: blink 1s step-end infinite;
  color: var(--accent);
  margin-left: 2px;
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}

.chat-input {
  display: flex;
  gap: 8px;
  padding: 12px 16px;
  border-top: 1px solid var(--border);
}

.chat-input textarea {
  flex: 1;
  padding: 10px 12px;
  font-size: 14px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--bg1);
  color: var(--text1);
  resize: none;
  font-family: inherit;
  line-height: 1.4;
  min-height: 40px;
  max-height: 120px;
}

.chat-input textarea::placeholder {
  color: var(--text3);
}

.chat-input textarea:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}

.send-btn {
  align-self: flex-end;
  white-space: nowrap;
}
</style>
