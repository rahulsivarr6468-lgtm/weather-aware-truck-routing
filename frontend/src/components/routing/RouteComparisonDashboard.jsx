import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import RiskBadge from '../common/RiskBadge'
import SectionCard from '../common/SectionCard'
import StatusBadge from '../common/StatusBadge'

function formatDuration(minutes) {
  if (typeof minutes !== 'number' || Number.isNaN(minutes)) return '—'
  const hrs = Math.floor(minutes / 60)
  const mins = Math.round(minutes % 60)
  if (hrs === 0) return `${mins} min`
  return `${hrs}h ${mins}m`
}

export default function RouteComparisonDashboard({
  routeData,
  comparisonData,
  onSelectRoute,
}) {
  if (!routeData || !comparisonData) {
    return null
  }

  const {
    comparison_available,
    weather_recommendation_available,
    comparison_note,
    recommendation_summary,
    scoring_weights,
    rankings = [],
  } = comparisonData

  const chartData = rankings.map((r) => ({
    name: r.route_name,
    'Weather Safety': r.weather_safety_score,
    'Travel Efficiency': r.efficiency_score,
    'Total Score': r.total_score,
  }))

  const weatherPct = Math.round((scoring_weights?.weather_safety ?? 0.65) * 100)
  const efficiencyPct = Math.round((scoring_weights?.travel_efficiency ?? 0.35) * 100)

  return (
    <div className="space-y-6">
      <SectionCard
        title="Weather-Aware Route Recommendation"
        subtitle={`${routeData.origin} → ${routeData.destination} · Weights: ${weatherPct}% Weather Safety / ${efficiencyPct}% Travel Efficiency`}
        action={
          <StatusBadge
            status={weather_recommendation_available ? 'online' : 'offline'}
            label={
              weather_recommendation_available
                ? comparison_available
                  ? 'Comparison Ready'
                  : 'Single Route Only'
                : 'Weather Unavailable'
            }
          />
        }
      >
        <div className="space-y-3">
          <div
            className={`rounded-lg border px-4 py-3 text-sm ${
              weather_recommendation_available
                ? 'border-teal-500/35 bg-teal-500/10 text-teal-200'
                : 'border-amber-500/35 bg-amber-500/10 text-amber-200'
            }`}
          >
            <p className="font-semibold">{recommendation_summary}</p>
            <p className="mt-1 text-xs opacity-90">{comparison_note}</p>
          </div>
        </div>
      </SectionCard>

      <SectionCard
        title="Route Score Comparison"
        subtitle="Composite suitability, weather safety, and travel efficiency scores (0–100)"
      >
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
              <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={12} />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0b162c',
                  borderColor: '#334155',
                  color: '#e2e8f0',
                  fontSize: '12px',
                }}
              />
              <Legend wrapperStyle={{ fontSize: '12px' }} />
              <Bar dataKey="Weather Safety" fill="#14b8a6" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Travel Efficiency" fill="#38bdf8" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Total Score" fill="#a855f7" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </SectionCard>

      <SectionCard
        title="Detailed Route Rankings & Scoring Breakdown"
        subtitle="Non-overlapping scoring: 40 pts Corridor Risk Tier + 40 pts Live Weather Margins + 20 pts Live Coverage"
      >
        <div className="overflow-x-auto rounded-lg border border-slate-800">
          <table className="w-full min-w-[820px] border-collapse text-left text-xs">
            <thead className="bg-[#081123] text-slate-400">
              <tr className="border-b border-slate-800">
                <th className="px-3.5 py-2.5 font-medium">Rank</th>
                <th className="px-3.5 py-2.5 font-medium">Route</th>
                <th className="px-3.5 py-2.5 font-medium">Total Score</th>
                <th className="px-3.5 py-2.5 font-medium">Weather Safety</th>
                <th className="px-3.5 py-2.5 font-medium">Efficiency</th>
                <th className="px-3.5 py-2.5 font-medium">Distance / ETA</th>
                <th className="px-3.5 py-2.5 font-medium">Peak Wind / Rain</th>
                <th className="px-3.5 py-2.5 font-medium">Min Visibility</th>
                <th className="px-3.5 py-2.5 font-medium">Risk</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70 bg-[#0b162c]">
              {rankings.map((entry) => (
                <tr
                  key={entry.route_id}
                  onClick={() => onSelectRoute?.(entry.route_id)}
                  className={`transition ${
                    onSelectRoute ? 'cursor-pointer hover:bg-[#11213f]/60' : ''
                  } ${entry.is_recommended ? 'bg-teal-500/5' : ''}`}
                >
                  <td className="px-3.5 py-3 font-semibold text-slate-100">
                    #{entry.rank}
                    {entry.is_recommended && (
                      <span className="ml-2 rounded-full border border-teal-400/40 bg-teal-500/15 px-2 py-0.5 text-[10px] font-semibold text-teal-300">
                        Recommended
                      </span>
                    )}
                  </td>
                  <td className="px-3.5 py-3">
                    <div className="font-semibold text-slate-100">{entry.route_name}</div>
                    <div className="mt-1 max-w-md text-[11px] leading-relaxed text-slate-400">
                      {entry.explanation}
                    </div>
                  </td>
                  <td className="px-3.5 py-3 font-semibold text-teal-300">
                    {entry.total_score} / 100
                  </td>
                  <td className="px-3.5 py-3 text-slate-200">
                    <div>{entry.weather_safety_score} / 100</div>
                    <div className="text-[10px] text-slate-400">
                      Tier {entry.score_breakdown?.tier_score} · Margin{' '}
                      {Math.round(
                        ((entry.score_breakdown?.wind_margin_score ?? 0) +
                          (entry.score_breakdown?.precip_margin_score ?? 0) +
                          (entry.score_breakdown?.visibility_margin_score ?? 0)) *
                          10,
                      ) / 10}{' '}
                      · Cov {entry.score_breakdown?.coverage_score}
                    </div>
                  </td>
                  <td className="px-3.5 py-3 text-slate-200">
                    {entry.efficiency_score} / 100
                  </td>
                  <td className="px-3.5 py-3 text-slate-200">
                    <div>{entry.distance_miles} mi</div>
                    <div className="text-[11px] text-slate-400">
                      {formatDuration(entry.duration_minutes)}
                    </div>
                  </td>
                  <td className="px-3.5 py-3 text-slate-200">
                    <div>
                      {entry.max_wind_mph != null ? `${entry.max_wind_mph} mph` : '—'}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      {entry.max_precipitation_in != null
                        ? `${entry.max_precipitation_in} in/hr`
                        : '—'}
                    </div>
                  </td>
                  <td className="px-3.5 py-3 text-slate-200">
                    {entry.min_visibility_miles != null
                      ? `${entry.min_visibility_miles} mi`
                      : '—'}
                  </td>
                  <td className="px-3.5 py-3">
                    <RiskBadge level={entry.overall_risk} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  )
}
