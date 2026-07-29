import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import {
  Upload, Play, Loader2, AlertCircle, CheckCircle, Download, Subtitles, Image, Copy,
} from 'lucide-react'
import { videosApi } from '../api/videos'
import { topicsApi } from '../api/topics'
import { scriptsApi } from '../api/scripts'
import { coversApi, type CoverTemplateInfo } from '../api/covers'
import { analyticsApi } from '../api/analytics'
import type { Topic, Script, Video, CoverImage, PlatformPublishCopy } from '../types'
import ScoreRing from '../components/ScoreRing'
import Spinner from '../components/Spinner'

type ScriptVersion = 'short' | 'medium' | 'long'

function mediaUrlFromPath(absOrRel?: string | null): string | undefined {
  if (!absOrRel) return undefined
  if (absOrRel.startsWith('/api/media/')) return absOrRel
  const marker = 'uploads/'
  const idx = absOrRel.includes(marker) ? absOrRel.lastIndexOf(marker) : -1
  if (idx >= 0) return `/api/media/${absOrRel.slice(idx + marker.length)}`
  if (absOrRel.includes('covers/')) {
    return `/api/media/covers/${absOrRel.split('covers/').pop()}`
  }
  if (absOrRel.includes('produced/')) {
    return `/api/media/produced/${absOrRel.split('produced/').pop()}`
  }
  return undefined
}

function getCoverData(video: Video): CoverImage | null {
  const raw = video.cover_suggestions
  if (raw && !Array.isArray(raw)) {
    const c = raw as CoverImage
    if (c.image_url || c.cover_text) return c
  }
  if (video.cover_image_path || video.cover_main_text) {
    return {
      title: video.cover_title,
      cover_text: video.cover_main_text || '',
      cover_subtitle: video.cover_subtitle,
      image_url: mediaUrlFromPath(video.cover_image_path),
    }
  }
  return null
}

function getProducedUrl(video: Video): string | undefined {
  return video.produced_url || mediaUrlFromPath(video.produced_path)
}

async function copyText(text: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    const el = document.createElement('textarea')
    el.value = text
    document.body.appendChild(el)
    el.select()
    document.execCommand('copy')
    document.body.removeChild(el)
  }
}

function PlatformCopyCard({
  label,
  data,
}: {
  label: string
  data?: PlatformPublishCopy
}) {
  if (!data?.title) return null
  const tagsLine = (data.tags || []).map((t) => `#${t}`).join(' ')
  const full = [data.title, data.content, tagsLine].filter(Boolean).join('\n\n')

  return (
    <div className="rounded-xl border border-gray-800 bg-gray-950/40 p-4 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h4 className="text-sm font-semibold">{label}</h4>
        <button
          type="button"
          onClick={() => copyText(full)}
          className="btn-secondary text-xs inline-flex items-center gap-1"
        >
          <Copy size={12} />复制全部
        </button>
      </div>
      <div className="space-y-2 text-sm">
        <p>
          <span className="text-gray-500">标题：</span>
          <span className="text-amber-200">{data.title}</span>
          <button
            type="button"
            onClick={() => copyText(data.title)}
            className="ml-2 text-[10px] text-gray-500 hover:text-gray-300"
          >
            复制
          </button>
        </p>
        <p className="text-gray-300 whitespace-pre-wrap leading-relaxed text-xs">
          {data.content}
        </p>
        {data.tags && data.tags.length > 0 && (
          <div className="space-y-1">
            <div className="flex items-center justify-between gap-2">
              <span className="text-gray-500 text-xs">标签</span>
              <button
                type="button"
                onClick={() => copyText(tagsLine)}
                className="text-[10px] text-gray-500 hover:text-gray-300 inline-flex items-center gap-1"
              >
                <Copy size={10} />复制标签
              </button>
            </div>
            <p className="text-xs text-brand-300 select-all break-all leading-relaxed font-mono bg-gray-900/60 rounded-lg px-2.5 py-2 border border-gray-800">
              {tagsLine}
            </p>
          </div>
        )}
        {data.match_key && (
          <p className="text-[10px] text-gray-600">复盘键：{data.match_key}</p>
        )}
      </div>
    </div>
  )
}

