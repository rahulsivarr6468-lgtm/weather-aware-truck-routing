import apiClient from './apiClient'

/**
 * Analyze weather checkpoints and truck risk levels for generated routes.
 * POST /api/weather/analyze/
 */
export async function analyzeRouteWeather(routes) {
  const response = await apiClient.post(
    '/weather/analyze/',
    { routes },
    { timeout: 30000 },
  )
  return response.data
}

/**
 * Retrieve current conditions, 24h hourly forecast, and 7-day daily forecast.
 * GET /api/weather/forecast/
 */
export async function fetchWeatherForecast({ location, lat, lon }) {
  const params = {}
  if (lat !== undefined && lon !== undefined) {
    params.lat = lat
    params.lon = lon
  }
  if (location) {
    params.location = location
  }
  const response = await apiClient.get('/weather/forecast/', {
    params,
    timeout: 20000,
  })
  return response.data
}
