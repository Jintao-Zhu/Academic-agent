import { useMemo, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Network, Loader2, AlertTriangle, GitBranch, Table2, RefreshCw, Layers3 } from 'lucide-react'

import { GlassCard } from '@/components/ui/GlassCard'
import { Button } from '@/components/ui/Button'
import { apiClient } from '@/api/client'
import type {
  KGPaperFactsResponse,
  KGProjectGraphResponse,
  KGStatementResponse,
} from '@/types/api'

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
  statementType?: string
  evidenceCount?: number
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

function buildProjectGraph(data: KGProjectGraphResponse, statusFilter: string): { nodes: NodeType[]; edges: EdgeType[] } {
  const nodeBase = data.nodes.map((node) => ({
    id: node.id,
    label: node.label || node.canonical_name,
    kind: node.entity_type,
  }))
  const nodeSet = new Set(nodeBase.map((n) => n.id))
  const edges: EdgeType[] = []

  data.edges.forEach((edge) => {
    if (statusFilter !== 'all' && edge.status !== statusFilter) return
    if (!nodeSet.has(edge.source_id) || !nodeSet.has(edge.target_id)) return
    edges.push({
      id: String(edge.id),
      sourceId: edge.source_id,
      targetId: edge.target_id,
      label: edge.predicate,
      status: edge.status,
      statementType: edge.statement_type,
      evidenceCount: edge.evidence_count,
    })
  })

  const usedNodeIds = new Set<number>()
  edges.forEach((edge) => {
    usedNodeIds.add(edge.sourceId)
    usedNodeIds.add(edge.targetId)
  })
  const visibleNodes = nodeBase.filter((node) => usedNodeIds.has(node.id))
  return { nodes: calcLayout(visibleNodes), edges }
}

function statNumber(stats: Record<string, unknown> | undefined, key: string) {
  const value = stats?.[key]
  return typeof value === 'number' ? value : 0
}

