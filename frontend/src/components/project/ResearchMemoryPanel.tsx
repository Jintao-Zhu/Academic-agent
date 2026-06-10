import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  BrainCircuit,
  CheckCircle2,
  Clock3,
  FileText,
  History,
  Loader2,
  MessageSquareText,
  RefreshCw,
  Sparkles,
} from 'lucide-react'

import { apiClient } from '@/api/client'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { GlassCard } from '@/components/ui/GlassCard'
import type { MemoryItemResponse } from '@/types/api'

interface ResearchMemoryPanelProps {
  projectId: number
  sessionId: string
}

function formatDate(value?: string | null) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '-'
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function memoryTypeLabel(type: string) {
  const map: Record<string, string> = {
    task_checkpoint: '任务检查点',
    preference: '偏好',
    conclusion: '研究结论',
    filter_constraint: '约束',
    note: '笔记',
  }
  return map[type] ?? type
}

function memoryVariant(type: string): 'default' | 'success' | 'warning' | 'primary' {
  if (type === 'conclusion') return 'success'
  if (type === 'task_checkpoint') return 'primary'
  if (type === 'filter_constraint') return 'warning'
  return 'default'
}

function safeJsonPreview(value?: string | null) {
  if (!value) return ''
  try {
    const parsed = JSON.parse(value)
    return JSON.stringify(parsed, null, 2)
  } catch {
    return value
  }
}

function MemoryCard({ item }: { item: MemoryItemResponse }) {
  const [expanded, setExpanded] = useState(false)
  const structured = safeJsonPreview(item.structured_data_json)

  return (
    <div className="rounded-lg border border-gray-200 bg-white px-4 py-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <Badge variant={memoryVariant(item.memory_type)}>
            {memoryTypeLabel(item.memory_type)}
          </Badge>
          {item.is_pinned ? <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> : null}
          <h4 className="truncate text-sm font-semibold text-gray-900">{item.title}</h4>
        </div>
        <span className="text-[11px] text-gray-400">{formatDate(item.updated_at)}</span>
      </div>
      <p className="mt-2 line-clamp-3 text-sm leading-6 text-gray-600">{item.summary_text}</p>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-gray-400">
        {item.importance_score ? <span>重要度 {item.importance_score}</span> : null}
        {item.confidence ? <span>置信度 {item.confidence}</span> : null}
        {item.session_id ? <span>来自当前会话</span> : <span>项目级记忆</span>}
      </div>
      {structured && (
        <div className="mt-2">
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="text-xs font-medium text-primary hover:underline"
          >
            {expanded ? '收起结构化信息' : '查看结构化信息'}
          </button>
          {expanded && (
            <pre className="mt-2 max-h-48 overflow-auto rounded-lg bg-gray-50 p-3 text-xs leading-5 text-gray-600">
              {structured}
            </pre>
          )}
        </div>
      )}
    </div>
  )
}

