import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { AnimatePresence, motion } from 'framer-motion'
import { FolderPlus, BookOpen, Clock, ArrowRight, Loader2, Pencil, Trash2, X, TriangleAlert } from 'lucide-react'
import { GlassCard } from '@/components/ui/GlassCard'
import { Button } from '@/components/ui/Button'
import { CreateProjectModal } from '@/components/project/CreateProjectModal'
import { apiClient } from '@/api/client'
import type { ProjectResponse, ProjectScenario } from '@/types/api'

interface ProjectActionModalProps {
  isOpen: boolean
  title: string
  description: string
  confirmLabel: string
  confirmVariant?: 'primary' | 'outline'
  isPending?: boolean
  errorMessage?: string
  onClose: () => void
  onConfirm: () => void
  children?: React.ReactNode
}

function ProjectActionModal({
  isOpen,
  title,
  description,
  confirmLabel,
  confirmVariant = 'primary',
  isPending = false,
  errorMessage,
  onClose,
  onConfirm,
  children,
}: ProjectActionModalProps) {
  if (!isOpen) return null

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/35 px-4 backdrop-blur-sm">
        <motion.div
          initial={{ opacity: 0, y: 12, scale: 0.98 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 12, scale: 0.98 }}
          className="w-full max-w-md"
        >
          <GlassCard className="relative">
            <button
              type="button"
              onClick={onClose}
              className="absolute right-4 top-4 rounded-lg p-2 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-700"
              aria-label="关闭弹窗"
            >
              <X className="h-4 w-4" />
            </button>

            <div className="space-y-5">
              <div>
                <h3 className="text-lg font-semibold text-gray-900">{title}</h3>
                <p className="mt-1 text-sm leading-6 text-gray-500">{description}</p>
              </div>

              {children}

              {errorMessage && (
                <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">
                  {errorMessage}
                </div>
              )}

              <div className="flex justify-end gap-3">
                <Button variant="ghost" onClick={onClose} disabled={isPending}>
                  取消
                </Button>
                <Button variant={confirmVariant} onClick={onConfirm} disabled={isPending} className="gap-2">
                  {isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                  {confirmLabel}
                </Button>
              </div>
            </div>
          </GlassCard>
        </motion.div>
      </div>
    </AnimatePresence>
  )
}