export function KGTab({ projectId, paperIds }: KGTabProps) {
  const [viewMode, setViewMode] = useState<'project' | 'paper'>('project')
  const [selectedPaperId, setSelectedPaperId] = useState<number | null>(paperIds[0] ?? null)
  const [statusFilter, setStatusFilter] = useState<'all' | 'trusted' | 'candidate' | 'rejected'>('trusted')
  const [buildHint, setBuildHint] = useState<string>('')

  const projectGraphQuery = useQuery({
    queryKey: ['kg-project-graph', projectId, statusFilter],
    queryFn: () => apiClient.getProjectKGGraph(projectId, { status: statusFilter, limit: 400 }),
    enabled: projectId > 0,
  })

  const factsQuery = useQuery({
    queryKey: ['kg-facts', selectedPaperId],
    queryFn: () => apiClient.getPaperKGFacts(selectedPaperId!),
    enabled: viewMode === 'paper' && selectedPaperId !== null,
  })

  const rebuildMutation = useMutation({
    mutationFn: () => apiClient.rebuildProjectKG(projectId),
    onSuccess: (res) => {
      projectGraphQuery.refetch()
      conflictsQuery.refetch()
      setBuildHint(`项目 KG 已重建：处理 ${res.papers_processed} 篇，可信 ${res.total_trusted}，冲突 ${res.total_conflicts}`)
    },
    onError: (err) => {
      setBuildHint(`项目 KG 重建失败：${(err as Error)?.message || '未知错误'}`)
    },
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
      projectGraphQuery.refetch()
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
    if (viewMode === 'project') {
      if (!projectGraphQuery.data) return { nodes: [], edges: [] }
      return buildProjectGraph(projectGraphQuery.data, statusFilter)
    }
    if (!factsQuery.data) return { nodes: [], edges: [] }
    return buildGraph(factsQuery.data, statusFilter)
  }, [factsQuery.data, projectGraphQuery.data, statusFilter, viewMode])

  const projectStats = projectGraphQuery.data?.stats
  const projectResults = projectGraphQuery.data?.results ?? []

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant={viewMode === 'project' ? 'primary' : 'outline'}
          size="sm"
          className="gap-2"
          onClick={() => setViewMode('project')}
        >
          <GitBranch className="w-4 h-4" />
          项目图谱
        </Button>
        <Button
          variant={viewMode === 'paper' ? 'primary' : 'outline'}
          size="sm"
          onClick={() => setViewMode('paper')}
        >
          单篇图谱
        </Button>
        <select
          className="rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm"
          value={selectedPaperId ?? ''}
          onChange={(e) => setSelectedPaperId(Number(e.target.value))}
          disabled={paperIds.length === 0 || viewMode === 'project'}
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
          disabled={selectedPaperId === null || buildMutation.isPending || viewMode === 'project'}
          onClick={() => buildMutation.mutate()}
        >
          {buildMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
          构建 KG
        </Button>
        <Button
          variant="outline"
          size="sm"
          className="gap-2"
          disabled={rebuildMutation.isPending}
          onClick={() => rebuildMutation.mutate()}
        >
          {rebuildMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
          重建项目 KG
        </Button>
      </div>

      {buildHint && (
        <div className="text-sm rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-gray-700">
          {buildHint}
        </div>
      )}

      {viewMode === 'project' && (
        <section className="grid grid-cols-1 gap-3 md:grid-cols-4">
          {[
            { label: '实体', value: statNumber(projectStats, 'nodes'), Icon: Layers3 },
            { label: '关系', value: statNumber(projectStats, 'edges'), Icon: Network },
            { label: '结果事实', value: statNumber(projectStats, 'results'), Icon: Table2 },
            { label: '论文', value: statNumber(projectStats, 'papers'), Icon: GitBranch },
          ].map(({ label, value, Icon }) => (
            <GlassCard key={String(label)} className="bg-white">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="text-sm text-gray-500">{String(label)}</p>
                  <p className="mt-2 text-2xl font-semibold text-gray-900">{value}</p>
                </div>
                <Icon className="h-5 w-5 text-primary" />
              </div>
            </GlassCard>
          ))}
        </section>
      )}

      <GlassCard className="p-0 overflow-hidden">
        <div className="p-4 border-b border-gray-100 flex items-center justify-between">
          <div className="flex items-center gap-2 text-gray-800 font-semibold">
            <Network className="w-4 h-4" />
            {viewMode === 'project' ? '项目级知识图谱' : '单篇知识图谱'}
          </div>
          {(factsQuery.isLoading || projectGraphQuery.isLoading) && <Loader2 className="w-4 h-4 animate-spin text-primary" />}
        </div>

        <div className="p-4">
          {viewMode === 'paper' && !selectedPaperId && (
            <p className="text-sm text-gray-500">当前项目还没有可视化的论文图谱。</p>
          )}

          {viewMode === 'project' && projectGraphQuery.isError && (
            <div className="space-y-2">
              <p className="text-sm text-red-600">加载项目图谱失败，请尝试重建项目 KG。</p>
              <Button size="sm" onClick={() => rebuildMutation.mutate()} disabled={rebuildMutation.isPending}>
                {rebuildMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                重建项目 KG
              </Button>
            </div>
          )}

          {viewMode === 'paper' && selectedPaperId && factsQuery.isError && (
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

          {viewMode === 'project' && !projectGraphQuery.isLoading && !projectGraphQuery.isError && graph.nodes.length === 0 && (
            <div className="space-y-2">
              <p className="text-sm text-gray-500">该项目暂无可显示的实体关系。可以先重建项目 KG，或确保论文已完成抽取。</p>
              <Button size="sm" onClick={() => rebuildMutation.mutate()} disabled={rebuildMutation.isPending}>
                {rebuildMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                立即重建项目 KG
              </Button>
            </div>
          )}

          {viewMode === 'paper' && selectedPaperId && !factsQuery.isLoading && !factsQuery.isError && graph.nodes.length === 0 && (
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
                      {edge.evidenceCount !== undefined && (
                        <text x={mx} y={my + 9} textAnchor="middle" fontSize={10} fill="#64748b">
                          ev:{edge.evidenceCount}
                        </text>
                      )}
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

      {viewMode === 'project' && projectResults.length > 0 && (
        <GlassCard>
          <div className="flex items-center gap-2 mb-3 text-sm font-semibold text-gray-700">
            <Table2 className="w-4 h-4 text-primary" />
            方法-数据集-指标结果表
          </div>
          <div className="overflow-x-auto rounded-lg border border-gray-200">
            <table className="min-w-full divide-y divide-gray-100 text-left text-sm">
              <thead className="bg-gray-50 text-xs text-gray-500">
                <tr>
                  <th className="px-3 py-2 font-medium">Method</th>
                  <th className="px-3 py-2 font-medium">Dataset</th>
                  <th className="px-3 py-2 font-medium">Metric</th>
                  <th className="px-3 py-2 font-medium">Value</th>
                  <th className="px-3 py-2 font-medium">Paper</th>
                  <th className="px-3 py-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {projectResults.slice(0, 12).map((item) => (
                  <tr key={item.statement_id} className="hover:bg-gray-50">
                    <td className="px-3 py-2 text-gray-800">{item.method || '-'}</td>
                    <td className="px-3 py-2 text-gray-600">{item.dataset || '-'}</td>
                    <td className="px-3 py-2 text-gray-600">{item.metric || '-'}</td>
                    <td className="px-3 py-2 font-medium text-gray-900">{item.value_num ?? item.value_text ?? '-'}</td>
                    <td className="px-3 py-2 text-gray-500">{item.paper_title || `#${item.paper_id}`}</td>
                    <td className="px-3 py-2 text-gray-500">{item.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>
      )}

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
