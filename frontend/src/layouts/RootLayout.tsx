import { Outlet, Link, useLocation } from 'react-router-dom'
import { Settings, GraduationCap } from 'lucide-react'

export default function RootLayout() {
  const location = useLocation()

  const navLink = (to: string, label: string, match: (p: string) => boolean) => (
    <Link
      to={to}
      className={`text-sm font-medium px-3 py-1.5 rounded-lg transition-colors ${
        match(location.pathname)
          ? 'text-primary bg-primary/8'
          : 'text-gray-500 hover:text-gray-900 hover:bg-gray-100'
      }`}
    >
      {label}
    </Link>
  )

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="sticky top-0 z-40 bg-white/80 backdrop-blur-md border-b border-gray-200/60">
        <div className="container mx-auto px-6 h-14 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center">
              <GraduationCap className="w-4.5 h-4.5 text-white" />
            </div>
            <span className="text-lg font-bold tracking-tight text-gray-900">StructuraScholar</span>
          </Link>

          <nav className="flex items-center gap-1">
            {navLink('/projects', '项目', p => p.startsWith('/projects'))}
            {navLink('/knowledge-base', '领域知识库', p => p.startsWith('/knowledge-base'))}
            <Link
              to="/settings"
              className={`flex items-center gap-1.5 text-sm font-medium px-3 py-1.5 rounded-lg transition-colors ${
                location.pathname === '/settings'
                  ? 'text-primary bg-primary/8'
                  : 'text-gray-500 hover:text-gray-900 hover:bg-gray-100'
              }`}
            >
              <Settings className="w-3.5 h-3.5" />
              设置
            </Link>
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="container mx-auto px-6 py-8">
        <Outlet />
      </main>
    </div>
  )
}
