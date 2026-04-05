import { FileText, Image, Table2 } from 'lucide-react'
import { EvidenceBlock } from '@/components/paper/EvidenceBlock'

interface Source {
  id: number
  paperTitle: string
  quote: string
  page: number
  node_id: string
  source_type: 'text' | 'figure' | 'table'
  caption: string | null
}

const SOURCE_BADGE = {
  text: { icon: FileText, label: '文本', className: 'bg-gray-100 text-gray-600' },
  figure: { icon: Image, label: '图片', className: 'bg-blue-50 text-blue-600' },
  table: { icon: Table2, label: '表格', className: 'bg-emerald-50 text-emerald-600' },
} as const

interface RagMessageProps {
  content: string
  sources: Source[]
}

export function RagMessage({ content, sources }: RagMessageProps) {
  const renderContentWithCitations = (text: string) => {
    const parts = text.split(/(\[\d+\])/g)
    return parts.map((part, index) => {
      if (/^\[\d+\]$/.test(part)) {
        return (
          <sup key={index} className="text-primary font-bold cursor-pointer hover:underline mx-0.5">
            {part}
          </sup>
        )
      }
      return <span key={index}>{part}</span>
    })
  }

  return (
    <div className="flex flex-col gap-4">
      {/* AI 回答正文 */}
      <div className="bg-white rounded-2xl rounded-tl-sm p-5 border border-gray-100 shadow-sm text-gray-800 leading-relaxed">
        {renderContentWithCitations(content)}
      </div>

      {/* 来源列表 */}
      {sources && sources.length > 0 && (
        <div className="pl-4 border-l-2 border-gray-200 space-y-3 mt-2">
          <p className="text-xs font-bold tracking-wider text-gray-500 uppercase">Sources & Evidence</p>
          <div className="flex flex-col gap-3">
            {sources.map((source) => {
              const badge = SOURCE_BADGE[source.source_type] || SOURCE_BADGE.text
              const BadgeIcon = badge.icon
              return (
                <div key={source.id} className="flex gap-2 items-start">
                  <span className="text-xs font-bold text-primary mt-1.5 min-w-[1.5rem]">[{source.id}]</span>
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-1">
                      <span className={`inline-flex items-center gap-1 text-[10px] font-bold px-1.5 py-0.5 rounded ${badge.className}`}>
                        <BadgeIcon className="w-2.5 h-2.5" />
                        {badge.label}
                      </span>
                    </div>
                    {source.caption && source.source_type !== 'text' && (
                      <p className="text-xs font-medium text-gray-700 mb-1 pl-1">{source.caption}</p>
                    )}
                    <EvidenceBlock
                      paperTitle={source.paperTitle}
                      quote={source.quote}
                      page={source.page}
                      nodeId={source.node_id}
                    />
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
