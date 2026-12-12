const timeFmt = new Intl.DateTimeFormat('ru-RU', { hour: '2-digit', minute: '2-digit' })
const dayFmt = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'long' })
const fullDayFmt = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' })

export const formatTime = (iso: string) => timeFmt.format(new Date(iso))

export function formatDay(iso: string): string {
  const date = new Date(iso)
  const today = new Date()
  const yesterday = new Date()
  yesterday.setDate(today.getDate() - 1)
  if (date.toDateString() === today.toDateString()) return 'Сегодня'
  if (date.toDateString() === yesterday.toDateString()) return 'Вчера'
  return dayFmt.format(date)
}

/** Дата для строки «комната создана …»: без года, если год текущий. */
export function formatDate(iso: string): string {
  const date = new Date(iso)
  return date.getFullYear() === new Date().getFullYear() ? dayFmt.format(date) : fullDayFmt.format(date)
}

export const initial = (name: string) => (name.trim()[0] ?? '?').toUpperCase()

/** Номер цвета аватара. Цвет закреплён за пользователем и не меняется между сессиями. */
export const avatarTone = (userId: number) => userId % 6

/** Склонение по числу: plural(3, ['участник', 'участника', 'участников']). */
export function plural(n: number, forms: [string, string, string]): string {
  const mod10 = n % 10
  const mod100 = n % 100
  if (mod10 === 1 && mod100 !== 11) return forms[0]
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return forms[1]
  return forms[2]
}
