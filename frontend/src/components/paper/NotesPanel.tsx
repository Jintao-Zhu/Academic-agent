import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  StickyNote, MessageCircleQuestion, CheckSquare, Highlighter,
  Plus, Trash2, Check, X, Edit3,
} from 'lucide-react'
import { apiClient } from '@/api/client'
import type { AnnotationResponse, AnnotationType } from '@/types/api'

const TYPE_META: Record<AnnotationType, { label: string; icon: typeof StickyNote; color: string; bg: string }> = {
  note:      { label: '笔记', icon: StickyNote, color: 'text-blue-600', bg: 'bg-blue-50' },
  highlight: { label: '高亮', icon: Highlighter, color: 'text-yellow-600', bg: 'bg-yellow-50' },
  question:  { label: '问题', icon: MessageCircleQuestion, color: 'text-orange-600', bg: 'bg-orange-50' },
  todo:      { label: '待办', icon: CheckSquare, color: 'text-green-600', bg: 'bg-green-50' },
}

const COLORS = [
  { value: 'yellow', bg: 'bg-yellow-200', ring: 'ring-yellow-400' },
  { value: 'green', bg: 'bg-green-200', ring: 'ring-green-400' },
  { value: 'blue', bg: 'bg-blue-200', ring: 'ring-blue-400' },
  { value: 'pink', bg: 'bg-pink-200', ring: 'ring-pink-400' },
]

const COLOR_BG: Record<string, string> = {
  yellow: 'border-l-yellow-400 bg-yellow-50/50',
  green:  'border-l-green-400 bg-green-50/50',
  blue:   'border-l-blue-400 bg-blue-50/50',
  pink:   'border-l-pink-400 bg-pink-50/50',
}

interface Props {
  paperId: number
}

