import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { FileUp, FileText, Grid3X3, Target, MessageSquare, ArrowLeft, BookOpen, Loader2, Play, Sparkles, Search, BrainCircuit, GitBranch } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { GlassCard } from '@/components/ui/GlassCard'
import { Badge } from '@/components/ui/Badge'
import { ImportModal } from '@/components/project/ImportModal'
import { MatrixTab } from '@/components/project/MatrixTab'
import { GapTab } from '@/components/project/GapTab'
import { RagTab } from '@/components/project/RagTab'
import { KGTab } from '@/components/project/KGTab'
import { ReferenceImportDialog } from '@/components/project/ReferenceImportDialog'
import { ResearchMemoryPanel } from '@/components/project/ResearchMemoryPanel'
import { ReportTab } from '@/components/project/ReportTab'
import { ReferenceNetworkTab } from '@/components/project/ReferenceNetworkTab'
import { SCENARIO_UI_CONFIG } from '@/config/scenarioConfig'
import { apiClient } from '@/api/client'
import { PaperStatus, ProjectScenario, TaskStatus } from '@/types/api'
import type { PaperResponse } from '@/types/api'

const TABS = [
  { id: 'papers', label: '文献列表', icon: FileText },
  { id: 'kg', label: '知识图谱', icon: Sparkles },
  { id: 'references', label: '引用网络', icon: GitBranch },
  { id: 'matrix', label: '对比矩阵', icon: Grid3X3 },
  { id: 'gap', label: 'Gap 分析', icon: Target },
  { id: 'report', label: '报告生成', icon: FileText },
  { id: 'rag', label: '跨文献对话', icon: MessageSquare },
  { id: 'memory', label: '研究记忆', icon: BrainCircuit },
]

function statusBadge(status: PaperStatus) {
  switch (status) {
    case PaperStatus.Ready: return <Badge variant="success">抽取完成</Badge>
    case PaperStatus.Parsing: return <Badge variant="warning" className="animate-pulse">版面分析与 OCR 中...</Badge>
    case PaperStatus.Extracting: return <Badge variant="warning" className="animate-pulse">AI 定向抽取中...</Badge>
    case PaperStatus.Queued: return <Badge variant="warning">排队中...</Badge>
    case PaperStatus.Failed: return <Badge variant="default" className="text-red-500">失败</Badge>
    case PaperStatus.NeedsReview: return <Badge variant="warning">需审查</Badge>
    default: return <Badge variant="default">已上传</Badge>
  }
}

function PaperRow({ paper, projectId, onImported }: { paper: PaperResponse; projectId: number; onImported: () => void }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [taskId, setTaskId] = useState<number | null>(null)
  const [isReferenceOpen, setIsReferenceOpen] = useState(false)

  const parseMutation = useMutation({
    mutationFn: () => apiClient.parsePaper(paper.id),
    onSuccess: (task) => setTaskId(task.id),
  })

  const { data: task } = useQuery({
    queryKey: ['task', taskId],
    queryFn: () => apiClient.getTask(taskId!),
    enabled: taskId !== null,
    refetchInterval: (query) => {
      const status = query.state.data?.status
      if (status === TaskStatus.Success || status === TaskStatus.Failed) {
        queryClient.invalidateQueries({ queryKey: ['papers', projectId] })
        return false
      }
      return 1500
    },
  })

  const isProcessing = paper.status === PaperStatus.Parsing ||
    paper.status === PaperStatus.Extracting ||
    paper.status === PaperStatus.Queued ||
    parseMutation.isPending ||
    (task && task.status === TaskStatus.Running)
  const canDiscoverReferences = paper.status === PaperStatus.Ready || paper.status === PaperStatus.NeedsReview

  return (
    <>
    <div className="flex items-center justify-between p-4 hover:bg-gray-50 transition-colors">
      <div
        className="flex items-center gap-4 flex-1 cursor-pointer"
        onClick={() => navigate(`/papers/${paper.id}`)}
      >
        <div className="p-2 bg-blue-50 text-blue-600 rounded-lg">
          <FileText className="w-4 h-4" />
        </div>
        <div>
          <h4 className="font-medium text-gray-900 text-sm">{paper.title}</h4>
          <p className="text-xs text-gray-400 mt-0.5">
            {paper.authors ?? '作者未知'}
            {paper.publish_year ? ` · ${paper.publish_year}` : ''}
          </p>
        </div>
      </div>
      <div className="flex items-center gap-3">
        {statusBadge(paper.status)}
        {paper.status === PaperStatus.Uploaded && !isProcessing && (
          <button
            onClick={() => parseMutation.mutate()}
            className="p-1.5 text-gray-400 hover:text-primary transition-colors"
            title="启动解析"
          >
            <Play className="w-4 h-4" />
          </button>
        )}
        {canDiscoverReferences && (
          <button
            onClick={() => setIsReferenceOpen(true)}
            className="p-1.5 text-gray-400 hover:text-primary transition-colors"
            title="发现 arXiv 参考文献"
          >
            <Search className="w-4 h-4" />
          </button>
        )}
        {isProcessing && <Loader2 className="w-4 h-4 animate-spin text-primary" />}
      </div>
    </div>
    <ReferenceImportDialog
      isOpen={isReferenceOpen}
      projectId={projectId}
      paper={paper}
      onClose={() => setIsReferenceOpen(false)}
      onImported={onImported}
    />
    </>
  )
}

