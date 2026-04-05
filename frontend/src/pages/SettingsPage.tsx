import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Settings, Key, Globe, Cpu, CheckCircle2, XCircle, Loader2, Save, Zap, Eye, EyeOff } from 'lucide-react'
import { apiClient } from '@/api/client'
import type { LLMProvider, LLMSettingsRequest } from '@/types/api'

// 预设服务商
const PRESETS: Record<string, Partial<LLMSettingsRequest> & { label: string; desc: string }> = {
  qwen: {
    label: '通义千问 (阿里云)',
    desc: '推荐：qwen-plus / qwen-turbo / qwen-max',
    provider: 'qwen',
    base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    model: 'qwen-plus',
  },
  openai: {
    label: 'OpenAI',
    desc: '支持 GPT-4o / GPT-4o-mini / GPT-3.5-turbo',
    provider: 'openai',
    base_url: '',
    model: 'gpt-4o-mini',
  },
  custom: {
    label: '自定义兼容接口',
    desc: '任何 OpenAI 兼容的端点（如 DeepSeek、本地 Ollama 等）',
    provider: 'custom',
    base_url: '',
    model: '',
  },
  mock: {
    label: 'Mock 模式（测试）',
    desc: '不调用真实模型，返回占位文本，用于开发调试',
    provider: 'mock',
    base_url: '',
    model: '',
  },
}

