import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, setToken } from './api'

afterEach(() => {
  setToken('')
  vi.unstubAllGlobals()
})
describe('API client', () => {
  it('refreshes a session and retries a protected request with the new token', async () => {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(new Response('{}', { status: 401 }))
      .mockResolvedValueOnce(Response.json({ access_token: 'rotated' }))
      .mockResolvedValueOnce(Response.json({ id: 1 }))
    vi.stubGlobal('fetch', fetch)
    expect(await api('/me')).toEqual({ id: 1 })
    expect(fetch.mock.calls[1][0]).toBe('/api/v1/auth/refresh')
    expect(fetch.mock.calls[2][1].headers.get('Authorization')).toBe('Bearer rotated')
  })
  it('surfaces authorization failures', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(Response.json({ detail: 'Workspace not found' }, { status: 404 })),
    )
    await expect(api('/workspaces/8')).rejects.toThrow('Workspace not found')
  })
})
