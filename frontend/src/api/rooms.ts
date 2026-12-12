import type { Message, Room } from '../types'
import { request } from './http'

export const getRooms = () => request<Room[]>('/api/rooms')

export const createRoom = (name: string, description: string) =>
  request<Room>('/api/rooms', { method: 'POST', body: JSON.stringify({ name, description }) })

export const joinRoom = (roomId: number) => request<void>(`/api/rooms/${roomId}/join`, { method: 'POST' })

export function getHistory(roomId: number, beforeId?: number, limit = 50): Promise<Message[]> {
  const params = new URLSearchParams({ limit: String(limit) })
  if (beforeId) params.set('before_id', String(beforeId))
  return request<Message[]>(`/api/rooms/${roomId}/messages?${params}`)
}

export const markRead = (roomId: number, messageId: number) =>
  request<void>(`/api/rooms/${roomId}/read`, { method: 'POST', body: JSON.stringify({ message_id: messageId }) })

/** Сообщения, пропущенные за время разрыва соединения. */
export const getMessagesAfter = (roomId: number, afterId: number) =>
  request<Message[]>(`/api/rooms/${roomId}/messages?after_id=${afterId}&limit=200`)
