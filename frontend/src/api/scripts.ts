import client from './client'
import type { Script } from '../types'

export interface ScriptWithTopic extends Script {
  topic_title: string
}

export const scriptsApi = {
  generate: (topicId: number): Promise<Script> =>
    client.post('/scripts/generate', { topic_id: topicId }, { timeout: 180000 }).then((r) => r.data),

  list: (limit = 50): Promise<ScriptWithTopic[]> =>
    client.get('/scripts', { params: { limit } }).then((r) => r.data),

  byTopic: (topicId: number): Promise<Script[]> =>
    client.get(`/scripts/by-topic/${topicId}`).then((r) => r.data),

  latest: (topicId: number): Promise<Script | null> =>
    client.get(`/scripts/latest/${topicId}`).then((r) => r.data),
}
