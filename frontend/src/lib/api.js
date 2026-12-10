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
