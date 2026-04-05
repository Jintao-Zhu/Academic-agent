import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Languages, X, ArrowRight, Copy, Check, Loader2 } from 'lucide-react'
import { apiClient } from '@/api/client'

const LANGUAGES = [
  { code: 'zh', label: '中文' },
  { code: 'en', label: 'English' },
  { code: 'ja', label: '日本語' },
  { code: 'ko', label: '한국어' },
  { code: 'de', label: 'Deutsch' },
  { code: 'fr', label: 'Français' },
] as const

interface Props {
  open: boolean
  onClose: () => void
  initialText?: string
}

export default function TranslationPanel({ open, onClose, initialText = '' }: Props) {
  const [inputText, setInputText] = useState(initialText)
  const [targetLang, setTargetLang] = useState('zh')
  const [translated, setTranslated] = useState('')
  const [copied, setCopied] = useState(false)

  const translateMut = useMutation({
    mutationFn: () =>
      apiClient.translate({
        text: inputText,
        target_lang: targetLang,
      }),
    onSuccess: (data) => {
      setTranslated(data.translated)
    },
  })

  const handleCopy = () => {
    navigator.clipboard.writeText(translated)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 backdrop-blur-sm">
      <div className="w-full max-w-2xl mx-4 bg-white rounded-2xl shadow-2xl border border-gray-200 overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3 border-b border-gray-100 bg-gray-50/50">
          <div className="flex items-center gap-2">
            <Languages className="w-4.5 h-4.5 text-primary" />
            <h3 className="font-semibold text-gray-900 text-sm">智能翻译</h3>
          </div>
          <button onClick={onClose} className="p-1.5 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-4">
          {/* 目标语言选择 */}
          <div className="flex items-center gap-2">
            <span className="text-xs text-gray-500">目标语言：</span>
            <div className="flex gap-1">
              {LANGUAGES.map(lang => (
                <button
                  key={lang.code}
                  onClick={() => setTargetLang(lang.code)}
                  className={`px-2.5 py-1 text-xs rounded-full transition-colors ${
                    targetLang === lang.code
                      ? 'bg-primary text-white'
                      : 'text-gray-500 hover:bg-gray-100 border border-gray-200'
                  }`}
                >
                  {lang.label}
                </button>
              ))}
            </div>
          </div>

          {/* 输入区域 */}
          <div>
            <label className="text-xs text-gray-500 mb-1 block">原文</label>
            <textarea
              value={inputText}
              onChange={e => setInputText(e.target.value)}
              placeholder="粘贴要翻译的文本..."
              className="w-full px-3 py-2.5 text-sm border border-gray-200 rounded-xl resize-none focus:ring-2 focus:ring-primary/20 focus:border-primary bg-gray-50/50"
              rows={5}
            />
          </div>

          {/* 翻译按钮 */}
          <div className="flex justify-center">
            <button
              onClick={() => translateMut.mutate()}
              disabled={!inputText.trim() || translateMut.isPending}
              className="flex items-center gap-2 px-6 py-2 text-sm font-medium bg-primary text-white rounded-xl hover:bg-primary/90 disabled:opacity-50 transition-all shadow-sm"
            >
              {translateMut.isPending ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" /> 翻译中...
                </>
              ) : (
                <>
                  翻译 <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          </div>

          {/* 结果区域 */}
          {(translated || translateMut.isError) && (
            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="text-xs text-gray-500">译文</label>
                {translated && (
                  <button
                    onClick={handleCopy}
                    className="flex items-center gap-1 px-2 py-0.5 text-xs text-gray-500 hover:text-primary rounded"
                  >
                    {copied ? <Check className="w-3 h-3 text-green-500" /> : <Copy className="w-3 h-3" />}
                    {copied ? '已复制' : '复制'}
                  </button>
                )}
              </div>
              {translateMut.isError ? (
                <div className="px-3 py-2.5 text-sm bg-red-50 text-red-600 border border-red-200 rounded-xl">
                  翻译失败：{(translateMut.error as Error)?.message || '未知错误'}
                </div>
              ) : (
                <div className="px-3 py-2.5 text-sm bg-green-50/50 border border-green-200 rounded-xl text-gray-800 whitespace-pre-wrap leading-relaxed">
                  {translated}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
