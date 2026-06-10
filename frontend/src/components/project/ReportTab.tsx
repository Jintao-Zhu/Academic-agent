import { useMemo, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import rehypeKatex from 'rehype-katex'
import rehypeRaw from 'rehype-raw'
import rehypeSanitize, { defaultSchema } from 'rehype-sanitize'
import { Check, Clipboard, Download, Edit3, Eye, FileText, Loader2, PanelRightOpen, Settings2 } from 'lucide-react'
import { apiClient } from '@/api/client'
import { Button } from '@/components/ui/Button'
import { GlassCard } from '@/components/ui/GlassCard'
import type { PaperResponse, ReportGenerateRequest, ReportGenerateResponse } from '@/types/api'
import 'katex/dist/katex.min.css'

interface ReportTabProps {
  projectId: number
  papers: PaperResponse[]
}

const REPORT_TYPES = [
  { id: 'literature_review', label: '文献综述' },
  { id: 'technical_report', label: '技术报告' },
  { id: 'gap_report', label: 'Gap 报告' },
] as const

type ReportViewMode = 'preview' | 'edit' | 'split'

function statText(report?: ReportGenerateResponse) {
  if (!report) return '尚未生成'
  const paperCount = Number(report.stats.paper_count ?? report.sources.length)
  const sectionCount = Number(report.stats.sections ?? report.outline.length)
  return `${paperCount} 篇论文 · ${sectionCount} 个章节 · Markdown`
}

export function ReportTab({ projectId, papers }: ReportTabProps) {
  const [reportType, setReportType] = useState<ReportGenerateRequest['report_type']>('literature_review')
  const [language, setLanguage] = useState<'zh' | 'en'>('zh')
  const [topic, setTopic] = useState('')
  const [includeGap, setIncludeGap] = useState(true)
  const [includeKg, setIncludeKg] = useState(true)
  const [includeReferences, setIncludeReferences] = useState(true)
  const [citationStyle, setCitationStyle] = useState<'numeric' | 'author_year'>('numeric')
  const [selectedPaperIds, setSelectedPaperIds] = useState<number[]>([])
  const [copied, setCopied] = useState(false)
  const [editableMarkdown, setEditableMarkdown] = useState('')
  const [viewMode, setViewMode] = useState<ReportViewMode>('preview')

  const selectedPapers = useMemo(
    () => papers.filter((paper) => selectedPaperIds.includes(paper.id)),
    [papers, selectedPaperIds]
  )

  const generateMutation = useMutation({
    mutationFn: () => apiClient.generateReport(projectId, {
      report_type: reportType,
      language,
      topic: topic.trim() || undefined,
      paper_ids: selectedPaperIds.length ? selectedPaperIds : undefined,
      include_gap: includeGap,
      include_kg: includeKg,
      include_references: includeReferences,
      citation_style: citationStyle,
    }),
    onSuccess: (report) => {
      setEditableMarkdown(report.markdown)
      setCopied(false)
      setViewMode('preview')
    },
  })

  const report = generateMutation.data

  const togglePaper = (paperId: number) => {
    setSelectedPaperIds((current) =>
      current.includes(paperId)
        ? current.filter((id) => id !== paperId)
        : [...current, paperId]
    )
  }

  const handleCopy = async () => {
    if (!editableMarkdown) return
    await navigator.clipboard.writeText(editableMarkdown)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1600)
  }

  const handleDownload = () => {
    if (!editableMarkdown) return
    const blob = new Blob([editableMarkdown], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${report?.title ?? 'project-report'}.md`.replace(/[\\/:*?"<>|]/g, '_')
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  }

  const sanitizeSchema = useMemo(
    () => ({
      ...defaultSchema,
      tagNames: [...(defaultSchema.tagNames || []), 'span', 'sup', 'sub'],
      attributes: {
        ...defaultSchema.attributes,
        span: ['className'],
        code: ['className'],
        sup: [],
        sub: [],
      },
    }),
    [],
  )

  const rehypePlugins = useMemo<any[]>(
    () => [rehypeRaw, [rehypeSanitize, sanitizeSchema], rehypeKatex],
    [sanitizeSchema],
  )

  const markdownPreview = useMemo(() => {
    if (!editableMarkdown) return null
    return (
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={rehypePlugins}
        components={{
          table({ children, ...rest }) {
            return (
              <div className="my-5 overflow-x-auto rounded-lg border border-gray-200 bg-white">
                <table {...rest} className="w-full min-w-[720px] border-collapse text-sm">
                  {children}
                </table>
              </div>
            )
          },
          th({ children, ...rest }) {
            return (
              <th {...rest} className="border-b border-gray-200 bg-gray-50 px-3 py-2 text-left text-xs font-semibold text-gray-600">
                {children}
              </th>
            )
          },
          td({ children, ...rest }) {
            return (
              <td {...rest} className="border-b border-gray-100 px-3 py-2 align-top text-gray-700">
                {children}
              </td>
            )
          },
          code({ children, className, ...rest }) {
            const isBlock = className?.includes('language-')
            if (isBlock) {
              return (
                <code {...rest} className={className}>
                  {children}
                </code>
              )
            }
            return (
              <code {...rest} className="rounded bg-gray-100 px-1 py-0.5 text-[0.9em] text-gray-800">
                {children}
              </code>
            )
          },
        }}
      >
        {editableMarkdown}
      </ReactMarkdown>
    )
  }, [editableMarkdown, rehypePlugins])

  const editorPane = (
    <textarea
      value={editableMarkdown}
      onChange={(event) => setEditableMarkdown(event.target.value)}
      spellCheck={false}
      className="h-[680px] w-full resize-none border-0 bg-slate-950 p-5 font-mono text-sm leading-6 text-slate-100 outline-none"
    />
  )

  const previewPane = (
    <div className="h-[680px] overflow-auto bg-white px-6 py-6">
      <div className="prose prose-sm max-w-none text-gray-700 prose-headings:font-semibold prose-headings:text-gray-950 prose-h1:text-2xl prose-h2:mt-8 prose-h2:border-b prose-h2:border-gray-200 prose-h2:pb-2 prose-p:leading-7 prose-a:text-primary prose-strong:text-gray-900 prose-ul:my-4 prose-ol:my-4 prose-li:my-1 prose-blockquote:border-l-primary/40 prose-blockquote:text-gray-600 prose-pre:overflow-x-auto prose-pre:rounded-lg prose-pre:bg-slate-950 prose-pre:p-4 prose-pre:text-slate-100">
        {markdownPreview}
      </div>
    </div>
  )

  return (
    <div className="grid grid-cols-1 gap-5 xl:grid-cols-[360px_1fr]">
      <GlassCard className="p-5">
        <div className="flex items-center gap-2 text-gray-900">
          <Settings2 className="h-4 w-4 text-primary" />
          <h2 className="text-base font-semibold">报告设置</h2>
        </div>

        <div className="mt-5 space-y-5">
          <div>
            <p className="mb-2 text-xs font-medium text-gray-500">报告类型</p>
            <div className="grid grid-cols-3 gap-2">
              {REPORT_TYPES.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setReportType(item.id)}
                  className={`rounded-lg border px-2 py-2 text-xs font-medium transition-colors ${
                    reportType === item.id
                      ? 'border-primary bg-primary/10 text-primary'
                      : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300'
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-gray-500">
              语言
              <select
                value={language}
                onChange={(event) => setLanguage(event.target.value as 'zh' | 'en')}
                className="mt-2 w-full rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-800 outline-none focus:ring-2 focus:ring-primary/30"
              >
                <option value="zh">中文</option>
                <option value="en">English</option>
              </select>
            </label>
            <label className="text-xs font-medium text-gray-500">
              引用样式
              <select
                value={citationStyle}
                onChange={(event) => setCitationStyle(event.target.value as 'numeric' | 'author_year')}
                className="mt-2 w-full rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-800 outline-none focus:ring-2 focus:ring-primary/30"
              >
                <option value="numeric">[P1]</option>
                <option value="author_year">作者 年份</option>
              </select>
            </label>
          </div>

          <label className="block text-xs font-medium text-gray-500">
            聚焦主题
            <input
              value={topic}
              onChange={(event) => setTopic(event.target.value)}
              placeholder="例如：机器人模仿学习中的泛化问题"
              className="mt-2 w-full rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-800 outline-none focus:ring-2 focus:ring-primary/30"
            />
          </label>

          <div className="space-y-2 text-sm text-gray-700">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={includeGap} onChange={(event) => setIncludeGap(event.target.checked)} />
              包含 Gap 观察
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={includeKg} onChange={(event) => setIncludeKg(event.target.checked)} />
              包含 KG 事实表
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={includeReferences} onChange={(event) => setIncludeReferences(event.target.checked)} />
              包含参考文献
            </label>
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <p className="text-xs font-medium text-gray-500">纳入论文</p>
              <button
                type="button"
                onClick={() => setSelectedPaperIds([])}
                className="text-xs font-medium text-primary hover:text-primary/80"
              >
                使用全部
              </button>
            </div>
            <div className="max-h-48 space-y-2 overflow-auto rounded-lg border border-gray-200 bg-white p-2">
              {papers.length === 0 && <p className="py-4 text-center text-xs text-gray-400">暂无论文</p>}
              {papers.map((paper) => (
                <label key={paper.id} className="flex cursor-pointer items-start gap-2 rounded-md px-2 py-1.5 text-xs text-gray-600 hover:bg-gray-50">
                  <input
                    type="checkbox"
                    checked={selectedPaperIds.includes(paper.id)}
                    onChange={() => togglePaper(paper.id)}
                    className="mt-0.5"
                  />
                  <span className="line-clamp-2">{paper.title}</span>
                </label>
              ))}
            </div>
            <p className="mt-2 text-xs text-gray-400">
              {selectedPaperIds.length ? `已选择 ${selectedPapers.length} 篇` : '未选择时默认使用项目全部论文'}
            </p>
          </div>

          <Button
            className="w-full gap-2"
            onClick={() => generateMutation.mutate()}
            disabled={generateMutation.isPending}
          >
            {generateMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4" />}
            生成 Markdown 报告
          </Button>

          {generateMutation.isError && (
            <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-600">
              {(generateMutation.error as Error).message}
            </p>
          )}
        </div>
      </GlassCard>

      <GlassCard className="overflow-hidden p-0">
        <div className="flex flex-col gap-3 border-b border-gray-100 px-5 py-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h2 className="text-base font-semibold text-gray-900">{report?.title ?? '报告预览'}</h2>
            <p className="mt-1 text-xs text-gray-500">{statText(report)}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {editableMarkdown && (
              <div className="flex rounded-lg border border-gray-200 bg-gray-50 p-0.5">
                <button
                  type="button"
                  onClick={() => setViewMode('preview')}
                  className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
                    viewMode === 'preview' ? 'bg-white text-primary shadow-sm' : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  <Eye className="h-3.5 w-3.5" />
                  预览
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode('edit')}
                  className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
                    viewMode === 'edit' ? 'bg-white text-primary shadow-sm' : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  <Edit3 className="h-3.5 w-3.5" />
                  编辑
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode('split')}
                  className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
                    viewMode === 'split' ? 'bg-white text-primary shadow-sm' : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  <PanelRightOpen className="h-3.5 w-3.5" />
                  分屏
                </button>
              </div>
            )}
            <Button variant="outline" size="sm" className="gap-2" onClick={handleCopy} disabled={!editableMarkdown}>
              {copied ? <Check className="h-4 w-4" /> : <Clipboard className="h-4 w-4" />}
              {copied ? '已复制' : '复制'}
            </Button>
            <Button variant="outline" size="sm" className="gap-2" onClick={handleDownload} disabled={!editableMarkdown}>
              <Download className="h-4 w-4" />
              下载 .md
            </Button>
          </div>
        </div>

        {editableMarkdown ? (
          viewMode === 'split' ? (
            <div className="grid grid-cols-1 lg:grid-cols-2">
              <div className="border-b border-gray-100 lg:border-b-0 lg:border-r">{editorPane}</div>
              {previewPane}
            </div>
          ) : viewMode === 'edit' ? (
            editorPane
          ) : (
            previewPane
          )
        ) : (
          <div className="flex h-[680px] flex-col items-center justify-center gap-3 text-gray-400">
            <FileText className="h-8 w-8" />
            <p className="text-sm">设置报告类型后生成可编辑 Markdown 初稿</p>
          </div>
        )}
      </GlassCard>
    </div>
  )
}
