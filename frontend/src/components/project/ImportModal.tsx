import { useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { X, FileUp, Link as LinkIcon, Hash, Search, Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { GlassCard } from '@/components/ui/GlassCard'

interface ImportModalProps {
  isOpen: boolean
  onClose: () => void
  onImport: (type: 'file' | 'arxiv' | 'doi', payload: File | string) => Promise<void>
}

export function ImportModal({ isOpen, onClose, onImport }: ImportModalProps) {
  const [activeTab, setActiveTab] = useState<'file' | 'arxiv' | 'doi'>('file')
  const [inputValue, setInputValue] = useState('')
  const [selectedFileName, setSelectedFileName] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const handleFileChange = async (file?: File) => {
    if (!file) return
    setSelectedFileName(file.name)
    setIsSubmitting(true)
    try {
      await onImport('file', file)
      onClose()
    } finally {
      setIsSubmitting(false)
      setSelectedFileName('')
    }
  }

  const handleSubmit = async () => {
    if (!inputValue.trim()) return
    setIsSubmitting(true)
    try {
      await onImport(activeTab, inputValue.trim())
      onClose()
    } finally {
      setIsSubmitting(false)
      setInputValue('')
    }
  }

  if (!isOpen) return null

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center px-4 bg-black/40 backdrop-blur-sm">
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 20 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 20 }}
          className="relative w-full max-w-lg"
        >
          <GlassCard className="p-6 bg-white/80">
            <button
              onClick={onClose}
              className="absolute top-4 right-4 p-2 text-gray-500 hover:text-gray-900 transition-colors"
              aria-label="关闭导入弹窗"
            >
              <X className="w-5 h-5" />
            </button>

            <h2 className="text-xl font-bold mb-6 text-gray-900">导入文献</h2>

            <div className="flex p-1 space-x-1 bg-gray-100/50 rounded-lg mb-6">
              {[
                { id: 'file', label: '本地 PDF', icon: FileUp },
                { id: 'arxiv', label: 'arXiv ID', icon: Hash },
                { id: 'doi', label: 'DOI 链接', icon: LinkIcon },
              ].map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => {
                    setActiveTab(tab.id as 'file' | 'arxiv' | 'doi')
                    setInputValue('')
                    setSelectedFileName('')
                  }}
                  className={`flex-1 flex items-center justify-center gap-2 py-2 text-sm font-medium rounded-md transition-all ${
                    activeTab === tab.id
                      ? 'bg-white shadow-sm text-primary'
                      : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  <tab.icon className="w-4 h-4" /> {tab.label}
                </button>
              ))}
            </div>

            <div className="min-h-[140px] flex flex-col justify-center">
              {activeTab === 'file' && (
                <div
                  className="border-2 border-dashed border-gray-300 rounded-xl p-8 text-center hover:border-primary/50 transition-colors cursor-pointer bg-white/50"
                  onClick={() => fileInputRef.current?.click()}
                >
                  <FileUp className="w-8 h-8 mx-auto text-gray-400 mb-3" />
                  <p className="text-sm text-gray-600">点击选择 PDF 文件进行导入</p>
                  {selectedFileName && (
                    <p className="text-xs mt-2 text-primary truncate">{selectedFileName}</p>
                  )}
                  <input
                    ref={fileInputRef}
                    type="file"
                    className="hidden"
                    accept=".pdf"
                    onChange={(e) => handleFileChange(e.target.files?.[0])}
                  />
                </div>
              )}

              {activeTab === 'arxiv' && (
                <div className="space-y-4">
                  <p className="text-sm text-gray-500">输入 arXiv 编号（例如：2303.08774），系统将自动拉取 PDF 与元数据。</p>
                  <div className="relative">
                    <Hash className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
                    <input
                      autoFocus
                      type="text"
                      placeholder="e.g., 2303.08774"
                      value={inputValue}
                      onChange={(e) => setInputValue(e.target.value)}
                      className="w-full pl-10 pr-4 py-3 bg-white border border-gray-200 rounded-xl focus:ring-2 focus:ring-primary/50 outline-none"
                    />
                  </div>
                </div>
              )}

              {activeTab === 'doi' && (
                <div className="space-y-4">
                  <p className="text-sm text-gray-500">输入 DOI，系统将尝试通过 CrossRef/开放链接下载公开版本文献。</p>
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
                    <input
                      autoFocus
                      type="text"
                      placeholder="e.g., 10.1109/CVPR.2023.12345"
                      value={inputValue}
                      onChange={(e) => setInputValue(e.target.value)}
                      className="w-full pl-10 pr-4 py-3 bg-white border border-gray-200 rounded-xl focus:ring-2 focus:ring-primary/50 outline-none"
                    />
                  </div>
                </div>
              )}
            </div>

            {activeTab !== 'file' && (
              <div className="mt-6 flex justify-end">
                <Button onClick={handleSubmit} disabled={!inputValue.trim() || isSubmitting} className="w-full sm:w-auto gap-2">
                  {isSubmitting && <Loader2 className="w-5 h-5 animate-spin" />}
                  确认导入并解析
                </Button>
              </div>
            )}
          </GlassCard>
        </motion.div>
      </div>
    </AnimatePresence>
  )
}
