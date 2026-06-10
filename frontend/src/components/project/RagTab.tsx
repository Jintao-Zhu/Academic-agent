import { useState, useRef, useEffect } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Send, Bot, User, Loader2, Sparkles, MessageSquare, Database } from 'lucide-react'
import { RagMessage } from './RagMessage'
import { apiClient } from '@/api/client'
import { SCENARIO_UI_CONFIG } from '@/config/scenarioConfig'
import { ProjectScenario } from '@/types/api'
import type { PaperResponse } from '@/types/api'

interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  sources?: {
    id: number
    paperTitle: string
    quote: string
    page: number
    node_id: string
    source_type: 'text' | 'figure' | 'table'
    caption: string | null
  }[]
  retrievalStats?: Record<string, unknown> | null
}

interface RagTabProps {
  projectId: number
  scenario: ProjectScenario
  sessionId: string
  papers?: PaperResponse[]
}

function formatRetrievalStats(stats?: Record<string, unknown> | null) {
  if (!stats) return ''
  const vectorSources = Number(stats.vector_sources ?? 0)
  const graphStatements = Number(stats.graph_statements ?? 0)
  const candidateChunks = Number(stats.candidate_chunks ?? 0)
  const filteredChunks = Number(stats.filtered_chunks ?? 0)
  const indexedPapers = Number(stats.auto_indexed_papers ?? 0)
  const indexedChunks = Number(stats.auto_indexed_chunks ?? 0)
  const mode = String(stats.retrieval_mode ?? 'hybrid')
  return `${mode} · 向量证据 ${vectorSources} 条 · 图谱事实 ${graphStatements} 条 · 候选 ${candidateChunks}/${filteredChunks} 块 · 本轮自动索引 ${indexedPapers} 篇/${indexedChunks} 块`
}

const SOURCE_OPTIONS = [
  { id: 'text', label: '文本' },
  { id: 'figure', label: '图' },
  { id: 'table', label: '表' },
] as const

