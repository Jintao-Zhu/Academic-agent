import { useMemo, useCallback, useState, useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import rehypeKatex from 'rehype-katex'
import rehypeRaw from 'rehype-raw'
import rehypeSanitize, { defaultSchema } from 'rehype-sanitize'
import { Languages, Loader2, Bold, Highlighter, StickyNote } from 'lucide-react'
import { apiClient } from '@/api/client'
import 'katex/dist/katex.min.css'

interface NativeReaderProps {
  markdown: string
  /** 点击段落回调：传递段落纯文本 */
  onParagraphClick?: (text: string) => void
  /** 是否启用逐段中译 */
  inlineTranslate?: boolean
  /** 逐段翻译目标语言 */
  targetLang?: string
  paperId?: number
  onAnnotationCreated?: () => void
  /** 外部触发的滚动定位请求 */
  scrollRequest?: {
    key: number
    page?: number
    nodeTitle?: string
  }
}

function normalizeText(input: string): string {
  return input
    .toLowerCase()
    .replace(/[\s\u00A0]+/g, ' ')
    .replace(/[^\p{L}\p{N}\s]/gu, '')
    .trim()
}

function extractText(node: ReactNode): string {
  if (typeof node === 'string' || typeof node === 'number') return String(node)
  if (!node) return ''
  if (Array.isArray(node)) return node.map(extractText).join('')
  if (typeof node === 'object' && 'props' in node) {
    return extractText((node as { props?: { children?: ReactNode } }).props?.children)
  }
  return ''
}

function InlineTranslatedParagraph({
  children,
  onParagraphClick,
  inlineTranslate,
  targetLang,
  className,
  ...rest
}: {
  children: ReactNode
  onParagraphClick?: (text: string) => void
  inlineTranslate: boolean
  targetLang: string
  className?: string
  [key: string]: unknown
}) {
  const [translated, setTranslated] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const paragraphText = useMemo(() => extractText(children).trim(), [children])
  const translatable = paragraphText.length >= 20 && /[A-Za-z]/.test(paragraphText)

  const handleParagraphClick = useCallback(
    (e: React.MouseEvent<HTMLParagraphElement>) => {
      if (onParagraphClick) {
        const text = (e.currentTarget.textContent || '').trim()
        if (text) onParagraphClick(text)
      }
    },
    [onParagraphClick],
  )

  const handleTranslate = useCallback(async () => {
    if (!translatable || loading || translated) return
    try {
      setLoading(true)
      setError('')
      const result = await apiClient.translate({
        text: paragraphText,
        target_lang: targetLang,
      })
      setTranslated(result.translated)
    } catch (err) {
      setError((err as Error)?.message || '翻译失败')
    } finally {
      setLoading(false)
    }
  }, [loading, paragraphText, targetLang, translated, translatable])

  return (
    <div className="my-4">
      <div className="flex items-start gap-2">
        <p
          {...rest}
          onClick={handleParagraphClick}
          className={className}
        >
          {children}
        </p>
        {inlineTranslate && translatable && (
          <button
            type="button"
            onClick={handleTranslate}
            disabled={loading || !!translated}
            className="mt-1 flex-shrink-0 rounded-md border border-gray-200 px-2 py-1 text-[11px] text-gray-600 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-60"
            title="将本段翻译为中文"
          >
            {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : '中译'}
          </button>
        )}
      </div>
      {translated && (
        <div className="mt-2 rounded-lg border border-emerald-200 bg-emerald-50/60 px-3 py-2 text-sm leading-6 text-emerald-900">
          <div className="mb-1 flex items-center gap-1 text-[11px] font-medium text-emerald-700">
            <Languages className="h-3.5 w-3.5" /> 中文译文
          </div>
          <div className="whitespace-pre-wrap">{translated}</div>
        </div>
      )}
      {error && (
        <div className="mt-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}
    </div>
  )
}

export default function NativeReader({
  markdown,
  onParagraphClick,
  inlineTranslate = false,
  targetLang = 'zh',
  paperId,
  onAnnotationCreated,
  scrollRequest,
}: NativeReaderProps) {
  const articleRef = useRef<HTMLElement | null>(null)
  const selectedRangeRef = useRef<Range | null>(null)
  const selectionBusyRef = useRef(false)
  const [selectionMenu, setSelectionMenu] = useState<{ visible: boolean; x: number; y: number; text: string }>({
    visible: false,
    x: 0,
    y: 0,
    text: '',
  })
  const [showNoteEditor, setShowNoteEditor] = useState(false)
  const [noteDraft, setNoteDraft] = useState('')
  const plugins = useMemo(() => [remarkGfm, remarkMath], [])
  const cleanedMarkdown = useMemo(
    () => markdown
      .replace(/\$\$([\s\S]+?)\$\$/g, (_, expr: string) => `\n$$\n${expr.trim()}\n$$\n`),
    [markdown],
  )

  const sanitizeSchema = useMemo(
    () => ({
      ...defaultSchema,
      tagNames: [...(defaultSchema.tagNames || []), 'span', 'sup', 'sub'],
      attributes: {
        ...defaultSchema.attributes,
        span: ['id'],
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

  useEffect(() => {
    if (!scrollRequest || !articleRef.current) return

    const root = articleRef.current
    let targetEl: HTMLElement | null = null

    // 1) 优先按页码锚点定位（marker 产物：<span id="page-x-y"></span>）
    if (scrollRequest.page) {
      const exact = root.querySelector(`#page-${scrollRequest.page}-0`) as HTMLElement | null
      const fuzzy = root.querySelector(`[id^="page-${scrollRequest.page}-"]`) as HTMLElement | null
      targetEl = exact || fuzzy
    }

    // 2) 兜底按节点标题模糊匹配 heading
    if (!targetEl && scrollRequest.nodeTitle) {
      const wanted = normalizeText(scrollRequest.nodeTitle)
      const headings = Array.from(root.querySelectorAll('h1, h2, h3, h4, h5, h6')) as HTMLElement[]
      targetEl =
        headings.find((h) => {
          const got = normalizeText(h.textContent || '')
          return got.includes(wanted) || wanted.includes(got)
        }) || null
    }

    if (targetEl) {
      targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' })
      targetEl.classList.add('ring-2', 'ring-primary/40', 'rounded')
      window.setTimeout(() => {
        targetEl?.classList.remove('ring-2', 'ring-primary/40', 'rounded')
      }, 1400)
    }
  }, [scrollRequest])

  useEffect(() => {
    const root = articleRef.current
    if (!root) return

    const updateSelectionMenu = () => {
      const sel = window.getSelection()
      if (!sel || sel.rangeCount === 0 || sel.isCollapsed) {
        if (selectionMenu.visible && selectedRangeRef.current) {
          return
        }
        setSelectionMenu((m) => ({ ...m, visible: false }))
        selectedRangeRef.current = null
        return
      }

      const range = sel.getRangeAt(0)
      const anchorNode = sel.anchorNode
      if (!anchorNode || !root.contains(anchorNode)) {
        setSelectionMenu((m) => ({ ...m, visible: false }))
        selectedRangeRef.current = null
        return
      }

      const text = sel.toString().trim()
      if (!text) {
        setSelectionMenu((m) => ({ ...m, visible: false }))
        selectedRangeRef.current = null
        return
      }

      const rect = range.getBoundingClientRect()
      selectedRangeRef.current = range.cloneRange()
      setSelectionMenu({
        visible: true,
        x: Math.max(8, rect.left + rect.width / 2),
        y: Math.max(8, rect.top - 10),
        text,
      })
    }

    root.addEventListener('mouseup', updateSelectionMenu)
    root.addEventListener('keyup', updateSelectionMenu)
    return () => {
      root.removeEventListener('mouseup', updateSelectionMenu)
      root.removeEventListener('keyup', updateSelectionMenu)
    }
  }, [selectionMenu.visible])

  const clearSelection = useCallback(() => {
    selectedRangeRef.current = null
    setSelectionMenu((m) => ({ ...m, visible: false }))
    setShowNoteEditor(false)
    setNoteDraft('')
    window.getSelection()?.removeAllRanges()
  }, [])

  const wrapSelectedRange = useCallback((tag: 'strong' | 'span', className?: string) => {
    const range = selectedRangeRef.current
    if (!range) return false
    const wrapper = document.createElement(tag)
    if (className) wrapper.className = className

    try {
      range.surroundContents(wrapper)
      return true
    } catch {
      try {
        const content = range.extractContents()
        wrapper.appendChild(content)
        range.insertNode(wrapper)
        return true
      } catch {
        return false
      }
    }
  }, [])

  const elementMatchesStyle = useCallback((el: HTMLElement, tag: 'strong' | 'span', className?: string) => {
    if (el.tagName.toLowerCase() !== tag) return false
    if (!className) return true
    const needed = className.split(' ').filter(Boolean)
    return needed.every((cls) => el.classList.contains(cls))
  }, [])

  const unwrapElement = useCallback((el: HTMLElement) => {
    const parent = el.parentNode
    if (!parent) return
    while (el.firstChild) {
      parent.insertBefore(el.firstChild, el)
    }
    parent.removeChild(el)
  }, [])

  const toggleSelectedRangeStyle = useCallback((tag: 'strong' | 'span', className?: string) => {
    const range = selectedRangeRef.current
    const root = articleRef.current
    if (!range || !root) return false

    const node = range.commonAncestorContainer
    const baseEl = node.nodeType === Node.TEXT_NODE
      ? (node.parentElement as HTMLElement | null)
      : (node as HTMLElement)

    if (!baseEl || !root.contains(baseEl)) {
      return wrapSelectedRange(tag, className)
    }

    const candidate = baseEl.closest(tag) as HTMLElement | null
    if (candidate && root.contains(candidate) && elementMatchesStyle(candidate, tag, className)) {
      unwrapElement(candidate)
      return true
    }

    return wrapSelectedRange(tag, className)
  }, [wrapSelectedRange, elementMatchesStyle, unwrapElement])

  const saveAnnotation = useCallback(async (annType: 'highlight' | 'note', content: string) => {
    if (!paperId || !selectionMenu.text) return
    await apiClient.createAnnotation(paperId, {
      ann_type: annType,
      content,
      selected_text: selectionMenu.text,
      color: annType === 'highlight' ? 'yellow' : undefined,
    })
    onAnnotationCreated?.()
  }, [paperId, selectionMenu.text, onAnnotationCreated])

  const applyBold = useCallback(() => {
    toggleSelectedRangeStyle('strong')
    clearSelection()
  }, [toggleSelectedRangeStyle, clearSelection])

  const applyHighlight = useCallback(async () => {
    if (selectionBusyRef.current) return
    selectionBusyRef.current = true
    const changed = toggleSelectedRangeStyle('span', 'bg-yellow-200 rounded px-0.5')
    try {
      if (changed) {
        await saveAnnotation('highlight', '文内高亮')
      }
    } catch {
      // Ignore persistence failure, keep local highlight effect.
    } finally {
      selectionBusyRef.current = false
      clearSelection()
    }
  }, [toggleSelectedRangeStyle, saveAnnotation, clearSelection])

  const addNote = useCallback(async () => {
    if (selectionBusyRef.current || !noteDraft.trim()) {
      clearSelection()
      return
    }
    selectionBusyRef.current = true
    wrapSelectedRange('span', 'bg-blue-100 rounded px-0.5')
    try {
      await saveAnnotation('note', noteDraft.trim())
    } catch {
      // Ignore persistence failure, keep local mark effect.
    } finally {
      selectionBusyRef.current = false
      clearSelection()
    }
  }, [wrapSelectedRange, saveAnnotation, clearSelection, noteDraft])

  const markdownBody = useMemo(
    () => (
      <ReactMarkdown
        remarkPlugins={plugins}
        rehypePlugins={rehypePlugins}
        components={{
          h2({ children, ...rest }) {
            return <h2 {...rest}>{children}</h2>
          },
          p({ children, ...rest }) {
            return (
              <InlineTranslatedParagraph
                {...(rest as Record<string, unknown>)}
                inlineTranslate={inlineTranslate}
                targetLang={targetLang}
                onParagraphClick={onParagraphClick}
                className="cursor-pointer rounded px-1.5 -mx-1.5 transition-colors hover:bg-primary/5"
              >
                {children}
              </InlineTranslatedParagraph>
            )
          },
          table({ children, ...rest }) {
            return (
              <div className="my-6 overflow-x-auto rounded-xl border border-gray-200 bg-white shadow-sm">
                <table {...rest} className="w-full border-collapse">
                  {children}
                </table>
              </div>
            )
          },
          img({ src, alt, ...rest }) {
            return (
              <img
                {...rest}
                src={src}
                alt={alt || ''}
                loading="lazy"
                className="rounded-lg shadow-md max-w-full h-auto mx-auto"
              />
            )
          },
        }}
      >
        {cleanedMarkdown}
      </ReactMarkdown>
    ),
    [plugins, rehypePlugins, inlineTranslate, targetLang, onParagraphClick, cleanedMarkdown],
  )

  return (
    <>
      {selectionMenu.visible && (
        <div
          className="fixed z-50 -translate-x-1/2 -translate-y-full rounded-lg border border-gray-200 bg-white px-1 py-1 shadow-lg"
          style={{ left: `${selectionMenu.x}px`, top: `${selectionMenu.y}px` }}
        >
          <div className="flex items-center gap-1">
            <button
              type="button"
              onMouseDown={(e) => {
                e.preventDefault()
                void applyBold()
              }}
              className="rounded px-2 py-1 text-xs text-gray-700 hover:bg-gray-100"
              title="加粗"
            >
              <Bold className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onMouseDown={(e) => {
                e.preventDefault()
                void applyHighlight()
              }}
              className="rounded px-2 py-1 text-xs text-gray-700 hover:bg-gray-100"
              title="高亮"
            >
              <Highlighter className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onMouseDown={(e) => {
                e.preventDefault()
                setShowNoteEditor(true)
              }}
              className="rounded px-2 py-1 text-xs text-gray-700 hover:bg-gray-100"
              title="写注释"
            >
              <StickyNote className="h-3.5 w-3.5" />
            </button>
          </div>
          {showNoteEditor && (
            <div className="mt-2 w-72 rounded-md border border-gray-200 bg-white p-2 shadow-sm">
              <textarea
                value={noteDraft}
                onChange={(e) => setNoteDraft(e.target.value)}
                placeholder="写下这段文字的注释..."
                className="w-full resize-none rounded border border-gray-200 px-2 py-1.5 text-xs leading-5 text-gray-700 focus:border-primary focus:outline-none"
                rows={3}
              />
              <div className="mt-2 flex justify-end gap-2">
                <button
                  type="button"
                  onMouseDown={(e) => e.preventDefault()}
                  onClick={() => {
                    setShowNoteEditor(false)
                    setNoteDraft('')
                  }}
                  className="rounded px-2 py-1 text-xs text-gray-500 hover:bg-gray-100"
                >
                  取消
                </button>
                <button
                  type="button"
                  onMouseDown={(e) => {
                    e.preventDefault()
                    void addNote()
                  }}
                  className="rounded bg-primary px-2 py-1 text-xs text-white hover:bg-primary/90"
                >
                  保存注释
                </button>
              </div>
            </div>
          )}
        </div>
      )}
      <article
        ref={articleRef}
        className="prose prose-sm md:prose-base lg:prose-lg max-w-none text-[15px] leading-7 prose-headings:font-semibold prose-headings:tracking-tight prose-headings:text-gray-950 prose-h1:mb-6 prose-h1:text-3xl prose-h1:leading-tight prose-h2:mt-12 prose-h2:mb-4 prose-h2:border-b prose-h2:border-gray-200 prose-h2:pb-2 prose-h3:mt-8 prose-h3:mb-3 prose-p:my-4 prose-p:text-gray-700 prose-p:leading-7 prose-strong:text-gray-900 prose-a:text-primary prose-a:no-underline hover:prose-a:underline prose-ul:my-4 prose-ol:my-4 prose-li:my-1 prose-blockquote:border-l-primary/40 prose-blockquote:text-gray-600 prose-code:rounded prose-code:bg-gray-100 prose-code:px-1 prose-code:py-0.5 prose-pre:overflow-x-auto prose-img:rounded-xl prose-img:shadow-md prose-img:ring-1 prose-img:ring-black/5 prose-table:block prose-table:w-full prose-table:overflow-x-auto prose-table:text-sm prose-th:bg-gray-50 prose-th:px-3 prose-th:py-2 prose-td:px-3 prose-td:py-2"
      >
      {markdownBody}
      </article>
    </>
  )
}
