export const RISK_BADGE_STYLES = {
  LOW: 'border-teal-500/40 bg-teal-500/15 text-teal-300',
  MEDIUM: 'border-amber-500/40 bg-amber-500/15 text-amber-300',
  HIGH: 'border-rose-500/40 bg-rose-500/15 text-rose-300',
  UNKNOWN: 'border-slate-600 bg-slate-800/80 text-slate-300',
}

export const RISK_COLORS = {
  LOW: '#14b8a6',
  MEDIUM: '#f59e0b',
  HIGH: '#f43f5e',
  UNKNOWN: '#94a3b8',
}

export default function RiskBadge({ level }) {
  const normalized = level || 'UNKNOWN'
  const style = RISK_BADGE_STYLES[normalized] || RISK_BADGE_STYLES.UNKNOWN
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${style}`}
    >
      {normalized} RISK
    </span>
  )
}
