import { motion } from 'framer-motion'
import { ReactNode } from 'react'
import { cn } from '@/lib/utils'

interface GlassCardProps {
  children: ReactNode
  className?: string
  onClick?: () => void
  delay?: number
}

export function GlassCard({ children, className, onClick, delay = 0 }: GlassCardProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay, ease: 'easeOut' }}
      whileHover={onClick ? { y: -2 } : undefined}
      onClick={onClick}
      className={cn(
        'relative overflow-hidden rounded-xl border border-gray-200 bg-white shadow-card transition-all duration-200',
        onClick && 'cursor-pointer hover:shadow-card-hover hover:border-gray-300',
        className
      )}
    >
      <div className="p-6 relative z-10">{children}</div>
    </motion.div>
  )
}
