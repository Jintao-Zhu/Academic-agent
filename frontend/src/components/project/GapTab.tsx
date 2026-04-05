import { useMutation, useQueryClient } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { Sparkles, ArrowRight, Loader2, RefreshCw, FileText, Image, Table2 } from 'lucide-react'
import { GlassCard } from '@/components/ui/GlassCard'
import { Button } from '@/components/ui/Button'
import { apiClient } from '@/api/client'
import { SCENARIO_UI_CONFIG } from '@/config/scenarioConfig'
import { ProjectScenario, GapAnalysisEvidence } from '@/types/api'

const EV_STYLE = {
  text: { icon: FileText, label: '文本证据', bg: 'bg-gray-50', border: 'border-gray-200', text: 'text-gray-700' },
  figure: { icon: Image, label: '图示证据', bg: 'bg-blue-50', border: 'border-blue-200', text: 'text-blue-700' },
  table: { icon: Table2, label: '表格证据', bg: 'bg-emerald-50', border: 'border-emerald-200', text: 'text-emerald-700' },
} as const

interface GapTabProps {
  projectId: number
  scenario: ProjectScenario
}

export function GapTab({ projectId, scenario }: GapTabProps) {
  const queryClient = useQueryClient()
  const config = SCENARIO_UI_CONFIG[scenario]

  // 调用真实 API 进行 Gap 分析
  const analyzeMutation = useMutation({
    mutationFn: () => apiClient.analyzeGap(projectId, {}),
    onSuccess: (data) => {
      queryClient.setQueryData(['gaps', projectId], data)
    },
  })

  // 从缓存或最新结果中获取数据
  const cached = queryClient.getQueryData<Awaited<ReturnType<typeof apiClient.analyzeGap>>>(['gaps', projectId])
  const result = cached ?? analyzeMutation.data

  // 初始状态：未开始分析
  if (!result && !analyzeMutation.isPending && !analyzeMutation.isSuccess) {
    return (
      <GlassCard className="flex flex-col items-center justify-center h-64 gap-4 text-gray-400">
        <Sparkles className={`w-10 h-10 opacity-20 ${config.color}`} />
        <p>{config.gapEmptyText}</p>
        <Button onClick={() => analyzeMutation.mutate()} className="gap-2">
          <Sparkles className="w-4 h-4" />
          启动 Gap 分析
        </Button>
      </GlassCard>
    )
  }

  // 分析中状态
  if (analyzeMutation.isPending) {
    return (
      <div className="flex flex-col items-center justify-center py-20 gap-4 text-gray-400">
        <Loader2 className={`w-8 h-8 animate-spin ${config.color}`} />
        <p className="text-gray-600 font-medium">{config.gapEmptyText}</p>
      </div>
    )
  }

  // 错误状态
  if (analyzeMutation.isError) {
    return (
      <GlassCard className="p-6 border-l-4 border-l-red-500 flex flex-col gap-4">
        <p className="text-red-600">分析失败，请确认文献库是否已完成解析。</p>
        <Button 
          onClick={() => analyzeMutation.mutate()} 
          variant="outline"
          className="w-fit gap-2"
        >
          <RefreshCw className="w-4 h-4" />
          重新尝试
        </Button>
      </GlassCard>
    )
  }

  // 没有结果
  if (!result || !result.potential_gaps || result.potential_gaps.length === 0) {
    return (
      <GlassCard className="p-6 text-gray-500 text-center">
        <p>文献量过少，暂无法挖掘出明显的研究空白。</p>
      </GlassCard>
    )
  }

  // 渲染真实数据
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Sparkles className="w-5 h-5 text-amber-500" />
          <h2 className="text-lg font-bold">AI 智能挖掘的研究空白</h2>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => analyzeMutation.mutate()}
          disabled={analyzeMutation.isPending}
          className="gap-2"
        >
          <RefreshCw className="w-4 h-4" />
          重新分析
        </Button>
      </div>

      {/* 总结摘要 */}
      {result.llm_summary && (
        <GlassCard className="p-5 border-l-4 border-l-amber-400">
          <p className="text-gray-700 leading-relaxed">{result.llm_summary}</p>
        </GlassCard>
      )}

      {/* 逐项展示 Gap */}
      {result.potential_gaps.map((gapText: string, idx: number) => {
        const splitIndex = gapText.indexOf(':')
        const title = splitIndex > -1 ? gapText.slice(0, splitIndex).trim() : `研究空白 ${idx + 1}`
        const desc = splitIndex > -1 ? gapText.slice(splitIndex + 1).trim() : gapText
        const allEvidence = (result.evidence || []) as GapAnalysisEvidence[]

        // 按类型分组证据
        const textEv = allEvidence.filter(e => (e.evidence_type || 'text') === 'text')
        const figureEv = allEvidence.filter(e => e.evidence_type === 'figure')
        const tableEv = allEvidence.filter(e => e.evidence_type === 'table')

        return (
        <motion.div
          key={idx}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: idx * 0.1 }}
        >
          <GlassCard className="p-6 border-l-4 border-l-amber-500">
            <div className="flex items-start justify-between gap-4 mb-3">
              <h3 className="text-lg font-bold text-gray-900">{title}</h3>
            </div>

            {/* 创新切入点 */}
            {desc && (
              <div className="flex items-start gap-3 mt-4 p-4 bg-amber-50 rounded-xl text-amber-800">
                <ArrowRight className="w-5 h-5 mt-0.5 shrink-0" />
                <div>
                  <span className="font-bold">创新切入点：</span>
                  {desc}
                </div>
              </div>
            )}

            {/* 事实支撑依据 — 按证据类型分组显示 */}
            {allEvidence.length > 0 && (
              <div className="mt-6 space-y-4">
                <h4 className="text-sm font-bold text-gray-500 uppercase tracking-wider">
                  事实支撑依据
                </h4>

                {([
                  { items: textEv, type: 'text' as const },
                  { items: tableEv, type: 'table' as const },
                  { items: figureEv, type: 'figure' as const },
                ]).map(({ items, type }) => {
                  if (items.length === 0) return null
                  const style = EV_STYLE[type]
                  const Icon = style.icon
                  return (
                    <div key={type}>
                      <div className={`flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider mb-2 ${style.text}`}>
                        <Icon className="w-3.5 h-3.5" />
                        {style.label} ({items.length})
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        {items.slice(0, 4).map((ev, i) => (
                          <div key={i} className={`rounded-xl p-3 border ${style.bg} ${style.border}`}>
                            <div className="flex items-center gap-2 mb-1">
                              <span className="text-xs font-semibold text-gray-800 truncate max-w-[200px]">{ev.title}</span>
                              <span className="text-[10px] text-gray-400">{ev.dimension}</span>
                            </div>
                            {ev.caption && (
                              <p className="text-xs font-medium text-gray-700 mb-1">{ev.caption}</p>
                            )}
                            <p className="text-xs text-gray-600 italic leading-relaxed line-clamp-3">
                              {ev.value || '请在论文详情中查看原文定位。'}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </GlassCard>
        </motion.div>
      )})}
    </div>
  )
}
