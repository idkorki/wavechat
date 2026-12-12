import { useState } from 'react'
import { clearSession, loadSession, saveSession } from './api/http'
import { ChatPage } from './pages/ChatPage'
import { LoginPage } from './pages/LoginPage'
import type { Session } from './types'

export default function App() {
  const [session, setSession] = useState<Session | null>(() => loadSession<Session>())

  if (!session) {
    return (
      <LoginPage
        onLogin={(s) => {
          saveSession(s)
          setSession(s)
        }}
      />
    )
  }
  return (
    <ChatPage
      session={session}
      onLogout={() => {
        clearSession()
        setSession(null)
      }}
    />
  )
}
