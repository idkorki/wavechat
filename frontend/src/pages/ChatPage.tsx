import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { createRoom, getHistory, getMessagesAfter, getRooms, joinRoom, markRead } from '../api/rooms'
import { Avatar } from '../components/Avatar'
import { ConnectionBadge } from '../components/ConnectionBadge'
import { MessageInput } from '../components/MessageInput'
import { MessageList, RoomIntro } from '../components/MessageList'
import { RoomList } from '../components/RoomList'
import { useRoomSocket } from '../hooks/useRoomSocket'
import { SignOut, X } from '@phosphor-icons/react'
import { Logo } from '../components/Logo'
import type { Message, Room, ServerEvent, Session, UiMessage, User } from '../types'

const PAGE_SIZE = 50
const TYPING_TTL_MS = 3000
const ROOMS_REFRESH_MS = 20_000

/** Добавляет сообщение в ленту: заменяет неподтверждённую копию с тем же client_id или пропускает дубликат. */
function mergeMessage(list: UiMessage[], message: Message): UiMessage[] {
  if (list.some((m) => m.id === message.id && !m.pending)) return list
  const pendingIndex = message.client_id ? list.findIndex((m) => m.pending && m.client_id === message.client_id) : -1
  if (pendingIndex >= 0) {
    const copy = [...list]
    copy[pendingIndex] = message
    return copy
  }
  return [...list, message]
}

