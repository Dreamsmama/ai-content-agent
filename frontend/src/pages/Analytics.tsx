import { useEffect, useState } from 'react'
import { TrendingUp, ThumbsUp, BarChart2, Video, PlusCircle } from 'lucide-react'
import { analyticsApi } from '../api/analytics'
import type { AnalyticsSummary, Content } from '../types'
import Spinner from '../components/Spinner'

function StatCard({ label, value, sub, icon: Icon, color }: {
  label: string; value: string | number; sub?: string
  icon: React.FC<{ size?: number }>; color: string
}) {
  return (
    <div className="card">
      <div className="flex items-center justify-between mb-3">
        <span className="text-sm text-gray-400">{label}</span>
        <div className={`p-2 rounded-lg ${color}`}><Icon size={16} /></div>
      </div>
      <p className="text-2xl font-bold">{value}</p>
      {sub && <p className="text-xs text-gray-500 mt-1">{sub}</p>}
    </div>
  )
}

export default function Analytics() {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null)
  const [contents, setContents] = useState<Content[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.allSettled([
      analyticsApi.summary().then(setSummary),
      analyticsApi.contents(20).then(setContents),
    ]).finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="flex justify-center py-20"><Spinner size={28} /></div>

  return (
    <div className="p-6 space-y-6">
      <h1 className="text-xl font-bold">数据分析</h1>

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="内容总量" value={summary?.total_contents ?? 0} icon={Video} color="bg-brand-500/20 text-brand-400" />
        <StatCard label="总播放量" value={(summary?.total_views ?? 0).toLocaleString()} icon={TrendingUp} color="bg-purple-500/20 text-purple-400" />
        <StatCard label="总点赞" value={(summary?.total_likes ?? 0).toLocaleString()} icon={ThumbsUp} color="bg-pink-500/20 text-pink-400" />
        <StatCard
          label="平均完播率"
          value={`${summary?.avg_completion_rate ?? 0}%`}
          icon={BarChart2}
          color="bg-amber-500/20 text-amber-400"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Top topics */}
        <div className="card">
          <h2 className="font-semibold text-sm mb-4">热门内容</h2>
          {(summary?.top_topics ?? []).length === 0 ? (
            <p className="text-gray-500 text-sm text-center py-8">暂无数据</p>
          ) : (
            <div className="space-y-3">
              {summary!.top_topics.map((t, i) => (
                <div key={i} className="space-y-1">
                  <div className="flex items-center justify-between text-sm">
                    <span className="truncate">{t.title}</span>
                    <span className="text-gray-400 ml-2 shrink-0">{t.views.toLocaleString()} 播</span>
                  </div>
                  <div className="h-1.5 bg-gray-800 rounded-full">
                    <div
                      className="h-full bg-brand-500 rounded-full transition-all"
                      style={{ width: `${Math.min(100, (t.views / (summary!.top_topics[0].views || 1)) * 100)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Quick add content record */}
        <div className="card">
          <h2 className="font-semibold text-sm mb-4">最近内容记录</h2>
          {contents.length === 0 ? (
            <div className="text-center py-8 space-y-3">
              <p className="text-gray-500 text-sm">暂无发布记录</p>
              <p className="text-xs text-gray-600">发布视频后，通过 API 录入数据可在此分析</p>
            </div>
          ) : (
            <div className="space-y-2 overflow-y-auto max-h-72">
              {contents.map((c) => (
                <div key={c.id} className="p-3 bg-gray-800 rounded-lg">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-medium line-clamp-1">{c.title}</p>
                    <div className="flex gap-3 text-xs text-gray-400 shrink-0">
                      <span>{c.views.toLocaleString()} 播</span>
                      <span>{c.likes} 赞</span>
                    </div>
                  </div>
                  {c.completion_rate > 0 && (
                    <div className="mt-2 flex items-center gap-2">
                      <div className="flex-1 h-1 bg-gray-700 rounded-full">
                        <div
                          className="h-full bg-green-500 rounded-full"
                          style={{ width: `${c.completion_rate}%` }}
                        />
                      </div>
                      <span className="text-xs text-gray-400">{c.completion_rate}%完播</span>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
