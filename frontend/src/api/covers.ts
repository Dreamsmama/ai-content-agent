import client from './client'
import type { Cover } from '../types'

export type CoverTemplateInfo = {
  ready: boolean
  image_url?: string | null
  preview_url?: string | null
  description?: string
}

export const coversApi = {
  generate: (topicId: number, scriptPreview = ''): Promise<Cover> =>
    client.post('/covers/generate', { topic_id: topicId, script_preview: scriptPreview }).then((r) => r.data),

  template: (): Promise<CoverTemplateInfo> =>
    client.get('/covers/template').then((r) => r.data),
}
