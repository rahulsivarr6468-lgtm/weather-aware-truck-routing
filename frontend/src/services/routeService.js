import apiClient from './apiClient'

/**
 * Request alternative driving routes from the Django OpenRouteService endpoint.
 * POST /api/routes/generate/
 */
export async function generateRoutes({ origin, destination }) {
  const response = await apiClient.post(
    '/routes/generate/',
    { origin, destination },
    { timeout: 25000 },
  )
  return response.data
}

/**
 * Compare actual routes using existing route and weather analysis payloads.
 * POST /api/routes/compare/
 */
export async function compareRoutes(routes, analyses) {
  const response = await apiClient.post(
    '/routes/compare/',
    { routes, analyses },
    { timeout: 15000 },
  )
  return response.data
}

/**
 * Generate and download the Driver Safety & Route Assessment PDF.
 * POST /api/routes/safety-report/
 */
export async function downloadSafetyReportPdf({
  origin,
  destination,
  route,
  weatherAnalysis,
  comparison,
}) {
  try {
    const response = await apiClient.post(
      '/routes/safety-report/',
      {
        origin,
        destination,
        route,
        weather_analysis: weatherAnalysis,
        comparison,
      },
      {
        responseType: 'blob',
        timeout: 20000,
      },
    )

    const blob = new Blob([response.data], { type: 'application/pdf' })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `driver-safety-report-${route?.route_id || 'route'}.pdf`
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  } catch (err) {
    if (err.response?.data instanceof Blob) {
      const text = await err.response.data.text()
      try {
        const parsed = JSON.parse(text)
        if (parsed?.error) {
          throw new Error(parsed.error)
        }
      } catch (parseErr) {
        if (parseErr.message && !parseErr.message.includes('JSON')) {
          throw parseErr
        }
      }
    }
    throw err
  }
}
