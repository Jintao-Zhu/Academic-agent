import { useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useQuery, useQueryClient, useMutation } from '@tanstack/react-query'
import {
  ArrowLeft, Target, Cpu, Database, BarChart, Loader2, BookOpen,
  FileText, RefreshCw, AlertTriangle, ScrollText, StickyNote, Languages,
  Eye, ScanLine, Image, Table2, Tag, Download, GitBranch, ZoomIn, Copy, Sparkles,
} from 'lucide-react'
import { GlassCard } from '@/components/ui/GlassCard'
import { Badge } from '@/components/ui/Badge'
import { EvidenceBlock } from '@/components/paper/EvidenceBlock'
import NotesPanel from '@/components/paper/NotesPanel'
import TranslationPanel from '@/components/paper/TranslationPanel'
import { apiClient } from '@/api/client'
import { PaperStatus } from '@/types/api'
import type { AssetDeepDiveResponse, PaperExtractionResponse } from '@/types/api'
import NativeReader from '@/components/paper/NativeReader'

const DIM_META = [
  { id: 'problem', title: 'Problem (研究问题)', icon: Target, color: 'text-rose-600', bg: 'bg-rose-50' },
  { id: 'method', title: 'Method (核心方法)', icon: Cpu, color: 'text-blue-600', bg: 'bg-blue-50' },
  { id: 'datasets', title: 'Datasets (数据集)', icon: Database, color: 'text-emerald-600', bg: 'bg-emerald-50' },
  { id: 'metrics', title: 'Metrics (评估指标)', icon: BarChart, color: 'text-purple-600', bg: 'bg-purple-50' },
] as const

type DimKey = 'problem' | 'method' | 'datasets' | 'metrics'

function getDim(extraction: PaperExtractionResponse, key: DimKey) {
  return extraction[key]
}

function buildMarkdownFromNodes(
  nodes: Array<{ title?: string | null; content?: string | null; level?: number | null }> | undefined,
) {
  if (!nodes?.length) return ''

  return nodes
    .map((node, index) => {
      const title = node.title?.trim() ?? ''
      const content = node.content?.trim() ?? ''
      if (!title && !content) return ''

      if (index === 0 && !title && content) {
        const lines = content.split('\n').map((line) => line.trim()).filter(Boolean)
        if (lines.length > 0 && lines[0].length >= 12 && lines[0].length <= 220) {
          const rest = lines.slice(1).join('\n').trim()
          return [`# ${lines[0]}`, rest].filter(Boolean).join('\n\n')
        }
      }

      const blocks: string[] = []
      if (title) {
        const level = Math.max(1, Math.min(6, (node.level ?? 0) + 1))
        blocks.push(`${'#'.repeat(level)} ${title}`)
      }
      if (content) {
        blocks.push(content)
      }
      return blocks.join('\n\n')
    })
    .filter(Boolean)
    .join('\n\n')
}

