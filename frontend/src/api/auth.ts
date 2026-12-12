import type { Session, User } from '../types'
import { request } from './http'

interface TokenResponse {
  access_token: string
  user: User
}

const toSession = (r: TokenResponse): Session => ({ token: r.access_token, user: r.user })

export async function login(username: string, password: string): Promise<Session> {
  return toSession(
    await request<TokenResponse>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  )
}

export async function register(username: string, displayName: string, password: string): Promise<Session> {
  return toSession(
    await request<TokenResponse>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ username, display_name: displayName, password }),
    }),
  )
}
