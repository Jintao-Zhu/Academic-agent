import { useState, useRef, useEffect } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Send, Bot, User, Loader2, Sparkles, MessageSquare } from 'lucide-react'
import { RagMessage } from './RagMessage'
import { apiClient } from '@/api/client'
import { SCENARIO_UI_CONFIG } from '@/config/scenarioConfig'
import { ProjectScenario } from '@/types/api'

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
}

interface RagTabProps {
  projectId: number
  scenario: ProjectScenario
}

export function RagTab({ projectId, scenario }: RagTabProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)
  const config = SCENARIO_UI_CONFIG[scenario]
  const starterQuestions = config.ragStarterQuestions

  const indexMutation = useMutation({
    mutationFn: () => apiClient.indexProject(projectId),
  })

  const queryMutation = useMutation({
    mutationFn: (question: string) =>
      apiClient.queryRAG(projectId, { question, top_k: 5 }),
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
        { role: 'assistant', content: data.answer, sources },
      ])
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

  return (
    <div className="flex flex-col h-[600px] bg-white/40 backdrop-blur-xl rounded-2xl border border-white/20 shadow-sm overflow-hidden">
      {/* 知识库构建提示栏 */}
      <div className="px-5 py-2.5 bg-amber-50/80 border-b border-amber-100 flex items-center justify-between">
        <p className="text-xs text-amber-700">
          首次使用前，请先构建项目知识库索引，问答将严格基于知识库证据。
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
                <RagMessage content={msg.content} sources={msg.sources ?? []} />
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