export default function SettingsPage() {
  const queryClient = useQueryClient()

  const { data: saved, isLoading } = useQuery({
    queryKey: ['llm-settings'],
    queryFn: () => apiClient.getLLMSettings(),
  })

  const [form, setForm] = useState<LLMSettingsRequest>({
    provider: 'mock',
    api_key: '',
    base_url: '',
    model: '',
    vision_model: '',
    timeout: 30,
  })
  const [showKey, setShowKey] = useState(false)
  const [initialized, setInitialized] = useState(false)

  // 数据加载后初始化表单（只初始化一次）
  if (saved && !initialized) {
    setInitialized(true)
    setForm({
      provider: (saved.provider as LLMProvider) || 'mock',
      api_key: '',            // key 不回填，显示脱敏值
      base_url: saved.base_url,
      model: saved.model,
      vision_model: saved.vision_model || '',
      timeout: saved.timeout,
    })
  }

  const saveMutation = useMutation({
    mutationFn: (data: LLMSettingsRequest) => apiClient.saveLLMSettings(data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['llm-settings'] }),
  })

  const testMutation = useMutation({
    mutationFn: () => apiClient.testLLMConnection(),
  })

  const applyPreset = (key: string) => {
    const p = PRESETS[key]
    setForm(prev => ({
      ...prev,
      provider: (p.provider ?? 'mock') as LLMProvider,
      base_url: p.base_url ?? '',
      model: p.model ?? '',
      api_key: '',
    }))
  }

  const handleSave = () => {
    saveMutation.mutate(form)
  }

  const handleTest = async () => {
    // 先保存，再测试
    await saveMutation.mutateAsync(form)
    testMutation.mutate()
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-60">
        <Loader2 className="w-6 h-6 animate-spin text-primary" />
      </div>
    )
  }

  return (
    <div className="max-w-2xl mx-auto space-y-8">
      {/* 页面标题 */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-primary/10 text-primary flex items-center justify-center">
          <Settings className="w-5 h-5" />
        </div>
        <div>
          <h1 className="text-xl font-bold text-gray-900">模型设置</h1>
          <p className="text-sm text-gray-500">配置用于四维抽取、Gap 分析和 RAG 问答的 AI 模型</p>
        </div>
      </div>

      {/* 当前状态 */}
      {saved && (
        <div className={`flex items-center gap-3 px-4 py-3 rounded-lg border text-sm ${
          saved.is_configured
            ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
            : 'bg-amber-50 border-amber-200 text-amber-700'
        }`}>
          {saved.is_configured
            ? <CheckCircle2 className="w-4 h-4 shrink-0" />
            : <Zap className="w-4 h-4 shrink-0" />
          }
          <span>
            {saved.is_configured
              ? `当前模式：${saved.provider} · 模型：${saved.model}${saved.api_key_masked ? ` · Key: ${saved.api_key_masked}` : ''}`
              : 'Mock 模式 — AI 功能未启用，返回占位文本。请配置真实 API Key 后保存。'
            }
          </span>
        </div>
      )}

      {/* 服务商预设 */}
      <div>
        <p className="text-sm font-semibold text-gray-700 mb-3">选择服务商</p>
        <div className="grid grid-cols-2 gap-3">
          {Object.entries(PRESETS).map(([key, p]) => (
            <button
              key={key}
              onClick={() => applyPreset(key)}
              className={`text-left p-4 rounded-lg border transition-all ${
                form.provider === p.provider
                  ? 'border-primary bg-primary/5 shadow-sm'
                  : 'border-gray-200 hover:border-gray-300 bg-white'
              }`}
            >
              <p className="font-medium text-sm text-gray-900">{p.label}</p>
              <p className="text-xs text-gray-500 mt-0.5">{p.desc}</p>
            </button>
          ))}
        </div>
      </div>

      {/* 表单区 */}
      <div className="space-y-4 bg-white rounded-xl border border-gray-200 p-6">
        {/* API Key */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">
            <Key className="w-3.5 h-3.5 inline mr-1" />API Key
          </label>
          <div className="relative">
            <input
              type={showKey ? 'text' : 'password'}
              value={form.api_key}
              onChange={e => setForm(f => ({ ...f, api_key: e.target.value }))}
              placeholder={saved?.api_key_masked ? `已保存（${saved.api_key_masked}），不填则保留原值` : 'sk-...'}
              className="w-full bg-gray-50 border border-gray-200 rounded-lg px-4 pr-10 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary/30"
            />
            <button
              type="button"
              onClick={() => setShowKey(v => !v)}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
            >
              {showKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
          </div>
          {form.provider === 'mock' && (
            <p className="text-xs text-gray-400 mt-1">Mock 模式无需填写</p>
          )}
        </div>

        {/* Base URL */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">
            <Globe className="w-3.5 h-3.5 inline mr-1" />Base URL
            <span className="text-gray-400 font-normal ml-1">（openai 官方可留空）</span>
          </label>
          <input
            type="text"
            value={form.base_url}
            onChange={e => setForm(f => ({ ...f, base_url: e.target.value }))}
            placeholder="https://dashscope.aliyuncs.com/compatible-mode/v1"
            className="w-full bg-gray-50 border border-gray-200 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary/30"
          />
        </div>

        {/* 模型名 */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">
            <Cpu className="w-3.5 h-3.5 inline mr-1" />模型名称
          </label>
          <input
            type="text"
            value={form.model}
            onChange={e => setForm(f => ({ ...f, model: e.target.value }))}
            placeholder={form.provider === 'qwen' ? 'qwen-plus' : form.provider === 'openai' ? 'gpt-4o-mini' : ''}
            className="w-full bg-gray-50 border border-gray-200 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary/30"
            disabled={form.provider === 'mock'}
          />
        </div>

        {/* Vision 模型 */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">
            <Eye className="w-3.5 h-3.5 inline mr-1" />Vision 模型名称
            <span className="text-gray-400 font-normal ml-1">（留空不启用图像理解）</span>
          </label>
          <input
            type="text"
            value={form.vision_model}
            onChange={e => setForm(f => ({ ...f, vision_model: e.target.value }))}
            placeholder={form.provider === 'qwen' ? 'qwen-vl-plus' : form.provider === 'openai' ? 'gpt-4o' : ''}
            className="w-full bg-gray-50 border border-gray-200 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary/30"
            disabled={form.provider === 'mock'}
          />
        </div>

        {/* 超时 */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">
            超时时间（秒）
          </label>
          <input
            type="number"
            min={5}
            max={300}
            value={form.timeout}
            onChange={e => setForm(f => ({ ...f, timeout: Number(e.target.value) }))}
            className="w-32 bg-gray-50 border border-gray-200 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary/30"
          />
        </div>
      </div>

      {/* 测试结果 */}
      {testMutation.data && (
        <div className={`flex items-start gap-3 px-4 py-3 rounded-lg border text-sm ${
          testMutation.data.success
            ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
            : 'bg-red-50 border-red-200 text-red-700'
        }`}>
          {testMutation.data.success
            ? <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0" />
            : <XCircle className="w-4 h-4 mt-0.5 shrink-0" />
          }
          <span>{testMutation.data.message}</span>
        </div>
      )}

      {/* 按钮区 */}
      <div className="flex gap-3">
        <button
          onClick={handleSave}
          disabled={saveMutation.isPending}
          className="flex items-center gap-2 px-5 py-2.5 bg-primary text-white rounded-lg hover:bg-primary/90 disabled:opacity-50 transition-all font-medium text-sm"
        >
          {saveMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
          保存
        </button>
        <button
          onClick={handleTest}
          disabled={testMutation.isPending || saveMutation.isPending || form.provider === 'mock'}
          className="flex items-center gap-2 px-5 py-2.5 border border-gray-200 text-gray-700 rounded-lg hover:bg-gray-50 disabled:opacity-40 transition-all font-medium text-sm"
        >
          {testMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
          保存并测试连接
        </button>
        {saveMutation.isSuccess && !testMutation.isPending && (
          <span className="flex items-center gap-1 text-sm text-emerald-600">
            <CheckCircle2 className="w-4 h-4" />已保存
          </span>
        )}
      </div>
    </div>
  )
}
