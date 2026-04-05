import { BookOpen, BarChart2, Target, Zap } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { ProjectScenario } from '@/types/api'

type ScenarioUI = {
  label: string
  icon: LucideIcon
  color: string
  bg: string
  border: string
  heroText: string
  matrixTitle: string
  gapEmptyText: string
  ragPlaceholder: string
  ragStarterQuestions: string[]
}

export const SCENARIO_UI_CONFIG: Record<ProjectScenario, ScenarioUI> = {
  [ProjectScenario.Review]: {
    label: '文献综述调研 (Literature Review)',
    icon: BookOpen,
    color: 'text-blue-500',
    bg: 'bg-blue-50 dark:bg-blue-900/20',
    border: 'border-blue-200 dark:border-blue-800',
    heroText: '正在为您梳理该领域的全景脉络，侧重提取核心问题与方法架构。',
    matrixTitle: '核心方法与架构对比矩阵',
    gapEmptyText: 'AI 将分析现有文献在方法论上的共性缺陷，为您寻找下一个理论突破口...',
    ragPlaceholder: '例如：总结这些文献在解决这个问题时，最常用的三种思路是什么？',
    ragStarterQuestions: [
      '这些论文主要解决了哪些核心痛点？',
      '主流的解决方法可以分为哪几个流派？',
      '这几篇文献在解决思路上有什么明显的传承或演进关系？',
    ],
  },
  [ProjectScenario.Benchmark]: {
    label: '实验性能对标 (Benchmark Comparison)',
    icon: BarChart2,
    color: 'text-emerald-500',
    bg: 'bg-emerald-50 dark:bg-emerald-900/20',
    border: 'border-emerald-200 dark:border-emerald-800',
    heroText: '正在为您提取实验数据，侧重横向比对数据集(Datasets)与评估指标(Metrics)。',
    matrixTitle: '数据集与性能指标 (SOTA) 对比矩阵',
    gapEmptyText: 'AI 将对比各项性能指标的局限性，寻找当前模型在特定数据集上的性能瓶颈...',
    ragPlaceholder: '例如：在这几篇论文中，哪一种方法在小样本数据集上的准确率最高？',
    ragStarterQuestions: [
      '这些方法分别在哪些数据集和指标上进行了对比？',
      '哪一种方法在特定指标上达到了 SOTA？',
      '这几篇论文的实验设定和 Baseline 选择是否公平一致？',
    ],
  },
  [ProjectScenario.Gap]: {
    label: '寻找研究空白 (Gap Discovery)',
    icon: Target,
    color: 'text-amber-500',
    bg: 'bg-amber-50 dark:bg-amber-900/20',
    border: 'border-amber-200 dark:border-amber-800',
    heroText: '正在进行批判性阅读，侧重挖掘现有方法的局限性与潜在创新点。',
    matrixTitle: '局限性与未解问题对比矩阵',
    gapEmptyText: 'AI 正在全力计算这批文献的盲区，即将为您输出可行的创新切入点...',
    ragPlaceholder: '例如：结合这几篇论文的 Future Work，我如果想从计算延迟角度切入，有戏吗？',
    ragStarterQuestions: [
      '现有工作在哪些方向或边界场景下仍然存在明显的不足？',
      '结合这几篇论文的 Future Work，目前最有潜力的改进方向是什么？',
      '如果我要从提升算法实时性角度切入，哪篇论文最适合作为 Baseline？',
    ],
  },
  [ProjectScenario.General]: {
    label: '通用文献分析 (General Analysis)',
    icon: Zap,
    color: 'text-primary',
    bg: 'bg-primary/5 dark:bg-primary/10',
    border: 'border-primary/20 dark:border-primary/30',
    heroText: '正在为您进行全方位的文献结构化解析。',
    matrixTitle: '四维要素对比矩阵',
    gapEmptyText: '基于当前文献库，AI 将为您挖掘潜在的研究空白...',
    ragPlaceholder: '基于当前文献库，向 AI 提问...',
    ragStarterQuestions: [
      '请用一句话分别总结这几篇论文的核心贡献。',
      '这几篇文献中，最高频出现的数据集是什么？',
      '列出这些论文中提到的所有核心算法模型。',
    ],
  },
}
