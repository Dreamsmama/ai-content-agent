import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Flame, RefreshCw, CheckCircle, XCircle, User, BookOpen, AlertTriangle, Video } from 'lucide-react'
import { topicsApi } from '../api/topics'
import type { Topic } from '../types'
import Spinner from '../components/Spinner'
import clsx from 'clsx'

const statusColors: Record<Topic['status'], string> = {
  pending: 'bg-gray-700 text-gray-300',
  approved: 'bg-green-900/50 text-green-400',
  rejected: 'bg-red-900/50 text-red-400',
  used: 'bg-brand-900/50 text-brand-300',
}
const statusLabels: Record<Topic['status'], string> = {
  pending: '待处理', approved: '已采纳', rejected: '已拒绝', used: '已使用',
}

function ScoreBar({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="text-gray-400">{label}</span>
        <span className={`font-bold ${color}`}>{Math.round(value)}</span>
      </div>
      <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all ${color.replace('text-', 'bg-')}`}
          style={{ width: `${value}%` }}
        />
      </div>
    </div>
  )
}

function DetailBlock({ icon: Icon, label, content, color = 'text-gray-400' }: {
  icon: React.FC<{ size?: number; className?: string }>
  label: string
  content?: string | null
  color?: string
}) {
  if (!content) return null
  return (
    <div className="space-y-1">
      <div className={`flex items-center gap-1.5 text-xs font-medium ${color}`}>
        <Icon size={12} />
        {label}
      </div>
      <p className="text-sm text-gray-300 bg-gray-800/60 rounded-lg px-3 py-2 leading-relaxed">{content}</p>
    </div>
  )
}

export default function Topics() {
  const [topics, setTopics] = useState<Topic[]>([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [generateError, setGenerateError] = useState<string | null>(null)
  const [selected, setSelected] = useState<Topic | null>(null)
  const navigate = useNavigate()
  const location = useLocation()
  const preferredId = (location.state as { selectedTopicId?: number } | null)?.selectedTopicId

  const load = () => {
    setLoading(true)
    topicsApi.list(30).then((list) => {
      setTopics(list)
      if (preferredId) {
        const hit = list.find((t) => t.id === preferredId)
        if (hit) setSelected(hit)
        else if (list.length > 0 && !selected) setSelected(list[0])
      } else if (list.length > 0 && !selected) {
        setSelected(list[0])
      }
    }).finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  useEffect(() => {
    if (!preferredId || topics.length === 0) return
    const hit = topics.find((t) => t.id === preferredId)
    if (hit) setSelected(hit)
  }, [preferredId, topics])

  const generate = async () => {
    setGenerating(true)
    setGenerateError(null)
    try {
      const newTopics = await topicsApi.generate(10)
      setTopics((prev) => [...newTopics, ...prev])
      if (newTopics.length > 0) setSelected(newTopics[0])
    } catch (err) {
      const msg = err instanceof Error ? err.message : '生成失败，请稍后重试'
      setGenerateError(msg)
    } finally {
      setGenerating(false)
    }
  }

  const setStatus = async (id: number, status: Topic['status']) => {
    const updated = await topicsApi.updateStatus(id, status)
    setTopics((prev) => prev.map((t) => (t.id === id ? updated : t)))
    if (selected?.id === id) setSelected(updated)
  }

  return (
    <div className="p-6 flex gap-6 h-full overflow-hidden">
      {/* ── 左侧列表 ── */}
      <div className="flex-1 min-w-0 flex flex-col gap-4 overflow-hidden">
        <div className="flex items-center justify-between shrink-0">
          <h1 className="text-xl font-bold">选题库</h1>
          <div className="flex gap-2">
            <button onClick={load} className="btn-secondary flex items-center gap-2">
              <RefreshCw size={14} />刷新
            </button>
            <button onClick={generate} disabled={generating} className="btn-primary flex items-center gap-2">
              {generating ? <Spinner size={14} /> : <Flame size={14} />}
              {generating ? 'AI 生成中（约 20-40 秒）' : '生成今日选题'}
            </button>
          </div>
        </div>

        {generateError && (
          <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-sm text-red-300 shrink-0">
            生成失败：{generateError}
          </div>
        )}

        {loading ? (
          <div className="flex justify-center py-20"><Spinner size={28} /></div>
        ) : topics.length === 0 ? (
          <div className="card text-center py-16 text-gray-500">
            <p>暂无选题</p>
            <button onClick={generate} disabled={generating} className="btn-primary mt-4">
              {generating ? <Spinner size={14} /> : '立即生成'}
            </button>
          </div>
        ) : (
          <div className="space-y-2 overflow-y-auto flex-1">
            {topics.map((t) => (
              <button
                key={t.id}
                onClick={() => setSelected(t)}
                className={clsx(
                  'w-full text-left p-4 rounded-xl border transition-all',
                  selected?.id === t.id
                    ? 'border-brand-500 bg-brand-500/5'
                    : 'border-gray-800 bg-gray-900 hover:border-gray-700'
                )}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex-1 min-w-0">
                    <p className="font-medium text-sm">{t.title}</p>
                    {t.hook && <p className="text-xs text-gray-400 mt-1 line-clamp-1">{t.hook}</p>}
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {t.needs_review && (
                      <span className="flex items-center gap-1 text-xs text-orange-400" title="需人工审核">
                        <AlertTriangle size={11} />
                      </span>
                    )}
                    <span className="flex items-center gap-1 text-xs text-amber-400">
                      <Flame size={11} />{t.hot_score}
                    </span>
                    <span className={clsx('badge', statusColors[t.status])}>
                      {statusLabels[t.status]}
                    </span>
                  </div>
                </div>
                {/* 三维评分小条 */}
                {(t.personal_fit > 0 || t.story_score > 0) && (
                  <div className="flex gap-4 mt-2 pt-2 border-t border-gray-800">
                    <span className="text-xs text-gray-500 flex items-center gap-1">
                      <User size={10} />人设契合 <span className="text-purple-400 font-medium">{Math.round(t.personal_fit)}</span>
                    </span>
                    <span className="text-xs text-gray-500 flex items-center gap-1">
                      <BookOpen size={10} />故事性 <span className="text-brand-400 font-medium">{Math.round(t.story_score)}</span>
                    </span>
                  </div>
                )}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* ── 右侧详情 ── */}
      {selected && (
        <div className="w-96 shrink-0 space-y-4 overflow-y-auto">
          {/* 评分卡片 */}
          <div className="card space-y-3">
            <h2 className="font-semibold text-sm">评分</h2>
            {selected.needs_review && (
              <div className="flex items-start gap-2 p-2 rounded-lg bg-orange-500/10 border border-orange-500/30 text-xs text-orange-300">
                <AlertTriangle size={14} className="shrink-0 mt-0.5" />
                <div>
                  <p className="font-medium">需人工审核</p>
                  {selected.risk_check && <p className="mt-1 text-orange-200/80">{selected.risk_check}</p>}
                </div>
              </div>
            )}
            <ScoreBar label="🔥 传播热度" value={selected.hot_score} color="text-amber-400" />
            <ScoreBar label="👤 人设契合度" value={selected.personal_fit} color="text-purple-400" />
            <ScoreBar label="💼 商业价值" value={selected.business_value_score} color="text-green-400" />
          </div>

          {/* 选题内容 */}
          <div className="card space-y-3">
            <h2 className="font-semibold text-sm">选题内容</h2>
            <p className="text-sm font-medium leading-relaxed">{selected.title}</p>
            {selected.hook && (
              <div>
                <p className="text-xs text-gray-500 mb-1">开头 Hook</p>
                <p className="text-sm text-amber-300 bg-amber-500/5 border border-amber-500/20 rounded-lg px-3 py-2">
                  {selected.hook}
                </p>
              </div>
            )}
            {selected.target_audience && (
              <div>
                <p className="text-xs text-gray-500 mb-1">目标受众</p>
                <p className="text-sm text-gray-300">{selected.target_audience}</p>
              </div>
            )}
            {selected.recommended_angle && (
              <div>
                <p className="text-xs text-gray-500 mb-1">切入角度</p>
                <p className="text-sm text-gray-300">{selected.recommended_angle}</p>
              </div>
            )}
          </div>

          {/* 选题分析 */}
          <div className="card space-y-3">
            <h2 className="font-semibold text-sm">选题分析</h2>
            <DetailBlock
              icon={User}
              label="为什么适合恩瑞讲？"
              content={selected.why_me}
              color="text-purple-400"
            />
            {!selected.needs_review && selected.risk_check && (
              <DetailBlock
                icon={CheckCircle}
                label="真实性校验"
                content={selected.risk_check}
                color="text-green-400"
              />
            )}
            {!selected.why_me && (
              <p className="text-xs text-gray-600 text-center py-2">暂无选题分析（旧数据）</p>
            )}
          </div>

          {/* 推荐理由 & 商业价值 */}
          <div className="card space-y-3">
            {selected.reason && (
              <div>
                <p className="text-xs text-gray-500 mb-1">推荐理由</p>
                <p className="text-sm text-gray-300">{selected.reason}</p>
              </div>
            )}
            {selected.business_value && (
              <div>
                <p className="text-xs text-gray-500 mb-1">商业价值</p>
                <p className="text-sm text-gray-300">{selected.business_value}</p>
              </div>
            )}
          </div>

          {/* 操作按钮 */}
          <div className="flex flex-col gap-2">
            <button
              onClick={() => navigate('/videos', { state: { topic: selected } })}
              className="btn-primary flex items-center justify-center gap-2 w-full"
            >
              <Video size={14} />去短视频生产
            </button>
            <div className="flex gap-2">
              <button
                onClick={() => setStatus(selected.id, 'approved')}
                className="flex-1 btn-secondary flex items-center justify-center gap-1 text-green-400"
              >
                <CheckCircle size={13} />采纳
              </button>
              <button
                onClick={() => setStatus(selected.id, 'rejected')}
                className="flex-1 btn-secondary flex items-center justify-center gap-1 text-red-400"
              >
                <XCircle size={13} />拒绝
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
