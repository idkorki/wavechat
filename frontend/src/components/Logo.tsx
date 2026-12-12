/** Знак WaveChat: две волны. Тот же рисунок лежит в public/favicon.svg. */
export function Logo({ size = 18 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true" className="logo">
      <path d="M3 9.5c2-2.4 4-2.4 6 0s4 2.4 6 0 4-2.4 6 0" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
      <path d="M3 15.5c2-2.4 4-2.4 6 0s4 2.4 6 0 4-2.4 6 0" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" opacity=".45" />
    </svg>
  )
}