export function ResearchMemoryPanel({ projectId, sessionId }: ResearchMemoryPanelProps) {
  const queryClient = useQueryClient()

  const stateQuery = useQuery({
    queryKey: ['context-state', projectId, sessionId],
    queryFn: () => apiClient.getSessionState(sessionId, projectId),
    enabled: !!sessionId && projectId > 0,
  })

  const recentQuery = useQuery({
    queryKey: ['context-recent', sessionId],
    queryFn: () => apiClient.getRecentTurns(sessionId, 8),
    enabled: !!sessionId,
  })

  const summariesQuery = useQuery({
    queryKey: ['context-summaries', sessionId],
    queryFn: () => apiClient.getSessionSummaries(sessionId),
    enabled: !!sessionId,
  })

  const memoriesQuery = useQuery({
    queryKey: ['context-memories', projectId, sessionId],
    queryFn: () => apiClient.getProjectMemories(projectId, sessionId),
    enabled: !!sessionId && projectId > 0,
  })

  const compactMutation = useMutation({
    mutationFn: () => apiClient.compactSessionMemory(sessionId, projectId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['context-state', projectId, sessionId] })
      queryClient.invalidateQueries({ queryKey: ['context-recent', sessionId] })
      queryClient.invalidateQueries({ queryKey: ['context-summaries', sessionId] })
      queryClient.invalidateQueries({ queryKey: ['context-memories', projectId, sessionId] })
    },
  })

  const isLoading = stateQuery.isLoading || recentQuery.isLoading || summariesQuery.isLoading || memoriesQuery.isLoading
  const memories = memoriesQuery.data ?? []
  const pinned = useMemo(() => memories.filter((item) => item.is_pinned), [memories])
  const unpinned = useMemo(() => memories.filter((item) => !item.is_pinned), [memories])
  const state = stateQuery.data

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-bold text-gray-900">
            <BrainCircuit className="h-5 w-5 text-primary" />
            研究记忆工作台
          </h2>
          <p className="mt-1 text-sm text-gray-500">
            这里保存当前项目会话的任务状态、阶段摘要和可复用研究结论。
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="primary">Session: {sessionId.slice(-10)}</Badge>
          <Button
            variant="outline"
            size="sm"
            className="gap-2"
            onClick={() => compactMutation.mutate()}
            disabled={compactMutation.isPending || !state}
          >
            {compactMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            压缩记忆
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="gap-2"
            onClick={() => {
              stateQuery.refetch()
              recentQuery.refetch()
              summariesQuery.refetch()
              memoriesQuery.refetch()
            }}
            disabled={isLoading}
          >
            <RefreshCw className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
            刷新
          </Button>
        </div>
      </div>

      {compactMutation.isSuccess && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          已生成摘要 {compactMutation.data.summary_created ?? '-'}，检查点 {compactMutation.data.checkpoint_created ?? '-'}，清理低价值记忆 {compactMutation.data.pruned_count} 条。
        </div>
      )}

      {(stateQuery.isError || recentQuery.isError || summariesQuery.isError || memoriesQuery.isError || compactMutation.isError) && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">
          记忆工作台加载失败：{((stateQuery.error || recentQuery.error || summariesQuery.error || memoriesQuery.error || compactMutation.error) as Error)?.message}
        </div>
      )}

      <section className="grid grid-cols-1 gap-4 xl:grid-cols-4">
        <GlassCard className="border-gray-200 bg-white">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-sm text-gray-500">当前任务</p>
              <p className="mt-2 text-xl font-semibold text-gray-900">{state?.current_task_type ?? 'qa'}</p>
            </div>
            <MessageSquareText className="h-5 w-5 text-primary" />
          </div>
        </GlassCard>
        <GlassCard className="border-gray-200 bg-white">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-sm text-gray-500">长期记忆</p>
              <p className="mt-2 text-xl font-semibold text-gray-900">{memories.length}</p>
            </div>
            <BrainCircuit className="h-5 w-5 text-emerald-600" />
          </div>
        </GlassCard>
        <GlassCard className="border-gray-200 bg-white">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-sm text-gray-500">阶段摘要</p>
              <p className="mt-2 text-xl font-semibold text-gray-900">{summariesQuery.data?.length ?? 0}</p>
            </div>
            <FileText className="h-5 w-5 text-amber-600" />
          </div>
        </GlassCard>
        <GlassCard className="border-gray-200 bg-white">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-sm text-gray-500">最近更新</p>
              <p className="mt-2 text-xl font-semibold text-gray-900">{formatDate(state?.updated_at)}</p>
            </div>
            <Clock3 className="h-5 w-5 text-gray-500" />
          </div>
        </GlassCard>
      </section>

      <section className="grid grid-cols-1 gap-5 xl:grid-cols-[1.15fr_0.85fr]">
        <GlassCard className="border-gray-200 bg-white">
          <div className="space-y-4">
            <div>
              <h3 className="text-base font-semibold text-gray-900">长期记忆</h3>
              <p className="mt-1 text-sm text-gray-500">RAG 在对比、解释和 Gap 类问题中会自动沉淀结论。</p>
            </div>
            {isLoading && (
              <div className="flex justify-center py-10">
                <Loader2 className="h-5 w-5 animate-spin text-primary" />
              </div>
            )}
            {!isLoading && memories.length === 0 && (
              <div className="rounded-lg border border-dashed border-gray-200 py-10 text-center text-sm text-gray-400">
                还没有长期记忆。去“跨文献对话”里问一个对比、原因或 Gap 问题后，这里会出现自动沉淀的结论。
              </div>
            )}
            {pinned.length > 0 && (
              <div className="space-y-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-gray-400">置顶</p>
                {pinned.map((item) => <MemoryCard key={item.id} item={item} />)}
              </div>
            )}
            {unpinned.length > 0 && (
              <div className="space-y-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-gray-400">全部</p>
                {unpinned.map((item) => <MemoryCard key={item.id} item={item} />)}
              </div>
            )}
          </div>
        </GlassCard>

        <div className="space-y-5">
          <GlassCard className="border-gray-200 bg-white">
            <div className="space-y-4">
              <h3 className="flex items-center gap-2 text-base font-semibold text-gray-900">
                <History className="h-4 w-4 text-primary" />
                最近对话
              </h3>
              {!recentQuery.data?.length && !recentQuery.isLoading && (
                <p className="text-sm text-gray-400">暂无会话记录。</p>
              )}
              <div className="space-y-3">
                {(recentQuery.data ?? []).map((turn) => (
                  <div key={turn.id} className="rounded-lg border border-gray-200 bg-gray-50 px-3 py-2">
                    <div className="mb-1 flex items-center justify-between gap-2">
                      <Badge variant={turn.role === 'user' ? 'primary' : 'warning'}>{turn.role}</Badge>
                      <span className="text-[11px] text-gray-400">#{turn.turn_index}</span>
                    </div>
                    <p className="line-clamp-3 text-xs leading-5 text-gray-600">{turn.content}</p>
                  </div>
                ))}
              </div>
            </div>
          </GlassCard>

          <GlassCard className="border-gray-200 bg-white">
            <div className="space-y-4">
              <h3 className="flex items-center gap-2 text-base font-semibold text-gray-900">
                <FileText className="h-4 w-4 text-amber-600" />
                阶段摘要
              </h3>
              {!summariesQuery.data?.length && !summariesQuery.isLoading && (
                <p className="text-sm text-gray-400">暂无摘要。会话变长后可点击“压缩记忆”生成。</p>
              )}
              <div className="space-y-3">
                {(summariesQuery.data ?? []).slice(0, 5).map((summary) => (
                  <div key={summary.id} className="rounded-lg border border-gray-200 bg-gray-50 px-3 py-2">
                    <div className="mb-1 flex items-center justify-between gap-2">
                      <Badge>{summary.summary_type}</Badge>
                      <span className="text-[11px] text-gray-400">{formatDate(summary.created_at)}</span>
                    </div>
                    <p className="line-clamp-4 text-xs leading-5 text-gray-600">{summary.summary_text}</p>
                  </div>
                ))}
              </div>
            </div>
          </GlassCard>
        </div>
      </section>
    </div>
  )
}
