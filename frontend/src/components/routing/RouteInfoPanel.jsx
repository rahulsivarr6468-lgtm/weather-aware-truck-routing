import RiskBadge from '../common/RiskBadge'

function formatDuration(minutes) {
  if (typeof minutes !== 'number' || Number.isNaN(minutes)) return '—'
  const hrs = Math.floor(minutes / 60)
  const mins = Math.round(minutes % 60)
  if (hrs === 0) return `${mins} min`
  return `${hrs}h ${mins}m (${minutes} min)`
}

export default function RouteInfoPanel({
  origin,
  destination,
  route,
  weatherAnalysis,
  weatherLoading,
}) {
  if (!route) return null

  const totalCheckpoints = weatherAnalysis?.checkpoint_count ?? '—'
  const liveCheckpoints = weatherAnalysis?.live_checkpoints ?? '—'
  const unavailableCheckpoints = weatherAnalysis?.unavailable_checkpoints ?? '—'

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-slate-800 bg-[#081123] p-3.5">
          <p className="text-[11px] font-medium text-slate-400">Corridor</p>
          <p className="mt-1 text-xs font-semibold text-slate-100">
            {origin} &rarr; {destination}
          </p>
        </div>

        <div className="rounded-lg border border-slate-800 bg-[#081123] p-3.5">
          <p className="text-[11px] font-medium text-slate-400">
            Distance &amp; Duration
          </p>
          <p className="mt-1 text-sm font-semibold text-slate-100">
            {route.distance_miles} mi &middot; {formatDuration(route.duration_minutes)}
          </p>
        </div>

        <div className="rounded-lg border border-slate-800 bg-[#081123] p-3.5">
          <p className="text-[11px] font-medium text-slate-400">
            Overall Weather Risk
          </p>
          <div className="mt-1.5">
            {weatherLoading ? (
              <span className="text-xs text-slate-400">Analyzing...</span>
            ) : (
              <RiskBadge level={weatherAnalysis?.overall_risk || 'UNKNOWN'} />
            )}
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-[#081123] p-3.5">
          <p className="text-[11px] font-medium text-slate-400">
            Weather Checkpoints
          </p>
          <p className="mt-1 text-xs font-semibold text-slate-100">
            Total: {totalCheckpoints} &middot;{' '}
            <span className="text-teal-300">Live: {liveCheckpoints}</span> &middot;{' '}
            <span className="text-slate-400">
              Unavailable: {unavailableCheckpoints}
            </span>
          </p>
        </div>
      </div>

      {weatherAnalysis && (
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
              Driver Warnings &amp; Risky Sections
            </h4>
            {weatherAnalysis.warnings?.length > 0 ? (
              <ul className="mt-2.5 space-y-1.5 text-xs text-amber-200">
                {weatherAnalysis.warnings.map((warning, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-400" />
                    <span>{warning}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-xs text-teal-300">
                No hazardous weather sections identified along this corridor.
              </p>
            )}
          </div>

          <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
              Driver Recommendations
            </h4>
            <ul className="mt-2.5 space-y-1.5 text-xs text-slate-300">
              {weatherAnalysis.recommendations?.map((rec, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-400" />
                  <span>{rec}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  )
}
