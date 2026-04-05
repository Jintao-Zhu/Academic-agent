import { Quote, ExternalLink, ShieldCheck } from 'lucide-react'

interface EvidenceProps {
  quote: string
  page?: number | string
  nodeId?: string
  paperTitle?: string
  onClick?: () => void
}

export function EvidenceBlock({ quote, page, nodeId, paperTitle, onClick }: EvidenceProps) {
  const compactNodeId = nodeId ? String(nodeId).split('_').pop() : undefined

  return (
    <div className="relative mt-3 rounded-xl bg-gray-50/80 p-4 border border-gray-200/60 group transition-all hover:border-primary/30 hover:shadow-md">
      {/* 左侧引用装饰线 */}
      <div className="absolute left-0 top-4 bottom-4 w-1 bg-primary/40 rounded-r-md" />

      <div className="pl-3">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-emerald-100 text-emerald-700 border border-emerald-200">
              <ShieldCheck className="w-3 h-3" /> 100% 原文溯源
            </span>

            {paperTitle && (
              <span className="text-xs font-medium text-gray-500 truncate max-w-[150px]" title={paperTitle}>
                {paperTitle}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 text-xs text-gray-400 font-mono">
            {page && <span>Pg.{page}</span>}
            {compactNodeId && <span>#{compactNodeId}</span>}
          </div>
        </div>

        {/* 原文 Quote */}
        <div className="relative">
          <Quote className="absolute -left-2 -top-1 w-5 h-5 text-gray-300 opacity-60 rotate-180" />
          <p className="text-sm text-gray-700 italic leading-relaxed pl-5 relative z-10 selection:bg-primary/20">
            "{quote}"
          </p>
        </div>

        {/* 跳转按钮 */}
        {onClick && (
          <button
            onClick={onClick}
            className="mt-4 flex items-center gap-1.5 text-xs text-primary bg-primary/5 hover:bg-primary/10 px-3 py-1.5 rounded-lg font-medium opacity-0 group-hover:opacity-100 transition-all duration-300 translate-y-2 group-hover:translate-y-0"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            在 PDF 原件中高亮定位
          </button>
        )}
      </div>
    </div>
  )
}
