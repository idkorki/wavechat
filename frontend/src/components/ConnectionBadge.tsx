import { WifiSlash } from '@phosphor-icons/react'
import type { ConnectionState } from '../types'

const LABELS: Record<ConnectionState, string> = {
  connecting: 'Подключаемся к комнате…',
  open: 'Подключено',
  reconnecting: 'Связь с сервером потеряна. Переподключаемся, сообщения догрузятся автоматически.',
  closed: 'Нет соединения с сервером.',
}

/**
 * Состояние WebSocket-соединения. Пока всё работает, статус слышит только скринридер;
 * полоса над лентой появляется при подключении и при обрыве.
 */
export function ConnectionBadge({ state }: { state: ConnectionState }) {
  if (state === 'open') {
    return (
      <span className="conn conn-open sr-only" role="status">
        {LABELS.open}
      </span>
    )
  }
  return (
    <div className={`conn conn-${state}`} role="status">
      {state !== 'connecting' && <WifiSlash size={15} />}
      {LABELS[state]}
    </div>
  )
}
