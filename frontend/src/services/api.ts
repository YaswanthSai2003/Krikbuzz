import { preference } from './preferences'
export const matchPath = '/api/matches/demo'
export function token(value?: string) {
  return preference('token', value, true)
}
export const describe = (error: unknown) =>
  error instanceof Error ? error.message : 'Please try again.'
export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const headers = new Headers()
  if (token()) headers.set('Authorization', 'Bearer ' + token())
  if (body !== undefined) headers.set('Content-Type', 'application/json')
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 12000)
  try {
    const res = await fetch(path, {
      headers,
      method: body === undefined ? 'GET' : 'POST',
      body: JSON.stringify(body),
      cache: 'no-store',
      signal: controller.signal,
    })
    const data = await res.json().catch(() => null)
    if (res.status >= 500)
      throw new ApiError(res.status, 'The match service is temporarily unavailable. Please try again.')
    if (res.ok && (!data || typeof data !== 'object'))
      throw new ApiError(502, 'Incomplete response from the match service. Please try again.')
    if (!res.ok) {
      if (res.status === 401 && path.startsWith(matchPath)) {
        token('')
        window.dispatchEvent(new Event('session-ended'))
        throw new ApiError(401, 'Your session has expired. Please sign in again.')
      }
      const reason = Array.isArray(data?.detail) ? data.detail[0]?.msg : data?.detail
      throw new ApiError(
        res.status,
        typeof reason === 'string' && reason ? reason : 'Request failed. Please retry.',
      )
    }
    return data as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError(
      0,
      controller.signal.aborted
        ? 'The request timed out. Check your connection and try again.'
        : 'Could not reach the match. Check your connection and try again.',
    )
  } finally {
    clearTimeout(timer)
  }
}
