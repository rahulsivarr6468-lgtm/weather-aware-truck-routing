import StatusBadge from '../common/StatusBadge'

export default function Header({ title, onMenuClick, healthStatus }) {
  const badgeConfig = {
    online: { status: 'online', label: 'API Connected' },
    checking: { status: 'checking', label: 'Checking API...' },
    offline: { status: 'offline', label: 'API Disconnected' },
  }[healthStatus] || { status: 'checking', label: 'Checking API...' }

  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b border-slate-800/80 bg-[#081123] px-4 sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          className="rounded-lg border border-slate-800 bg-[#0b162c] p-2 text-slate-300 hover:border-teal-500/40 hover:text-teal-300 lg:hidden"
          aria-label="Open navigation menu"
        >
          <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>

        <div>
          <h1 className="text-base font-semibold tracking-tight text-slate-100 sm:text-lg">
            {title}
          </h1>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <StatusBadge status={badgeConfig.status} label={badgeConfig.label} />
      </div>
    </header>
  )
}
