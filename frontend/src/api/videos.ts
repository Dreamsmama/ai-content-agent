import client from './client'
import type { Video } from '../types'

export const videosApi = {
  upload: (file: File, originalScript?: string, topic?: string): Promise<Video> => {
    const form = new FormData()
    form.append('file', file)
    if (originalScript?.trim()) form.append('original_script', originalScript.trim())
    if (topic?.trim()) form.append('topic', topic.trim())
    return client.post('/videos/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
    }).then((r) => r.data)
  },

  /** 完整生产：ASR → 对齐 → 字幕 → 封面 → 成品 → 质检 → 抖音/小红书文案 */
  produce: (
    id: number,
    payload?: { original_script?: string; topic?: string },
  ): Promise<Video> =>
    client.post(`/videos/produce/${id}`, payload ?? {}, { timeout: 900000 }).then((r) => r.data),

  review: (id: number): Promise<Video> =>
    client.post(`/videos/review/${id}`, {}, { timeout: 900000 }).then((r) => r.data),

  list: (): Promise<Video[]> =>
    client.get('/videos').then((r) => r.data),

  get: (id: number): Promise<Video> =>
    client.get(`/videos/${id}`).then((r) => r.data),

  subtitleSrtUrl: (id: number) => `/api/videos/${id}/subtitles.srt`,
  subtitleAssUrl: (id: number) => `/api/videos/${id}/subtitles.ass`,
}
