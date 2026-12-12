import { useEffect, useLayoutEffect, useRef, type ReactNode } from 'react'
import type { Room, UiMessage, User } from '../types'
import { formatDate, formatDay, formatTime, plural } from '../format'
import { Avatar } from './Avatar'

interface Props {
  room: Room
  messages: UiMessage[]
  currentUser: User
  hasMore: boolean
  loadingOlder: boolean
  onLoadOlder: () => void
}

const GROUP_WINDOW_MS = 5 * 60 * 1000

/** Начало истории комнаты. Показывается, когда более ранних сообщений нет. */
export function RoomIntro({ room }: { room: Room }) {
  return (
    <header className="room-intro">
      <h2># {room.name}</h2>
      {room.description && <p>{room.description}</p>}
      <p className="room-meta">
        Создана {formatDate(room.created_at)}, {room.members_count}{' '}
        {plural(room.members_count, ['участник', 'участника', 'участников'])}
      </p>
    </header>
  )
}

/**
 * Лента комнаты. Подряд идущие сообщения одного автора (с разницей до 5 минут)
 * собираются в группу: имя и аватар выводятся один раз, время продолжений видно при наведении.
 */
export function MessageList({ room, messages, currentUser, hasMore, loadingOlder, onLoadOlder }: Props) {
  const scrollRef = useRef<HTMLDivElement>(null)
  const prevHeight = useRef(0)
  const prevFirstId = useRef<number | null>(null)
  const stickToBottom = useRef(true)

  // Сохраняем позицию прокрутки при добавлении старых сообщений сверху
  // и прокручиваем вниз при новом сообщении, если пользователь был внизу.
  useLayoutEffect(() => {
    const el = scrollRef.current
    if (!el) return
    const firstId = messages[0]?.id ?? null
    if (prevFirstId.current !== null && firstId !== prevFirstId.current && el.scrollHeight > prevHeight.current) {
      el.scrollTop += el.scrollHeight - prevHeight.current
    } else if (stickToBottom.current) {
      el.scrollTop = el.scrollHeight
    }
    prevFirstId.current = firstId
    prevHeight.current = el.scrollHeight
  }, [messages])

  useEffect(() => {
    stickToBottom.current = true
  }, [currentUser.id])

  const onScroll = () => {
    const el = scrollRef.current!
    stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
    if (el.scrollTop < 60 && hasMore && !loadingOlder) onLoadOlder()
  }

  const items: ReactNode[] = []
  messages.forEach((m, i) => {
    const prev = messages[i - 1]
    const newDay = !prev || new Date(prev.created_at).toDateString() !== new Date(m.created_at).toDateString()
    if (newDay) {
      items.push(
        <div key={`d-${m.id}-${m.client_id ?? ''}`} className="day" role="separator">
          <span>{formatDay(m.created_at)}</span>
        </div>,
      )
    }
    const grouped =
      !newDay &&
      prev &&
      prev.author.id === m.author.id &&
      new Date(m.created_at).getTime() - new Date(prev.created_at).getTime() < GROUP_WINDOW_MS
    const time = m.pending ? 'отправляется…' : formatTime(m.created_at)
    items.push(
      <article key={m.client_id ?? m.id} className={`msg${grouped ? ' grouped' : ''}${m.pending ? ' pending' : ''}`}>
        <div className="msg-gutter">
          {grouped ? (
            <time className="msg-time-side" dateTime={m.created_at}>
              {m.pending ? '' : formatTime(m.created_at)}
            </time>
          ) : (
            <Avatar user={m.author} />
          )}
        </div>
        <div className="msg-body">
          {!grouped && (
            <div className="msg-head">
              <span className="msg-author">{m.author.display_name}</span>
              <time className="msg-time" dateTime={m.created_at}>
                {time}
              </time>
            </div>
          )}
          <p className="msg-text">{m.text}</p>
        </div>
      </article>,
    )
  })

  return (
    <div className="feed" ref={scrollRef} onScroll={onScroll}>
      {hasMore ? (
        <div className="feed-status">{loadingOlder ? 'Загружаем более ранние сообщения…' : ' '}</div>
      ) : (
        <RoomIntro room={room} />
      )}
      {messages.length === 0 && !hasMore && <p className="feed-empty">Сообщений пока нет.</p>}
      {items}
    </div>
  )
}
