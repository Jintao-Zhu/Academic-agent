import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AnimatePresence, motion } from 'framer-motion'
import { CheckCircle2, Download, FilePlus2, Loader2, RefreshCw, Search, X } from 'lucide-react'
import { apiClient } from '@/api/client'
import { Button } from '@/components/ui/Button'
import { GlassCard } from '@/components/ui/GlassCard'
import type { PaperResponse, ReferenceCandidateResponse } from '@/types/api'

interface ReferenceImportDialogProps {
  isOpen: boolean
  projectId: number
  paper: PaperResponse
  onClose: () => void
  onImported: () => void
}

function statusClass(status: string) {
  if (status === 'high_confidence') return 'bg-emerald-50 text-emerald-700 border-emerald-200'
  if (status === 'ambiguous') return 'bg-amber-50 text-amber-700 border-amber-200'
  if (status === 'low_confidence') return 'bg-sky-50 text-sky-700 border-sky-200'
  return 'bg-gray-50 text-gray-600 border-gray-200'
}

function importStatusLabel(status: string) {
  if (status === 'existing') return '项目已存在'
  if (status === 'imported') return '已导入'
  if (status === 'failed') return '失败'
  return '待确认'
}

function matchStatusLabel(status: string) {
  if (status === 'high_confidence') return '高置信'
  if (status === 'low_confidence') return '低置信'
  if (status === 'ambiguous') return '需确认'
  return status
}

function sourceLabel(source: string) {
  if (source === 'arxiv') return 'arXiv'
  if (source === 'crossref') return 'Crossref'
  if (source === 'openalex') return 'OpenAlex'
  return source
}

function compactAuthors(authors: string[]) {
  if (!authors.length) return '作者未知'
  if (authors.length <= 3) return authors.join(', ')
  return `${authors.slice(0, 3).join(', ')} 等`
}

