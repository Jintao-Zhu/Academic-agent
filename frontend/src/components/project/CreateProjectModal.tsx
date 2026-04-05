import { useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { X, BookOpen, BarChart2, Target, ArrowRight } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { GlassCard } from '@/components/ui/GlassCard'
import { ProjectScenario } from '@/types/api'

const SCENARIOS = [
  {
    id: 'review',
    title: '文献综述调研',
    desc: '侧重提取核心问题与方法架构',
    icon: BookOpen,
    color: 'text-blue-500',
    bg: 'bg-blue-50',
  },
  {
    id: 'benchmark',
    title: '实验性能对标',
    desc: '侧重对比数据集与评估指标 (Metrics)',
    icon: BarChart2,
    color: 'text-emerald-500',
    bg: 'bg-emerald-50',
  },
  {
    id: 'gap',
    title: '寻找研究空白',
    desc: '侧重分析现有方法的局限性与创新切入点',
    icon: Target,
    color: 'text-amber-500',
    bg: 'bg-amber-50',
  },
]

interface CreateProjectModalProps {
  isOpen: boolean
  onClose: () => void
  onCreate: (payload: { name: string; scenario: ProjectScenario }) => void | Promise<void>
}

export function CreateProjectModal({ isOpen, onClose, onCreate }: CreateProjectModalProps) {
  const [projectName, setProjectName] = useState('')
  const [selectedScenario, setSelectedScenario] = useState<ProjectScenario>(ProjectScenario.Review)

  if (!isOpen) return null

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center px-4 bg-black/40 backdrop-blur-sm">
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 0.95 }}
          className="w-full max-w-xl"
        >
          <GlassCard className="p-8 bg-white/90">
            <button onClick={onClose} className="absolute top-4 right-4 text-gray-400 hover:text-gray-900">
              <X className="w-5 h-5" />
            </button>

            <h2 className="text-2xl font-bold mb-2">新建研究项目</h2>
            <p className="text-gray-500 mb-8">告诉我你的核心诉求，AI Agent 将为你量身定制分析策略。</p>

            <div className="space-y-6">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">项目名称</label>
                <input
                  autoFocus
                  type="text"
                  value={projectName}
                  onChange={(e) => setProjectName(e.target.value)}
                  placeholder="e.g. 巡查-处置闭环系统的协同设计与实现"
                  className="w-full bg-white border border-gray-200 rounded-xl px-4 py-3 focus:ring-2 focus:ring-primary outline-none"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-3">本次研究的主要目的</label>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  {SCENARIOS.map((s) => (
                    <div
                      key={s.id}
                      onClick={() => setSelectedScenario(s.id as ProjectScenario)}
                      className={`cursor-pointer rounded-xl border-2 p-4 transition-all ${
                        selectedScenario === s.id
                          ? 'border-primary bg-primary/5'
                          : 'border-gray-100 hover:border-primary/30'
                      }`}
                    >
                      <div className={`w-8 h-8 rounded-lg ${s.bg} ${s.color} flex items-center justify-center mb-3`}>
                        <s.icon className="w-4 h-4" />
                      </div>
                      <h4 className="font-semibold text-sm mb-1">{s.title}</h4>
                      <p className="text-xs text-gray-500 leading-relaxed">{s.desc}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex justify-end pt-4">
                <Button
                  onClick={() => onCreate({ name: projectName.trim(), scenario: selectedScenario })}
                  disabled={!projectName.trim()}
                  className="w-full sm:w-auto gap-2"
                >
                  创建并导入文献 <ArrowRight className="w-4 h-4" />
                </Button>
              </div>
            </div>
          </GlassCard>
        </motion.div>
      </div>
    </AnimatePresence>
  )
}
