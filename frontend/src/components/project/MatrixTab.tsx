import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { Target, Cpu, Database, BarChart, Loader2, RefreshCw, FileText, Image, Table2 } from 'lucide-react'
import { GlassCard } from '@/components/ui/GlassCard'
import { Button } from '@/components/ui/Button'
import { apiClient } from '@/api/client'
import { SCENARIO_UI_CONFIG } from '@/config/scenarioConfig'
import { ProjectScenario, MatrixCell, MatrixCellEvidence } from '@/types/api'

const DIM_META = [
  { id: 'problem' as const, name: 'Problem', icon: Target, color: 'text-rose-500' },
  { id: 'method' as const, name: 'Method', icon: Cpu, color: 'text-blue-500' },
  { id: 'datasets' as const, name: 'Datasets', icon: Database, color: 'text-emerald-500' },
  { id: 'metrics' as const, name: 'Metrics', icon: BarChart, color: 'text-purple-500' },
]

const EV_TYPE_ICON = {
  text: FileText,
  figure: Image,
  table: Table2,
} as const

const EV_TYPE_LABEL = { text: '文本', figure: '图片', table: '表格' } as const

function EvidencePopover({ evidence }: { evidence: MatrixCellEvidence[] }) {
  if (evidence.length === 0) return null
  const grouped = { text: [] as MatrixCellEvidence[], figure: [] as MatrixCellEvidence[], table: [] as MatrixCellEvidence[] }
  for (const ev of evidence) {
    const key = ev.type in grouped ? ev.type : 'text'
    grouped[key as keyof typeof grouped].push(ev)
  }
  return (
    <div className="absolute z-50 left-0 right-0 top-full mt-1 bg-white rounded-xl shadow-xl border border-gray-200 p-3 space-y-2 max-h-72 overflow-y-auto">
      {(Object.entries(grouped) as [keyof typeof grouped, MatrixCellEvidence[]][]).map(([type, items]) => {
        if (items.length === 0) return null
        const Icon = EV_TYPE_ICON[type]
        const label = EV_TYPE_LABEL[type]
        return (
          <div key={type}>
            <div className="flex items-center gap-1.5 text-xs font-bold text-gray-500 uppercase tracking-wider mb-1">
              <Icon className="w-3 h-3" />
              {label} ({items.length})
            </div>
            {items.map((ev, i) => (
              <div key={i} className="text-xs text-gray-600 pl-4 py-1 border-l-2 border-gray-200 mb-1 leading-relaxed">
                {ev.caption && <span className="font-medium text-gray-800">{ev.caption} </span>}
                {ev.quote && <span className="italic">"{ev.quote.slice(0, 120)}{ev.quote.length > 120 ? '…' : ''}"</span>}
                {!ev.caption && !ev.quote && <span className="text-gray-400">Pg.{ev.page}</span>}
              </div>
            ))}
          </div>
        )
      })}
    </div>
  )
}

interface MatrixTabProps {
  projectId: number
  scenario: ProjectScenario
}

