const TOKEN_KEY = 'wavechat.session'

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export function getToken(): string | null {
  const raw = localStorage.getItem(TOKEN_KEY)
  return raw ? (JSON.parse(raw).token as string) : null
}

export function saveSession(session: unknown): void {
  localStorage.setItem(TOKEN_KEY, JSON.stringify(session))
}

export function loadSession<T>(): T | null {
  const raw = localStorage.getItem(TOKEN_KEY)
  return raw ? (JSON.parse(raw) as T) : null
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY)
}

/** Общая обёртка над fetch: добавляет JWT, сериализует тело и проверяет код ответа. */
export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken()
  const response = await fetch(path, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init.headers,
    },
  })
  if (response.status === 401 && token) {
    // Срок действия токена истёк: сбрасываем сессию и возвращаемся к экрану входа.
    clearSession()
    location.reload()
  }
  if (!response.ok) {
    let detail = `HTTP ${response.status}`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') detail = body.detail
      else if (Array.isArray(body.detail)) detail = body.detail[0]?.msg ?? detail
    } catch {
      /* тело ответа не JSON */
    }
    throw new ApiError(response.status, detail)
  }
  return response.status === 204 ? (undefined as T) : ((await response.json()) as T)
}
