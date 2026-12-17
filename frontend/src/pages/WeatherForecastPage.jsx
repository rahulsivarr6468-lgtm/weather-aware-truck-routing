import { useState } from 'react'
import {
  Area,
  AreaChart,
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import RiskBadge from '../components/common/RiskBadge'
import SectionCard from '../components/common/SectionCard'
import StatusBadge from '../components/common/StatusBadge'
import { useRoutingState } from '../context/RoutingContext'
import { fetchWeatherForecast } from '../services/weatherService'

function formatHourLabel(isoTime) {
  if (!isoTime) return '—'
  const idx = isoTime.indexOf('T')
  return idx !== -1 ? isoTime.slice(idx + 1, idx + 6) : isoTime
}

function formatWindDirection(deg) {
  if (deg === null || deg === undefined || Number.isNaN(deg)) return '—'
  const dirs = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']
  const idx = Math.round(((deg % 360) / 45)) % 8
  return `${dirs[idx]} (${deg}°)`
}

function parseCoordinatePair(input) {
  const match = input.match(/^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$/)
  if (!match) return null
  return { lat: Number(match[1]), lon: Number(match[2]) }
}

export default function WeatherForecastPage() {
  const { routeData } = useRoutingState()
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [forecast, setForecast] = useState(null)

  async function runForecastLookup(params) {
    setLoading(true)
    setError(null)
    try {
      const data = await fetchWeatherForecast(params)
      setForecast(data)
    } catch (err) {
      setError(
        err.response?.data?.error ||
          err.message ||
          'Unable to fetch weather forecast.',
      )
      setForecast(null)
    } finally {
      setLoading(false)
    }
  }

  function handleSubmit(event) {
    event.preventDefault()
    const trimmed = query.trim()
    if (!trimmed) {
      setError('Enter a city/state (e.g. Dallas, Texas) or lat, lon coordinates.')
      return
    }
    const coords = parseCoordinatePair(trimmed)
    if (coords) {
      runForecastLookup({ lat: coords.lat, lon: coords.lon })
    } else {
      runForecastLookup({ location: trimmed })
    }
  }

  const activeRoute = routeData?.routes?.[0]
  const activeCoords = activeRoute?.geometry?.coordinates || []
  const routeOriginCoord = activeCoords.length > 0 ? activeCoords[0] : null
  const routeDestCoord =
    activeCoords.length > 1 ? activeCoords[activeCoords.length - 1] : null

  const current = forecast?.current
  const hourly = forecast?.hourly || []
  const daily = forecast?.daily || []

  const chartData = hourly.map((slot) => ({
    time: formatHourLabel(slot.time),
    temp: slot.temperature_f,
    feelsLike: slot.feels_like_f,
    wind: slot.wind_speed_mph,
    gusts: slot.wind_gusts_mph,
    precip: slot.precipitation_in,
  }))

  return (
    <div className="space-y-6">
      <SectionCard
        title="Weather Forecast Search"
        subtitle="Inspect current conditions, 24-hour hourly trends, and 7-day forecasts via Open-Meteo"
      >
        <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1">
            <label
              htmlFor="forecast-location-input"
              className="mb-1.5 block text-xs font-medium text-slate-300"
            >
              Location or Coordinates (lat, lon)
            </label>
            <input
              id="forecast-location-input"
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. Dallas, Texas or 32.7767, -96.7970"
              disabled={loading}
              className="w-full rounded-lg border border-slate-700/80 bg-[#081123] px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 outline-none transition focus:border-teal-400 focus:ring-1 focus:ring-teal-400/40 disabled:opacity-60"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="inline-flex h-[42px] items-center justify-center gap-2 rounded-lg bg-teal-500 px-5 text-sm font-semibold text-slate-950 transition hover:bg-teal-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading && (
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-950 border-t-transparent" />
            )}
            {loading ? 'Loading Forecast...' : 'Get Forecast'}
          </button>
        </form>

        {(routeOriginCoord || routeDestCoord) && (
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
            <span className="text-slate-400">Quick fill from active route:</span>
            {routeOriginCoord && (
              <button
                type="button"
                onClick={() => {
                  setQuery(routeData.origin)
                  runForecastLookup({
                    lat: routeOriginCoord[1],
                    lon: routeOriginCoord[0],
                    location: routeData.origin,
                  })
                }}
                className="rounded-md border border-slate-700 bg-[#081123] px-2.5 py-1 text-slate-200 transition hover:border-teal-500/50 hover:text-teal-300"
              >
                Origin: {routeData.origin}
              </button>
            )}
            {routeDestCoord && (
              <button
                type="button"
                onClick={() => {
                  setQuery(routeData.destination)
                  runForecastLookup({
                    lat: routeDestCoord[1],
                    lon: routeDestCoord[0],
                    location: routeData.destination,
                  })
                }}
                className="rounded-md border border-slate-700 bg-[#081123] px-2.5 py-1 text-slate-200 transition hover:border-teal-500/50 hover:text-teal-300"
              >
                Destination: {routeData.destination}
              </button>
            )}
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-300"
          >
            <span className="font-semibold">Forecast error:</span> {error}
          </div>
        )}
      </SectionCard>

      {!forecast && !loading && !error && (
        <SectionCard title="Standalone Weather Dashboard">
          <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-700/80 bg-[#081123] px-6 py-14 text-center">
            <p className="text-base font-semibold text-slate-100">
              Search a location to inspect live weather
            </p>
            <p className="mt-2 max-w-md text-sm text-slate-400">
              Enter any city, state, or coordinate pair above to view current truck-relevant weather conditions, hourly charts, and 7-day forecasts.
            </p>
          </div>
        </SectionCard>
      )}

      {forecast && forecast.data_status === 'unavailable' && (
        <SectionCard
          title={`Weather Unavailable — ${forecast.location}`}
          action={<RiskBadge level="UNKNOWN" />}
        >
          <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
            <p className="font-semibold">Live weather data is currently unavailable.</p>
            <p className="mt-1 opacity-90">
              {forecast.error || 'Open-Meteo returned no observations for this location.'}
            </p>
          </div>
        </SectionCard>
      )}

      {forecast && forecast.data_status === 'live' && current && (
        <>
          <SectionCard
            title={`Current Conditions — ${forecast.location}`}
            subtitle={`Coords: ${forecast.latitude}, ${forecast.longitude} · Timezone: ${forecast.timezone || 'UTC'} (${forecast.timezone_abbreviation || ''}) · Observed: ${current.time || '—'}`}
            action={
              <div className="flex items-center gap-2">
                <StatusBadge status="online" label="Current Observation" />
                <RiskBadge level={current.risk_level} />
              </div>
            }
          >
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
                <p className="text-[11px] font-medium text-slate-400">Temperature / Feels Like</p>
                <p className="mt-1 text-xl font-bold text-slate-100">
                  {current.temperature_f != null ? `${current.temperature_f} °F` : '—'}
                </p>
                <p className="mt-0.5 text-xs text-slate-400">
                  Feels like {current.feels_like_f != null ? `${current.feels_like_f} °F` : '—'}
                </p>
              </div>

              <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
                <p className="text-[11px] font-medium text-slate-400">Condition &amp; Visibility</p>
                <p className="mt-1 text-base font-semibold text-teal-300">
                  {current.condition}
                </p>
                <p className="mt-0.5 text-xs text-slate-400">
                  Visibility:{' '}
                  {current.visibility_miles != null
                    ? `${current.visibility_miles} mi`
                    : 'Unavailable'}
                </p>
              </div>

              <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
                <p className="text-[11px] font-medium text-slate-400">Wind &amp; Gusts</p>
                <p className="mt-1 text-base font-semibold text-slate-100">
                  {current.wind_speed_mph != null ? `${current.wind_speed_mph} mph` : '—'}
                </p>
                <p className="mt-0.5 text-xs text-slate-400">
                  Gusts {current.wind_gusts_mph != null ? `${current.wind_gusts_mph} mph` : '—'} ·{' '}
                  {formatWindDirection(current.wind_direction_deg)}
                </p>
              </div>

              <div className="rounded-lg border border-slate-800 bg-[#081123] p-4">
                <p className="text-[11px] font-medium text-slate-400">Precipitation &amp; Rain</p>
                <p className="mt-1 text-base font-semibold text-slate-100">
                  {current.precipitation_in != null ? `${current.precipitation_in} in` : '—'}
                </p>
                <p className="mt-0.5 text-xs text-slate-400">
                  Rain: {current.rain_in != null ? `${current.rain_in} in` : '—'} · WMO{' '}
                  {current.weather_code ?? '—'}
                </p>
              </div>
            </div>

            {current.risk_reasons?.length > 0 && (
              <div className="mt-4 rounded-lg border border-slate-800 bg-[#081123] px-4 py-2.5 text-xs text-slate-300">
                <span className="font-semibold text-slate-100">Risk Assessment: </span>
                {current.risk_reasons.join(' · ')}
              </div>
            )}
          </SectionCard>

          {chartData.length > 0 && (
            <div className="grid gap-6 lg:grid-cols-2">
              <SectionCard
                title="24-Hour Temperature Forecast"
                subtitle="Hourly temperature vs. feels-like (°F)"
                action={<StatusBadge status="checking" label="Hourly Forecast" />}
              >
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="time" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} unit="°F" />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#0b162c',
                          borderColor: '#334155',
                          color: '#e2e8f0',
                          fontSize: '12px',
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: '12px' }} />
                      <Area
                        type="monotone"
                        dataKey="temp"
                        name="Temperature (°F)"
                        stroke="#2dd4bf"
                        fill="#14b8a6"
                        fillOpacity={0.2}
                      />
                      <Line
                        type="monotone"
                        dataKey="feelsLike"
                        name="Feels Like (°F)"
                        stroke="#38bdf8"
                        strokeWidth={2}
                        dot={false}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </SectionCard>

              <SectionCard
                title="24-Hour Wind &amp; Precipitation Forecast"
                subtitle="Wind speed, gusts (mph), and precipitation (in)"
                action={<StatusBadge status="checking" label="Hourly Forecast" />}
              >
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="time" stroke="#94a3b8" fontSize={11} />
                      <YAxis yAxisId="wind" stroke="#94a3b8" fontSize={11} unit=" mph" />
                      <YAxis yAxisId="rain" orientation="right" stroke="#94a3b8" fontSize={11} unit=" in" />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#0b162c',
                          borderColor: '#334155',
                          color: '#e2e8f0',
                          fontSize: '12px',
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: '12px' }} />
                      <Bar
                        yAxisId="rain"
                        dataKey="precip"
                        name="Precipitation (in)"
                        fill="#38bdf8"
                        radius={[3, 3, 0, 0]}
                      />
                      <Line
                        yAxisId="wind"
                        type="monotone"
                        dataKey="wind"
                        name="Wind (mph)"
                        stroke="#2dd4bf"
                        strokeWidth={2}
                        dot={false}
                      />
                      <Line
                        yAxisId="wind"
                        type="monotone"
                        dataKey="gusts"
                        name="Gusts (mph)"
                        stroke="#f59e0b"
                        strokeWidth={1.5}
                        strokeDasharray="4 4"
                        dot={false}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </SectionCard>
            </div>
          )}

          {hourly.length > 0 && (
            <SectionCard
              title="Hourly Forecast Timeline (Next 24 Hours)"
              subtitle={`Local timezone: ${forecast.timezone || 'UTC'}`}
            >
              <div className="flex gap-3 overflow-x-auto pb-2">
                {hourly.map((slot) => (
                  <div
                    key={slot.time}
                    className="min-w-[148px] shrink-0 rounded-lg border border-slate-800 bg-[#081123] p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-100">
                        {formatHourLabel(slot.time)}
                      </span>
                      <RiskBadge level={slot.risk_level} />
                    </div>
                    <p className="mt-2 text-sm font-bold text-teal-300">
                      {slot.temperature_f != null ? `${slot.temperature_f} °F` : '—'}
                    </p>
                    <p className="mt-0.5 truncate text-[11px] text-slate-300">
                      {slot.condition}
                    </p>
                    <div className="mt-2 space-y-0.5 border-t border-slate-800/80 pt-2 text-[11px] text-slate-400">
                      <p>Wind: {slot.wind_speed_mph ?? '—'} mph</p>
                      <p>Precip: {slot.precipitation_in ?? '—'} in</p>
                      <p>Vis: {slot.visibility_miles != null ? `${slot.visibility_miles} mi` : '—'}</p>
                    </div>
                  </div>
                ))}
              </div>
            </SectionCard>
          )}

          {daily.length > 0 && (
            <SectionCard
              title="7-Day Daily Forecast"
              subtitle="Daily temperature range, precipitation totals, and peak wind advisories"
            >
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
                {daily.map((day) => (
                  <div
                    key={day.date}
                    className="flex flex-col justify-between rounded-lg border border-slate-800 bg-[#081123] p-3.5 text-xs"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-1">
                        <span className="font-semibold text-slate-100">{day.date}</span>
                      </div>
                      <div className="mt-1.5">
                        <RiskBadge level={day.risk_level} />
                      </div>
                      <p className="mt-2 text-slate-300">{day.condition}</p>
                    </div>

                    <div className="mt-3 space-y-1 border-t border-slate-800/80 pt-2.5 text-[11px]">
                      <p className="font-semibold text-slate-100">
                        {day.temp_max_f ?? '—'}° /{' '}
                        <span className="text-slate-400">{day.temp_min_f ?? '—'}°F</span>
                      </p>
                      <p className="text-slate-400">
                        Precip: {day.precipitation_sum_in ?? '—'} in
                      </p>
                      <p className="text-slate-400">
                        Max Wind: {day.wind_speed_max_mph ?? '—'} mph
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </SectionCard>
          )}
        </>
      )}
    </div>
  )
}
