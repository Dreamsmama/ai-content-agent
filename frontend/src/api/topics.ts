import client from './client'
import type { Topic } from '../types'

export const topicsApi = {
  list: (limit = 20): Promise<Topic[]> =>
    client.get('/topics', { params: { limit } }).then((r) => r.data),

  generate: (count = 10, keywords?: string[]): Promise<Topic[]> =>
    client.post('/topics/generate', { count, keywords }).then((r) => r.data),

  updateStatus: (id: number, status: Topic['status']): Promise<Topic> =>
    client.patch(`/topics/${id}`, { status }).then((r) => r.data),
}
