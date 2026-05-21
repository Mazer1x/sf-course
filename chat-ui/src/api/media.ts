const MEDIA_API_BASE = '/api/v1/media'
const POLL_INTERVAL_MS = 2500

export interface PhotoResult {
  url: string
  thumb_url: string
  alt: string
  author: string
  author_url: string
}

export interface ImageJob {
  thread_id: string
  run_id: string
  status: string
}

export interface VideoJob {
  job_id: string
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${MEDIA_API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${MEDIA_API_BASE}${path}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}

export async function searchPhotos(
  query: string,
  perPage = 8,
  orientation?: string,
  sessionId?: string,
): Promise<PhotoResult[]> {
  const data = await post<{ photos: PhotoResult[] }>('/search-photos', {
    query,
    per_page: perPage,
    orientation,
    session_id: sessionId ?? null,
  })
  return data.photos
}

export async function startImageGeneration(prompt: string): Promise<ImageJob> {
  return post<ImageJob>('/generate-image', { prompt })
}

export async function pollImageGeneration(
  job: ImageJob,
  signal: AbortSignal,
): Promise<string> {
  while (!signal.aborted) {
    await new Promise(r => setTimeout(r, POLL_INTERVAL_MS))
    if (signal.aborted) break
    const status = await get<{ status: string; image_url?: string; error?: string }>(
      `/image-status/${job.thread_id}/${job.run_id}`,
    )
    if (status.status === 'success' && status.image_url) return status.image_url
    if (status.status === 'error') throw new Error(status.error ?? 'Image generation failed')
  }
  throw new DOMException('Aborted', 'AbortError')
}

export async function startVideoGeneration(
  prompt: string,
  aspectRatio = '16:9',
  duration = 6,
): Promise<VideoJob> {
  return post<VideoJob>('/generate-video', { prompt, aspect_ratio: aspectRatio, duration })
}

export async function pollVideoGeneration(
  job: VideoJob,
  signal: AbortSignal,
): Promise<string> {
  while (!signal.aborted) {
    await new Promise(r => setTimeout(r, POLL_INTERVAL_MS))
    if (signal.aborted) break
    const status = await get<{ status: string; video_url?: string; error?: string }>(
      `/video-status/${job.job_id}`,
    )
    if (status.status === 'done' && status.video_url) return status.video_url
    if (status.status === 'error') throw new Error(status.error ?? 'Video generation failed')
  }
  throw new DOMException('Aborted', 'AbortError')
}

export async function describeImage(url: string): Promise<string | null> {
  try {
    const data = await post<{ description: string | null }>('/describe-image', { url })
    return data.description ?? null
  } catch {
    return null
  }
}
