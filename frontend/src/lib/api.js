// Backend URL. Set VITE_API_BASE_URL in frontend/.env for deployments.
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '')

// One id per browser tab, so each visitor gets their own chat history.
export function getSessionId() {
  const KEY = 'saarthi-session-id'
  try {
    let id = sessionStorage.getItem(KEY)
    if (!id) {
      id = crypto.randomUUID()
      sessionStorage.setItem(KEY, id)
    }
    return id
  } catch {
    return 'anonymous'
  }
}

// A response with an error status. `detail` is the server's message for the user, if any.
export class ApiError extends Error {
  constructor(status, detail) {
    super(detail || `Request failed (${status})`)
    this.status = status
    this.detail = detail
  }
}

async function postChat(path, message, language, signal) {
  const body = new FormData()
  body.append('message', message)
  body.append('language', language)
  body.append('session_id', getSessionId())
  const response = await fetch(`${API_BASE_URL}${path}`, { method: 'POST', body, signal })
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    throw new ApiError(response.status, typeof data?.detail === 'string' ? data.detail : null)
  }
  return response
}

// The whole answer in one response.
export async function sendChat(message, language, signal) {
  const response = await postChat('/chat', message, language, signal)
  return response.json()
}

// The answer as server-sent events. Calls onSources, then onDelta for each piece of
// text, then onDone or onError. Throws if the request fails or the stream stops early.
export async function streamChat(message, language, { onSources, onDelta, onDone, onError, signal }) {
  const response = await postChat('/chat/stream', message, language, signal)
  const handlers = { sources: onSources, delta: onDelta, done: onDone, error: onError }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let finished = false

  try {
    for (;;) {
      const { done, value } = await reader.read()
      if (done) break
      // A chunk can end in the middle of a line, or of a multi-byte character.
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop()
      for (const line of lines) {
        if (!line.startsWith('data:')) continue
        const event = JSON.parse(line.slice(5))
        if (event.type === 'done' || event.type === 'error') finished = true
        handlers[event.type]?.(event)
      }
    }
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
  if (!finished) throw new Error('The answer stream stopped early')
}