function pickScriptText(s: Script | null, version: ScriptVersion): string {
  if (!s) return ''
  if (version === 'short') return s.short_script || s.medium_script || s.long_script || ''
  if (version === 'long') return s.long_script || s.medium_script || s.short_script || ''
  return s.medium_script || s.short_script || s.long_script || ''
}

async function loadOrGenerateScript(topicId: number): Promise<Script> {
  const existing = await scriptsApi.latest(topicId)
  if (existing) return existing
  return scriptsApi.generate(topicId)
}

export default function Videos() {
  const location = useLocation()
  const navState = location.state as {
    topic?: Topic
    script?: Script
    scriptVersion?: ScriptVersion
    scriptText?: string
  } | null

  const [videos, setVideos] = useState<Video[]>([])
  const [topics, setTopics] = useState<Topic[]>([])
  const [selectedTopicId, setSelectedTopicId] = useState<number | ''>('')
  const [linkedScript, setLinkedScript] = useState<Script | null>(null)
  const [scriptVersion, setScriptVersion] = useState<ScriptVersion>('medium')
  const [selected, setSelected] = useState<Video | null>(null)
  const [uploading, setUploading] = useState(false)
  const [producing, setProducing] = useState(false)
  const [loadingScript, setLoadingScript] = useState(false)
  const [error, setError] = useState('')
  const [script, setScript] = useState('')
  const [topic, setTopic] = useState('')
  const [pendingFile, setPendingFile] = useState<File | null>(null)
  const [coverTemplate, setCoverTemplate] = useState<CoverTemplateInfo | null>(null)
  const [registering, setRegistering] = useState(false)
  const [registerMsg, setRegisterMsg] = useState('')
  const fileRef = useRef<HTMLInputElement>(null)
  const appliedNav = useRef(false)

  const load = () => videosApi.list().then(setVideos)
  useEffect(() => {
    load()
    topicsApi.list(50).then((list) =>
      setTopics(list.filter((t) => t.status === 'approved')),
    )
    coversApi.template().then(setCoverTemplate).catch(() => setCoverTemplate(null))
  }, [])

  // 从选题页跳转过来时自动带入并准备口播文案
  useEffect(() => {
    if (appliedNav.current || !navState?.topic) return
    appliedNav.current = true
    setSelectedTopicId(navState.topic.id)
    setTopic(navState.topic.title)
    if (navState.script) {
      setLinkedScript(navState.script)
      const ver = navState.scriptVersion || 'medium'
      setScriptVersion(ver)
      setScript(navState.scriptText || pickScriptText(navState.script, ver))
      return
    }
    setLoadingScript(true)
    loadOrGenerateScript(navState.topic.id)
      .then((s) => {
        setLinkedScript(s)
        setScript(pickScriptText(s, 'medium'))
      })
      .catch((e: unknown) => {
        setError(e instanceof Error ? e.message : '口播文案准备失败')
      })
      .finally(() => setLoadingScript(false))
  }, [navState])

  useEffect(() => {
    if (selected) {
      setScript(selected.original_script || script)
      setTopic(selected.topic || topic)
    }
  }, [selected?.id])

  const onSelectTopic = async (idStr: string) => {
    if (!idStr) {
      setSelectedTopicId('')
      setLinkedScript(null)
      setTopic('')
      setScript('')
      return
    }
    const id = Number(idStr)
    setSelectedTopicId(id)
    const t = topics.find((x) => x.id === id)
    setTopic(t?.title || '')
    setLoadingScript(true)
    setError('')
    try {
      const s = await loadOrGenerateScript(id)
      setLinkedScript(s)
      setScript(pickScriptText(s, scriptVersion))
    } catch (e: unknown) {
      setLinkedScript(null)
      setScript('')
      setError(e instanceof Error ? e.message : '口播文案准备失败')
    } finally {
      setLoadingScript(false)
    }
  }

  const onChangeVersion = (ver: ScriptVersion) => {
    setScriptVersion(ver)
    if (linkedScript) setScript(pickScriptText(linkedScript, ver))
  }

  const pickFile = (file: File) => {
    setPendingFile(file)
    setError('')
  }

  const upload = async () => {
    if (!pendingFile) {
      setError('请先选择视频文件')
      return
    }
    if (!script.trim()) {
      setError('请先选择选题，系统将自动准备口播文案')
      return
    }
    setUploading(true)
    setError('')
    try {
      const v = await videosApi.upload(pendingFile, script, topic)
      setVideos((prev) => [v, ...prev])
      setSelected(v)
      setPendingFile(null)
      if (fileRef.current) fileRef.current.value = ''
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '上传失败')
    } finally {
      setUploading(false)
    }
  }

  const produce = async () => {
    if (!selected) return
    setProducing(true)
    setError('')
    try {
      const v = await videosApi.produce(selected.id, {
        original_script: script || undefined,
        topic: topic || undefined,
      })
      setVideos((prev) => prev.map((x) => (x.id === v.id ? v : x)))
      setSelected(v)
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : '生产流程失败'
      // 前端超时后，后端可能仍已跑完（尤其本地 Whisper 较慢）
      if (/timeout/i.test(msg)) {
        try {
          const latest = await videosApi.get(selected.id)
          if (latest.produced_path || latest.subtitle_srt || latest.cover_image_path || latest.score != null) {
            setVideos((prev) => prev.map((x) => (x.id === latest.id ? latest : x)))
            setSelected(latest)
            setError('')
            return
          }
        } catch {
          /* ignore refetch failure */
        }
        setError('生产耗时较长已超时。若列表里已有字幕/封面，刷新后即可查看；也可再点一次开始生产。')
        return
      }
      setError(msg)
    } finally {
      setProducing(false)
    }
  }

  const registerForAnalytics = async () => {
    if (!selected?.platform_copy) return
    setRegistering(true)
    setRegisterMsg('')
    setError('')
    try {
      const rows = await analyticsApi.registerFromVideo(selected.id)
      setRegisterMsg(`已登记 ${rows.length} 条到复盘表，可用标题/match_key 回流数据`)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '登记复盘失败')
    } finally {
      setRegistering(false)
    }
  }

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault()
    const file = e.dataTransfer.files[0]
    if (file) pickFile(file)
  }

  const analysis = selected?.analysis_result
  const cover = selected ? getCoverData(selected) : null
  const producedUrl = selected ? getProducedUrl(selected) : undefined

  return (
    <div className="p-6 flex gap-6 h-full">
      <div className="w-80 shrink-0 space-y-4 overflow-y-auto">
        <div>
          <h1 className="text-lg font-bold">短视频生产</h1>
          <p className="text-xs text-gray-500 mt-1">选题文案 → 上传视频 → 字幕 / 封面 / 成品</p>
        </div>

        {coverTemplate?.ready && (
          <div className="space-y-2">
            <label className="text-xs text-gray-500">通用抖音封面母版（固定，不可选）</label>
            <div className="rounded-xl border border-gray-800 bg-gray-900/60 p-3">
              <img
                src={`${coverTemplate.preview_url || coverTemplate.image_url}?t=${Date.now()}`}
                alt="通用封面母版"
                className="w-full rounded-lg border border-gray-800"
              />
              <p className="text-[11px] text-gray-500 mt-2 leading-relaxed">
                {coverTemplate.description || '本人出镜 + 背景 + 选题问题（示例）'}
              </p>
            </div>
          </div>
        )}

        <div className="space-y-2">
          <label className="text-xs text-gray-500">选择选题（自动带出口播文案）</label>
          <select
            value={selectedTopicId}
            onChange={(e) => onSelectTopic(e.target.value)}
            className="w-full bg-gray-900 border border-gray-800 rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-brand-500"
          >
            <option value="">请选择已有选题...</option>
            {topics.map((t) => (
              <option key={t.id} value={t.id}>{t.title}</option>
            ))}
          </select>
          {loadingScript && <p className="text-xs text-gray-500">正在准备口播文案...</p>}
        </div>

        {linkedScript && (
          <div className="space-y-2">
            <label className="text-xs text-gray-500">文案版本</label>
            <div className="flex gap-1">
              {([
                ['short', '30秒'],
                ['medium', '60秒'],
                ['long', '3分钟'],
              ] as const).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => onChangeVersion(key)}
                  className={`flex-1 text-xs py-1.5 rounded-lg border transition-colors ${
                    scriptVersion === key
                      ? 'border-brand-500 bg-brand-500/10 text-brand-300'
                      : 'border-gray-800 text-gray-500 hover:border-gray-700'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="space-y-2">
          <label className="text-xs text-gray-500">主题</label>
          <input
            value={topic}
            readOnly
            placeholder="选择选题后自动填入"
            className="w-full bg-gray-900/60 border border-gray-800 rounded-lg px-3 py-2 text-sm text-gray-300"
          />
        </div>

        <div className="space-y-2">
          <label className="text-xs text-gray-500">口播文案（来自选题，可微调）</label>
          <textarea
            value={script}
            onChange={(e) => setScript(e.target.value)}
            rows={8}
            placeholder="选择选题后自动带出已保存的口播文案"
            className="w-full bg-gray-900 border border-gray-800 rounded-lg px-3 py-2 text-sm leading-relaxed focus:outline-none focus:border-brand-500 resize-none"
          />
        </div>

        <div
          onDrop={onDrop}
          onDragOver={(e) => e.preventDefault()}
          onClick={() => fileRef.current?.click()}
          className="border-2 border-dashed border-gray-700 rounded-xl p-5 text-center cursor-pointer hover:border-brand-500 transition-colors"
        >
          <input
            ref={fileRef}
            type="file"
            accept="video/*"
            className="hidden"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) pickFile(f) }}
          />
          <Upload size={22} className="mx-auto text-gray-500 mb-2" />
          {pendingFile ? (
            <p className="text-sm text-brand-300 truncate px-2">{pendingFile.name}</p>
          ) : (
            <>
              <p className="text-sm text-gray-400">拖放或点击选择视频</p>
              <p className="text-xs text-gray-600 mt-1">mp4 / mov / avi</p>
            </>
          )}
        </div>

        <button
          onClick={upload}
          disabled={uploading || !pendingFile}
          className="btn-primary w-full flex items-center justify-center gap-2"
        >
          {uploading ? <><Spinner size={14} />上传中...</> : '上传视频'}
        </button>

        {error && (
          <div className="flex items-start gap-2 text-red-400 text-sm bg-red-900/20 rounded-lg p-3">
            <AlertCircle size={14} className="mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="space-y-2 pt-2 border-t border-gray-800">
          {videos.map((v) => (
            <button
              key={v.id}
              onClick={() => setSelected(v)}
              className={`w-full text-left p-3 rounded-xl border transition-all ${
                selected?.id === v.id
                  ? 'border-brand-500 bg-brand-500/5'
                  : 'border-gray-800 bg-gray-900 hover:border-gray-700'
              }`}
            >
              <div className="flex items-center gap-2">
                <Play size={12} className="text-gray-400" />
                <p className="text-xs truncate flex-1">{v.original_filename ?? `视频 #${v.id}`}</p>
                {v.score != null && (
                  <span className={`text-xs font-bold ${v.score >= 80 ? 'text-green-400' : v.score >= 60 ? 'text-amber-400' : 'text-red-400'}`}>
                    {Math.round(v.score)}
                  </span>
                )}
              </div>
              <div className="flex gap-2 mt-1 ml-5 text-[10px] text-gray-600">
                {v.topic && <span className="truncate max-w-[120px]">{v.topic}</span>}
                {v.produced_path && <span className="text-green-500">成品</span>}
                {v.platform_copy && <span className="text-brand-400">发布文案</span>}
                {v.subtitle_srt && <span>字幕</span>}
                {getCoverData(v) && <span>封面</span>}
              </div>
            </button>
          ))}
        </div>
      </div>

      {selected ? (
        <div className="flex-1 space-y-5 overflow-y-auto">
          <div className="flex items-center justify-between gap-4">
            <div>
              <h1 className="text-lg font-bold">{selected.original_filename ?? `视频 #${selected.id}`}</h1>
              <p className="text-sm text-gray-400">
                {selected.topic && <span className="mr-3">主题：{selected.topic}</span>}
                {selected.duration != null && <span>时长：{Math.round(selected.duration)}秒</span>}
              </p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              {analysis?.publish_ready && (
                <span className="flex items-center gap-1 text-green-400 text-sm mr-2">
                  <CheckCircle size={15} />可发布
                </span>
              )}
              <button onClick={produce} disabled={producing} className="btn-primary flex items-center gap-2">
                {producing ? (
                  <><Loader2 size={14} className="animate-spin" />生产中（字幕→封面→成品→发布文案）...</>
                ) : (
                  '开始生产'
                )}
              </button>
            </div>
          </div>

          {producing && (
            <div className="card flex flex-col items-center py-10 gap-3">
              <Spinner size={28} />
              <p className="text-sm text-gray-400">流水线：ASR → 对齐 → 字幕 → Seedream封面 → 合成成品 → 质检 → 抖音/小红书文案</p>
              <p className="text-xs text-gray-600">本地 Whisper + 合成可能需要几分钟</p>
            </div>
          )}

          {producedUrl && (
            <div className="card space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold flex items-center gap-2">
                  <Play size={14} />成品视频（封面片头 + 烧录字幕）
                </h3>
                <a href={producedUrl} download className="btn-secondary text-xs flex items-center gap-1">
                  <Download size={12} />下载成品
                </a>
              </div>
              <video
                key={producedUrl}
                src={producedUrl}
                controls
                className="w-full max-h-[520px] rounded-lg bg-black border border-gray-800"
              />
            </div>
          )}

          {analysis && (
            <div className="card">
              <div className="flex items-center justify-around py-2 flex-wrap gap-4">
                <ScoreRing score={analysis.score} label="综合" />
                <ScoreRing score={analysis.hook_score} label="Hook" />
                <ScoreRing score={analysis.authenticity_score ?? analysis.content_score} label="真实性" />
                <ScoreRing score={analysis.viewpoint_score ?? 0} label="个人观点" />
                <ScoreRing score={analysis.value_score ?? 0} label="明确价值" />
                <ScoreRing score={analysis.info_density_score ?? 0} label="信息密度" />
              </div>
            </div>
          )}

          {analysis && (
            <div className="grid grid-cols-2 gap-4">
              <div className="card">
                <h3 className="text-sm font-semibold text-red-400 mb-3">问题</h3>
                {analysis.problems.length === 0 ? (
                  <p className="text-xs text-gray-500">暂无明显问题</p>
                ) : (
                  <ul className="space-y-2">
                    {analysis.problems.map((p, i) => (
                      <li key={i} className="flex items-start gap-2 text-sm">
                        <AlertCircle size={13} className="text-red-400 mt-0.5 shrink-0" />
                        {p}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div className="card">
                <h3 className="text-sm font-semibold text-brand-400 mb-3">建议</h3>
                <ul className="space-y-2">
                  {analysis.suggestions.map((s, i) => (
                    <li key={i} className="flex items-start gap-2 text-sm">
                      <CheckCircle size={13} className="text-brand-400 mt-0.5 shrink-0" />
                      {s}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {selected.subtitle_srt && (
            <div className="card space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold flex items-center gap-2">
                  <Subtitles size={14} />字幕产物
                </h3>
                <div className="flex gap-2">
                  <a href={videosApi.subtitleSrtUrl(selected.id)} className="btn-secondary text-xs flex items-center gap-1" download>
                    <Download size={12} />SRT
                  </a>
                  <a href={videosApi.subtitleAssUrl(selected.id)} className="btn-secondary text-xs flex items-center gap-1" download>
                    <Download size={12} />ASS
                  </a>
                </div>
              </div>
              {selected.keywords && selected.keywords.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {selected.keywords.map((k) => (
                    <span key={k} className="text-xs px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/20">
                      {k}
                    </span>
                  ))}
                </div>
              )}
              <pre className="text-xs text-gray-400 bg-gray-950/50 rounded-lg p-3 max-h-48 overflow-y-auto whitespace-pre-wrap">
                {selected.subtitle_srt}
              </pre>
            </div>
          )}

          {cover && (
            <div className="card space-y-3">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <Image size={14} />封面图
              </h3>
              {cover.image_url ? (
                <div className="flex flex-col sm:flex-row gap-4 items-start">
                  <img
                    src={cover.image_url}
                    alt={cover.cover_text}
                    className="w-48 rounded-lg border border-gray-800 shadow-lg"
                  />
                  <div className="space-y-2 text-sm flex-1">
                    {cover.title && <p><span className="text-gray-500">标题：</span>{cover.title}</p>}
                    <p><span className="text-gray-500">封面文案：</span>
                      <span className="text-amber-300 font-medium">{cover.cover_text}</span>
                      {cover.cover_subtitle ? ` · ${cover.cover_subtitle}` : ''}
                    </p>
                    {cover.description && <p className="text-xs text-gray-400">{cover.description}</p>}
                    <a
                      href={cover.image_url}
                      download
                      className="btn-secondary text-xs inline-flex items-center gap-1"
                    >
                      <Download size={12} />下载封面
                    </a>
                  </div>
                </div>
              ) : (
                <p className="text-sm text-gray-400">封面文案：{cover.cover_text}</p>
              )}
            </div>
          )}

          {selected.platform_copy && (selected.platform_copy.douyin || selected.platform_copy.xiaohongshu) && (
            <div className="card space-y-4">
              <div className="flex items-center justify-between gap-3 flex-wrap">
                <div>
                  <h3 className="text-sm font-semibold">发布文案（抖音 / 小红书）</h3>
                  {selected.platform_copy.core_point && (
                    <p className="text-xs text-gray-500 mt-1">
                      核心观点：{selected.platform_copy.core_point}
                    </p>
                  )}
                </div>
                <button
                  type="button"
                  onClick={registerForAnalytics}
                  disabled={registering}
                  className="btn-secondary text-xs inline-flex items-center gap-1"
                >
                  {registering ? <Loader2 size={12} className="animate-spin" /> : null}
                  登记到复盘表
                </button>
              </div>
              {registerMsg && <p className="text-xs text-green-400">{registerMsg}</p>}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <PlatformCopyCard label="抖音" data={selected.platform_copy.douyin} />
                <PlatformCopyCard label="小红书" data={selected.platform_copy.xiaohongshu} />
              </div>
            </div>
          )}

          {(selected.aligned_script || selected.original_script || selected.transcript) && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {(selected.aligned_script || selected.original_script) && (
                <div className="card space-y-2">
                  <h3 className="text-sm font-semibold">对齐后字幕文案（以实际口播为准）</h3>
                  <p className="text-sm text-gray-300 whitespace-pre-wrap leading-relaxed">
                    {selected.aligned_script || selected.original_script}
                  </p>
                </div>
              )}
              {selected.transcript && (
                <div className="card space-y-2">
                  <h3 className="text-sm font-semibold">ASR 原文</h3>
                  <p className="text-sm text-gray-400 whitespace-pre-wrap leading-relaxed">
                    {selected.transcript}
                  </p>
                </div>
              )}
            </div>
          )}

          {!analysis && !producing && (
            <div className="card text-center py-12 text-gray-500">
              <p className="text-sm">确认选题文案后点击「开始生产」</p>
              <p className="text-xs mt-2 text-gray-600">系统将：ASR → 文案对齐 → 生成字幕 → 封面方案 → 内容质检</p>
            </div>
          )}
        </div>
      ) : (
        <div className="flex-1 flex items-center justify-center text-gray-500">
          <div className="text-center space-y-2">
            <p>先选选题带出文案，再上传视频</p>
            <p className="text-xs text-gray-600">或从左侧历史视频中选择</p>
          </div>
        </div>
      )}
    </div>
  )
}
