import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, GitBranch, Loader2, RefreshCw, Search } from 'lucide-react'
import { apiClient } from '@/api/client'
import { Button } from '@/components/ui/Button'
import { GlassCard } from '@/components/ui/GlassCard'
import type { PaperResponse, ReferenceGraphNode } from '@/types/api'

interface ReferenceNetworkTabProps {
  projectId: number
  papers: PaperResponse[]
}

const LAYERS: Array<{ id: ReferenceGraphNode['pool_layer']; label: string }> = [
  { id: 'seed', label: 'Seed Papers' },
  { id: 'cited', label: 'Cited Papers' },
  { id: 'citing', label: 'Citing Papers' },
  { id: 'cited_candidate', label: 'Cited Candidates' },
  { id: 'citing_candidate', label: 'Citing Candidates' },
]

function numberStat(value: unknown) {
  return typeof value === 'number' ? value : 0
}

function shortTitle(title: string) {
  return title.length > 86 ? `${title.slice(0, 85)}...` : title
}

export function ReferenceNetworkTab({ projectId, papers }: ReferenceNetworkTabProps) {
  const queryClient = useQueryClient()
  const [selectedPaperId, setSelectedPaperId] = useState<number | ''>('')
  const [maxResults, setMaxResults] = useState(12)
  const activePaperId = selectedPaperId || papers[0]?.id || ''

  const graphQuery = useQuery({
    queryKey: ['reference-graph', projectId],
    queryFn: () => apiClient.getProjectReferenceGraph(projectId),
  })

  const discoverCitingMutation = useMutation({
    mutationFn: () => apiClient.discoverCitingReferences(projectId, Number(activePaperId), {
      max_results: maxResults,
      include_existing: true,
    }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['reference-graph', projectId] })
      queryClient.invalidateQueries({ queryKey: ['reference-candidates', projectId, Number(activePaperId)] })
    },
  })

  const graph = graphQuery.data
  const nodesByLayer = useMemo(() => {
    const grouped = new Map<ReferenceGraphNode['pool_layer'], ReferenceGraphNode[]>()
    for (const layer of LAYERS) grouped.set(layer.id, [])
    for (const node of graph?.nodes ?? []) {
      grouped.get(node.pool_layer)?.push(node)
    }
    return grouped
  }, [graph])

  const nodeTitle = useMemo(() => {
    const map = new Map<string, string>()
    for (const node of graph?.nodes ?? []) map.set(node.id, node.title)
    return map
  }, [graph])

  return (
    <div className="space-y-5">
      <GlassCard className="p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-center gap-3">
            <div className="rounded-lg bg-cyan-50 p-2 text-cyan-700">
              <GitBranch className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-gray-900">引用网络</h2>
              <p className="mt-0.5 text-xs text-gray-500">
                {numberStat(graph?.stats.papers)} 篇论文 · {numberStat(graph?.stats.paper_edges)} 条引用边 · {numberStat(graph?.stats.pending_candidates)} 个待确认候选
              </p>
            </div>
          </div>

          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <select
              value={activePaperId}
              onChange={(event) => setSelectedPaperId(Number(event.target.value))}
              className="min-w-[260px] rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-700 outline-none focus:ring-2 focus:ring-primary/30"
            >
              {papers.map((paper) => (
                <option key={paper.id} value={paper.id}>{paper.title}</option>
              ))}
            </select>
            <input
              type="number"
              min={1}
              max={50}
              value={maxResults}
              onChange={(event) => setMaxResults(Number(event.target.value))}
              className="w-20 rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-700 outline-none focus:ring-2 focus:ring-primary/30"
            />
            <Button
              className="gap-2"
              onClick={() => discoverCitingMutation.mutate()}
              disabled={!activePaperId || discoverCitingMutation.isPending}
            >
              {discoverCitingMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
              发现向后引用
            </Button>
            <Button
              variant="outline"
              className="gap-2"
              onClick={() => graphQuery.refetch()}
              disabled={graphQuery.isFetching}
            >
              {graphQuery.isFetching ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
              刷新
            </Button>
          </div>
        </div>

        {discoverCitingMutation.isError && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">
            {(discoverCitingMutation.error as Error).message}
          </div>
        )}
      </GlassCard>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-5">
        {LAYERS.map((layer) => {
          const nodes = nodesByLayer.get(layer.id) ?? []
          return (
            <GlassCard key={layer.id} className="p-4">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-gray-900">{layer.label}</h3>
                <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-500">{nodes.length}</span>
              </div>
              <div className="space-y-2">
                {nodes.length === 0 && <p className="py-6 text-center text-xs text-gray-400">空</p>}
                {nodes.map((node) => (
                  <div key={node.id} className="rounded-lg border border-gray-200 bg-white p-3">
                    <p className="text-xs font-medium leading-5 text-gray-900">{shortTitle(node.title)}</p>
                    <div className="mt-2 flex flex-wrap gap-1.5 text-[11px] text-gray-500">
                      {node.year && <span>{node.year}</span>}
                      {node.source && <span>{node.source}</span>}
                      {node.import_status && <span>{node.import_status}</span>}
                      {node.match_status && <span>{node.match_status}</span>}
                    </div>
                  </div>
                ))}
              </div>
            </GlassCard>
          )
        })}
      </div>

      <GlassCard className="overflow-hidden p-0">
        <div className="border-b border-gray-100 px-5 py-4">
          <h3 className="text-sm font-semibold text-gray-900">引用边</h3>
        </div>
        <div className="max-h-[420px] overflow-auto">
          <table className="min-w-full divide-y divide-gray-100 text-left text-sm">
            <thead className="sticky top-0 bg-gray-50 text-xs text-gray-500">
              <tr>
                <th className="px-4 py-2 font-medium">Source</th>
                <th className="px-4 py-2 font-medium"></th>
                <th className="px-4 py-2 font-medium">Target</th>
                <th className="px-4 py-2 font-medium">Type</th>
                <th className="px-4 py-2 font-medium">Status</th>
                <th className="px-4 py-2 font-medium">Confidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {(graph?.edges ?? []).length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-sm text-gray-400">暂无引用边</td>
                </tr>
              )}
              {(graph?.edges ?? []).map((edge) => (
                <tr key={edge.id} className="hover:bg-gray-50">
                  <td className="max-w-sm px-4 py-3 text-xs text-gray-700">{shortTitle(nodeTitle.get(edge.source_id) ?? edge.source_id)}</td>
                  <td className="px-4 py-3 text-gray-400"><ArrowRight className="h-4 w-4" /></td>
                  <td className="max-w-sm px-4 py-3 text-xs text-gray-700">{shortTitle(nodeTitle.get(edge.target_id) ?? edge.target_id)}</td>
                  <td className="px-4 py-3 text-xs text-gray-500">{edge.edge_type}</td>
                  <td className="px-4 py-3 text-xs text-gray-500">{edge.import_status ?? '-'}</td>
                  <td className="px-4 py-3 text-xs text-gray-500">{edge.confidence.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </div>
  )
}
