import { useMemo, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Network, Loader2, AlertTriangle } from 'lucide-react'

import { GlassCard } from '@/components/ui/GlassCard'
import { Button } from '@/components/ui/Button'
import { apiClient } from '@/api/client'
import type { KGPaperFactsResponse, KGStatementResponse } from '@/types/api'

type NodeType = {
  id: number
  label: string
  kind: string
  x: number
  y: number
}

type EdgeType = {
  id: string
  sourceId: number
  targetId: number
  label: string
  status: string
}

interface KGTabProps {
  projectId: number
  paperIds: number[]
}

const NODE_COLORS: Record<string, string> = {
  Paper: '#1d4ed8',
  Method: '#059669',
  Dataset: '#7c3aed',
  Metric: '#db2777',
  Task: '#c2410c',
  Evaluation: '#0f766e',
}

const STAGE_COLORS: Record<string, string> = {
  trusted: '#16a34a',
  candidate: '#f59e0b',
  rejected: '#ef4444',
}

function calcLayout(nodes: Omit<NodeType, 'x' | 'y'>[]): NodeType[] {
  const grouped = new Map<string, Omit<NodeType, 'x' | 'y'>[]>()
  for (const n of nodes) {
    const list = grouped.get(n.kind) || []
    list.push(n)
    grouped.set(n.kind, list)
  }

  const columns = Array.from(grouped.keys()).sort((a, b) => a.localeCompare(b))
  const out: NodeType[] = []
  columns.forEach((kind, colIndex) => {
    const list = grouped.get(kind) || []
    list.forEach((n, rowIndex) => {
      out.push({
        ...n,
        x: 140 + colIndex * 220,
        y: 90 + rowIndex * 100,
      })
    })
  })
  return out
}

function buildGraph(facts: KGPaperFactsResponse, statusFilter: string): { nodes: NodeType[]; edges: EdgeType[] } {
  const nodeBase = facts.entities.map((ent) => ({
    id: ent.id,
    label: ent.display_name || ent.canonical_name,
    kind: ent.entity_type,
  }))

  const nodeSet = new Set(nodeBase.map((n) => n.id))
  const edges: EdgeType[] = []

  facts.statements.forEach((st: KGStatementResponse) => {
    if (statusFilter !== 'all' && st.status !== statusFilter) return

    const sourceId = st.subject_entity_id
    const targetId = st.object_entity_id
    if (!sourceId || !targetId) return
    if (!nodeSet.has(sourceId) || !nodeSet.has(targetId)) return

    edges.push({
      id: `${st.id}-${sourceId}-${targetId}`,
      sourceId,
      targetId,
      label: st.predicate,
      status: st.status,
    })
  })

  const usedNodeIds = new Set<number>()
  edges.forEach((e) => {
    usedNodeIds.add(e.sourceId)
    usedNodeIds.add(e.targetId)
  })

  const visibleNodes = nodeBase.filter((n) => usedNodeIds.has(n.id))
  return { nodes: calcLayout(visibleNodes), edges }
}

