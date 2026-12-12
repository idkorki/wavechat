import { useState, type FormEvent } from 'react'
import { login, register } from '../api/auth'
import { Logo } from '../components/Logo'
import type { Session } from '../types'

export function LoginPage({ onLogin }: { onLogin: (session: Session) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [username, setUsername] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const session =
        mode === 'login'
          ? await login(username, password)
          : await register(username, displayName || username, password)
      onLogin(session)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось войти')
    } finally {
      setBusy(false)
    }
  }

  const switchMode = () => {
    setMode(mode === 'login' ? 'register' : 'login')
    setError(null)
  }

  return (
    <div className="auth">
      <form className="auth-form" onSubmit={submit}>
        <span className="auth-logo">
          <Logo size={28} />
        </span>
        <h1>{mode === 'login' ? 'Вход в WaveChat' : 'Новый аккаунт'}</h1>

        <label className="field">
          Логин
          <input
            className="input"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            autoFocus
            required
            minLength={3}
          />
        </label>
        {mode === 'register' && (
          <label className="field">
            Имя в чате
            <input className="input" value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
          </label>
        )}
        <label className="field">
          Пароль
          <input
            className="input"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            required
            minLength={6}
          />
          {mode === 'register' && <span className="field-note">Не короче 6 символов</span>}
        </label>

        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <button className="btn btn-primary btn-wide" disabled={busy}>
          {mode === 'login' ? (busy ? 'Входим…' : 'Войти') : busy ? 'Создаём…' : 'Создать аккаунт'}
        </button>
        <p className="auth-switch">
          {mode === 'login' ? 'Нет аккаунта? ' : 'Уже есть аккаунт? '}
          <button type="button" className="link-btn" onClick={switchMode}>
            {mode === 'login' ? 'Зарегистрироваться' : 'Войти'}
          </button>
        </p>
      </form>
    </div>
  )
}
