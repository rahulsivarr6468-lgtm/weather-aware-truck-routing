import SectionCard from '../components/common/SectionCard'
import StatusBadge from '../components/common/StatusBadge'
import { API_BASE_URL } from '../services/apiClient'

export default function OverviewPage({ healthState, onRefreshHealth }) {
  const { status, data, error } = healthState

  const badgeLabel =
    status === 'online'
      ? 'Healthy (200 OK)'
      : status === 'checking'
        ? 'Checking...'
        : 'Unreachable'

  return (
    <div className="space-y-6">
      <SectionCard
        title="Backend Service Health"
        subtitle={`Live connectivity check against ${API_BASE_URL}/health/`}
        action={
          <button
            type="button"
            onClick={onRefreshHealth}
            disabled={status === 'checking'}
            className="rounded-lg border border-teal-500/40 bg-teal-500/15 px-3.5 py-1.5 text-xs font-medium text-teal-300 transition hover:bg-teal-500/25 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {status === 'checking' ? 'Checking...' : 'Re-check Health'}
          </button>
        }
      >
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
            <p className="text-xs font-medium text-slate-400">Connection Status</p>
            <div className="mt-2">
              <StatusBadge status={status} label={badgeLabel} />
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
            <p className="text-xs font-medium text-slate-400">Service Name</p>
            <p className="mt-2 truncate text-sm font-semibold text-slate-100">
              {data?.service || '—'}
            </p>
          </div>

          <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
            <p className="text-xs font-medium text-slate-400">API Version</p>
            <p className="mt-2 text-sm font-semibold text-slate-100">
              {data?.version || '—'}
            </p>
          </div>

          <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
            <p className="text-xs font-medium text-slate-400">Last Checked (UTC)</p>
            <p className="mt-2 truncate text-sm font-semibold text-slate-100">
              {data?.timestamp ? new Date(data.timestamp).toUTCString() : '—'}
            </p>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-300">
            <span className="font-semibold">Health check error:</span> {error}
          </div>
        )}
      </SectionCard>

      <SectionCard
        title="Platform Modules"
        subtitle="Core workspace navigation for Weather-Aware Truck Routing"
      >
        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-teal-400">
              Route Planner
            </p>
            <p className="mt-1.5 text-sm font-medium text-slate-100">
              MapLibre GL JS Ready
            </p>
            <p className="mt-1 text-xs leading-relaxed text-slate-400">
              Configured for origin-destination corridor mapping and truck route visualization.
            </p>
          </div>

          <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-teal-400">
              Route Analysis
            </p>
            <p className="mt-1.5 text-sm font-medium text-slate-100">
              Recharts Ready
            </p>
            <p className="mt-1 text-xs leading-relaxed text-slate-400">
              Prepared for segment-level risk scoring, ETA variance, and weather impact charts.
            </p>
          </div>

          <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-teal-400">
              Weather Forecast
            </p>
            <p className="mt-1.5 text-sm font-medium text-slate-100">
              DRF Service Layer Ready
            </p>
            <p className="mt-1 text-xs leading-relaxed text-slate-400">
              Backend configured with Python requests and environment-based API key isolation.
            </p>
          </div>
        </div>
      </SectionCard>
    </div>
  )
}