export function ChatPage({ session, onLogout }: { session: Session; onLogout: () => void }) {
  const [rooms, setRooms] = useState<Room[]>([])
  const [activeRoom, setActiveRoom] = useState<Room | null>(null)
  const [messages, setMessages] = useState<UiMessage[]>([])
  const [hasMore, setHasMore] = useState(false)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const [online, setOnline] = useState<User[]>([])
  const [typing, setTyping] = useState<Record<number, { user: User; until: number }>>({})
  const [error, setError] = useState<string | null>(null)
  const messagesRef = useRef<UiMessage[]>([])
  useLayoutEffect(() => {
    messagesRef.current = messages
  })

  const refreshRooms = useCallback(async () => {
    try {
      const list = await getRooms()
      setRooms(list)
      // Обновляем счётчики открытой комнаты (например, число участников после вступления нового).
      setActiveRoom((current) => (current ? (list.find((r) => r.id === current.id) ?? current) : current))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось загрузить комнаты')
    }
  }, [])

  useEffect(() => {
    void Promise.resolve().then(refreshRooms)
    const timer = window.setInterval(refreshRooms, ROOMS_REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [refreshRooms])

  // Загрузка последней страницы истории при выборе комнаты.
  useEffect(() => {
    if (!activeRoom?.is_member) return
    let cancelled = false
    getHistory(activeRoom.id, undefined, PAGE_SIZE).then((page) => {
      if (cancelled) return
      setMessages(page)
      setHasMore(page.length === PAGE_SIZE)
    })
    return () => {
      cancelled = true
    }
  }, [activeRoom?.id, activeRoom?.is_member])

  const handleEvent = useCallback(
    (event: ServerEvent) => {
      switch (event.type) {
        case 'message':
          setMessages((list) => mergeMessage(list, event.message))
          setTyping((t) => {
            const { [event.message.author.id]: _, ...rest } = t
            return rest
          })
          setRooms((list) =>
            list.map((r) => (r.id === event.message.room_id ? { ...r, last_message: event.message } : r)),
          )
          break
        case 'presence':
          setOnline(event.online)
          void refreshRooms()
          break
        case 'typing':
          setTyping((t) => ({ ...t, [event.user.id]: { user: event.user, until: Date.now() + TYPING_TTL_MS } }))
          break
        case 'error':
          setError(event.detail)
          break
      }
    },
    [refreshRooms],
  )

  // После переподключения догружаем сообщения, пришедшие во время разрыва.
  const handleReconnect = useCallback(() => {
    const roomId = activeRoom?.id
    const lastId = [...messagesRef.current].reverse().find((m) => !m.pending)?.id ?? 0
    if (!roomId) return
    getMessagesAfter(roomId, lastId).then((missed) =>
      setMessages((list) => missed.reduce(mergeMessage, list)),
    )
  }, [activeRoom?.id])

  const { state, send } = useRoomSocket({
    roomId: activeRoom?.is_member ? activeRoom.id : null,
    token: session.token,
    onEvent: handleEvent,
    onReconnect: handleReconnect,
  })

  // Отметка о прочтении последнего сообщения открытой комнаты.
  const lastConfirmedId = [...messages].reverse().find((m) => !m.pending)?.id
  useEffect(() => {
    if (!activeRoom?.is_member || !lastConfirmedId) return
    const timer = window.setTimeout(() => {
      if (!send({ type: 'read', message_id: lastConfirmedId })) markRead(activeRoom.id, lastConfirmedId)
      setRooms((list) => list.map((r) => (r.id === activeRoom.id ? { ...r, unread_count: 0 } : r)))
    }, 500)
    return () => window.clearTimeout(timer)
  }, [activeRoom?.id, activeRoom?.is_member, lastConfirmedId, send])

  // Индикатор набора текста исчезает через 3 секунды без новых событий.
  useEffect(() => {
    const timer = window.setInterval(() => {
      setTyping((t) => {
        const now = Date.now()
        const entries = Object.entries(t).filter(([, v]) => v.until > now)
        return entries.length === Object.keys(t).length ? t : Object.fromEntries(entries)
      })
    }, 1000)
    return () => window.clearInterval(timer)
  }, [])

  const loadOlder = async () => {
    if (!activeRoom || !messages.length) return
    setLoadingOlder(true)
    const firstId = messages.find((m) => !m.pending)?.id
    const page = await getHistory(activeRoom.id, firstId, PAGE_SIZE)
    setMessages((list) => [...page, ...list])
    setHasMore(page.length === PAGE_SIZE)
    setLoadingOlder(false)
  }

  const sendMessage = (text: string) => {
    if (!activeRoom) return
    const clientId = crypto.randomUUID()
    // Оптимистичное обновление: сообщение сразу появляется в ленте со статусом «отправляется».
    setMessages((list) => [
      ...list,
      {
        id: Number.MAX_SAFE_INTEGER,
        room_id: activeRoom.id,
        author: session.user,
        text,
        client_id: clientId,
        created_at: new Date().toISOString(),
        pending: true,
      },
    ])
    if (!send({ type: 'message', text, client_id: clientId })) {
      setMessages((list) => list.filter((m) => m.client_id !== clientId))
      setError('Нет соединения: сообщение не отправлено')
    }
  }

  const resetRoomState = () => {
    setMessages([])
    setOnline([])
    setTyping({})
    setHasMore(false)
    setError(null)
  }

  const selectRoom = (room: Room) => {
    if (room.id === activeRoom?.id) return
    resetRoomState()
    setActiveRoom(room)
  }

  const join = async () => {
    if (!activeRoom) return
    await joinRoom(activeRoom.id)
    const updated = { ...activeRoom, is_member: true, members_count: activeRoom.members_count + 1 }
    setActiveRoom(updated)
    setRooms((list) => list.map((r) => (r.id === updated.id ? updated : r)))
  }

  const create = async (name: string, description: string) => {
    const room = await createRoom(name, description)
    await refreshRooms()
    resetRoomState()
    setActiveRoom(room)
  }

  const typingNames = Object.values(typing).map((t) => t.user.display_name)
  const typingText = typingNames.length
    ? `${typingNames.join(', ')} ${typingNames.length === 1 ? 'печатает' : 'печатают'}…`
    : ''

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <Logo />
          WaveChat
        </div>
        <RoomList rooms={rooms} activeRoomId={activeRoom?.id ?? null} onSelect={selectRoom} onCreate={create} />
        <div className="me">
          <Avatar user={session.user} size={24} />
          <span className="me-name" title={`@${session.user.username}`}>
            {session.user.display_name}
          </span>
          <button className="icon-btn" onClick={onLogout} aria-label="Выйти" title="Выйти">
            <SignOut size={16} />
          </button>
        </div>
      </aside>

      <main className="main">
        {!activeRoom ? (
          <div className="blank">
            <p>Выберите комнату слева или создайте новую.</p>
          </div>
        ) : (
          <>
            <header className="topbar">
              <h1 className="topbar-title"># {activeRoom.name}</h1>
              {activeRoom.description && <span className="topbar-desc">{activeRoom.description}</span>}
              {activeRoom.is_member && online.length > 0 && (
                <div className="presence" title={online.map((u) => u.display_name).join(', ')}>
                  <span className="online-stack" aria-hidden="true">
                    {online.slice(0, 4).map((u) => (
                      <Avatar key={u.id} user={u} size={22} />
                    ))}
                  </span>
                  <span>
                    {online.length} из {activeRoom.members_count} в сети
                  </span>
                </div>
              )}
            </header>

            {activeRoom.is_member && <ConnectionBadge state={state} />}

            {error && (
              <div className="notice" role="alert">
                <span>{error}</span>
                <button className="icon-btn" onClick={() => setError(null)} aria-label="Скрыть" title="Скрыть">
                  <X size={14} />
                </button>
              </div>
            )}

            {activeRoom.is_member ? (
              <>
                <MessageList
                  room={activeRoom}
                  messages={messages}
                  currentUser={session.user}
                  hasMore={hasMore}
                  loadingOlder={loadingOlder}
                  onLoadOlder={loadOlder}
                />
                <MessageInput
                  roomName={activeRoom.name}
                  disabled={state !== 'open'}
                  typingText={typingText}
                  onSend={sendMessage}
                  onTyping={() => send({ type: 'typing' })}
                />
              </>
            ) : (
              <>
                <div className="feed">
                  <RoomIntro room={activeRoom} />
                </div>
                <div className="join-bar">
                  <p>Вы не участник этой комнаты. История и отправка сообщений откроются после вступления.</p>
                  <button className="btn btn-primary" onClick={join}>
                    Вступить в комнату
                  </button>
                </div>
              </>
            )}
          </>
        )}
      </main>
    </div>
  )
}