export default function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [activeTab, setActiveTab] = useState('papers')
  const [isImportOpen, setIsImportOpen] = useState(false)
  const pid = Number(projectId)
  const [sessionId] = useState(() => {
    const fallback = `project-${pid}-default-session`
    if (!Number.isInteger(pid) || pid <= 0 || typeof window === 'undefined') return fallback
    const key = `structura:project:${pid}:active-session`
    const existing = window.localStorage.getItem(key)
    if (existing) return existing
    const next = `project-${pid}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
    window.localStorage.setItem(key, next)
    return next
  })

  const { data: project } = useQuery({
    queryKey: ['project', pid],
    queryFn: () => apiClient.getProject(pid),
  })

  const { data: papers, isLoading } = useQuery({
    queryKey: ['papers', pid],
    queryFn: () => apiClient.getProjectPapers(pid),
    refetchInterval: (query) => {
      if (!query.state.data) return false
      const hasParsing = query.state.data.items?.some(
        (p: PaperResponse) => 
          p.status === PaperStatus.Parsing ||
          p.status === PaperStatus.Extracting ||
          p.status === PaperStatus.Queued
      )
      return hasParsing ? 3000 : false
    },
  })

  const importMutation = useMutation({
    mutationFn: async ({ type, payload }: { type: 'file' | 'arxiv' | 'doi'; payload: File | string }) => {
      if (type === 'file') {
        await apiClient.uploadPaper(pid, payload as File)
        return
      }
      if (type === 'arxiv') {
        await apiClient.importPaper({ project_id: pid, arxiv_id: payload as string })
        return
      }
      await apiClient.importPaper({ project_id: pid, doi: payload as string })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['papers', pid] })
    },
  })

  const handleImport = async (type: 'file' | 'arxiv' | 'doi', payload: File | string) => {
    if (!payload) return
    await importMutation.mutateAsync({ type, payload })
  }

  const readyCount = papers?.items?.filter((p: PaperResponse) => p.status === PaperStatus.Ready).length ?? 0
  const paperIds = papers?.items?.map((p: PaperResponse) => p.id) ?? []
  const hasReadyPapers = readyCount > 0
  const currentScenario = project?.scenario ?? ProjectScenario.General
  const scenarioConfig = SCENARIO_UI_CONFIG[currentScenario]
  const ScenarioIcon = scenarioConfig.icon

  return (
    <div className="space-y-6">
      {/* 头部导航与场景展示 */}
      <div className="flex flex-col gap-3 mb-6">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button onClick={() => navigate(-1)} className="p-2 hover:bg-gray-100 rounded-lg transition-colors">
              <ArrowLeft className="w-4 h-4 text-gray-500" />
            </button>
            <h1 className="text-xl font-bold tracking-tight text-gray-900">
              {project?.name ?? '未命名项目'}
            </h1>
          </div>

          <div className="flex items-center gap-2">
            <Button variant="outline" className="gap-2" onClick={() => navigate(`/projects/${pid}/knowledge-base`)}>
              <BookOpen className="w-4 h-4" /> 项目知识库
            </Button>
            {activeTab === 'papers' && (
              <>
                {importMutation.isPending && <Loader2 className="w-4 h-4 animate-spin text-primary" />}
                <Button className="gap-2" onClick={() => setIsImportOpen(true)} disabled={importMutation.isPending}>
                  <FileUp className="w-4 h-4" /> 上传 PDF
                </Button>
              </>
            )}
          </div>
        </div>

        <div className={`ml-11 flex items-center gap-3 px-4 py-2.5 rounded-lg border ${scenarioConfig.bg} ${scenarioConfig.border}`}>
          <ScenarioIcon className={`w-4 h-4 ${scenarioConfig.color}`} />
          <div>
            <span className={`text-xs font-bold ${scenarioConfig.color} uppercase tracking-wider`}>
              {scenarioConfig.label}
            </span>
            <p className="text-xs text-gray-500 mt-0.5">
              {scenarioConfig.heroText}
            </p>
          </div>
        </div>
      </div>

      <ImportModal
        isOpen={isImportOpen}
        onClose={() => setIsImportOpen(false)}
        onImport={handleImport}
      />

      {hasReadyPapers && activeTab === 'papers' && (
        <motion.div
          initial={{ opacity: 0, height: 0 }}
          animate={{ opacity: 1, height: 'auto' }}
          className="bg-gradient-to-r from-indigo-50 to-sky-50 border border-indigo-200 rounded-xl p-5 flex flex-col sm:flex-row items-center justify-between gap-4"
        >
          <div>
            <h3 className="text-base font-bold flex items-center gap-2 text-gray-900">
              <Sparkles className="w-4 h-4 text-primary" />
              文献解析已就绪
            </h3>
            <p className="text-gray-500 mt-0.5 text-sm">
              AI Agent 已成功提取 {readyCount} 篇文献的四维特征。
            </p>
          </div>
          <Button
            onClick={() => setActiveTab('matrix')}
            className="shrink-0 gap-2"
          >
            <Grid3X3 className="w-4 h-4" /> 查看对比矩阵
          </Button>
        </motion.div>
      )}

      {/* Tabs */}
      <div className="flex p-1 space-x-1 bg-gray-100 rounded-lg w-fit">
        {TABS.map((tab) => {
          const isActive = activeTab === tab.id
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`relative flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-md transition-colors ${
                isActive ? 'text-gray-900' : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              {isActive && (
                <motion.div
                  layoutId="active-tab"
                  className="absolute inset-0 bg-white shadow-sm rounded-md"
                  transition={{ type: 'spring', stiffness: 400, damping: 30 }}
                />
              )}
              <span className="relative z-10 flex items-center gap-1.5">
                <tab.icon className="w-3.5 h-3.5" />
                {tab.label}
              </span>
            </button>
          )
        })}
      </div>

      {/* Tab 内容区 */}
      <motion.div key={activeTab} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        {activeTab === 'papers' && (
          <GlassCard className="p-0 overflow-hidden">
            {isLoading && (
              <div className="flex justify-center py-12">
                <Loader2 className="w-5 h-5 animate-spin text-primary" />
              </div>
            )}
            {papers && papers.items.length === 0 && (
              <div className="text-center py-12 text-gray-400 text-sm">暂无文献，点击「上传 PDF」添加</div>
            )}
            {papers && papers.items.length > 0 && (
              <div className="divide-y divide-gray-100">
                {papers.items.map((paper: PaperResponse) => (
                  <PaperRow
                    key={paper.id}
                    paper={paper}
                    projectId={pid}
                    onImported={() => queryClient.invalidateQueries({ queryKey: ['papers', pid] })}
                  />
                ))}
              </div>
            )}
            {importMutation.isError && (
              <p className="text-red-500 text-sm p-4">{(importMutation.error as Error).message}</p>
            )}
          </GlassCard>
        )}

        {activeTab === 'matrix' && <MatrixTab projectId={pid} scenario={currentScenario} />}

        {activeTab === 'kg' && <KGTab projectId={pid} paperIds={paperIds} />}

        {activeTab === 'references' && <ReferenceNetworkTab projectId={pid} papers={papers?.items ?? []} />}

        {activeTab === 'gap' && <GapTab projectId={pid} scenario={currentScenario} />}

        {activeTab === 'report' && <ReportTab projectId={pid} papers={papers?.items ?? []} />}

        {activeTab === 'rag' && (
          <RagTab
            projectId={pid}
            scenario={currentScenario}
            sessionId={sessionId}
            papers={papers?.items ?? []}
          />
        )}

        {activeTab === 'memory' && <ResearchMemoryPanel projectId={pid} sessionId={sessionId} />}
      </motion.div>
    </div>
  )
}
