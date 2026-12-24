const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export function getToken() {
  return localStorage.getItem('twiggy_token') || ''
}

export function setToken(token) {
  if (token) localStorage.setItem('twiggy_token', token)
  else localStorage.removeItem('twiggy_token')
}

export async function apiFetch(path, options = {}) {
  const token = getToken()
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  }
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`)
  }
  return data
}

export async function streamAgentChat(message, sessionId, onEvent) {
  const token = getToken()
  const res = await fetch(`${API_BASE}/api/agent/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ message, session_id: sessionId }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Stream failed (${res.status})`)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parts = buffer.split('\n\n')
    buffer = parts.pop() || ''
    for (const part of parts) {
      const line = part.trim()
      if (line.startsWith('data: ')) {
        try {
          onEvent(JSON.parse(line.slice(6)))
        } catch {
          // ignore malformed chunk
        }
      }
    }
  }
}

export function orderStreamUrl(orderId) {
  return `${API_BASE}/api/orders/${orderId}/stream?token=${encodeURIComponent(getToken())}`
}
