import { NavLink, Outlet } from 'react-router-dom'
import { LayoutDashboard, BookOpen, Video, BarChart2, Sparkles } from 'lucide-react'
import clsx from 'clsx'

const nav = [
  { to: '/', icon: LayoutDashboard, label: '首页' },
  { to: '/topics', icon: BookOpen, label: '选题' },
  { to: '/videos', icon: Video, label: '短视频生产' },
  { to: '/analytics', icon: BarChart2, label: '数据分析' },
]

export default function Layout() {
  return (
    <div className="flex h-screen">
      {/* Sidebar */}
      <aside className="w-56 bg-gray-900 border-r border-gray-800 flex flex-col shrink-0">
        <div className="p-5 border-b border-gray-800 flex items-center gap-2">
          <Sparkles size={20} className="text-brand-500" />
          <span className="font-bold text-sm tracking-wide">AI Content Agent</span>
        </div>
        <nav className="flex-1 p-3 space-y-1">
          {nav.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                clsx(
                  'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors',
                  isActive
                    ? 'bg-brand-600 text-white'
                    : 'text-gray-400 hover:bg-gray-800 hover:text-gray-100'
                )
              }
            >
              <Icon size={16} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="p-4 border-t border-gray-800 text-xs text-gray-600">
          恩瑞 · AI创业者 / FDE实践者
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  )
}
