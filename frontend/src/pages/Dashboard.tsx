import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Flame, Video, BarChart2, ChevronRight, TrendingUp } from 'lucide-react'
import { topicsApi } from '../api/topics'
import { analyticsApi } from '../api/analytics'
import { videosApi } from '../api/videos'
import type { Topic, AnalyticsSummary, Video as VideoType } from '../types'
import Spinner from '../components/Spinner'

function StatCard({ label, value, icon: Icon, color }: {
  label: string; value: string | number; icon: React.FC<{ size?: number }>; color: string
}) {
  return (
    <div className="card flex items-center gap-4">
      <div className={`p-3 rounded-xl ${color}`}>
        <Icon size={20} />
      </div>
      <div>
        <p className="text-2xl font-bold">{value}</p>
        <p className="text-sm text-gray-400">{label}</p>
      </div>
    </div>
  )
}

export default function Dashboard() {
  const navigate = useNavigate()
  const [topics, setTopics] = useState<Topic[]>([])
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null)
  const [videos, setVideos] = useState<VideoType[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.allSettled([
      topicsApi.list(5).then(setTopics),
      analyticsApi.summary().then(setSummary),
      videosApi.list().then((v) => setVideos(v.slice(0, 5))),
    ]).finally(() => setLoading(false))
  }, [])

  const openTopic = (t: Topic) => {
    navigate('/topics', { state: { selectedTopicId: t.id } })
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <Spinner size={32} />
      </div>
    )
  }

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <p className="text-gray-400 text-sm mt-1">欢迎回来，恩瑞 👋</p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="内容总量" value={summary?.total_contents ?? 0} icon={BarChart2} color="bg-brand-500/20 text-brand-400" />
        <StatCard label="总播放量" value={(summary?.total_views ?? 0).toLocaleString()} icon={TrendingUp} color="bg-purple-500/20 text-purple-400" />
        <StatCard label="待处理视频" value={videos.filter(v => !v.analysis_result).length} icon={Video} color="bg-amber-500/20 text-amber-400" />
        <StatCard label="平均完播率" value={`${summary?.avg_completion_rate ?? 0}%`} icon={Flame} color="bg-rose-500/20 text-rose-400" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Today's topics */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold">今日推荐选题</h2>
            <Link to="/topics" className="text-xs text-brand-400 hover:text-brand-300 flex items-center gap-1">
              查看全部 <ChevronRight size={12} />
            </Link>
          </div>
          {topics.length === 0 ? (
            <div className="text-center py-8 text-gray-500 text-sm">
              暂无选题，<Link to="/topics" className="text-brand-400">去生成</Link>
            </div>
          ) : (
            <div className="space-y-3">
              {topics.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => openTopic(t)}
                  className="w-full text-left flex items-start gap-3 p-3 bg-gray-800 rounded-lg hover:bg-gray-700 hover:ring-1 hover:ring-brand-500/40 transition-all"
                >
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium line-clamp-1">{t.title}</p>
                    {t.hook && <p className="text-xs text-gray-400 mt-0.5 line-clamp-1">{t.hook}</p>}
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <Flame size={12} className="text-amber-400" />
                    <span className="text-xs font-medium text-amber-400">{t.hot_score}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Recent videos */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold">最近视频</h2>
            <Link to="/videos" className="text-xs text-brand-400 hover:text-brand-300 flex items-center gap-1">
              查看全部 <ChevronRight size={12} />
            </Link>
          </div>
          {videos.length === 0 ? (
            <div className="text-center py-8 text-gray-500 text-sm">
              暂无视频，<Link to="/videos" className="text-brand-400">去上传</Link>
            </div>
          ) : (
            <div className="space-y-3">
              {videos.map((v) => (
                <div key={v.id} className="flex items-center gap-3 p-3 bg-gray-800 rounded-lg">
                  <Video size={16} className="text-gray-400 shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm truncate">{v.original_filename ?? `视频 #${v.id}`}</p>
                    <p className="text-xs text-gray-500">
                      {v.duration ? `${Math.round(v.duration)}s` : '时长未知'}
                    </p>
                  </div>
                  {v.score != null ? (
                    <span className={`text-xs font-bold ${v.score >= 80 ? 'text-green-400' : v.score >= 60 ? 'text-amber-400' : 'text-red-400'}`}>
                      {Math.round(v.score)}分
                    </span>
                  ) : (
                    <span className="text-xs text-gray-500">未审核</span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Top topics */}
      {(summary?.top_topics ?? []).length > 0 && (
        <div className="card">
          <h2 className="font-semibold mb-4">热门内容方向</h2>
          <div className="space-y-2">
            {summary!.top_topics.map((t, i) => (
              <div key={i} className="flex items-center gap-3">
                <span className="text-xs text-gray-500 w-4">{i + 1}</span>
                <div className="flex-1">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-sm truncate">{t.title}</span>
                    <span className="text-xs text-gray-400 ml-2">{t.views.toLocaleString()}</span>
                  </div>
                  <div className="h-1 bg-gray-800 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-brand-500 rounded-full"
                      style={{ width: `${Math.min(100, (t.views / (summary!.top_topics[0].views || 1)) * 100)}%` }}
                    />
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
