const STATUS_STYLES = {
  online: {
    container: 'border-teal-500/30 bg-teal-500/10 text-teal-300',
    dot: 'bg-teal-400',
  },
  checking: {
    container: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
    dot: 'bg-amber-400 animate-pulse',
  },
  offline: {
    container: 'border-rose-500/30 bg-rose-500/10 text-rose-300',
    dot: 'bg-rose-400',
  },
}

export default function StatusBadge({ status = 'checking', label }) {
  const style = STATUS_STYLES[status] || STATUS_STYLES.checking

  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium tracking-wide ${style.container}`}
    >
      <span className={`h-2 w-2 rounded-full ${style.dot}`} />
      {label}
    </span>
  )
}
