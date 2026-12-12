export interface User {
  id: number
  username: string
  display_name: string
}

export interface Message {
  id: number
  room_id: number
  author: User
  text: string
  client_id: string | null
  created_at: string
}

/** Сообщение в интерфейсе: отправленное, но ещё не подтверждённое сервером, имеет статус pending. */
export interface UiMessage extends Message {
  pending?: boolean
}

export interface Room {
  id: number
  name: string
  description: string | null
  created_at: string
  members_count: number
  is_member: boolean
  unread_count: number
  last_message: Message | null
}

export interface Session {
  token: string
  user: User
}

/** События, которые сервер отправляет по WebSocket. */
export type ServerEvent =
  | { type: 'message'; message: Message }
  | { type: 'typing'; user: User }
  | { type: 'presence'; online: User[] }
  | { type: 'error'; detail: string }
  | { type: 'pong' }

/** События, которые клиент отправляет по WebSocket. */
export type ClientEvent =
  | { type: 'message'; text: string; client_id: string }
  | { type: 'typing' }
  | { type: 'read'; message_id: number }
  | { type: 'ping' }

export type ConnectionState = 'connecting' | 'open' | 'reconnecting' | 'closed'
