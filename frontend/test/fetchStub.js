import { vi } from 'vitest'

// Replaces fetch with canned answers: routes maps "METHOD path" (or just "path" for GET) to a body or a function.
export function stubFetch(routes) {
  const calls = []
  global.fetch = vi.fn(async (url, options = {}) => {
    const method = options.method || 'GET'
    const path = url.replace(/^\/api\//, '')
    const body = options.body ? JSON.parse(options.body) : undefined
    calls.push({ method, path, body })
    const handler = routes[`${method} ${path}`] ?? (method === 'GET' ? routes[path] : undefined)
    if (handler === undefined) return { ok: false, status: 404, json: async () => ({ error: `No stub for ${method} ${path}` }) }
    const data = typeof handler === 'function' ? handler(body) : handler
    return { ok: true, status: 200, json: async () => data }
  })
  return calls
}