export default function NotesPanel({ paperId }: Props) {
  const queryClient = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [editContent, setEditContent] = useState('')
  const [filterType, setFilterType] = useState<AnnotationType | 'all'>('all')

  // Form state
  const [formType, setFormType] = useState<AnnotationType>('note')
  const [formContent, setFormContent] = useState('')
  const [formSelectedText, setFormSelectedText] = useState('')
  const [formPage, setFormPage] = useState('')
  const [formColor, setFormColor] = useState('yellow')

  const { data: annotations = [], isLoading } = useQuery({
    queryKey: ['annotations', paperId],
    queryFn: () => apiClient.getAnnotations(paperId),
  })

  const createMut = useMutation({
    mutationFn: () =>
      apiClient.createAnnotation(paperId, {
        ann_type: formType,
        content: formContent,
        selected_text: formSelectedText || undefined,
        page_number: formPage ? parseInt(formPage) : undefined,
        color: formColor,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['annotations', paperId] })
      setShowForm(false)
      setFormContent('')
      setFormSelectedText('')
      setFormPage('')
    },
  })

  const deleteMut = useMutation({
    mutationFn: (id: number) => apiClient.deleteAnnotation(paperId, id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['annotations', paperId] }),
  })

  const updateMut = useMutation({
    mutationFn: ({ id, content }: { id: number; content: string }) =>
      apiClient.updateAnnotation(paperId, id, { content }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['annotations', paperId] })
      setEditingId(null)
    },
  })

  const toggleResolved = useMutation({
    mutationFn: (ann: AnnotationResponse) =>
      apiClient.updateAnnotation(paperId, ann.id, { is_resolved: ann.is_resolved ? 0 : 1 }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['annotations', paperId] }),
  })

  const filtered = filterType === 'all' ? annotations : annotations.filter(a => a.ann_type === filterType)

  const counts: Record<string, number> = { all: annotations.length }
  for (const a of annotations) {
    counts[a.ann_type] = (counts[a.ann_type] || 0) + 1
  }

  return (
    <div className="space-y-4">
      {/* 工具栏 */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1">
          {(['all', 'note', 'highlight', 'question', 'todo'] as const).map(t => (
            <button
              key={t}
              onClick={() => setFilterType(t)}
              className={`px-2.5 py-1 text-xs rounded-full transition-colors ${
                filterType === t
                  ? 'bg-primary text-white'
                  : 'text-gray-500 hover:bg-gray-100'
              }`}
            >
              {t === 'all' ? '全部' : TYPE_META[t].label}
              {(counts[t] || 0) > 0 && (
                <span className="ml-1 opacity-70">({counts[t]})</span>
              )}
            </button>
          ))}
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg bg-primary text-white hover:bg-primary/90 transition-colors"
        >
          <Plus className="w-3.5 h-3.5" /> 新建
        </button>
      </div>

      {/* 新建表单 */}
      {showForm && (
        <div className="p-4 rounded-xl border border-gray-200 bg-white shadow-sm space-y-3">
          {/* 类型选择 */}
          <div className="flex gap-2">
            {(Object.entries(TYPE_META) as [AnnotationType, typeof TYPE_META['note']][]).map(([key, meta]) => (
              <button
                key={key}
                onClick={() => setFormType(key)}
                className={`flex items-center gap-1 px-3 py-1.5 text-xs rounded-lg border transition-colors ${
                  formType === key
                    ? `${meta.bg} ${meta.color} border-current`
                    : 'border-gray-200 text-gray-500 hover:bg-gray-50'
                }`}
              >
                <meta.icon className="w-3.5 h-3.5" /> {meta.label}
              </button>
            ))}
          </div>

          {/* 高亮原文 */}
          {formType === 'highlight' && (
            <textarea
              value={formSelectedText}
              onChange={e => setFormSelectedText(e.target.value)}
              placeholder="粘贴要高亮的原文片段..."
              className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg resize-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
              rows={2}
            />
          )}

          {/* 内容 */}
          <textarea
            value={formContent}
            onChange={e => setFormContent(e.target.value)}
            placeholder={formType === 'highlight' ? '添加批注（可选）...' : '输入内容...'}
            className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg resize-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
            rows={3}
          />

          {/* 页码和颜色 */}
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <span className="text-xs text-gray-500">页码：</span>
              <input
                type="number"
                value={formPage}
                onChange={e => setFormPage(e.target.value)}
                placeholder="可选"
                className="w-16 px-2 py-1 text-xs border border-gray-200 rounded-md"
                min={1}
              />
            </div>

            <div className="flex items-center gap-2">
              <span className="text-xs text-gray-500">颜色：</span>
              {COLORS.map(c => (
                <button
                  key={c.value}
                  onClick={() => setFormColor(c.value)}
                  className={`w-5 h-5 rounded-full ${c.bg} ${formColor === c.value ? `ring-2 ${c.ring}` : ''}`}
                />
              ))}
            </div>
          </div>

          {/* 提交 */}
          <div className="flex justify-end gap-2">
            <button
              onClick={() => setShowForm(false)}
              className="px-3 py-1.5 text-xs text-gray-500 hover:bg-gray-100 rounded-lg"
            >
              取消
            </button>
            <button
              onClick={() => createMut.mutate()}
              disabled={!formContent.trim() || createMut.isPending}
              className="px-4 py-1.5 text-xs font-medium bg-primary text-white rounded-lg hover:bg-primary/90 disabled:opacity-50"
            >
              {createMut.isPending ? '保存中...' : '保存'}
            </button>
          </div>
        </div>
      )}

      {/* 标注列表 */}
      {isLoading ? (
        <div className="text-center py-8 text-gray-400 text-sm">加载中...</div>
      ) : filtered.length === 0 ? (
        <div className="text-center py-12 text-gray-400">
          <StickyNote className="w-8 h-8 mx-auto mb-2 opacity-30" />
          <p className="text-sm">暂无标注</p>
          <p className="text-xs mt-1">点击「新建」开始添加笔记、高亮或问题</p>
        </div>
      ) : (
        <div className="space-y-2">
          {filtered.map(ann => {
            const meta = TYPE_META[ann.ann_type as AnnotationType] || TYPE_META.note
            const Icon = meta.icon
            const isEditing = editingId === ann.id
            const colorClass = COLOR_BG[ann.color || 'yellow'] || COLOR_BG.yellow

            return (
              <div
                key={ann.id}
                className={`p-3 rounded-lg border-l-4 border border-gray-100 ${colorClass} group transition-all`}
              >
                {/* Header */}
                <div className="flex items-center justify-between mb-1.5">
                  <div className="flex items-center gap-2">
                    <Icon className={`w-3.5 h-3.5 ${meta.color}`} />
                    <span className={`text-xs font-medium ${meta.color}`}>{meta.label}</span>
                    {ann.page_number && (
                      <span className="text-xs text-gray-400">p.{ann.page_number}</span>
                    )}
                    {(ann.ann_type === 'todo' || ann.ann_type === 'question') && (
                      <button
                        onClick={() => toggleResolved.mutate(ann)}
                        className={`text-xs px-1.5 py-0.5 rounded ${
                          ann.is_resolved
                            ? 'bg-green-100 text-green-700'
                            : 'bg-gray-100 text-gray-500 hover:bg-gray-200'
                        }`}
                      >
                        {ann.is_resolved ? '✓ 已解决' : '未解决'}
                      </button>
                    )}
                  </div>

                  <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                    <button
                      onClick={() => {
                        setEditingId(ann.id)
                        setEditContent(ann.content)
                      }}
                      className="p-1 text-gray-400 hover:text-primary rounded"
                    >
                      <Edit3 className="w-3 h-3" />
                    </button>
                    <button
                      onClick={() => deleteMut.mutate(ann.id)}
                      className="p-1 text-gray-400 hover:text-red-500 rounded"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                </div>

                {/* 高亮原文 */}
                {ann.selected_text && (
                  <div className="mb-2 px-2 py-1.5 bg-white/60 rounded border border-gray-200 text-xs text-gray-600 italic">
                    "{ann.selected_text}"
                  </div>
                )}

                {/* 内容 */}
                {isEditing ? (
                  <div className="space-y-2">
                    <textarea
                      value={editContent}
                      onChange={e => setEditContent(e.target.value)}
                      className="w-full px-2 py-1.5 text-sm border border-gray-200 rounded-md resize-none focus:ring-2 focus:ring-primary/20"
                      rows={3}
                    />
                    <div className="flex gap-1">
                      <button
                        onClick={() => updateMut.mutate({ id: ann.id, content: editContent })}
                        className="p-1 text-green-600 hover:bg-green-50 rounded"
                      >
                        <Check className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => setEditingId(null)}
                        className="p-1 text-gray-400 hover:bg-gray-100 rounded"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ) : (
                  <p className={`text-sm text-gray-700 whitespace-pre-wrap ${ann.is_resolved ? 'line-through opacity-60' : ''}`}>
                    {ann.content}
                  </p>
                )}

                {/* 时间 */}
                <div className="mt-1.5 text-xs text-gray-400">
                  {new Date(ann.created_at).toLocaleString('zh-CN')}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
