export interface Topic {
  id: number
  title: string
  hook?: string
  reason?: string
  target_audience?: string
  hot_score: number
  personal_fit: number
  story_score: number
  business_value?: string
  business_value_score: number
  recommended_angle?: string
  why_me?: string
  why_stop?: string
  story_angle?: string
  needs_review: boolean
  risk_check?: string
  status: 'pending' | 'approved' | 'rejected' | 'used'
  created_at: string
}

export interface Script {
  id: number
  topic_id: number
  short_script?: string
  medium_script?: string
  long_script?: string
  created_at: string
}

export interface VideoAnalysis {
  score: number
  hook_score: number
  authenticity_score?: number
  viewpoint_score?: number
  value_score?: number
  info_density_score?: number
  content_score: number
  expression_score: number
  problems: string[]
  suggestions: string[]
  transcript_preview?: string
  duration_seconds?: number
  has_subtitle?: boolean
  info_density?: string
  publish_ready: boolean
  alignment_corrections?: string[]
  keywords?: string[]
}

export interface CoverImage {
  title?: string
  cover_text: string
  cover_subtitle?: string
  description?: string
  image_path?: string
  image_url?: string
}

export interface CoverSuggestion {
  title: string
  cover_text: string
  cover_subtitle?: string
  description: string
  style?: string
  image_prompt?: string
  image_url?: string
}

export interface PlatformPublishCopy {
  title: string
  content: string
  tags: string[]
  match_key?: string
  platform?: string
}

export interface PlatformCopy {
  douyin?: PlatformPublishCopy
  xiaohongshu?: PlatformPublishCopy
  core_point?: string
  meta?: {
    topic?: string
    generated_at?: string
    source?: string
    platforms?: string[]
    match_keys?: string[]
  }
}

export interface Video {
  id: number
  file_path: string
  original_filename?: string
  original_script?: string
  topic?: string
  duration?: number
  transcript?: string
  asr_segments?: { start: number; end: number; text: string }[]
  aligned_script?: string
  subtitle_srt?: string
  subtitle_ass?: string
  keywords?: string[]
  cover_image_path?: string
  cover_title?: string
  cover_main_text?: string
  cover_subtitle?: string
  cover_suggestions?: CoverImage | CoverSuggestion[]
  produced_path?: string
  produced_url?: string
  platform_copy?: PlatformCopy
  score?: number
  analysis_result?: VideoAnalysis
  created_at: string
}

export interface Cover {
  id: number
  topic_id: number
  suggestions: CoverSuggestion[]
  created_at: string
}

export interface Content {
  id: number
  title: string
  script?: string
  video_path?: string
  topic_id?: number
  video_id?: number
  platform?: string
  body?: string
  tags?: string[]
  match_key?: string
  external_id?: string
  publish_time?: string
  views: number
  likes: number
  comments: number
  completion_rate: number
  created_at: string
}

export interface AnalyticsSummary {
  total_contents: number
  total_views: number
  total_likes: number
  avg_completion_rate: number
  avg_score: number
  top_topics: { title: string; views: number }[]
  content_by_direction: { direction: string; count: number }[]
}