export function MatrixTab({ projectId, scenario }: MatrixTabProps) {
  const queryClient = useQueryClient()
  const config = SCENARIO_UI_CONFIG[scenario]
  const [hoveredCell, setHoveredCell] = useState<string | null>(null)

  const { data: matrix, isLoading, error } = useQuery({
    queryKey: ['matrix', projectId],
    queryFn: () => apiClient.getMatrix(projectId),
    retry: false,
  })

  const buildMutation = useMutation({
    mutationFn: () => apiClient.buildMatrix(projectId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['matrix', projectId] }),
  })

  if (isLoading) {
    return (
      <div className="flex justify-center py-20">
        <Loader2 className="w-6 h-6 animate-spin text-primary" />
      </div>
    )
  }

  if (error || !matrix || !matrix.rows || matrix.rows.length === 0) {
    return (
      <GlassCard className="flex flex-col items-center justify-center h-64 gap-4 text-gray-400">
        <p>尚无对比矩阵。请先确保项目内有已完成解析的论文，然后点击生成。</p>
        <Button
          variant="outline"
          onClick={() => buildMutation.mutate()}
          disabled={buildMutation.isPending}
          className="gap-2"
        >
          {buildMutation.isPending ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <RefreshCw className="w-4 h-4" />
          )}
          生成对比矩阵
        </Button>
        {buildMutation.isError && (
          <p className="text-red-500 text-sm">{(buildMutation.error as Error).message}</p>
        )}
      </GlassCard>
    )
  }

  const rows = matrix.rows
  const colCount = rows.length

  return (
    <div className="space-y-4">
      <div className="px-2">
        <h2 className={`text-lg font-bold flex items-center gap-2 ${config.color}`}>
          <config.icon className="w-5 h-5" />
          {config.matrixTitle}
        </h2>
        <p className="text-sm text-gray-500 mt-1">系统已根据您的研究目的，高亮对齐了核心对比维度。悬停单元格可查看关联证据。</p>
      </div>

      <div className="flex justify-end">
        <Button
          variant="outline"
          size="sm"
          onClick={() => buildMutation.mutate()}
          disabled={buildMutation.isPending}
          className="gap-2"
        >
          {buildMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
          重新生成
        </Button>
      </div>

      <div className="overflow-x-auto pb-4">
        <div style={{ minWidth: `${Math.max(800, colCount * 280)}px` }}>
          {/* 表头 */}
          <div
            className="grid gap-3 mb-3"
            style={{ gridTemplateColumns: `200px repeat(${colCount}, 1fr)` }}
          >
            <div className="p-3 text-xs font-bold text-gray-400 uppercase tracking-wider flex items-end">
              维度 \ 文献
            </div>
            {rows.map((row) => (
              <div
                key={row.paper_id}
                className="p-3 bg-white/60 backdrop-blur-md rounded-xl border border-white/20 shadow-sm"
              >
                <div className="font-semibold text-gray-900 text-sm line-clamp-2">
                  {row.title}
                </div>
              </div>
            ))}
          </div>

          {/* 矩阵行 */}
          {DIM_META.map((dim, idx) => (
            <motion.div
              key={dim.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.08 }}
              className="grid gap-3 mb-3"
              style={{ gridTemplateColumns: `200px repeat(${colCount}, 1fr)` }}
            >
              <div className="p-3 flex items-center gap-2 bg-white/40 backdrop-blur-md rounded-xl border border-white/20">
                <dim.icon className={`w-4 h-4 ${dim.color}`} />
                <span className="font-semibold text-gray-800 text-sm">{dim.name}</span>
              </div>

              {rows.map((row) => {
                const cell: MatrixCell = row[dim.id]
                const cellId = `${row.paper_id}-${dim.id}`
                const hasEvidence = cell.evidence && cell.evidence.length > 0
                const evCounts = { text: 0, figure: 0, table: 0 }
                for (const ev of cell.evidence || []) {
                  if (ev.type in evCounts) evCounts[ev.type as keyof typeof evCounts]++
                }
                return (
                  <div
                    key={row.paper_id}
                    className="relative"
                    onMouseEnter={() => hasEvidence && setHoveredCell(cellId)}
                    onMouseLeave={() => setHoveredCell(null)}
                  >
                    <GlassCard className="p-3">
                      <p className="text-sm text-gray-700 leading-relaxed">
                        {cell.text ?? <span className="text-gray-400 italic">暂无数据</span>}
                      </p>
                      {/* 证据类型指示器 */}
                      {hasEvidence && (
                        <div className="flex items-center gap-1.5 mt-2 pt-2 border-t border-gray-100">
                          {evCounts.text > 0 && (
                            <span className="inline-flex items-center gap-0.5 text-[10px] text-gray-500 bg-gray-100 px-1.5 py-0.5 rounded">
                              <FileText className="w-2.5 h-2.5" />{evCounts.text}
                            </span>
                          )}
                          {evCounts.figure > 0 && (
                            <span className="inline-flex items-center gap-0.5 text-[10px] text-blue-600 bg-blue-50 px-1.5 py-0.5 rounded">
                              <Image className="w-2.5 h-2.5" />{evCounts.figure}
                            </span>
                          )}
                          {evCounts.table > 0 && (
                            <span className="inline-flex items-center gap-0.5 text-[10px] text-emerald-600 bg-emerald-50 px-1.5 py-0.5 rounded">
                              <Table2 className="w-2.5 h-2.5" />{evCounts.table}
                            </span>
                          )}
                        </div>
                      )}
                    </GlassCard>
                    {/* hover 弹出证据详情 */}
                    {hoveredCell === cellId && <EvidencePopover evidence={cell.evidence} />}
                  </div>
                )
              })}
            </motion.div>
          ))}
        </div>
      </div>
    </div>
  )
}
