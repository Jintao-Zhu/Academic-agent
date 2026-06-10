import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { useNavigate, useParams } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  Database,
  Layers3,
  Loader2,
  Network,
  Pencil,
  Plus,
  Search,
  Sparkles,
  ShieldCheck,
  Target,
  Trash2,
} from 'lucide-react'
import { apiClient } from '@/api/client'
import { Button } from '@/components/ui/Button'
import { GlassCard } from '@/components/ui/GlassCard'

const defaultQuestion = '机械臂方向的核心概念有哪些？'

export default function KnowledgeBasePage() {
  const { projectId } = useParams<{ projectId?: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const pid = Number(projectId)
  const hasProject = Number.isInteger(pid) && pid > 0
  const [query, setQuery] = useState(defaultQuestion)
  const [isEditing, setIsEditing] = useState(false)
  const [conceptName, setConceptName] = useState('')
  const [conceptSummary, setConceptSummary] = useState('')
  const [conceptCategory, setConceptCategory] = useState('custom')
  const [conceptAliases, setConceptAliases] = useState('')
  const [editingConceptId, setEditingConceptId] = useState<string | null>(null)

  const { data: projects } = useQuery({
    queryKey: ['projects', 'for-domain-kb'],
    queryFn: () => apiClient.getProjects(0, 100),
    enabled: !hasProject,
  })

  const { data: overview, isLoading, error } = useQuery({
    queryKey: ['domain-kb', 'overview', pid],
    queryFn: () => apiClient.getDomainKBOverview(pid),
    enabled: hasProject,
  })

  const searchMutation = useMutation({
    mutationFn: (value: string) => apiClient.searchDomainKB(pid, value),
  })

  const suggestionsQuery = useQuery({
    queryKey: ['domain-kb', 'suggestions', pid],
    queryFn: () => apiClient.getDomainKBSuggestions(pid, 12),
    enabled: hasProject && isEditing,
  })

  const saveConceptMutation = useMutation({
    mutationFn: () => apiClient.saveDomainKBConcept(pid, {
      id: editingConceptId,
      name: conceptName.trim(),
      summary: conceptSummary.trim(),
      category: conceptCategory.trim() || 'custom',
      aliases: conceptAliases.split(',').map((item) => item.trim()).filter(Boolean),
    }),
    onSuccess: (result) => {
      queryClient.setQueryData(['domain-kb', 'overview', pid], result.overview)
      setConceptName('')
      setConceptSummary('')
      setConceptAliases('')
      setConceptCategory('custom')
      setEditingConceptId(null)
    },
  })

  const deleteConceptMutation = useMutation({
    mutationFn: (conceptId: string) => apiClient.deleteDomainKBConcept(pid, conceptId),
    onSuccess: (result) => {
      queryClient.setQueryData(['domain-kb', 'overview', pid], result.overview)
      if (editingConceptId) setEditingConceptId(null)
    },
  })

  useEffect(() => {
    if (overview && !searchMutation.data && !searchMutation.isPending) {
      searchMutation.mutate(defaultQuestion)
    }
  }, [overview])

  const stats = useMemo(() => {
    if (!overview) return []
    return [
      { label: '概念节点', value: overview.stats.concepts ?? 0, icon: Layers3 },
      { label: '资料来源', value: overview.stats.sources ?? 0, icon: BookOpen },
      { label: '知识关系', value: overview.stats.relations ?? 0, icon: Network },
      { label: '分类层级', value: overview.stats.categories ?? 0, icon: Database },
    ]
  }, [overview])

  const handleSearch = () => {
    if (!query.trim()) return
    searchMutation.mutate(query.trim())
  }

  const beginEditConcept = (conceptId: string) => {
    const concept = overview?.concepts.find((item) => item.id === conceptId)
    if (!concept) return
    setEditingConceptId(concept.id)
    setConceptName(concept.name)
    setConceptSummary(concept.summary)
    setConceptCategory(concept.category)
    setConceptAliases(concept.aliases.join(', '))
    setIsEditing(true)
  }

  const acceptSuggestion = (suggestionName: string) => {
    const suggestion = suggestionsQuery.data?.items.find((item) => item.name === suggestionName)
    if (!suggestion) return
    setEditingConceptId(null)
    setConceptName(suggestion.name)
    setConceptSummary(suggestion.summary)
    setConceptCategory(suggestion.suggested_category)
    setConceptAliases(suggestion.aliases.join(', '))
    setIsEditing(true)
  }

  const searchResult = searchMutation.data

  if (!hasProject) {
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4 text-sm text-amber-800">
          领域知识库已改为项目级能力。请先选择一个项目，再进入知识库。
        </div>
        <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {(projects?.items ?? []).map((project) => (
            <button
              key={project.id}
              type="button"
              onClick={() => navigate(`/projects/${project.id}/knowledge-base`)}
              className="rounded-2xl border border-slate-200 bg-white p-4 text-left transition hover:border-cyan-200 hover:bg-cyan-50"
            >
              <p className="text-sm text-slate-500">项目 #{project.id}</p>
              <h3 className="mt-1 text-base font-semibold text-slate-900">{project.name}</h3>
              <p className="mt-1 text-xs text-slate-500">点击进入项目领域知识库</p>
            </button>
          ))}
        </section>
      </div>
    )
  }

  return (
    <div className="space-y-8 pb-12">
      <motion.section
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="relative overflow-hidden rounded-3xl border border-slate-200 bg-gradient-to-br from-slate-950 via-slate-900 to-cyan-950 px-6 py-8 text-white shadow-2xl sm:px-8"
      >
        <div className="absolute inset-0 opacity-30 [background-image:radial-gradient(circle_at_20%_20%,rgba(56,189,248,0.4),transparent_25%),radial-gradient(circle_at_80%_0%,rgba(14,165,233,0.25),transparent_22%),radial-gradient(circle_at_80%_80%,rgba(103,232,249,0.18),transparent_24%)]" />
        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-3xl space-y-4">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-4 py-1.5 text-xs font-medium tracking-wide text-cyan-100 backdrop-blur">
              <Sparkles className="h-3.5 w-3.5" />
              项目级知识库 · 可编辑领域底座
            </div>
            <div className="space-y-3">
              <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
                不是固定模板，而是随项目生长的概念底座。
              </h1>
              <p className="max-w-3xl text-sm leading-7 text-slate-200 sm:text-base">
                这里把项目方向拆成概念、资料与关系三层；你可以维护术语、补充别名，
                也可以从项目知识图谱中吸收新概念。
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button variant="outline" className="gap-2 border-white/15 bg-white/10 text-white hover:bg-white/15" onClick={handleSearch}>
              查看当前知识库
              <ArrowRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </motion.section>

      {isLoading && (
        <div className="flex justify-center py-14">
          <Loader2 className="h-6 w-6 animate-spin text-primary" />
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">
          领域知识库加载失败：{(error as Error).message}
        </div>
      )}

      {overview && (
        <>
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {stats.map((item, index) => (
              <GlassCard key={item.label} delay={index * 0.05} className="border-slate-200/80 bg-white/90">
                <div className="flex items-center justify-between gap-4">
                  <div>
                    <p className="text-sm text-slate-500">{item.label}</p>
                    <p className="mt-2 text-3xl font-bold tracking-tight text-slate-900">{item.value}</p>
                  </div>
                  <div className="rounded-2xl bg-cyan-50 p-3 text-cyan-700">
                    <item.icon className="h-5 w-5" />
                  </div>
                </div>
              </GlassCard>
            ))}
          </section>

          <section className="grid grid-cols-1 gap-5 xl:grid-cols-[0.9fr_1.1fr]">
            <GlassCard className="border-slate-200/80 bg-white/90">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">编辑项目概念</h2>
                  <p className="mt-1 text-sm text-slate-500">新增术语、别名和定义，会保存到项目级覆盖层。</p>
                </div>
                <Button variant="outline" size="sm" className="gap-2" onClick={() => setIsEditing((value) => !value)}>
                  <Pencil className="h-4 w-4" />
                  {isEditing ? '收起' : '编辑'}
                </Button>
              </div>

              {isEditing && (
                <div className="mt-5 space-y-3">
                  <input
                    value={conceptName}
                    onChange={(event) => setConceptName(event.target.value)}
                    placeholder="概念名称"
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-cyan-100"
                  />
                  <input
                    value={conceptCategory}
                    onChange={(event) => setConceptCategory(event.target.value)}
                    placeholder="分类 ID，例如 methods / datasets / custom"
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-cyan-100"
                  />
                  <input
                    value={conceptAliases}
                    onChange={(event) => setConceptAliases(event.target.value)}
                    placeholder="别名，用英文逗号分隔"
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-cyan-100"
                  />
                  <textarea
                    value={conceptSummary}
                    onChange={(event) => setConceptSummary(event.target.value)}
                    placeholder="概念定义 / 常见混淆 / 使用场景"
                    className="h-28 w-full resize-none rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-cyan-100"
                  />
                  <div className="flex justify-end gap-2">
                    {editingConceptId && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          setEditingConceptId(null)
                          setConceptName('')
                          setConceptSummary('')
                          setConceptAliases('')
                        }}
                      >
                        取消编辑
                      </Button>
                    )}
                    <Button
                      size="sm"
                      className="gap-2"
                      disabled={!conceptName.trim() || saveConceptMutation.isPending}
                      onClick={() => saveConceptMutation.mutate()}
                    >
                      {saveConceptMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                      保存概念
                    </Button>
                  </div>
                </div>
              )}
            </GlassCard>

            <GlassCard className="border-slate-200/80 bg-white/90">
              <div>
                <h2 className="text-xl font-bold text-slate-900">KG 推荐概念</h2>
                <p className="mt-1 text-sm text-slate-500">从项目知识图谱实体中发现可沉淀到知识库的术语。</p>
              </div>
              <div className="mt-4 grid grid-cols-1 gap-3 lg:grid-cols-2">
                {isEditing && suggestionsQuery.isLoading && (
                  <div className="col-span-full flex items-center gap-2 text-sm text-slate-500">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    正在读取 KG 实体...
                  </div>
                )}
                {isEditing && (suggestionsQuery.data?.items ?? []).map((item) => (
                  <button
                    key={item.entity_id}
                    type="button"
                    onClick={() => acceptSuggestion(item.name)}
                    className={`rounded-xl border p-3 text-left transition ${
                      item.already_in_kb
                        ? 'border-slate-200 bg-slate-50 text-slate-400'
                        : 'border-cyan-100 bg-cyan-50/60 hover:border-cyan-300'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-3">
                      <p className="text-sm font-semibold text-slate-900">{item.name}</p>
                      <span className="rounded-full bg-white px-2 py-0.5 text-[11px] text-slate-500">
                        {item.entity_type}
                      </span>
                    </div>
                    <p className="mt-1 line-clamp-2 text-xs leading-5 text-slate-500">{item.summary}</p>
                    <p className="mt-2 text-[11px] text-slate-400">证据 {item.evidence_count} · {item.suggested_category}</p>
                  </button>
                ))}
                {isEditing && !suggestionsQuery.isLoading && (suggestionsQuery.data?.items ?? []).length === 0 && (
                  <p className="col-span-full rounded-xl bg-slate-50 px-4 py-8 text-center text-sm text-slate-400">
                    暂无 KG 推荐。构建项目知识图谱后会出现候选概念。
                  </p>
                )}
                {!isEditing && (
                  <p className="rounded-xl bg-slate-50 px-4 py-8 text-center text-sm text-slate-400 lg:col-span-2">
                    打开编辑模式后查看推荐概念。
                  </p>
                )}
              </div>
            </GlassCard>
          </section>

          <section className="grid grid-cols-1 gap-5 xl:grid-cols-[1.2fr_0.8fr]">
            <GlassCard className="border-slate-200/80 bg-white/90">
              <div className="space-y-5">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">知识库骨架</h2>
                  <p className="mt-1 text-sm leading-6 text-slate-500">每个分类都是一组可继续展开的概念入口。</p>
                </div>
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  {overview.categories.map((category) => (
                    <div key={category.id} className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <h3 className="text-base font-semibold text-slate-900">{category.title}</h3>
                          <p className="mt-1 text-sm leading-6 text-slate-500">{category.description}</p>
                        </div>
                        <span className="rounded-full bg-white px-3 py-1 text-xs font-medium text-slate-500 shadow-sm">
                          {category.concept_ids.length}
                        </span>
                      </div>
                      <div className="mt-4 flex flex-wrap gap-2">
                        {category.concept_ids.slice(0, 6).map((conceptId) => {
                          const concept = overview.concepts.find((item) => item.id === conceptId)
                          return (
                            <span key={conceptId} className="rounded-full border border-cyan-100 bg-cyan-50 px-3 py-1 text-xs font-medium text-cyan-800">
                              {concept?.name ?? conceptId}
                            </span>
                          )
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </GlassCard>

            <GlassCard className="border-slate-200/80 bg-white/90">
              <div className="space-y-5">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">知识库怎么组织</h2>
                  <p className="mt-1 text-sm leading-6 text-slate-500">这套结构适合老师展示，也适合后续继续扩展。</p>
                </div>
                <div className="space-y-3">
                  {overview.relations.slice(0, 8).map((relation) => {
                    const sourceConcept = overview.concepts.find((item) => item.id === relation.source_id)
                    const targetConcept = overview.concepts.find((item) => item.id === relation.target_id)
                    return (
                      <div key={`${relation.source_id}-${relation.predicate}-${relation.target_id}`} className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3">
                        <div className="flex items-start justify-between gap-3">
                          <div>
                            <p className="text-sm font-medium text-slate-900">
                              {sourceConcept?.name ?? relation.source_id} <span className="text-slate-400">{relation.predicate}</span> {targetConcept?.name ?? relation.target_id}
                            </p>
                            <p className="mt-1 text-xs leading-5 text-slate-500">{relation.note}</p>
                          </div>
                          <Network className="mt-0.5 h-4 w-4 shrink-0 text-cyan-600" />
                        </div>
                      </div>
                    )
                  })}
                </div>
              </div>
            </GlassCard>
          </section>

          <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">
            <GlassCard className="border-slate-200/80 bg-white/90">
              <div className="space-y-5">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">代表资料库</h2>
                  <p className="mt-1 text-sm leading-6 text-slate-500">这些是方向级知识库最该优先收集的公开资源。</p>
                </div>
                <div className="space-y-3">
                  {overview.sources.map((source) => (
                    <div key={source.id} className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-4">
                      <div className="flex items-start justify-between gap-4">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="text-base font-semibold text-slate-900">{source.title}</h3>
                            <span className="rounded-full bg-white px-2.5 py-0.5 text-[11px] font-medium text-slate-500 shadow-sm">
                              {source.source_type}
                            </span>
                            {source.year ? <span className="text-xs text-slate-400">{source.year}</span> : null}
                          </div>
                          <p className="mt-2 text-sm leading-6 text-slate-500">{source.summary}</p>
                          <p className="mt-1 text-sm leading-6 text-slate-700">{source.why_it_matters}</p>
                        </div>
                      </div>
                      <div className="mt-3 flex flex-wrap gap-2">
                        {source.tags.map((tag) => (
                          <span key={tag} className="rounded-full border border-emerald-100 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
                            {tag}
                          </span>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </GlassCard>

            <GlassCard className="border-slate-200/80 bg-white/90">
              <div className="space-y-5">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">知识库问答</h2>
                  <p className="mt-1 text-sm leading-6 text-slate-500">优先回答概念，再给出可追溯的资料入口。</p>
                </div>

                <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 shadow-sm">
                    <Search className="h-4 w-4 text-slate-400" />
                    <input
                      value={query}
                      onChange={(event) => setQuery(event.target.value)}
                      onKeyDown={(event) => {
                        if (event.key === 'Enter') {
                          handleSearch()
                        }
                      }}
                      className="w-full bg-transparent text-sm text-slate-800 outline-none placeholder:text-slate-400"
                      placeholder="输入问题，例如：模仿学习和 VLA 有什么区别？"
                    />
                    <Button size="sm" onClick={handleSearch} className="gap-2">
                      查询
                      <ArrowRight className="h-4 w-4" />
                    </Button>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {overview.highlight_questions.map((question) => (
                      <button
                        key={question}
                        type="button"
                        onClick={() => {
                          setQuery(question)
                          searchMutation.mutate(question)
                        }}
                        className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:border-cyan-200 hover:text-cyan-700"
                      >
                        {question}
                      </button>
                    ))}
                  </div>

                  {searchMutation.isPending && (
                    <div className="flex items-center gap-2 rounded-xl border border-cyan-100 bg-cyan-50 px-4 py-3 text-sm text-cyan-800">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      正在从领域知识库中检索相关概念和资料...
                    </div>
                  )}

                  {searchResult && (
                    <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-4">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-cyan-700">回答</p>
                        <p className="mt-2 whitespace-pre-line text-sm leading-7 text-slate-700">{searchResult.answer}</p>
                      </div>

                      {searchResult.matched_concepts.length > 0 && (
                        <div>
                          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">命中的概念</p>
                          <div className="mt-2 flex flex-wrap gap-2">
                            {searchResult.matched_concepts.map((concept) => (
                              <span key={concept.id} className="rounded-full border border-blue-100 bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700">
                                {concept.name}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {searchResult.matched_sources.length > 0 && (
                        <div>
                          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">建议优先看的资料</p>
                          <div className="mt-2 flex flex-wrap gap-2">
                            {searchResult.matched_sources.map((source) => (
                              <span key={source.id} className="rounded-full border border-emerald-100 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
                                {source.title}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {searchResult.matched_relations.length > 0 && (
                        <div>
                          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">相关关系</p>
                          <div className="mt-2 space-y-2">
                            {searchResult.matched_relations.map((relation) => {
                              const sourceConcept = overview.concepts.find((item) => item.id === relation.source_id)
                              const targetConcept = overview.concepts.find((item) => item.id === relation.target_id)
                              return (
                                <div key={`${relation.source_id}-${relation.predicate}-${relation.target_id}`} className="rounded-xl bg-slate-50 px-3 py-2 text-sm text-slate-600">
                                  {sourceConcept?.name ?? relation.source_id} {relation.predicate} {targetConcept?.name ?? relation.target_id}
                                </div>
                              )
                            })}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">
                  <div className="flex items-center gap-2 text-slate-900">
                    <ShieldCheck className="h-4 w-4 text-emerald-600" />
                    这个知识库的设计原则
                  </div>
                  <p className="mt-2 leading-7">
                    先用概念层回答“是什么”，再用资料层解释“为什么”，最后用关系层连接“它和谁相关”。
                    这样模型回答机械臂问题时，不会只记住几篇论文，而是能在整个方向的知识结构里定位答案。
                  </p>
                </div>
              </div>
            </GlassCard>
          </section>

          <section className="grid grid-cols-1 gap-5 xl:grid-cols-3">
            <GlassCard className="border-slate-200/80 bg-white/90 xl:col-span-2">
              <div className="space-y-4">
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <h2 className="text-xl font-bold text-slate-900">关键概念清单</h2>
                    <p className="mt-1 text-sm text-slate-500">这部分可以继续向老师展示为“知识本体”。</p>
                  </div>
                  <Target className="h-5 w-5 text-cyan-600" />
                </div>

                <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                  {overview.concepts.slice(0, 12).map((concept) => (
                    <div key={concept.id} className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-4">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <h3 className="text-sm font-semibold text-slate-900">{concept.name}</h3>
                          <p className="mt-2 text-sm leading-6 text-slate-500">{concept.summary}</p>
                        </div>
                        <div className="flex shrink-0 flex-col items-end gap-2">
                          <span className="rounded-full bg-white px-2.5 py-0.5 text-[11px] font-medium text-slate-500 shadow-sm">
                            {concept.category}
                          </span>
                          {isEditing && (
                            <div className="flex gap-1">
                              <button
                                type="button"
                                onClick={() => beginEditConcept(concept.id)}
                                className="rounded-md p-1 text-slate-400 hover:bg-white hover:text-cyan-700"
                                title="编辑概念"
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={() => deleteConceptMutation.mutate(concept.id)}
                                className="rounded-md p-1 text-slate-400 hover:bg-white hover:text-red-600"
                                title="删除概念"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          )}
                        </div>
                      </div>
                      <div className="mt-3 flex flex-wrap gap-2">
                        {concept.related.slice(0, 3).map((item) => (
                          <span key={item} className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] text-slate-500">
                            {item}
                          </span>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </GlassCard>

            <GlassCard className="border-slate-200/80 bg-white/90">
              <div className="space-y-4">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">展示重点</h2>
                  <p className="mt-1 text-sm text-slate-500">如果你要向老师汇报，这四句话最能讲清楚系统目标。</p>
                </div>
                <div className="space-y-3 text-sm leading-7 text-slate-600">
                  <div className="rounded-2xl bg-slate-50 px-4 py-3">1. 它不是只检索论文，而是先建立方向级概念骨架。</div>
                  <div className="rounded-2xl bg-slate-50 px-4 py-3">2. 概念、资料、关系三层分开，便于持续扩展和质检。</div>
                  <div className="rounded-2xl bg-slate-50 px-4 py-3">3. 回答问题时先命中概念，再回到来源与资料。</div>
                  <div className="rounded-2xl bg-slate-50 px-4 py-3">4. 后续可以继续补论文、课程、benchmark 和开源工具。</div>
                </div>
              </div>
            </GlassCard>
          </section>
        </>
      )}
    </div>
  )
}