export function ReferenceImportDialog({ isOpen, projectId, paper, onClose, onImported }: ReferenceImportDialogProps) {
  const queryClient = useQueryClient()
  const [selectedIds, setSelectedIds] = useState<number[]>([])
  const [downloadPdf, setDownloadPdf] = useState(false)
  const [runExtraction, setRunExtraction] = useState(false)
  const [buildKg, setBuildKg] = useState(false)

  const candidatesQuery = useQuery({
    queryKey: ['reference-candidates', projectId, paper.id],
    queryFn: () => apiClient.getReferenceCandidates(projectId, paper.id),
    enabled: isOpen,
  })

  const candidates = candidatesQuery.data ?? []

  useEffect(() => {
    if (!isOpen) return
    const defaults = candidates
      .filter((candidate) => candidate.is_selected_default && candidate.import_status === 'pending')
      .map((candidate) => candidate.id)
    setSelectedIds(defaults)
  }, [isOpen, candidates.length])

  const discoverMutation = useMutation({
    mutationFn: () => apiClient.discoverReferenceCandidates(projectId, paper.id, {
      max_references: 50,
      match_by_title: true,
      include_low_confidence: true,
    }),
    onSuccess: (result) => {
      queryClient.setQueryData(['reference-candidates', projectId, paper.id], result.candidates)
      setSelectedIds(
        result.candidates
          .filter((candidate) => candidate.is_selected_default && candidate.import_status === 'pending')
          .map((candidate) => candidate.id)
      )
    },
  })

  const importMutation = useMutation({
    mutationFn: () => apiClient.importReferenceCandidates(projectId, paper.id, {
      candidate_ids: selectedIds,
      download_pdf: downloadPdf,
      run_extraction: runExtraction,
      build_kg: buildKg,
      skip_existing: true,
    }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['reference-candidates', projectId, paper.id] })
      queryClient.invalidateQueries({ queryKey: ['papers', projectId] })
      onImported()
    },
  })

  const stats = useMemo(() => {
    return {
      total: candidates.length,
      high: candidates.filter((item) => item.match_status === 'high_confidence').length,
      low: candidates.filter((item) => item.match_status === 'low_confidence').length,
      ambiguous: candidates.filter((item) => item.match_status === 'ambiguous').length,
      existing: candidates.filter((item) => item.import_status === 'existing' || item.existing_paper_id).length,
    }
  }, [candidates])

  const toggleCandidate = (candidate: ReferenceCandidateResponse) => {
    if (candidate.import_status === 'imported') return
    setSelectedIds((current) =>
      current.includes(candidate.id)
        ? current.filter((id) => id !== candidate.id)
        : [...current, candidate.id]
    )
  }

  const selectHighConfidence = () => {
    setSelectedIds(
      candidates
        .filter((candidate) => candidate.match_status === 'high_confidence' && candidate.import_status === 'pending')
        .map((candidate) => candidate.id)
    )
  }

  if (!isOpen) return null

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4 backdrop-blur-sm">
        <motion.div
          initial={{ opacity: 0, y: 16, scale: 0.98 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 16, scale: 0.98 }}
          className="w-full max-w-6xl"
        >
          <GlassCard className="relative max-h-[88vh] overflow-hidden bg-white/90 p-0">
            <button
              type="button"
              onClick={onClose}
              className="absolute right-4 top-4 z-10 rounded-lg p-2 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-700"
              aria-label="关闭参考文献扩展导入"
            >
              <X className="h-4 w-4" />
            </button>

            <div className="space-y-5 p-6">
              <div className="pr-10">
                <h2 className="text-lg font-semibold text-gray-900">参考文献扩展导入</h2>
                <p className="mt-1 line-clamp-1 text-sm text-gray-500">{paper.title}</p>
              </div>

              <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
                {[
                  ['候选', stats.total],
                  ['高置信', stats.high],
                  ['低置信', stats.low],
                  ['需确认', stats.ambiguous],
                  ['已存在', stats.existing],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-lg border border-gray-200 bg-white px-3 py-2">
                    <p className="text-xs text-gray-500">{label}</p>
                    <p className="mt-1 text-xl font-semibold text-gray-900">{value}</p>
                  </div>
                ))}
              </div>

              <div className="flex flex-col gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  优先按 arXiv ID 精确识别；没有 ID 时会用标题搜索 arXiv，低置信候选需人工确认。
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    className="gap-2 bg-white"
                    onClick={() => discoverMutation.mutate()}
                    disabled={discoverMutation.isPending}
                  >
                    {discoverMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
                    发现候选
                  </Button>
                  <Button variant="outline" size="sm" className="gap-2 bg-white" onClick={selectHighConfidence}>
                    <CheckCircle2 className="h-4 w-4" />
                    全选高置信
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="gap-2"
                    onClick={() => candidatesQuery.refetch()}
                    disabled={candidatesQuery.isFetching}
                  >
                    {candidatesQuery.isFetching ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
                    刷新
                  </Button>
                </div>
              </div>

              {(discoverMutation.isError || importMutation.isError) && (
                <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">
                  {((discoverMutation.error || importMutation.error) as Error).message}
                </div>
              )}

              <div className="max-h-[42vh] overflow-auto rounded-lg border border-gray-200 bg-white">
                <table className="min-w-full divide-y divide-gray-100 text-left text-sm">
                  <thead className="sticky top-0 bg-gray-50 text-xs text-gray-500">
                    <tr>
                      <th className="w-10 px-3 py-2"></th>
                      <th className="min-w-[260px] px-3 py-2 font-medium">Title</th>
                      <th className="min-w-[180px] px-3 py-2 font-medium">Authors</th>
                      <th className="px-3 py-2 font-medium">Year</th>
                      <th className="px-3 py-2 font-medium">来源</th>
                      <th className="px-3 py-2 font-medium">ID</th>
                      <th className="px-3 py-2 font-medium">Categories</th>
                      <th className="px-3 py-2 font-medium">置信度</th>
                      <th className="px-3 py-2 font-medium">Status</th>
                      <th className="px-3 py-2 font-medium">Links</th>
                      <th className="px-3 py-2 font-medium">Import</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {candidates.length === 0 && (
                      <tr>
                        <td colSpan={11} className="px-4 py-10 text-center text-sm text-gray-400">
                          暂无候选，点击“发现候选”从 References 中识别或搜索外部文献库。
                        </td>
                      </tr>
                    )}
                    {candidates.map((candidate) => {
                      const checked = selectedIds.includes(candidate.id)
                      const disabled = candidate.import_status === 'imported'
                      return (
                        <tr key={candidate.id} className={checked ? 'bg-cyan-50/50' : 'hover:bg-gray-50'}>
                          <td className="px-3 py-3 align-top">
                            <input
                              type="checkbox"
                              checked={checked}
                              disabled={disabled}
                              onChange={() => toggleCandidate(candidate)}
                              className="mt-1 h-4 w-4 rounded border-gray-300 text-primary focus:ring-primary"
                            />
                          </td>
                          <td className="px-3 py-3 align-top">
                            <p className="max-w-sm font-medium text-gray-900">{candidate.title ?? 'Untitled'}</p>
                            {candidate.doi && <p className="mt-1 text-xs text-gray-400">DOI: {candidate.doi}</p>}
                          </td>
                          <td className="px-3 py-3 align-top text-xs leading-5 text-gray-500">{compactAuthors(candidate.authors)}</td>
                          <td className="px-3 py-3 align-top text-gray-500">{candidate.year ?? '-'}</td>
                          <td className="px-3 py-3 align-top text-xs text-gray-600">{sourceLabel(candidate.source)}</td>
                          <td className="px-3 py-3 align-top font-mono text-xs text-gray-700">
                            {candidate.arxiv_id ?? candidate.doi ?? '-'}
                          </td>
                          <td className="px-3 py-3 align-top">
                            <div className="flex max-w-[180px] flex-wrap gap-1">
                              {candidate.categories.slice(0, 3).map((category) => (
                                <span key={category} className="rounded border border-gray-200 bg-gray-50 px-1.5 py-0.5 text-[10px] text-gray-500">
                                  {category}
                                </span>
                              ))}
                            </div>
                          </td>
                          <td className="px-3 py-3 align-top text-gray-700">{Math.round(candidate.match_confidence * 100)}%</td>
                          <td className="px-3 py-3 align-top">
                            <span className={`whitespace-nowrap rounded-full border px-2 py-1 text-xs ${statusClass(candidate.match_status)}`}>
                              {matchStatusLabel(candidate.match_status)}
                            </span>
                          </td>
                          <td className="px-3 py-3 align-top text-xs">
                            <div className="flex flex-col gap-1">
                              {candidate.abs_url && <a className="text-primary hover:underline" href={candidate.abs_url} target="_blank" rel="noreferrer">abs</a>}
                              {candidate.pdf_url && <a className="text-primary hover:underline" href={candidate.pdf_url} target="_blank" rel="noreferrer">pdf</a>}
                            </div>
                          </td>
                          <td className="px-3 py-3 align-top text-xs text-gray-500">
                            {importStatusLabel(candidate.import_status)}
                            {candidate.existing_paper_id && (
                              <span className="ml-1 text-gray-400">#{candidate.existing_paper_id}</span>
                            )}
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>

              <div className="flex flex-col gap-4 border-t border-gray-100 pt-4 lg:flex-row lg:items-center lg:justify-between">
                <div className="flex flex-wrap gap-4 text-sm text-gray-600">
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={downloadPdf}
                      onChange={(event) => {
                        setDownloadPdf(event.target.checked)
                        if (!event.target.checked) {
                          setRunExtraction(false)
                          setBuildKg(false)
                        }
                      }}
                    />
                    <Download className="h-4 w-4" />
                    导入并下载 PDF
                  </label>
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={runExtraction}
                      onChange={(event) => {
                        setRunExtraction(event.target.checked)
                        if (event.target.checked) setDownloadPdf(true)
                      }}
                    />
                    <FilePlus2 className="h-4 w-4" />
                    导入后自动抽取
                  </label>
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={buildKg}
                      onChange={(event) => {
                        setBuildKg(event.target.checked)
                        if (event.target.checked) {
                          setRunExtraction(true)
                          setDownloadPdf(true)
                        }
                      }}
                    />
                    构建 KG
                  </label>
                </div>
                <div className="flex items-center justify-end gap-3">
                  <Button variant="ghost" onClick={onClose}>跳过</Button>
                  <Button
                    className="gap-2"
                    onClick={() => importMutation.mutate()}
                    disabled={selectedIds.length === 0 || importMutation.isPending}
                  >
                    {importMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                    {downloadPdf ? '确认导入' : '仅导入元数据'}
                    {selectedIds.length > 0 ? ` (${selectedIds.length})` : ''}
                  </Button>
                </div>
              </div>
            </div>
          </GlassCard>
        </motion.div>
      </div>
    </AnimatePresence>
  )
}