export default function PaperDetailPage() {
  const { paperId } = useParams<{ paperId: string }>()
  const navigate = useNavigate()
  const pid = Number(paperId)

  const { data: paper, isLoading: paperLoading } = useQuery({
    queryKey: ['paper', pid],
    queryFn: () => apiClient.getPaper(pid),
  })

  const { data: nodes } = useQuery({
    queryKey: ['paper-nodes', pid],
    queryFn: () => apiClient.getPaperNodes(pid),
    enabled: !!paper,
  })

  const { data: extraction, isLoading: extractionLoading } = useQuery({
    queryKey: ['paper-extraction', pid],
    queryFn: () => apiClient.getPaperExtraction(pid),
    enabled: paper?.status === PaperStatus.Ready || paper?.status === PaperStatus.NeedsReview,
    retry: false,
  })

  const fulltextMarkdown = useMemo(() => {
    if (paper?.markdown_content?.trim()) {
      return paper.markdown_content
    }
    return buildMarkdownFromNodes(nodes)
  }, [nodes, paper?.markdown_content])

  const latestExtraction = extraction?.[0]
  const queryClient = useQueryClient()
  const [reExtracting, setReExtracting] = useState(false)
  const [activeTab, setActiveTab] = useState<'extraction' | 'fulltext' | 'notes' | 'assets'>('extraction')
  const [showTranslation, setShowTranslation] = useState(false)
  const [inlineTranslate, setInlineTranslate] = useState(false)
  const [assetAnalyses, setAssetAnalyses] = useState<Record<number, AssetDeepDiveResponse>>({})
  const [zoomAssetId, setZoomAssetId] = useState<number | null>(null)
  const [fulltextScrollRequest, setFulltextScrollRequest] = useState<{
    key: number
    page?: number
    nodeTitle?: string
  } | null>(null)

  const { data: assets } = useQuery({
    queryKey: ['paper-assets', pid],
    queryFn: () => apiClient.getPaperAssets(pid),
    enabled: paper?.status === PaperStatus.Ready || paper?.status === PaperStatus.NeedsReview,
  })

  const visionMutation = useMutation({
    mutationFn: (force: boolean) => apiClient.visionAnalyzePaper(pid, force),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['paper-assets', pid] })
    },
  })

  const ocrMutation = useMutation({
    mutationFn: (force: boolean) => apiClient.ocrAnalyzePaper(pid, force),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['paper-assets', pid] })
    },
  })

  const deepAnalyzeMutation = useMutation({
    mutationFn: (assetId: number) => apiClient.deepAnalyzeAsset(pid, assetId),
    onSuccess: (data) => {
      setAssetAnalyses((prev) => ({ ...prev, [data.asset_id]: data }))
      queryClient.invalidateQueries({ queryKey: ['paper-assets', pid] })
    },
  })

  const kgFactMutation = useMutation({
    mutationFn: (assetId: number) => apiClient.buildAssetKGFacts(pid, assetId),
    onSuccess: (data) => {
      setAssetAnalyses((prev) => ({
        ...prev,
        [data.asset_id]: prev[data.asset_id]
          ? { ...prev[data.asset_id], result_facts: data.result_facts }
          : prev[data.asset_id],
      }))
      queryClient.invalidateQueries({ queryKey: ['paper-assets', pid] })
      queryClient.invalidateQueries({ queryKey: ['kg-paper-facts', pid] })
    },
  })

  const copyText = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text)
    } catch (err) {
      console.error('Copy failed:', err)
    }
  }

  const isMockOrFallback = latestExtraction?.version?.includes('mock') || latestExtraction?.version?.includes('fallback')

  const handleReExtract = async () => {
    setReExtracting(true)
    try {
      await apiClient.extractPaper(pid)
      queryClient.invalidateQueries({ queryKey: ['paper-extraction', pid] })
    } catch (err) {
      console.error('Re-extract failed:', err)
    } finally {
      setReExtracting(false)
    }
  }

  if (paperLoading) {
    return (
      <div className="flex justify-center py-20">
        <Loader2 className="w-6 h-6 animate-spin text-primary" />
      </div>
    )
  }

  if (!paper) {
    return <div className="text-center py-20 text-gray-400">论文不存在</div>
  }

  return (
    <div className="space-y-6">
      {/* 头部返回 */}
      <div className="flex items-center gap-3">
        <button onClick={() => navigate(-1)} className="p-2 hover:bg-gray-100 rounded-lg transition-colors">
          <ArrowLeft className="w-4 h-4 text-gray-500" />
        </button>
        <div>
          <h1 className="text-lg font-bold line-clamp-1 text-gray-900">{paper.title}</h1>
          <div className="flex gap-2 mt-1 flex-wrap">
            {paper.publish_year && <Badge variant="primary">{paper.publish_year}</Badge>}
            {paper.doi && <Badge>DOI: {paper.doi}</Badge>}
            {paper.language && <Badge>{paper.language.toUpperCase()}</Badge>}
            <Badge variant={paper.status === PaperStatus.Ready ? 'success' : 'warning'}>
              {paper.status}
            </Badge>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* 左侧侧边栏：元信息 */}
        <div className="lg:col-span-4 space-y-4 sticky top-20">
          <GlassCard className="p-5">
            <h3 className="font-semibold mb-4 text-gray-900 text-sm">文献元数据</h3>
            <div className="space-y-3 text-sm text-gray-500">
              {paper.authors && (
                <p><strong className="text-gray-700">作者：</strong>{paper.authors}</p>
              )}
              {paper.abstract && (
                <div>
                  <strong className="text-gray-700">摘要：</strong>
                  <p className="mt-1 text-xs leading-relaxed line-clamp-6">{paper.abstract}</p>
                </div>
              )}
              {paper.page_count && (
                <p><strong className="text-gray-700">页数：</strong>{paper.page_count} 页</p>
              )}
              {paper.source_type && (
                <p><strong className="text-gray-700">来源：</strong>{paper.source_type}</p>
              )}
            </div>
          </GlassCard>

          {nodes && nodes.length > 0 && (
            <GlassCard className="p-5">
              <h3 className="font-semibold mb-3 text-gray-900 text-sm flex items-center gap-2">
                <BookOpen className="w-3.5 h-3.5" /> 章节结构
              </h3>
              <div className="space-y-0.5 max-h-64 overflow-y-auto">
                {nodes.map((node) => (
                  <div
                    key={node.id}
                    className="text-xs py-1 text-gray-500 hover:text-primary transition-colors cursor-pointer truncate"
                    style={{ paddingLeft: `${(node.level ?? 0) * 12 + 4}px` }}
                    onClick={() => {
                      setActiveTab('fulltext')
                      setFulltextScrollRequest({
                        key: Date.now(),
                        nodeTitle: node.title || undefined,
                      })
                    }}
                  >
                    <FileText className="w-3 h-3 inline mr-1 opacity-40" />
                    {node.title ?? '（无标题）'}
                  </div>
                ))}
              </div>
            </GlassCard>
          )}
        </div>

        {/* 右侧主区 */}
        <div className="lg:col-span-8 space-y-5">
          {/* Tab 切换 */}
          <div className="flex items-center justify-between border-b border-gray-200">
            <div className="flex items-center gap-1">
              <button
                onClick={() => setActiveTab('extraction')}
                className={`flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                  activeTab === 'extraction'
                    ? 'border-primary text-primary'
                    : 'border-transparent text-gray-500 hover:text-gray-700'
                }`}
              >
                <Target className="w-3.5 h-3.5" /> 抽取报告
              </button>
              <button
                onClick={() => setActiveTab('fulltext')}
                className={`flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                  activeTab === 'fulltext'
                    ? 'border-primary text-primary'
                    : 'border-transparent text-gray-500 hover:text-gray-700'
                }`}
              >
                <ScrollText className="w-3.5 h-3.5" /> 论文原文
              </button>
              <button
                onClick={() => setActiveTab('notes')}
                className={`flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                  activeTab === 'notes'
                    ? 'border-primary text-primary'
                    : 'border-transparent text-gray-500 hover:text-gray-700'
                }`}
              >
                <StickyNote className="w-3.5 h-3.5" /> 笔记标注
              </button>
              <button
                onClick={() => setActiveTab('assets')}
                className={`flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                  activeTab === 'assets'
                    ? 'border-primary text-primary'
                    : 'border-transparent text-gray-500 hover:text-gray-700'
                }`}
              >
                <Image className="w-3.5 h-3.5" /> 图表资源
              </button>
            </div>
            <button
              onClick={() => setShowTranslation(true)}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg text-gray-600 hover:bg-gray-100 transition-colors mr-1 mb-0.5"
            >
              <Languages className="w-3.5 h-3.5" /> 翻译
            </button>
          </div>

          {/* ========== 抽取报告 Tab ========== */}
          {activeTab === 'extraction' && (
            <div className="space-y-5">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-bold flex items-center gap-2 text-gray-900">
                  <Target className="w-4 h-4 text-primary" /> Agent 结构化抽取报告
                </h2>
                {latestExtraction && (paper.status === PaperStatus.Ready || paper.status === PaperStatus.NeedsReview) && (
                  <button
                    onClick={handleReExtract}
                    disabled={reExtracting}
                    className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-primary/10 text-primary hover:bg-primary/20 transition-colors disabled:opacity-50"
                  >
                    {reExtracting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
                    重新抽取
                  </button>
                )}
              </div>

              {isMockOrFallback && latestExtraction && (
                <div className="flex items-start gap-2 p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-sm">
                  <AlertTriangle className="w-4 h-4 mt-0.5 flex-shrink-0" />
                  <div>
                    <p className="font-medium">当前抽取结果为占位数据（{latestExtraction.version}）</p>
                    <p className="text-xs mt-0.5 text-amber-600">请先在「设置」页面配置 LLM（如 Qwen），然后点击「重新抽取」获取真实分析结果。</p>
                  </div>
                </div>
              )}

              {paper.status !== PaperStatus.Ready && paper.status !== PaperStatus.NeedsReview && (
                <GlassCard className="flex items-center justify-center h-36 text-gray-400 flex-col gap-3">
                  <Loader2 className="w-6 h-6 opacity-30" />
                  <p className="text-sm">论文尚未完成解析（当前状态：{paper.status}）</p>
                </GlassCard>
              )}

              {extractionLoading && (
                <div className="flex justify-center py-10">
                  <Loader2 className="w-5 h-5 animate-spin text-primary" />
                </div>
              )}

              {latestExtraction && DIM_META.map((meta, idx) => {
                const dim = getDim(latestExtraction, meta.id as DimKey)
                return (
                  <GlassCard key={meta.id} delay={idx * 0.08} className="p-5">
                    <div className="flex items-center gap-3 mb-3">
                      <div className={`p-2 rounded-lg ${meta.bg} ${meta.color}`}>
                        <meta.icon className="w-4 h-4" />
                      </div>
                      <h3 className="text-base font-semibold text-gray-900">{meta.title}</h3>
                    </div>

                    {dim.text ? (
                      <p className="text-gray-700 text-sm leading-relaxed">
                        {dim.text}
                      </p>
                    ) : (
                      <p className="text-gray-400 italic text-sm">未抽取到相关信息</p>
                    )}

                    {dim.quote && (
                      <EvidenceBlock
                        quote={dim.quote}
                        page={dim.page ?? undefined}
                        nodeId={dim.node_id ? String(dim.node_id) : undefined}
                        onClick={() => {
                          setActiveTab('fulltext')
                          const title = nodes?.find((n) => n.id === dim.node_id)?.title || undefined
                          setFulltextScrollRequest({
                            key: Date.now(),
                            page: dim.page ?? undefined,
                            nodeTitle: title,
                          })
                        }}
                      />
                    )}
                  </GlassCard>
                )
              })}

              {!extractionLoading && !latestExtraction &&
                (paper.status === PaperStatus.Ready || paper.status === PaperStatus.NeedsReview) && (
                <GlassCard className="flex items-center justify-center h-28 text-gray-400">
                  <p className="text-sm">暂无抽取结果</p>
                </GlassCard>
              )}
            </div>
          )}

          {/* ========== 论文原文 Tab ========== */}
          {activeTab === 'fulltext' && (
            fulltextMarkdown ? (
              <div className="rounded-xl overflow-hidden border border-gray-200 shadow-sm bg-white p-6 md:p-8 max-h-[calc(100vh-180px)] overflow-y-auto">
                <div className="mb-4 flex items-center justify-between rounded-lg border border-gray-200 bg-gray-50 px-3 py-2">
                  <div className="text-xs text-gray-500">逐段翻译会在每段正文下方显示中文结果</div>
                  <button
                    type="button"
                    onClick={() => setInlineTranslate((v) => !v)}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                      inlineTranslate
                        ? 'bg-primary text-white'
                        : 'border border-gray-200 text-gray-600 hover:bg-white'
                    }`}
                  >
                    {inlineTranslate ? '已开启逐段中译' : '开启逐段中译'}
                  </button>
                </div>
                <NativeReader
                  markdown={fulltextMarkdown}
                  inlineTranslate={inlineTranslate}
                  targetLang="zh"
                  paperId={pid}
                  onAnnotationCreated={() => {
                    queryClient.invalidateQueries({ queryKey: ['annotations', pid] })
                  }}
                  scrollRequest={fulltextScrollRequest ?? undefined}
                />
              </div>
            ) : (
              <div className="rounded-xl overflow-hidden border border-gray-200 shadow-sm bg-white">
                <object
                  data={`/api/papers/${pid}/pdf`}
                  type="application/pdf"
                  className="w-full border-0"
                  style={{ height: 'calc(100vh - 180px)', minHeight: '600px' }}
                >
                  <div className="flex flex-col items-center justify-center h-64 text-gray-500 gap-3">
                    <p className="text-sm">浏览器无法内嵌 PDF</p>
                    <a
                      href={`/api/papers/${pid}/pdf`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="px-4 py-2 text-sm bg-primary text-white rounded-lg hover:bg-primary/90 transition-colors"
                    >
                      在新标签页打开 PDF
                    </a>
                  </div>
                </object>
              </div>
            )
          )}

          {/* ========== 笔记标注 Tab ========== */}
          {activeTab === 'notes' && (
            <NotesPanel paperId={pid} />
          )}

          {/* ========== 图表资源 Tab ========== */}
          {activeTab === 'assets' && (
            <div className="space-y-5">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-bold flex items-center gap-2 text-gray-900">
                  <Image className="w-4 h-4 text-primary" /> 图表资源 & Vision/OCR
                </h2>
                <div className="flex gap-2">
                  <button
                    onClick={() => visionMutation.mutate(false)}
                    disabled={visionMutation.isPending}
                    className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-blue-50 text-blue-700 hover:bg-blue-100 transition-colors disabled:opacity-50"
                  >
                    {visionMutation.isPending ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Eye className="w-3.5 h-3.5" />}
                    Vision 分析
                  </button>
                  <button
                    onClick={() => ocrMutation.mutate(false)}
                    disabled={ocrMutation.isPending}
                    className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-amber-50 text-amber-700 hover:bg-amber-100 transition-colors disabled:opacity-50"
                  >
                    {ocrMutation.isPending ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <ScanLine className="w-3.5 h-3.5" />}
                    OCR 识别
                  </button>
                </div>
              </div>

              {visionMutation.isSuccess && (
                <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-blue-800 text-sm">
                  {visionMutation.data.message}
                </div>
              )}
              {ocrMutation.isSuccess && (
                <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-sm">
                  {ocrMutation.data.message}
                </div>
              )}

              {!assets || assets.length === 0 ? (
                <GlassCard className="flex items-center justify-center h-28 text-gray-400">
                  <p className="text-sm">暂无图表资源（论文需先完成解析）</p>
                </GlassCard>
              ) : (
                <div className="grid grid-cols-1 gap-4">
                  {assets.map((asset) => {
                    const analysis = assetAnalyses[asset.id]
                    const isDeepAnalyzing = deepAnalyzeMutation.isPending && deepAnalyzeMutation.variables === asset.id
                    const isBuildingKG = kgFactMutation.isPending && kgFactMutation.variables === asset.id
                    return (
                    <GlassCard key={asset.id} className="p-4">
                      <div className="flex gap-4">
                        {/* 缩略图 */}
                        {asset.asset_type === 'figure' && asset.file_path && (
                          <button
                            type="button"
                            onClick={() => setZoomAssetId(asset.id)}
                            className="relative flex-shrink-0 w-32 h-24 rounded-lg overflow-hidden border border-gray-200 bg-gray-50 group"
                            title="放大查看"
                          >
                            <img
                              src={`/api/papers/${pid}/assets/${asset.id}/file`}
                              alt={asset.caption || 'Figure'}
                              className="w-full h-full object-contain"
                              onError={(e) => { (e.target as HTMLImageElement).style.display = 'none' }}
                            />
                            <span className="absolute right-1.5 top-1.5 rounded bg-white/90 p-1 text-gray-500 opacity-0 shadow-sm transition-opacity group-hover:opacity-100">
                              <ZoomIn className="h-3 w-3" />
                            </span>
                          </button>
                        )}
                        {asset.asset_type === 'table' && (
                          <div className="flex-shrink-0 w-32 h-24 rounded-lg border border-gray-200 bg-emerald-50/50 flex items-center justify-center">
                            <Table2 className="w-8 h-8 text-emerald-400" />
                          </div>
                        )}

                        {/* 信息 */}
                        <div className="flex-1 min-w-0 space-y-2">
                          <div className="flex items-center gap-2 flex-wrap">
                            <Badge variant={asset.asset_type === 'figure' ? 'primary' : 'success'}>
                              {asset.asset_type === 'figure' ? 'Figure' : 'Table'}
                            </Badge>
                            {asset.page && <Badge>P.{asset.page}</Badge>}
                            {asset.figure_role && (
                              <Badge variant="primary">
                                {asset.figure_role}
                              </Badge>
                            )}
                            {asset.vision_model && (
                              <span className="text-[10px] text-gray-400 font-mono">{asset.vision_model}</span>
                            )}
                            {asset.ocr_engine && (
                              <span className="text-[10px] text-amber-500 font-mono">OCR: {asset.ocr_engine}</span>
                            )}
                          </div>

                          {asset.caption && (
                            <p className="text-sm text-gray-700 line-clamp-2">{asset.caption}</p>
                          )}

                          {asset.visual_summary && (
                            <div className="flex items-start gap-1.5 text-xs text-blue-700 bg-blue-50 rounded-lg p-2">
                              <Eye className="w-3.5 h-3.5 mt-0.5 flex-shrink-0" />
                              <span>{asset.visual_summary}</span>
                            </div>
                          )}

                          {asset.detected_labels_json && (
                            <div className="flex items-center gap-1 flex-wrap">
                              <Tag className="w-3 h-3 text-gray-400" />
                              {(() => {
                                try {
                                  const labels: string[] = JSON.parse(asset.detected_labels_json)
                                  return labels.map((l, i) => (
                                    <span key={i} className="px-1.5 py-0.5 text-[10px] bg-gray-100 text-gray-600 rounded">
                                      {l}
                                    </span>
                                  ))
                                } catch { return null }
                              })()}
                            </div>
                          )}

                          {asset.ocr_text && (
                            <div className="flex items-start gap-1.5 text-xs text-amber-700 bg-amber-50 rounded-lg p-2">
                              <ScanLine className="w-3.5 h-3.5 mt-0.5 flex-shrink-0" />
                              <span className="line-clamp-3">{asset.ocr_text}</span>
                            </div>
                          )}

                          <div className="flex flex-wrap items-center gap-2 pt-1">
                            <button
                              type="button"
                              onClick={() => deepAnalyzeMutation.mutate(asset.id)}
                              disabled={isDeepAnalyzing}
                              className="inline-flex items-center gap-1.5 rounded-md border border-gray-200 px-2.5 py-1 text-xs font-medium text-gray-600 hover:bg-gray-50 disabled:opacity-50"
                            >
                              {isDeepAnalyzing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                              深度解析
                            </button>
                            {asset.asset_type === 'table' && (
                              <>
                                <a
                                  href={apiClient.getAssetTableExportUrl(pid, asset.id, 'csv')}
                                  className="inline-flex items-center gap-1.5 rounded-md border border-gray-200 px-2.5 py-1 text-xs font-medium text-gray-600 hover:bg-gray-50"
                                >
                                  <Download className="h-3.5 w-3.5" />
                                  CSV
                                </a>
                                <a
                                  href={apiClient.getAssetTableExportUrl(pid, asset.id, 'json')}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1.5 rounded-md border border-gray-200 px-2.5 py-1 text-xs font-medium text-gray-600 hover:bg-gray-50"
                                >
                                  <Download className="h-3.5 w-3.5" />
                                  JSON
                                </a>
                                <button
                                  type="button"
                                  onClick={() => kgFactMutation.mutate(asset.id)}
                                  disabled={isBuildingKG}
                                  className="inline-flex items-center gap-1.5 rounded-md bg-primary/10 px-2.5 py-1 text-xs font-medium text-primary hover:bg-primary/20 disabled:opacity-50"
                                >
                                  {isBuildingKG ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <GitBranch className="h-3.5 w-3.5" />}
                                  生成事实
                                </button>
                              </>
                            )}
                            {asset.ocr_text && (
                              <button
                                type="button"
                                onClick={() => copyText(asset.ocr_text || '')}
                                className="inline-flex items-center gap-1.5 rounded-md border border-gray-200 px-2.5 py-1 text-xs font-medium text-gray-600 hover:bg-gray-50"
                              >
                                <Copy className="h-3.5 w-3.5" />
                                复制 OCR
                              </button>
                            )}
                          </div>

                          {analysis && (
                            <div className="mt-3 space-y-2 rounded-lg border border-gray-200 bg-gray-50 p-3">
                              <div className="flex flex-wrap items-center gap-2 text-xs text-gray-500">
                                <span>结构来源：{analysis.table.source || analysis.figure_profile.role as string || 'figure'}</span>
                                {!!analysis.table.row_count && <span>{analysis.table.row_count} 行</span>}
                                {!!analysis.table.column_count && <span>{analysis.table.column_count} 列</span>}
                              </div>
                              {analysis.quality_flags.length > 0 && (
                                <div className="flex flex-wrap gap-1.5">
                                  {analysis.quality_flags.map((flag) => (
                                    <span
                                      key={flag.code}
                                      className={`rounded px-1.5 py-0.5 text-[10px] ${
                                        flag.severity === 'high'
                                          ? 'bg-rose-50 text-rose-700'
                                          : flag.severity === 'medium'
                                            ? 'bg-amber-50 text-amber-700'
                                            : 'bg-gray-100 text-gray-600'
                                      }`}
                                      title={flag.message}
                                    >
                                      {flag.message}
                                    </span>
                                  ))}
                                </div>
                              )}
                              {analysis.result_facts.length > 0 && (
                                <div className="overflow-x-auto">
                                  <table className="min-w-full text-left text-xs">
                                    <thead className="text-gray-500">
                                      <tr>
                                        <th className="py-1 pr-3 font-medium">Method</th>
                                        <th className="py-1 pr-3 font-medium">Dataset</th>
                                        <th className="py-1 pr-3 font-medium">Metric</th>
                                        <th className="py-1 pr-3 font-medium">Value</th>
                                      </tr>
                                    </thead>
                                    <tbody className="text-gray-700">
                                      {analysis.result_facts.slice(0, 5).map((fact, index) => (
                                        <tr key={`${fact.row_index}-${fact.column_index}-${index}`} className="border-t border-gray-200">
                                          <td className="py-1 pr-3">{fact.method}</td>
                                          <td className="py-1 pr-3">{fact.dataset || '-'}</td>
                                          <td className="py-1 pr-3">{fact.metric}</td>
                                          <td className="py-1 pr-3 font-medium">{fact.value}</td>
                                        </tr>
                                      ))}
                                    </tbody>
                                  </table>
                                </div>
                              )}
                              {analysis.asset_type === 'figure' && Array.isArray(analysis.figure_profile.modules) && analysis.figure_profile.modules.length > 0 && (
                                <div className="flex flex-wrap gap-1.5">
                                  {analysis.figure_profile.modules.slice(0, 8).map((name) => (
                                    <span key={String(name)} className="rounded bg-white px-1.5 py-0.5 text-[10px] text-gray-600">
                                      {String(name)}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      </div>
                    </GlassCard>
                    )
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* 翻译面板 */}
      <TranslationPanel
        open={showTranslation}
        onClose={() => setShowTranslation(false)}
      />
      {zoomAssetId !== null && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-6"
          onClick={() => setZoomAssetId(null)}
        >
          <div className="max-h-full max-w-5xl rounded-lg bg-white p-3 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <img
              src={`/api/papers/${pid}/assets/${zoomAssetId}/file`}
              alt="Figure preview"
              className="max-h-[82vh] max-w-full object-contain"
            />
          </div>
        </div>
      )}
    </div>
  )
}