export function RagTab({ projectId, scenario, sessionId, papers = [] }: RagTabProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [topK, setTopK] = useState(5)
  const [retrievalMode, setRetrievalMode] = useState<'hybrid' | 'vector'>('hybrid')
  const [sourceTypes, setSourceTypes] = useState<Array<'text' | 'figure' | 'table'>>(['text', 'figure', 'table'])
  const [paperFilter, setPaperFilter] = useState<number | 'all'>('all')
  const bottomRef = useRef<HTMLDivElement>(null)
  const queryClient = useQueryClient()
  const config = SCENARIO_UI_CONFIG[scenario]
  const starterQuestions = config.ragStarterQuestions

  const indexMutation = useMutation({
    mutationFn: () => apiClient.indexProject(projectId),
  })

  const queryMutation = useMutation({
    mutationFn: (question: string) =>
      apiClient.queryRAG(projectId, {
        question,
        top_k: topK,
        paper_ids: paperFilter === 'all' ? undefined : [paperFilter],
        source_types: sourceTypes.length === SOURCE_OPTIONS.length ? undefined : sourceTypes,
        retrieval_mode: retrievalMode,
        session_id: sessionId,
        current_task_type: 'qa',
        output_mode: 'paragraph',
        language: 'zh',
        constraints: { need_evidence: true },
      }),
    onSuccess: (data) => {
      const sources = data.sources.map((s, i) => ({
        id: i + 1,
        paperTitle: s.paper_title ?? '',
        quote: s.content,
        page: s.page ?? 0,
        node_id: s.node_id ? String(s.node_id) : '',
        source_type: (s.source_type ?? 'text') as 'text' | 'figure' | 'table',
        caption: s.caption ?? null,
      }))
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: data.answer, sources, retrievalStats: data.retrieval_stats },
      ])
      queryClient.invalidateQueries({ queryKey: ['context-state', projectId, sessionId] })
      queryClient.invalidateQueries({ queryKey: ['context-recent', sessionId] })
      queryClient.invalidateQueries({ queryKey: ['context-summaries', sessionId] })
      queryClient.invalidateQueries({ queryKey: ['context-memories', projectId, sessionId] })
    },
  })

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSend = (value?: string) => {
    const q = (value ?? input).trim()
    if (!q || queryMutation.isPending) return
    setMessages((prev) => [...prev, { role: 'user', content: q }])
    setInput('')
    queryMutation.mutate(q)
  }

  const toggleSourceType = (sourceType: 'text' | 'figure' | 'table') => {
    setSourceTypes((current) => {
      if (current.includes(sourceType) && current.length > 1) {
        return current.filter((item) => item !== sourceType)
      }
      if (current.includes(sourceType)) return current
      return [...current, sourceType]
    })
  }

  return (
    <div className="flex flex-col h-[600px] bg-white/40 backdrop-blur-xl rounded-2xl border border-white/20 shadow-sm overflow-hidden">
      {/* 知识库构建提示栏 */}
      <div className="px-5 py-2.5 bg-amber-50/80 border-b border-amber-100 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <p className="text-xs text-amber-700">
          当前使用混合检索：语义向量 + 关键词覆盖共同排序，回答会严格基于命中的知识库证据。
        </p>
        <button
          onClick={() => indexMutation.mutate()}
          disabled={indexMutation.isPending || indexMutation.isSuccess}
          className="text-xs font-bold text-amber-600 hover:text-amber-800 disabled:opacity-50 flex items-center gap-1"
        >
          {indexMutation.isPending && <Loader2 className="w-3 h-3 animate-spin" />}
          {indexMutation.isSuccess ? '知识库已构建' : '构建知识库'}
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-3 border-b border-gray-100 bg-white/70 px-5 py-3 text-xs">
        <label className="flex items-center gap-2 text-gray-600">
          模式
          <select
            value={retrievalMode}
            onChange={(e) => setRetrievalMode(e.target.value as 'hybrid' | 'vector')}
            className="h-8 rounded-lg border border-gray-200 bg-white px-2 text-xs text-gray-700 focus:outline-none focus:ring-2 focus:ring-primary/20"
          >
            <option value="hybrid">混合检索</option>
            <option value="vector">仅向量</option>
          </select>
        </label>
        <label className="flex items-center gap-2 text-gray-600">
          Top K
          <select
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
            className="h-8 rounded-lg border border-gray-200 bg-white px-2 text-xs text-gray-700 focus:outline-none focus:ring-2 focus:ring-primary/20"
          >
            {[3, 5, 8, 12].map((value) => (
              <option key={value} value={value}>{value}</option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-gray-600">
          论文
          <select
            value={paperFilter}
            onChange={(e) => setPaperFilter(e.target.value === 'all' ? 'all' : Number(e.target.value))}
            className="h-8 max-w-56 rounded-lg border border-gray-200 bg-white px-2 text-xs text-gray-700 focus:outline-none focus:ring-2 focus:ring-primary/20"
          >
            <option value="all">全部论文</option>
            {papers.map((paper) => (
              <option key={paper.id} value={paper.id}>{paper.title}</option>
            ))}
          </select>
        </label>
        <div className="flex items-center gap-1 text-gray-600">
          证据
          {SOURCE_OPTIONS.map((item) => {
            const active = sourceTypes.includes(item.id)
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => toggleSourceType(item.id)}
                className={`rounded-lg border px-2.5 py-1.5 font-medium transition-colors ${
                  active
                    ? 'border-primary/30 bg-primary/10 text-primary'
                    : 'border-gray-200 bg-white text-gray-400'
                }`}
              >
                {item.label}
              </button>
            )
          })}
        </div>
      </div>

      {/* 消息区 */}
      <div className="flex-1 overflow-y-auto p-5 space-y-6 relative">
        {messages.length === 0 && (
          <div className="absolute inset-0 flex flex-col items-center justify-center px-8 text-center">
            <div className="w-16 h-16 rounded-2xl bg-primary/10 text-primary flex items-center justify-center shadow-sm mb-6">
              <Sparkles className="w-8 h-8" />
            </div>
            <h3 className="text-xl font-bold text-gray-900 mb-2">
              专业知识库问答
            </h3>
            <p className="text-sm text-gray-500 mb-8 max-w-xl leading-6">
              AI Agent 已准备就绪，将严格基于项目内文献证据回答，证据不足时会明确拒答，减少幻觉。你可以直接点击下面的问题开始对话。
            </p>
            <div className="flex flex-col gap-3 w-full max-w-2xl">
              {starterQuestions.map((question) => (
                <button
                  key={question}
                  onClick={() => handleSend(question)}
                  className="text-left px-5 py-3 rounded-xl bg-white/70 border border-gray-200 hover:border-primary/40 hover:bg-primary/5 transition-all shadow-sm flex items-center gap-3 group text-sm text-gray-700"
                >
                  <MessageSquare className="w-4 h-4 text-gray-400 group-hover:text-primary shrink-0" />
                  <span>{question}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, idx) => (
          <div key={idx} className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
            <div
              className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${
                msg.role === 'user'
                  ? 'bg-primary text-white'
                  : 'bg-amber-100 text-amber-600'
              }`}
            >
              {msg.role === 'user' ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
            </div>
            <div className="max-w-[80%]">
              {msg.role === 'user' ? (
                <div className="bg-primary/10 text-gray-800 px-4 py-3 rounded-2xl rounded-tr-sm">
                  {msg.content}
                </div>
              ) : (
                <div className="space-y-2">
                  <RagMessage content={msg.content} sources={msg.sources ?? []} />
                  {msg.retrievalStats && (
                    <div className="inline-flex items-center gap-1.5 rounded-lg border border-gray-200 bg-white px-2.5 py-1 text-[11px] text-gray-500">
                      <Database className="h-3 w-3" />
                      {formatRetrievalStats(msg.retrievalStats)}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        ))}

        {queryMutation.isPending && (
          <div className="flex gap-3">
            <div className="w-8 h-8 rounded-full bg-amber-100 text-amber-600 flex items-center justify-center">
              <Bot className="w-4 h-4" />
            </div>
            <div className="bg-white rounded-2xl rounded-tl-sm px-5 py-3 border border-gray-100">
              <Loader2 className="w-4 h-4 animate-spin text-primary" />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* 输入区 */}
      <div className="p-4 bg-white/60 border-t border-gray-100">
        <div className="relative flex items-center">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSend()}
            placeholder={config.ragPlaceholder}
            className="w-full bg-white border border-gray-200 rounded-full pl-5 pr-14 py-3.5 focus:outline-none focus:ring-2 focus:ring-primary/50 transition-all shadow-sm text-sm"
            disabled={queryMutation.isPending}
          />
          <button
            onClick={() => handleSend()}
            disabled={!input.trim() || queryMutation.isPending}
            className="absolute right-2 p-2 bg-primary text-white rounded-full hover:bg-primary/90 transition-all active:scale-95 disabled:opacity-40"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  )
}
