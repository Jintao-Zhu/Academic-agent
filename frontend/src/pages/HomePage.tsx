import { useState, useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import { ArrowRight, Sparkles, Grid3X3, Clock, ShieldCheck, Zap } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { GlassCard } from '@/components/ui/GlassCard';
import { Button } from '@/components/ui/Button';

// 极致丝滑、具有“水晶确定感”的 Spring 动画配置
const crystalTransition = { type: 'spring' as const, stiffness: 400, damping: 28, mass: 1 };

export default function HomePage() {
  const navigate = useNavigate();
  // 核心交互状态：是否悬停在中心区域，触发“混沌到秩序”的转换
  const [isHovered, setIsHovered] = useState(false);
  
  // 鼠标探照灯状态 (欧泊光晕)
  const [mousePosition, setMousePosition] = useState({ x: 0, y: 0 });
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleMouseMove = (e: MouseEvent) => {
      if (!containerRef.current) return;
      const rect = containerRef.current.getBoundingClientRect();
      setMousePosition({
        x: e.clientX - rect.left,
        y: e.clientY - rect.top,
      });
    };
    window.addEventListener('mousemove', handleMouseMove);
    return () => window.removeEventListener('mousemove', handleMouseMove);
  }, []);

  // 生成 36 个粒子 (6x6 矩阵)
  const particles = Array.from({ length: 36 });

  return (
      <div 
        ref={containerRef}
        className="relative min-h-screen w-screen ml-[calc(-50vw+50%)] flex flex-col items-center pb-32 overflow-hidden bg-slate-50 text-slate-900 selection:bg-blue-100/60"
      >
      {/* 1. 欧泊光晕探照灯层 (Iridescent Spotlight Overlay) - 产生极淡的彩虹光折射 */}
      <div 
        className="pointer-events-none absolute inset-0 z-20 transition-opacity duration-300 opacity-70"
        style={{
          background: `
            radial-gradient(400px circle at ${mousePosition.x}px ${mousePosition.y}px, rgba(236,72,153,0.03), transparent 30%),
            radial-gradient(500px circle at ${mousePosition.x+50}px ${mousePosition.y-50}px, rgba(59,130,246,0.03), transparent 30%),
            radial-gradient(600px circle at ${mousePosition.x-50}px ${mousePosition.y+50}px, rgba(168,85,247,0.03), transparent 30%)
          `
        }}
      />

      {/* 2. 动态珍珠极光背景 (Fluid Opalescent Aurora) - 五彩缤纷的白的核心 */}
      <div className="absolute inset-0 z-0 opacity-100 overflow-hidden pointer-events-none">
        {/* 粉色流体 */}
        <motion.div 
          animate={{ x: [-20, 20, -20], y: [-20, 20, -20], scale: [1, 1.1, 1] }} 
          transition={{ duration: 15, repeat: Infinity, ease: "linear" }}
          className="absolute top-[0%] left-[-10%] w-[60vw] h-[60vw] bg-pink-100/70 rounded-full blur-[120px] mix-blend-multiply" 
        />
        {/* 蓝色流体 */}
        <motion.div 
          animate={{ x: [30, -30, 30], y: [30, -30, 30], scale: [1, 1.2, 1] }} 
          transition={{ duration: 20, repeat: Infinity, ease: "linear" }}
          className="absolute bottom-[-10%] right-[-10%] w-[70vw] h-[70vw] bg-cyan-100/70 rounded-full blur-[150px] mix-blend-multiply" 
        />
        {/* 黄色流体点缀 */}
        <motion.div 
          animate={{ x: [-10, 10, -10], y: [10, -10, 10] }} 
          transition={{ duration: 10, repeat: Infinity, ease: "linear" }}
          className="absolute top-[20%] right-[10%] w-[30vw] h-[30vw] bg-yellow-100/60 rounded-full blur-[100px] mix-blend-multiply" 
        />
      </div>

      <section className="relative z-30 mt-32 flex flex-col items-center text-center px-6 w-full max-w-7xl mx-auto">
        
        {/* 顶部标签 - 极简 Linear 风格，高级投影 */}
        <motion.div
          initial={{ opacity: 0, scale: 0.96, y: 12 }} animate={{ opacity: 1, scale: 1, y: 0 }} transition={crystalTransition}
          className="inline-flex items-center gap-2.5 rounded-full border border-slate-200 bg-white/60 backdrop-blur-sm px-5 py-2 text-xs font-mono font-semibold tracking-wider text-slate-600 mb-10 shadow-[0_2px_10px_rgb(0,0,0,0.02)]"
        >
          <Sparkles className="h-3.5 w-3.5 text-blue-500 animate-pulse" />
          <span>Interactive AI Agent v0.1.2</span>
        </motion.div>

        {/* 标题 - 炭黑(Slate-900)，Tracking-tighter，更高级的黑到深灰渐变 */}
        <motion.h1
          initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ ...crystalTransition, delay: 0.1 }}
          className="text-6xl md:text-8xl font-extrabold tracking-tighter text-slate-900 mb-6 leading-[1.05] max-w-5xl"
        >
          从文本混沌， <br />
          到
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-slate-900 to-slate-500 font-extrabold">
            &nbsp;矩阵化洞察。
          </span>
        </motion.h1>

        {/* 段落 - 中级灰，大行高，优雅易读 */}
        <motion.p
          initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ ...crystalTransition, delay: 0.2 }}
          className="max-w-3xl text-xl text-slate-500 mb-16 leading-relaxed font-normal"
        >
          丢进你本周要看的 10 篇 PDF。体验 Agent 如何将非结构化的学术文本，瞬间重组为可验证的多维特征矩阵。
        </motion.p>

        {/* 3. 核心互动区：混沌到秩序 (Chaos to Matrix) - 耀白透明化重塑 */}
        <div className="relative w-full max-w-4xl flex flex-col items-center justify-center min-h-[350px] mb-20 px-8">
          
          {/* 粒子系统 (背后) - 水晶质感 */}
          <div className="absolute inset-0 flex items-center justify-center pointer-events-none z-0">
            {particles.map((_, i) => {
              // 计算矩阵模式下的目标位置 (6x6 网格)
              const row = Math.floor(i / 6);
              const col = i % 6;
              const targetX = (col - 2.5) * 50; // 间距 50px
              const targetY = (row - 2.5) * 50;

              // 随机的混沌散落位置
              const randomX = (Math.random() - 0.5) * 800;
              const randomY = (Math.random() - 0.5) * 500;
              const randomScale = Math.random() * 0.4 + 0.6; // 0.6 - 1.0

              return (
                <motion.div
                  key={i}
                  // 混沌态：更细的、轻微彩色的线框玻璃感觉
                  className={`absolute w-10 h-10 rounded-xl transition-all duration-300 flex items-center justify-center backdrop-blur-sm shadow-[0_2px_10px_rgb(0,0,0,0.01)] ${
                    isHovered 
                    ? 'border border-blue-100 bg-blue-50 shadow-[0_4px_15px_rgba(59,130,246,0.1)]' 
                    : 'border border-slate-200/60 bg-white/40'
                  }`}
                  animate={{
                    x: isHovered ? targetX : randomX,
                    y: isHovered ? targetY : randomY,
                    rotate: isHovered ? 0 : Math.random() * 120 - 60,
                    scale: isHovered ? 1 : randomScale,
                    opacity: isHovered ? 1 : 0.4,
                  }}
                  transition={{ 
                    type: "spring", 
                    stiffness: isHovered ? 400 : 60, 
                    damping: isHovered ? 25 : 12,
                    mass: 1,
                    // 矩阵吸附时交错感
                    delay: isHovered ? i * 0.008 : 0 
                  }}
                >
                  {/* 填色水晶 dot */}
                  {isHovered && <div className="w-2 h-2 bg-blue-400 rounded-full opacity-60 animate-pulse" />}
                </motion.div>
              );
            })}
          </div>

          {/* 交互触发器：“传送门”输入框 - 耀白升维，弥散阴影，悬浮时五彩边框 */}
          <motion.div
            initial={{ opacity: 0, scale: 0.98, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            transition={{ ...crystalTransition, delay: 0.3 }}
            className="relative z-10 w-full max-w-xl"
            onMouseEnter={() => setIsHovered(true)}
            onMouseLeave={() => setIsHovered(false)}
          >
            {/* 核心容器：纯白，极柔和弥散阴影 */}
            <div className={`relative overflow-hidden rounded-2xl border transition-all duration-500 backdrop-blur-md bg-white/70 ${
              isHovered 
              ? 'border-transparent shadow-[0_15px_50px_-10px_rgba(0,0,0,0.08)] scale-105' 
              : 'border-slate-200 shadow-[0_8px_30px_rgb(0,0,0,0.04)] scale-100'
            }`}>
              
              {/* 🔥 悬浮时显示的“五彩斑斓白”边框特效 (通过伪元素实现流体渐变边框) */}
              {isHovered && (
                <div className="absolute inset-[-2px] -z-10 animate-iridescent-border bg-[length:300%_300%] bg-[linear-gradient(110deg,#ec4899,45%,#3b82f6,55%,#a855f7)] opacity-40 blur-[1px]"></div>
              )}

              <Zap className={`absolute left-5 top-1/2 -translate-y-1/2 h-5 w-5 transition-colors duration-300 ${isHovered ? 'text-blue-500' : 'text-slate-400'}`} />
              
              <input
                type="text"
                readOnly
                placeholder="鼠标悬停以观察混沌归序..."
                className="w-full bg-transparent border-none pl-14 pr-40 py-5 text-base text-slate-800 outline-none cursor-pointer placeholder:text-slate-400"
                onClick={() => navigate('/projects')}
              />
              
              {/* 按钮：炭黑对比色，大气沉稳 */}
              <Button
                size="md"
                className={`absolute right-2 top-2 bottom-2 rounded-xl px-5 font-medium transition-all duration-300 gap-2 ${
                  isHovered 
                  ? 'bg-slate-900 text-white shadow-lg' 
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                }`}
                onClick={() => navigate('/projects')}
              >
                开启分析 <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
            
            {/* 提示文字 */}
            <motion.div 
              animate={{ opacity: isHovered ? 0 : 1 }} 
              className="absolute -bottom-9 left-0 right-0 text-center text-xs text-slate-400 font-mono tracking-wide"
            >
              [ 悬停以激活神经网络转化器 v0.1.2 ]
            </motion.div>
          </motion.div>

        </div>
      </section>

      {/* 底部特性卡片区 - 极简白卡片，弥散阴影，悬浮时重力解锁 */}
      <section className="relative z-30 container mx-auto max-w-7xl px-8 grid grid-cols-1 md:grid-cols-3 gap-8">
        {[
          { icon: Clock, title: '实时结构化', desc: '上传瞬间，数十篇文献被粉碎并按维度重构。', color: 'text-blue-600', bg: 'bg-blue-50', border: 'border-blue-100' },
          { icon: Grid3X3, title: '多维矩阵', desc: 'Problem、Method、Metrics，在网格中一目了然。', color: 'text-violet-600', bg: 'bg-violet-50', border: 'border-violet-100' },
          { icon: ShieldCheck, title: '物理级溯源', desc: '每一个论点，均被引力锁定至原文精确坐标。', color: 'text-emerald-600', bg: 'bg-emerald-50', border: 'border-emerald-100' },
        ].map((feat, idx) => (
          <GlassCard 
            key={idx} 
            delay={0.6 + idx * 0.1} 
            className="group relative flex flex-col items-start gap-4 p-9 bg-white border border-slate-100 rounded-3xl shadow-[0_2px_10px_rgb(0,0,0,0.02)] transition-all duration-500 hover:-translate-y-2 hover:shadow-[0_20px_40px_rgb(0,0,0,0.06)] hover:border-slate-200"
          >
            <div className={`p-3 rounded-2xl ${feat.bg} ${feat.color} border ${feat.border} group-hover:scale-110 transition-transform duration-500`}>
              <feat.icon className="h-6 w-6 stroke-[1.5]" />
            </div>
            <h3 className="text-2xl font-bold tracking-tight text-slate-900">{feat.title}</h3>
            <p className="text-slate-500 text-base leading-relaxed">{feat.desc}</p>
          </GlassCard>
        ))}
      </section>
    </div>
  );
}