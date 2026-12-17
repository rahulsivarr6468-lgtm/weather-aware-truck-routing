import { useState } from 'react'
import { Link } from 'react-router-dom'
import RiskBadge from '../components/common/RiskBadge'
import SectionCard from '../components/common/SectionCard'
import StatusBadge from '../components/common/StatusBadge'
import RouteMap from '../components/map/RouteMap'
import RouteInfoPanel from '../components/routing/RouteInfoPanel'
import { useRoutingState } from '../context/RoutingContext'
import {
  compareRoutes,
  downloadSafetyReportPdf,
  generateRoutes,
} from '../services/routeService'
import { analyzeRouteWeather } from '../services/weatherService'

function formatDuration(minutes) {
  if (typeof minutes !== 'number' || Number.isNaN(minutes)) return '—'
  const hrs = Math.floor(minutes / 60)
  const mins = Math.round(minutes % 60)
  if (hrs === 0) return `${mins} min`
  return `${hrs}h ${mins}m (${minutes} min)`
}

function formatUtcTime(isoString) {
  if (!isoString) return '—'
  const dt = new Date(isoString)
  if (Number.isNaN(dt.getTime())) return isoString
  return dt.toISOString().replace('T', ' ').slice(0, 16) + ' UTC'
}

export default function RoutePlannerPage() {
  const {
    origin,
    setOrigin,
    destination,
    setDestination,
    routeData,
    setRouteData,
    weatherMap,
    setWeatherMap,
    comparisonData,
    setComparisonData,
    selectedRouteId,
    setSelectedRouteId,
  } = useRoutingState()

  const [loading, setLoading] = useState(false)
  const [weatherLoading, setWeatherLoading] = useState(false)
  const [pdfLoading, setPdfLoading] = useState(false)
  const [error, setError] = useState(null)
  const [weatherError, setWeatherError] = useState(null)
  const [pdfError, setPdfError] = useState(null)

  async function handleSubmit(event) {
    event.preventDefault()

    const trimmedOrigin = origin.trim()
    const trimmedDestination = destination.trim()

    if (!trimmedOrigin || !trimmedDestination) {
      setError('Please enter both an origin and a destination.')
      return
    }

    setLoading(true)
    setError(null)
    setWeatherError(null)
    setWeatherMap({})
    setComparisonData(null)
    setSelectedRouteId(null)

    try {
      const data = await generateRoutes({
        origin: trimmedOrigin,
        destination: trimmedDestination,
      })
      setRouteData(data)
      if (data.routes?.length > 0) {
        setSelectedRouteId(data.routes[0].route_id)
      }
      setLoading(false)

      if (data.routes?.length > 0) {
        setWeatherLoading(true)
        try {
          const weatherRes = await analyzeRouteWeather(data.routes)
          const map = {}
          for (const item of weatherRes.analyses || []) {
            map[item.route_id] = item
          }
          setWeatherMap(map)

          const comparisonRes = await compareRoutes(
            data.routes,
            weatherRes.analyses || [],
          )
          setComparisonData(comparisonRes)
          if (comparisonRes.recommended_route_id) {
            setSelectedRouteId(comparisonRes.recommended_route_id)
          }
        } catch (wErr) {
          setWeatherError(
            wErr.response?.data?.error ||
              wErr.message ||
              'Unable to retrieve live weather analysis for this route.',
          )
        } finally {
          setWeatherLoading(false)
        }
      }
    } catch (err) {
      const serverMessage = err.response?.data?.error
      setError(
        serverMessage ||
          err.message ||
          'Failed to generate routes. Please try again.',
      )
      setRouteData(null)
      setComparisonData(null)
      setLoading(false)
    }
  }

  const selectedRoute =
    routeData?.routes?.find((r) => r.route_id === selectedRouteId) ||
    routeData?.routes?.[0]
  const selectedWeather = selectedRoute ? weatherMap[selectedRoute.route_id] : null
  const recommendedRouteId = comparisonData?.recommended_route_id || null

  const canDownloadReport =
    Boolean(selectedRoute) &&
    Boolean(selectedWeather) &&
    (selectedWeather?.live_checkpoints ?? 0) > 0 &&
    !weatherLoading &&
    !pdfLoading

  async function handleDownloadPdf() {
    if (!canDownloadReport) return
    setPdfLoading(true)
    setPdfError(null)
    try {
      await downloadSafetyReportPdf({
        origin: routeData?.origin || origin,
        destination: routeData?.destination || destination,
        route: selectedRoute,
        weatherAnalysis: selectedWeather,
        comparison: comparisonData,
      })
    } catch (err) {
      setPdfError(
        err.response?.data?.error ||
          err.message ||
          'Failed to generate Driver Safety PDF report.',
      )
    } finally {
      setPdfLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <SectionCard
        title="Route Planner"
        subtitle="Generate truck routes via OpenRouteService and evaluate live corridor weather risk via Open-Meteo"
      >
        <form onSubmit={handleSubmit} className="grid gap-4 md:grid-cols-[1fr_1fr_auto] md:items-end">
          <div>
            <label
              htmlFor="origin-input"
              className="mb-1.5 block text-xs font-medium text-slate-300"
            >
              Origin
            </label>
            <input
              id="origin-input"
              type="text"
              value={origin}
              onChange={(e) => setOrigin(e.target.value)}
              placeholder="e.g. Dallas, Texas"
              disabled={loading || weatherLoading}
              className="w-full rounded-lg border border-slate-700/80 bg-[#081123] px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 outline-none transition focus:border-teal-400 focus:ring-1 focus:ring-teal-400/40 disabled:opacity-60"
            />
          </div>

          <div>
            <label
              htmlFor="destination-input"
              className="mb-1.5 block text-xs font-medium text-slate-300"
            >
              Destination
            </label>
            <input
              id="destination-input"
              type="text"
              value={destination}
              onChange={(e) => setDestination(e.target.value)}
              placeholder="e.g. Houston, Texas"
              disabled={loading || weatherLoading}
              className="w-full rounded-lg border border-slate-700/80 bg-[#081123] px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 outline-none transition focus:border-teal-400 focus:ring-1 focus:ring-teal-400/40 disabled:opacity-60"
            />
          </div>

          <button
            type="submit"
            disabled={loading || weatherLoading}
            className="inline-flex h-[42px] items-center justify-center gap-2 rounded-lg bg-teal-500 px-5 text-sm font-semibold text-slate-950 transition hover:bg-teal-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {(loading || weatherLoading) && (
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-950 border-t-transparent" />
            )}
            {loading
              ? 'Generating Routes...'
              : weatherLoading
                ? 'Analyzing Weather...'
                : 'Generate Routes'}
          </button>
        </form>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-300"
          >
            <span className="font-semibold">Route generation error:</span> {error}
          </div>
        )}
      </SectionCard>

      {comparisonData && (
        <SectionCard
          title="Recommendation Summary"
          subtitle={comparisonData.comparison_note}
          action={
            <Link
              to="/route-analysis"
              className="rounded-lg border border-teal-500/40 bg-teal-500/15 px-3 py-1.5 text-xs font-medium text-teal-300 transition hover:bg-teal-500/25"
            >
              Open Route Analysis &rarr;
            </Link>
          }
        >
          <div
            className={`rounded-lg border px-4 py-3 text-xs ${
              comparisonData.weather_recommendation_available
                ? 'border-teal-500/30 bg-teal-500/10 text-teal-200'
                : 'border-amber-500/30 bg-amber-500/10 text-amber-200'
            }`}
          >
            {comparisonData.recommendation_summary}
          </div>
        </SectionCard>
      )}

      {routeData && (
        <SectionCard
          title="Generated Routes"
          subtitle={`${routeData.origin} → ${routeData.destination}`}
          action={
            <StatusBadge
              status="online"
              label={`${routeData.count} ${routeData.count === 1 ? 'Route' : 'Routes'} Found`}
            />
          }
        >
          <div className="grid gap-4 lg:grid-cols-3">
            {routeData.routes?.map((route) => {
              const analysis = weatherMap[route.route_id]
              const ranking = comparisonData?.rankings?.find(
                (r) => r.route_id === route.route_id,
              )
              const isSelected = route.route_id === selectedRoute?.route_id
              const isRecommended = route.route_id === recommendedRouteId

              return (
                <article
                  key={route.route_id}
                  onClick={() => setSelectedRouteId(route.route_id)}
                  className={`flex cursor-pointer flex-col justify-between rounded-xl border p-4 transition ${
                    isSelected
                      ? 'border-teal-400/70 bg-[#0d1c38]'
                      : 'border-slate-800 bg-[#081123] hover:border-teal-500/40'
                  }`}
                >
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold uppercase tracking-wider text-teal-400">
                        {route.route_id}
                      </span>
                      <div className="flex items-center gap-1.5">
                        {isRecommended && (
                          <span className="rounded-full border border-teal-400/40 bg-teal-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-teal-300">
                            Recommended
                          </span>
                        )}
                        {analysis && <RiskBadge level={analysis.overall_risk} />}
                      </div>
                    </div>

                    <h3 className="mt-1.5 text-base font-semibold text-slate-100">
                      {route.route_name}
                    </h3>

                    <p className="mt-2 text-xs leading-relaxed text-slate-400">
                      {ranking?.explanation || route.summary}
                    </p>
                  </div>

                  <div className="mt-4 grid grid-cols-3 gap-2 border-t border-slate-800/80 pt-3">
                    <div>
                      <p className="text-[11px] font-medium text-slate-400">Distance</p>
                      <p className="mt-0.5 text-sm font-semibold text-slate-100">
                        {route.distance_miles} mi
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] font-medium text-slate-400">Travel Time</p>
                      <p className="mt-0.5 text-sm font-semibold text-slate-100">
                        {formatDuration(route.duration_minutes)}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] font-medium text-slate-400">Score</p>
                      <p className="mt-0.5 text-sm font-semibold text-teal-300">
                        {ranking ? `${ranking.total_score}/100` : '—'}
                      </p>
                    </div>
                  </div>
                </article>
              )
            })}
          </div>
        </SectionCard>
      )}

      <SectionCard
        title={
          selectedRoute
            ? `Interactive Route Map — ${selectedRoute.route_name}`
            : 'Interactive Route Map'
        }
        subtitle={
          selectedRoute
            ? `${routeData.origin} → ${routeData.destination} (click any checkpoint marker for live weather details)`
            : 'OpenStreetMap corridor view with weather checkpoint markers'
        }
        action={
          selectedWeather ? <RiskBadge level={selectedWeather.overall_risk} /> : null
        }
      >
        <RouteMap
          route={selectedRoute}
          allRoutes={routeData?.routes || []}
          recommendedRouteId={recommendedRouteId}
          weatherAnalysis={selectedWeather}
          originLabel={routeData?.origin}
          destinationLabel={routeData?.destination}
          loading={loading}
          error={error}
        />
      </SectionCard>

      {selectedRoute && (
        <SectionCard
          title={`Route Information & Advisories — ${selectedRoute.route_name}`}
          subtitle="Corridor summary, checkpoint coverage, and driver guidance"
          action={
            <button
              type="button"
              onClick={handleDownloadPdf}
              disabled={!canDownloadReport}
              title={
                !selectedWeather || (selectedWeather?.live_checkpoints ?? 0) === 0
                  ? 'Live weather checkpoint data is required before downloading the safety report.'
                  : 'Download Driver Safety & Route Assessment PDF'
              }
              className="inline-flex items-center gap-2 rounded-lg border border-teal-400/50 bg-teal-500/15 px-3.5 py-1.5 text-xs font-semibold text-teal-300 transition hover:bg-teal-500/25 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {pdfLoading && (
                <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-teal-300 border-t-transparent" />
              )}
              {pdfLoading ? 'Generating PDF...' : 'Download Safety Report'}
            </button>
          }
        >
          {pdfError && (
            <div
              role="alert"
              className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-300"
            >
              <span className="font-semibold">PDF export error:</span> {pdfError}
            </div>
          )}
          <RouteInfoPanel
            origin={routeData?.origin}
            destination={routeData?.destination}
            route={selectedRoute}
            weatherAnalysis={selectedWeather}
            weatherLoading={weatherLoading}
          />
        </SectionCard>
      )}

      {weatherLoading && (
        <SectionCard
          title="Corridor Weather & Risk Analysis"
          subtitle="Fetching live Open-Meteo forecasts for sampled route checkpoints..."
        >
          <div className="flex items-center gap-3 py-6 text-sm text-slate-300">
            <span className="h-5 w-5 animate-spin rounded-full border-2 border-teal-400 border-t-transparent" />
            <span>Evaluating checkpoint arrival forecasts and truck safety thresholds...</span>
          </div>
        </SectionCard>
      )}

      {weatherError && (
        <SectionCard title="Corridor Weather & Risk Analysis">
          <div
            role="alert"
            className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-300"
          >
            <span className="font-semibold">Weather analysis unavailable:</span> {weatherError}
          </div>
        </SectionCard>
      )}

      {selectedWeather && (
        <SectionCard
          title={`Weather Checkpoints Table — ${selectedRoute?.route_name || selectedWeather.route_id}`}
          subtitle={`${selectedWeather.live_checkpoints}/${selectedWeather.checkpoint_count} live Open-Meteo checkpoints`}
          action={<RiskBadge level={selectedWeather.overall_risk} />}
        >
          <div className="overflow-x-auto rounded-lg border border-slate-800">
            <table className="w-full min-w-[720px] border-collapse text-left text-xs">
              <thead className="bg-[#081123] text-slate-400">
                <tr className="border-b border-slate-800">
                  <th className="px-3.5 py-2.5 font-medium">Checkpoint</th>
                  <th className="px-3.5 py-2.5 font-medium">Coordinates</th>
                  <th className="px-3.5 py-2.5 font-medium">Est. Arrival</th>
                  <th className="px-3.5 py-2.5 font-medium">Data Source</th>
                  <th className="px-3.5 py-2.5 font-medium">Condition</th>
                  <th className="px-3.5 py-2.5 font-medium">Temp</th>
                  <th className="px-3.5 py-2.5 font-medium">Wind</th>
                  <th className="px-3.5 py-2.5 font-medium">Precip</th>
                  <th className="px-3.5 py-2.5 font-medium">Visibility</th>
                  <th className="px-3.5 py-2.5 font-medium">Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 bg-[#0b162c]">
                {selectedWeather.checkpoints?.map((cp) => {
                  const w = cp.weather || {}
                  const isLive = w.data_status === 'live'

                  return (
                    <tr key={cp.checkpoint_id} className="hover:bg-[#11213f]/50">
                      <td className="px-3.5 py-3 font-medium text-slate-100">
                        <div>{cp.label}</div>
                        <div className="text-[11px] text-slate-400">
                          Mile {cp.mile_marker}
                        </div>
                      </td>
                      <td className="px-3.5 py-3 font-mono text-[11px] text-slate-300">
                        {cp.latitude}, {cp.longitude}
                      </td>
                      <td className="px-3.5 py-3 text-slate-300">
                        {formatUtcTime(cp.estimated_arrival_utc)}
                      </td>
                      <td className="px-3.5 py-3">
                        {isLive ? (
                          <span className="rounded-full border border-teal-500/30 bg-teal-500/10 px-2 py-0.5 text-[11px] text-teal-300">
                            Live
                          </span>
                        ) : (
                          <span className="rounded-full border border-slate-600 bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300">
                            Unavailable
                          </span>
                        )}
                      </td>
                      <td className="px-3.5 py-3 text-slate-200">
                        {w.condition || '—'}
                      </td>
                      <td className="px-3.5 py-3 text-slate-200">
                        {w.temperature_f != null ? `${w.temperature_f} °F` : '—'}
                      </td>
                      <td className="px-3.5 py-3 text-slate-200">
                        {w.wind_speed_mph != null ? `${w.wind_speed_mph} mph` : '—'}
                      </td>
                      <td className="px-3.5 py-3 text-slate-200">
                        {w.precipitation_in != null ? `${w.precipitation_in} in` : '—'}
                      </td>
                      <td className="px-3.5 py-3 text-slate-200">
                        {w.visibility_miles != null ? `${w.visibility_miles} mi` : '—'}
                      </td>
                      <td className="px-3.5 py-3">
                        <RiskBadge level={cp.risk_level} />
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </SectionCard>
      )}
    </div>
  )
}
