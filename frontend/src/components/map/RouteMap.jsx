import { useEffect, useMemo } from 'react'
import {
  CircleMarker,
  GeoJSON,
  MapContainer,
  Polyline,
  Popup,
  TileLayer,
  useMap,
} from 'react-leaflet'
import L from 'leaflet'
import RiskBadge, { RISK_COLORS } from '../common/RiskBadge'

const DEFAULT_CENTER = [39.5, -98.35]
const DEFAULT_ZOOM = 4

const RISK_PRIORITY = {
  HIGH: 3,
  MEDIUM: 2,
  UNKNOWN: 1,
  LOW: 0,
}

function formatUtcTime(isoString) {
  if (!isoString) return '—'
  const dt = new Date(isoString)
  if (Number.isNaN(dt.getTime())) return isoString
  return dt.toISOString().replace('T', ' ').slice(0, 16) + ' UTC'
}

function FitRouteBounds({ coordinates }) {
  const map = useMap()

  useEffect(() => {
    if (!Array.isArray(coordinates) || coordinates.length < 2) return
    const latLngs = coordinates.map(([lon, lat]) => [lat, lon])
    const bounds = L.latLngBounds(latLngs)
    if (bounds.isValid()) {
      map.fitBounds(bounds, { padding: [36, 36] })
    }
  }, [map, coordinates])

  return null
}

function findClosestCoordinateIndex(coords, targetLat, targetLon, startIndex) {
  let bestIdx = startIndex
  let bestDist = Infinity

  for (let i = startIndex; i < coords.length; i += 1) {
    const [lon, lat] = coords[i]
    const dLat = lat - targetLat
    const dLon = lon - targetLon
    const distSq = dLat * dLat + dLon * dLon
    if (distSq < bestDist) {
      bestDist = distSq
      bestIdx = i
    }
  }
  return bestIdx
}

function buildRiskSections(coords, checkpoints) {
  if (!Array.isArray(coords) || coords.length < 2) return []
  if (!Array.isArray(checkpoints) || checkpoints.length < 2) return []

  const indices = []
  let searchStart = 0
  for (const cp of checkpoints) {
    const idx = findClosestCoordinateIndex(
      coords,
      cp.latitude,
      cp.longitude,
      searchStart,
    )
    indices.push(idx)
    searchStart = idx
  }

  const sections = []
  for (let i = 0; i < checkpoints.length - 1; i += 1) {
    const startIdx = indices[i]
    const endIdx = indices[i + 1]
    if (endIdx <= startIdx) continue

    const leftRisk = checkpoints[i].risk_level || 'UNKNOWN'
    const rightRisk = checkpoints[i + 1].risk_level || 'UNKNOWN'
    const sectionRisk =
      (RISK_PRIORITY[leftRisk] ?? 1) >= (RISK_PRIORITY[rightRisk] ?? 1)
        ? leftRisk
        : rightRisk

    const positions = coords
      .slice(startIdx, endIdx + 1)
      .map(([lon, lat]) => [lat, lon])

    sections.push({
      id: `${checkpoints[i].checkpoint_id}-${checkpoints[i + 1].checkpoint_id}`,
      riskLevel: sectionRisk,
      positions,
    })
  }

  return sections
}

