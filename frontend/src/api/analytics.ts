import client from './client'
import type { AnalyticsSummary, Content } from '../types'

export const analyticsApi = {
  summary: (): Promise<AnalyticsSummary> =>
    client.get('/analytics/summary').then((r) => r.data),

  listContents: (limit = 20, offset = 0): Promise<Content[]> =>
    client.get('/analytics/contents', { params: { limit, offset } }).then((r) => r.data),

  /** @deprecated 兼容旧调用 */
  contents: (limit = 20): Promise<Content[]> =>
    client.get('/analytics/contents', { params: { limit } }).then((r) => r.data),

  createContent: (data: Partial<Content> & { title: string }): Promise<Content> =>
    client.post('/analytics/contents', data).then((r) => r.data),

  updateContent: (id: number, data: Partial<Content>): Promise<Content> =>
    client.patch(`/analytics/contents/${id}`, data).then((r) => r.data),

  /** 从视频 platform_copy 登记到复盘表 */
  registerFromVideo: (
    videoId: number,
    payload?: { platforms?: string[]; publish_time?: string },
  ): Promise<Content[]> =>
    client.post(`/analytics/contents/from-video/${videoId}`, payload ?? {}).then((r) => r.data),

  /** 按标题或 match_key 查找，供平台数据回流对齐 */
  lookup: (params: {
    title?: string
    match_key?: string
    platform?: string
  }): Promise<Content | null> =>
    client.get('/analytics/contents/lookup', { params }).then((r) => r.data),
}