export function KGTab({ projectId, paperIds }: KGTabProps) {
  const [selectedPaperId, setSelectedPaperId] = useState<number | null>(paperIds[0] ?? null)
  const [statusFilter, setStatusFilter] = useState<'all' | 'trusted' | 'candidate' | 'rejected'>('trusted')
  const [buildHint, setBuildHint] = useState<string>('')

  const factsQuery = useQuery({
    queryKey: ['kg-facts', selectedPaperId],
    queryFn: () => apiClient.getPaperKGFacts(selectedPaperId!),
    enabled: selectedPaperId !== null,
  })

  const buildMutation = useMutation({
    mutationFn: async () => {
      const first = await apiClient.buildPaperKG(selectedPaperId!)
      // 没有候选事实时尝试先做一次抽取，再重建 KG。
      if (first.candidates === 0) {
        try {
          await apiClient.extractPaper(selectedPaperId!)
          const second = await apiClient.buildPaperKG(selectedPaperId!)
          return second
        } catch {
          return first
        }
      }
      return first
    },
    onSuccess: (res) => {
      factsQuery.refetch()
      conflictsQuery.refetch()
      if (res.candidates > 0) {
        setBuildHint(`构建完成：候选 ${res.candidates}，可信 ${res.trusted}，冲突 ${res.conflicts}`)
      } else {
        setBuildHint('构建已执行，但当前论文缺少可抽取事实（可能尚未完成解析/抽取）。')
      }
    },
    onError: (err) => {
      const msg = (err as Error)?.message || '构建失败'
      setBuildHint(`构建失败：${msg}`)
    },
  })

  const conflictsQuery = useQuery({
    queryKey: ['kg-conflicts', projectId],
    queryFn: () => apiClient.getKGConflicts(projectId, 50),
    enabled: projectId > 0,
  })

  const graph = useMemo(() => {
    if (!factsQuery.data) return { nodes: [], edges: [] }
    return buildGraph(factsQuery.data, statusFilter)
  }, [factsQuery.data, statusFilter])

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <select
          className="rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm"
          value={selectedPaperId ?? ''}
          onChange={(e) => setSelectedPaperId(Number(e.target.value))}
          disabled={paperIds.length === 0}
        >
          {paperIds.map((pid) => (
            <option key={pid} value={pid}>
              论文 #{pid}
            </option>
          ))}
        </select>

        {(['all', 'trusted', 'candidate', 'rejected'] as const).map((s) => (
          <Button
            key={s}
            variant={statusFilter === s ? 'primary' : 'outline'}
            size="sm"
            onClick={() => setStatusFilter(s)}
          >
            {s}
          </Button>
        ))}

        <Button
          variant="outline"
          size="sm"
          disabled={selectedPaperId === null || buildMutation.isPending}
          onClick={() => buildMutation.mutate()}
        >
          {buildMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
          构建 KG
        </Button>
      </div>

      {buildHint && (
        <div className="text-sm rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-gray-700">
          {buildHint}
        </div>
      )}

      <GlassCard className="p-0 overflow-hidden">
        <div className="p-4 border-b border-gray-100 flex items-center justify-between">
          <div className="flex items-center gap-2 text-gray-800 font-semibold">
            <Network className="w-4 h-4" />
            知识图谱可视化
          </div>
          {factsQuery.isLoading && <Loader2 className="w-4 h-4 animate-spin text-primary" />}
        </div>

        <div className="p-4">
          {!selectedPaperId && (
            <p className="text-sm text-gray-500">当前项目还没有可视化的论文图谱。</p>
          )}

          {selectedPaperId && factsQuery.isError && (
            <div className="space-y-2">
              <p className="text-sm text-red-600">加载图谱失败，请先构建 KG。</p>
              <Button
                size="sm"
                onClick={() => buildMutation.mutate()}
                disabled={buildMutation.isPending}
              >
                {buildMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                一键构建当前论文 KG
              </Button>
            </div>
          )}

          {selectedPaperId && !factsQuery.isLoading && !factsQuery.isError && graph.nodes.length === 0 && (
            <div className="space-y-2">
              <p className="text-sm text-gray-500">该论文暂无可显示的实体关系，请先执行图谱构建。</p>
              <Button
                size="sm"
                onClick={() => buildMutation.mutate()}
                disabled={buildMutation.isPending}
              >
                {buildMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                立即构建 KG
              </Button>
            </div>
          )}

          {graph.nodes.length > 0 && (
            <div className="overflow-auto rounded-xl border border-gray-200 bg-white">
              <svg width={1200} height={560} className="block">
                {graph.edges.map((edge) => {
                  const source = graph.nodes.find((n) => n.id === edge.sourceId)
                  const target = graph.nodes.find((n) => n.id === edge.targetId)
                  if (!source || !target) return null
                  const color = STAGE_COLORS[edge.status] || '#94a3b8'
                  const mx = (source.x + target.x) / 2
                  const my = (source.y + target.y) / 2
                  return (
                    <g key={edge.id}>
                      <line x1={source.x} y1={source.y} x2={target.x} y2={target.y} stroke={color} strokeWidth={2} opacity={0.85} />
                      <text x={mx} y={my - 6} textAnchor="middle" fontSize={11} fill={color}>
                        {edge.label}
                      </text>
                    </g>
                  )
                })}

                {graph.nodes.map((node) => {
                  const fill = NODE_COLORS[node.kind] || '#334155'
                  return (
                    <g key={node.id}>
                      <circle cx={node.x} cy={node.y} r={26} fill={fill} opacity={0.9} />
                      <text x={node.x} y={node.y + 4} textAnchor="middle" fontSize={10} fill="#fff">
                        {node.kind.slice(0, 4)}
                      </text>
                      <text x={node.x} y={node.y + 44} textAnchor="middle" fontSize={12} fill="#0f172a">
                        {node.label.length > 26 ? `${node.label.slice(0, 26)}...` : node.label}
                      </text>
                    </g>
                  )
                })}
              </svg>
            </div>
          )}
        </div>
      </GlassCard>

      <GlassCard>
        <div className="flex items-center gap-2 mb-3 text-sm font-semibold text-gray-700">
          <AlertTriangle className="w-4 h-4 text-amber-500" />
          冲突事实
        </div>
        {conflictsQuery.isLoading && <p className="text-sm text-gray-500">加载冲突列表中...</p>}
        {!conflictsQuery.isLoading && (conflictsQuery.data?.items?.length ?? 0) === 0 && (
          <p className="text-sm text-gray-500">当前没有冲突记录。</p>
        )}
        {(conflictsQuery.data?.items ?? []).slice(0, 6).map((c) => (
          <div key={c.statement_id} className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800 mb-2">
            {c.subject} {c.predicate} {c.object} · {c.conflict_note || '冲突'}
          </div>
        ))}
      </GlassCard>
    </div>
  )
}
