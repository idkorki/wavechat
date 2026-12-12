import type { User } from '../types'
import { avatarTone, initial } from '../format'

export function Avatar({ user, size = 36 }: { user: User; size?: number }) {
  return (
    <span
      className={`avatar tone-${avatarTone(user.id)}`}
      style={{ width: size, height: size, fontSize: Math.round(size * 0.44) }}
      title={user.display_name}
      aria-hidden="true"
    >
      {initial(user.display_name)}
    </span>
  )
}
