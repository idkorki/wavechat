import { useLayoutEffect, useRef, useState, type KeyboardEvent } from 'react'
import { PaperPlaneRight } from '@phosphor-icons/react'

const TYPING_THROTTLE_MS = 2000
const MAX_LENGTH = 2000

interface Props {
  roomName: string
  disabled: boolean
  typingText: string
  onSend: (text: string) => void
  onTyping: () => void
}

export function MessageInput({ roomName, disabled, typingText, onSend, onTyping }: Props) {
  const [text, setText] = useState('')
  const lastTyping = useRef(0)
  const areaRef = useRef<HTMLTextAreaElement>(null)

  // Поле растёт вместе с текстом до max-height из CSS.
  useLayoutEffect(() => {
    const el = areaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight}px`
  }, [text])

  const send = () => {
    const value = text.trim()
    if (!value || disabled) return
    onSend(value)
    setText('')
  }

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
  }

  const onChange = (value: string) => {
    setText(value)
    // Событие typing отправляется не чаще раза в 2 секунды, чтобы не нагружать канал.
    const now = Date.now()
    if (value && now - lastTyping.current > TYPING_THROTTLE_MS) {
      lastTyping.current = now
      onTyping()
    }
  }

  const ready = !disabled && text.trim().length > 0

  return (
    <div className="composer-wrap">
      <div className="composer">
        <textarea
          ref={areaRef}
          rows={1}
          aria-label="Текст сообщения"
          placeholder={disabled ? 'Ждём соединения с сервером…' : `Сообщение в #${roomName}`}
          value={text}
          maxLength={MAX_LENGTH}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
          disabled={disabled}
        />
        <button className="send" onClick={send} disabled={!ready} aria-label="Отправить" title="Отправить">
          <PaperPlaneRight size={16} weight={ready ? 'fill' : 'regular'} />
        </button>
      </div>
      <div className="composer-foot">
        <span className="typing" aria-live="polite">
          {typingText}
        </span>
        {text && <span className="composer-hint">Shift+Enter: новая строка</span>}
      </div>
    </div>
  )
}