export default function ProjectsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [isCreating, setIsCreating] = useState(false)
  const [editingProject, setEditingProject] = useState<ProjectResponse | null>(null)
  const [deletingProject, setDeletingProject] = useState<ProjectResponse | null>(null)
  const [draftName, setDraftName] = useState('')

  const { data: projects, isLoading, error } = useQuery({
    queryKey: ['projects'],
    queryFn: () => apiClient.getProjects(),
  })

  const createMutation = useMutation({
    mutationFn: ({ name, scenario }: { name: string; scenario: ProjectScenario }) =>
      apiClient.createProject({ name, scenario }),
    onSuccess: (newProject) => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      setIsCreating(false)
      navigate(`/projects/${newProject.id}`)
    },
  })

  const renameMutation = useMutation({
    mutationFn: ({ id, name }: { id: number; name: string }) => apiClient.updateProject(id, { name }),
    onSuccess: (updatedProject) => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      queryClient.setQueryData(['project', updatedProject.id], updatedProject)
      setEditingProject(null)
      setDraftName('')
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (projectId: number) => apiClient.deleteProject(projectId),
    onSuccess: async (_, projectId) => {
      await queryClient.invalidateQueries({ queryKey: ['projects'] })
      queryClient.removeQueries({ queryKey: ['project', projectId] })
      queryClient.removeQueries({ queryKey: ['project-papers', projectId] })
      queryClient.removeQueries({ queryKey: ['matrix', projectId] })
      queryClient.removeQueries({ queryKey: ['gaps', projectId] })
      queryClient.removeQueries({ queryKey: ['rag', projectId] })
      setDeletingProject(null)
    },
  })

  useEffect(() => {
    if (editingProject) {
      setDraftName(editingProject.name)
    }
  }, [editingProject])

  const handleCreate = ({ name, scenario }: { name: string; scenario: ProjectScenario }) => {
    if (name.trim()) createMutation.mutate({ name: name.trim(), scenario })
  }

  const handleRename = () => {
    if (!editingProject || !draftName.trim()) return
    renameMutation.mutate({ id: editingProject.id, name: draftName.trim() })
  }

  const handleDelete = () => {
    if (!deletingProject) return
    deleteMutation.mutate(deletingProject.id)
  }

  return (
    <div className="space-y-8">
      {/* 页面头部 */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-gray-900">我的科研文献库</h1>
          <p className="text-gray-500 text-sm mt-1">管理你的所有学术项目与文献矩阵</p>
        </div>
        <Button onClick={() => setIsCreating(true)} className="gap-2">
          <FolderPlus className="w-4 h-4" />
          新建项目
        </Button>
      </div>

      <CreateProjectModal
        isOpen={isCreating}
        onClose={() => setIsCreating(false)}
        onCreate={handleCreate}
      />

      <ProjectActionModal
        isOpen={!!editingProject}
        title="重命名项目"
        description="更新项目名称，不会影响其中的论文、矩阵和分析结果。"
        confirmLabel="保存名称"
        isPending={renameMutation.isPending}
        errorMessage={renameMutation.isError ? (renameMutation.error as Error).message : undefined}
        onClose={() => {
          setEditingProject(null)
          setDraftName('')
        }}
        onConfirm={handleRename}
      >
        <div className="space-y-2">
          <label className="block text-sm font-medium text-gray-700">项目名称</label>
          <input
            autoFocus
            type="text"
            value={draftName}
            onChange={(event) => setDraftName(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter') {
                handleRename()
              }
            }}
            placeholder="输入新的项目名称"
            className="w-full rounded-lg border border-gray-200 bg-gray-50 px-4 py-3 text-sm text-gray-800 outline-none transition focus:border-primary/30 focus:ring-2 focus:ring-primary/40"
          />
        </div>
      </ProjectActionModal>

      <ProjectActionModal
        isOpen={!!deletingProject}
        title="删除项目"
        description={deletingProject ? `将永久删除“${deletingProject.name}”及其下的论文、抽取结果和本地文件。此操作不可撤销。` : ''}
        confirmLabel="确认删除"
        confirmVariant="outline"
        isPending={deleteMutation.isPending}
        errorMessage={deleteMutation.isError ? (deleteMutation.error as Error).message : undefined}
        onClose={() => setDeletingProject(null)}
        onConfirm={handleDelete}
      >
        <div className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <span>删除后无法恢复，如需保留结果请先导出或重命名。</span>
        </div>
      </ProjectActionModal>

      {createMutation.isError && (
        <div className="p-4 bg-red-50 text-red-600 rounded-lg border border-red-200 text-sm">
          创建项目失败：{(createMutation.error as Error).message}
        </div>
      )}

      {isLoading && (
        <div className="flex justify-center py-20">
          <Loader2 className="w-6 h-6 animate-spin text-primary" />
        </div>
      )}

      {error && (
        <div className="p-4 bg-red-50 text-red-600 rounded-lg border border-red-200 text-sm">
          获取项目列表失败，请检查网络或后端服务状态。
        </div>
      )}

      {!isLoading && !error && projects && projects.items.length === 0 && (
        <div className="text-center py-20 bg-gray-50 rounded-xl border border-dashed border-gray-300">
          <BookOpen className="w-10 h-10 text-gray-300 mx-auto mb-4" />
          <h3 className="text-base font-medium text-gray-900">暂无科研项目</h3>
          <p className="text-gray-500 text-sm mt-1 mb-4">点击右上角新建你的第一个研究项目</p>
        </div>
      )}

      {projects && projects.items.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {projects.items.map((project, idx) => (
            <GlassCard
              key={project.id}
              delay={idx * 0.08}
              onClick={() => navigate(`/projects/${project.id}`)}
              className="group flex flex-col justify-between h-44 cursor-pointer"
            >
              <div>
                <div className="flex justify-between items-start mb-3">
                  <div className="p-2 bg-indigo-50 rounded-lg text-primary">
                    <BookOpen className="w-5 h-5" />
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation()
                        setEditingProject(project)
                      }}
                      className="rounded-lg p-2 text-gray-400 opacity-0 transition hover:bg-gray-100 hover:text-gray-700 group-hover:opacity-100"
                      aria-label={`重命名 ${project.name}`}
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation()
                        setDeletingProject(project)
                      }}
                      className="rounded-lg p-2 text-gray-400 opacity-0 transition hover:bg-red-50 hover:text-red-600 group-hover:opacity-100"
                      aria-label={`删除 ${project.name}`}
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                    <motion.div
                      initial={{ opacity: 0, x: -8 }}
                      whileHover={{ opacity: 1, x: 0 }}
                      className="p-2 text-primary opacity-0 transition-opacity group-hover:opacity-100"
                    >
                      <ArrowRight className="w-4 h-4" />
                    </motion.div>
                  </div>
                </div>
                <h3 className="text-base font-semibold text-gray-900 line-clamp-2">{project.name}</h3>
              </div>

              <div className="flex items-center gap-4 text-xs text-gray-400 mt-4 border-t border-gray-100 pt-3">
                <span className="flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5" />
                  {new Date(project.created_at).toLocaleDateString('zh-CN')}
                </span>
              </div>
            </GlassCard>
          ))}
        </div>
      )}
    </div>
  )
}