export default function RouteMap({
  route,
  allRoutes = [],
  recommendedRouteId = null,
  weatherAnalysis,
  originLabel,
  destinationLabel,
  loading = false,
  error = null,
}) {
  const coordinates = route?.geometry?.coordinates || []
  const checkpoints = weatherAnalysis?.checkpoints || []
  const isRecommended =
    Boolean(recommendedRouteId) && route?.route_id === recommendedRouteId

  const otherRoutes = useMemo(
    () =>
      (allRoutes || []).filter(
        (r) => r?.route_id !== route?.route_id && r?.geometry?.coordinates?.length >= 2,
      ),
    [allRoutes, route?.route_id],
  )

  const riskSections = useMemo(
    () => buildRiskSections(coordinates, checkpoints),
    [coordinates, checkpoints],
  )

  const originCoord = coordinates.length > 0 ? coordinates[0] : null
  const destCoord =
    coordinates.length > 1 ? coordinates[coordinates.length - 1] : null

  if (loading) {
    return (
      <div className="flex h-[340px] flex-col items-center justify-center rounded-xl border border-slate-800 bg-[#081123] px-4 text-center sm:h-[420px]">
        <span className="h-7 w-7 animate-spin rounded-full border-2 border-teal-400 border-t-transparent" />
        <p className="mt-3 text-sm font-medium text-slate-200">
          Loading route geometry and map...
        </p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="flex h-[340px] flex-col items-center justify-center rounded-xl border border-rose-500/30 bg-rose-500/10 px-6 text-center sm:h-[420px]">
        <p className="text-sm font-semibold text-rose-300">Map unavailable</p>
        <p className="mt-1 max-w-md text-xs text-rose-200/80">{error}</p>
      </div>
    )
  }

  if (!route || coordinates.length < 2) {
    return (
      <div className="flex h-[340px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-700/80 bg-[#081123] px-6 text-center sm:h-[420px]">
        <p className="text-sm font-semibold text-slate-200">
          No route selected
        </p>
        <p className="mt-1 max-w-md text-xs text-slate-400">
          Enter an origin and destination above and click Generate Routes to view the interactive corridor map and weather checkpoints.
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      <div className="overflow-hidden rounded-xl border border-slate-800 bg-[#060d1b]">
        <MapContainer
          center={DEFAULT_CENTER}
          zoom={DEFAULT_ZOOM}
          className="h-[340px] w-full sm:h-[420px] lg:h-[480px]"
          scrollWheelZoom
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          <FitRouteBounds coordinates={coordinates} />

          {/* Non-selected alternative routes rendered subtly for comparison */}
          {otherRoutes.map((alt) => (
            <GeoJSON
              key={`alt-${alt.route_id}-${alt.geometry.coordinates.length}`}
              data={alt.geometry}
              style={{
                color: alt.route_id === recommendedRouteId ? '#2dd4bf' : '#64748b',
                weight: alt.route_id === recommendedRouteId ? 4 : 3,
                opacity: alt.route_id === recommendedRouteId ? 0.65 : 0.45,
                dashArray: alt.route_id === recommendedRouteId ? undefined : '6 6',
              }}
            />
          ))}

          {/* Highlighted glow underneath the recommended route */}
          {isRecommended && (
            <GeoJSON
              key={`rec-halo-${route.route_id}-${coordinates.length}`}
              data={route.geometry}
              style={{
                color: '#2dd4bf',
                weight: 10,
                opacity: 0.3,
              }}
            />
          )}

          {/* Base GeoJSON LineString from OpenRouteService */}
          <GeoJSON
            key={`${route.route_id}-${coordinates.length}`}
            data={route.geometry}
            style={{
              color: '#0d9488',
              weight: riskSections.length > 0 ? 3 : 5,
              opacity: riskSections.length > 0 ? 0.35 : 0.9,
            }}
          />

          {/* Risk-colored corridor sections derived from actual checkpoint risk levels */}
          {riskSections.map((section) => (
            <Polyline
              key={section.id}
              positions={section.positions}
              pathOptions={{
                color: RISK_COLORS[section.riskLevel] || RISK_COLORS.UNKNOWN,
                weight: 5,
                opacity: 0.9,
                dashArray: section.riskLevel === 'UNKNOWN' ? '6 6' : undefined,
              }}
            />
          ))}

          {/* Origin Marker */}
          {originCoord && (
            <CircleMarker
              center={[originCoord[1], originCoord[0]]}
              radius={8}
              pathOptions={{
                color: '#ffffff',
                weight: 2,
                fillColor: '#38bdf8',
                fillOpacity: 1,
              }}
            >
              <Popup>
                <div className="min-w-[180px] space-y-1 text-xs">
                  <p className="font-semibold text-sky-300">Origin</p>
                  <p className="text-slate-100">{originLabel || 'Start'}</p>
                  <p className="font-mono text-[11px] text-slate-400">
                    {originCoord[1].toFixed(5)}, {originCoord[0].toFixed(5)}
                  </p>
                </div>
              </Popup>
            </CircleMarker>
          )}

          {/* Destination Marker */}
          {destCoord && (
            <CircleMarker
              center={[destCoord[1], destCoord[0]]}
              radius={8}
              pathOptions={{
                color: '#ffffff',
                weight: 2,
                fillColor: '#a855f7',
                fillOpacity: 1,
              }}
            >
              <Popup>
                <div className="min-w-[180px] space-y-1 text-xs">
                  <p className="font-semibold text-purple-300">Destination</p>
                  <p className="text-slate-100">{destinationLabel || 'End'}</p>
                  <p className="font-mono text-[11px] text-slate-400">
                    {destCoord[1].toFixed(5)}, {destCoord[0].toFixed(5)}
                  </p>
                </div>
              </Popup>
            </CircleMarker>
          )}

          {/* Weather Checkpoint Markers */}
          {checkpoints.map((cp) => {
            const w = cp.weather || {}
            const isLive = w.data_status === 'live'
            const color = RISK_COLORS[cp.risk_level] || RISK_COLORS.UNKNOWN

            return (
              <CircleMarker
                key={cp.checkpoint_id}
                center={[cp.latitude, cp.longitude]}
                radius={7}
                pathOptions={{
                  color: '#060d1b',
                  weight: 2,
                  fillColor: color,
                  fillOpacity: 0.95,
                }}
              >
                <Popup>
                  <div className="min-w-[230px] space-y-2 text-xs text-slate-200">
                    <div className="flex items-center justify-between gap-2 border-b border-slate-700/80 pb-1.5">
                      <div>
                        <p className="font-semibold text-slate-100">{cp.label}</p>
                        <p className="text-[11px] text-slate-400">
                          Mile {cp.mile_marker}
                        </p>
                      </div>
                      <RiskBadge level={cp.risk_level} />
                    </div>

                    <div className="grid grid-cols-2 gap-x-3 gap-y-1 text-[11px]">
                      <span className="text-slate-400">Est. Arrival:</span>
                      <span className="text-right text-slate-100">
                        {formatUtcTime(cp.estimated_arrival_utc)}
                      </span>

                      <span className="text-slate-400">Data Status:</span>
                      <span
                        className={`text-right font-medium ${
                          isLive ? 'text-teal-300' : 'text-slate-400'
                        }`}
                      >
                        {isLive ? 'Live (Open-Meteo)' : 'Unavailable'}
                      </span>

                      <span className="text-slate-400">Condition:</span>
                      <span className="text-right text-slate-100">
                        {w.condition || 'Unavailable'}
                      </span>

                      <span className="text-slate-400">Temperature:</span>
                      <span className="text-right text-slate-100">
                        {w.temperature_f != null ? `${w.temperature_f} °F` : 'Unavailable'}
                      </span>

                      <span className="text-slate-400">Wind Speed:</span>
                      <span className="text-right text-slate-100">
                        {w.wind_speed_mph != null ? `${w.wind_speed_mph} mph` : 'Unavailable'}
                      </span>

                      <span className="text-slate-400">Precipitation:</span>
                      <span className="text-right text-slate-100">
                        {w.precipitation_in != null ? `${w.precipitation_in} in` : 'Unavailable'}
                      </span>

                      <span className="text-slate-400">Visibility:</span>
                      <span className="text-right text-slate-100">
                        {w.visibility_miles != null ? `${w.visibility_miles} mi` : 'Unavailable'}
                      </span>
                    </div>
                  </div>
                </Popup>
              </CircleMarker>
            )
          })}
        </MapContainer>
      </div>

      {/* Compact Map Legend */}
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-lg border border-slate-800/80 bg-[#081123] px-3.5 py-2 text-[11px] text-slate-300">
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-sky-400 ring-1 ring-white" />
          Origin
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-purple-500 ring-1 ring-white" />
          Destination
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-teal-500" />
          LOW Risk
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-amber-500" />
          MEDIUM Risk
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-rose-500" />
          HIGH Risk
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-slate-400" />
          UNKNOWN / Unavailable
        </span>
        {recommendedRouteId && (
          <span className="flex items-center gap-1.5 text-teal-300">
            <span className="h-2.5 w-5 rounded-full bg-teal-400/40 ring-1 ring-teal-400" />
            Recommended Route
          </span>
        )}
      </div>
    </div>
  )
}
