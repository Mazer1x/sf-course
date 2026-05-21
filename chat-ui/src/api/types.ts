/* ── Types mirroring api/src/survey/schemas.py ── */

export interface ButtonResponse {
  text: string
  action: string // "goto" | "answer" | "toggle"
  target?: string | null
  key?: string | null
  value?: string | null
  cls?: string | null
}

export interface QuestionResponse {
  text: string
  hint?: string | null
  input_enabled: boolean
  input_key?: string | null
  buttons: ButtonResponse[]
  step_type?: string | null
  file_key?: string | null
}

export interface SummaryRow {
  label: string
  key: string
  value: string
}

export interface SessionStateResponse {
  session_id: string
  state: string
  stage: string
  progress: number
  question: QuestionResponse
  can_go_back: boolean
  prev_state?: string | null
  answers: Record<string, string>
  summary?: SummaryRow[] | null
  requires_auth?: boolean
}

export interface UserResponse {
  id: number
  email: string
}

export interface ErrorResponse {
  code: string
  message: string
  details: Record<string, unknown>
}

export interface UploadFileResponse {
  file_name: string
  file_key: string
  url: string
  img?: {
    source: string
    description?: string | null
  } | null
}

export interface VersionStatusData {
  can_go_back: boolean
  can_go_forward: boolean
  is_generation_locked: boolean
  pointer: string
  stack_size: number
  url: string
}

export interface VersionStatusResponse {
  success: boolean
  data: VersionStatusData
}

export interface VersionActionResponse {
  success: boolean
  commit?: string
  pointer?: string
  url?: string
  error?: { code: string; message: string }
}
