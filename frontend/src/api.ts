export type User = { id: number; name: string; email: string }
export type Workspace = { id: number; name: string; role: string }
export type DocumentRecord = { id: number; name: string; status: string; error: string | null }
export type Evidence = { id: number; name: string; page: number; text: string; section?: string | null }
export type Finding = {
  claim: string
  evidence_id: number
  quote: string
  severity?: string
  mitigation?: string
}
export type Decision = {
  reviewer: string
  reviewer_id: number
  decision: string
  note: string
  created: string
}
export type Report = {
  summary: string
  findings: Finding[]
  limitations: string[]
  evidence: Evidence[]
}
export type Run = {
  id: number
  prompt: string
  status: string
  provider: string
  stages: string[]
  timeline: {
    name: string
    status: string
    duration_ms?: number
    started: string
    error?: string | null
  }[]
  author_id: number
  previous_run_id: number | null
  revision_id?: number | null
  decision?: Decision | null
  report: Report | null
  error: string | null
  created: string
}
export type Audit = {
  id: number
  action: string
  created: string
  actor: string
  target_type: string | null
  target_id: number | null
  outcome: string | null
}

let token = ''
let refresh: Promise<boolean> | undefined
export function setToken(value: string) {
  token = value
}
export async function restore() {
  refresh ??= fetch('/api/v1/auth/refresh', {
    method: 'POST',
    headers: { 'X-Aureon-Client': 'browser' },
  })
    .then(async (response) => {
      token = response.ok ? (await response.json()).access_token : ''
      return response.ok
    })
    .finally(() => {
      refresh = undefined
    })
  return refresh
}
export async function api<T>(path: string, options: RequestInit = {}, retry = true): Promise<T> {
  const sent = token
  const headers = new Headers(options.headers)
  headers.set('X-Aureon-Client', 'browser')
  if (token) headers.set('Authorization', 'Bearer ' + token)
  if (options.body && !(options.body instanceof FormData))
    headers.set('Content-Type', 'application/json')
  const response = await fetch('/api/v1' + path, { ...options, headers })
  if (
    response.status === 401 &&
    retry &&
    !path.startsWith('/auth/') &&
    ((token && token !== sent) || (await restore()))
  )
    return api(path, options, false)
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    if ([502, 503, 504].includes(response.status) && typeof body.detail !== 'string')
      throw new Error(
        'The service may be resuming after idle suspension. Wait about a minute and try again.',
      )
    throw new Error(
      typeof body.detail === 'string' ? body.detail : 'The request could not be completed.',
    )
  }
  if (response.status === 204) return undefined as T
  if (response.headers.get('content-type')?.includes('application/pdf'))
    return (await response.blob()) as T
  return response.json()
}

export async function uploadFile(
  path: string,
  file: File,
  progress: (percent: number) => void,
  retry = true,
): Promise<void> {
  const sent = token
  const response = await new Promise<{ status: number; detail?: string }>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', '/api/v1' + path)
    xhr.timeout = 120_000
    xhr.responseType = 'json'
    xhr.setRequestHeader('X-Aureon-Client', 'browser')
    if (sent) xhr.setRequestHeader('Authorization', 'Bearer ' + sent)
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) progress(Math.round((event.loaded * 100) / event.total))
    }
    xhr.onload = () => resolve({ status: xhr.status, detail: xhr.response?.detail })
    xhr.onerror = xhr.ontimeout = () => reject(new Error('The upload connection was interrupted.'))
    const body = new FormData()
    body.append('file', file)
    xhr.send(body)
  })
  if (response.status === 401 && retry && ((token && token !== sent) || (await restore())))
    return uploadFile(path, file, progress, false)
  if (response.status !== 202) throw new Error(response.detail || 'The file could not be uploaded.')
}
