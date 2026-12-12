import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { ClientEvent, ConnectionState, ServerEvent } from '../types'

const PING_INTERVAL_MS = 25_000
const MAX_RECONNECT_DELAY_MS = 15_000

interface Options {
  roomId: number | null
  token: string
  onEvent: (event: ServerEvent) => void
  /** Вызывается после повторного подключения, чтобы догрузить пропущенные сообщения. */
  onReconnect?: () => void
}

/**
 * Подключение к WebSocket-каналу комнаты.
 *
 * При обрыве соединения хук переподключается с экспоненциальной задержкой
 * (1, 2, 4, 8 … 15 с). Периодический ping не даёт промежуточным прокси
 * закрыть неактивное соединение.
 */
export function useRoomSocket({ roomId, token, onEvent, onReconnect }: Options) {
  const [state, setState] = useState<ConnectionState>('closed')
  const socketRef = useRef<WebSocket | null>(null)
  const onEventRef = useRef(onEvent)
  const onReconnectRef = useRef(onReconnect)
  useLayoutEffect(() => {
    onEventRef.current = onEvent
    onReconnectRef.current = onReconnect
  })

  useEffect(() => {
    if (roomId === null) return
    let attempt = 0
    let stopped = false
    let pingTimer: number | undefined
    let retryTimer: number | undefined

    const connect = () => {
      setState(attempt === 0 ? 'connecting' : 'reconnecting')
      const protocol = location.protocol === 'https:' ? 'wss' : 'ws'
      const ws = new WebSocket(`${protocol}://${location.host}/ws/rooms/${roomId}?token=${encodeURIComponent(token)}`)
      socketRef.current = ws

      ws.onopen = () => {
        if (attempt > 0) onReconnectRef.current?.()
        attempt = 0
        setState('open')
        pingTimer = window.setInterval(() => ws.send(JSON.stringify({ type: 'ping' })), PING_INTERVAL_MS)
      }
      ws.onmessage = (e) => onEventRef.current(JSON.parse(e.data) as ServerEvent)
      ws.onclose = (e) => {
        window.clearInterval(pingTimer)
        socketRef.current = null
        // 4401 и 4403: отказ в доступе: повторять подключение бессмысленно.
        if (stopped || e.code === 4401 || e.code === 4403) {
          setState('closed')
          return
        }
        attempt += 1
        setState('reconnecting')
        const delay = Math.min(1000 * 2 ** (attempt - 1), MAX_RECONNECT_DELAY_MS)
        retryTimer = window.setTimeout(connect, delay)
      }
    }

    connect()
    return () => {
      stopped = true
      window.clearTimeout(retryTimer)
      window.clearInterval(pingTimer)
      socketRef.current?.close(1000)
    }
  }, [roomId, token])

  const send = useCallback((event: ClientEvent): boolean => {
    const ws = socketRef.current
    if (!ws || ws.readyState !== WebSocket.OPEN) return false
    ws.send(JSON.stringify(event))
    return true
  }, [])

  return { state, send }
}
