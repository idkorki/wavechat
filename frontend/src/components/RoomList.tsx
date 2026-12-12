import { useState, type FormEvent } from 'react'
import { Hash, MagnifyingGlass, Plus } from '@phosphor-icons/react'
import type { Room } from '../types'

interface Props {
  rooms: Room[]
  activeRoomId: number | null
  onSelect: (room: Room) => void
  onCreate: (name: string, description: string) => Promise<void>
}

/** Боковая панель: поиск, создание комнаты, свои и остальные комнаты. */
export function RoomList({ rooms, activeRoomId, onSelect, onCreate }: Props) {
  const [query, setQuery] = useState('')
  const [creating, setCreating] = useState(false)
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [error, setError] = useState<string | null>(null)

  const visible = rooms.filter((r) => r.name.toLowerCase().includes(query.trim().toLowerCase()))
  const mine = visible.filter((r) => r.is_member)
  const other = visible.filter((r) => !r.is_member)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await onCreate(name, description)
      setName('')
      setDescription('')
      setCreating(false)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось создать комнату')
    }
  }

  const renderRoom = (room: Room) => {
    const unread = room.unread_count > 0
    const hint = room.last_message
      ? `${room.last_message.author.display_name}: ${room.last_message.text}`
      : (room.description ?? undefined)
    return (
      <button
        key={room.id}
        className={`room-row${unread ? ' unread' : ''}`}
        aria-current={room.id === activeRoomId}
        onClick={() => onSelect(room)}
        title={hint}
      >
        <Hash size={15} />
        <span className="room-name">{room.name}</span>
        {unread && (
          <span className="room-count" aria-label={`непрочитанных: ${room.unread_count}`}>
            {room.unread_count}
          </span>
        )}
      </button>
    )
  }

  return (
    <>
      <div className="side-actions">
        <label className="side-row side-search">
          <MagnifyingGlass size={15} />
          <input placeholder="Поиск" aria-label="Поиск комнат" value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
        <button className="side-row" onClick={() => setCreating((v) => !v)} aria-expanded={creating}>
          <Plus size={15} />
          Новая комната
        </button>
        {creating && (
          <form className="new-room" onSubmit={submit}>
            <input
              className="input"
              placeholder="Название"
              aria-label="Название комнаты"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              autoFocus
            />
            <input
              className="input"
              placeholder="Описание (необязательно)"
              aria-label="Описание комнаты"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
            {error && <p className="form-error">{error}</p>}
            <div className="actions">
              <button className="btn btn-primary">Создать</button>
              <button type="button" className="btn" onClick={() => setCreating(false)}>
                Отмена
              </button>
            </div>
          </form>
        )}
      </div>

      <nav className="room-scroll" aria-label="Комнаты">
        <div className="side-label">Мои комнаты</div>
        {mine.length ? mine.map(renderRoom) : <p className="side-empty">Вы пока ни в одной комнате</p>}
        {other.length > 0 && (
          <>
            <div className="side-label">Остальные</div>
            {other.map(renderRoom)}
          </>
        )}
        {query && !visible.length && <p className="side-empty">Ничего не нашлось</p>}
      </nav>
    </>
  )
}
