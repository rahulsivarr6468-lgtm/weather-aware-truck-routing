import apiClient from './apiClient'

/**
 * Query the Django REST Framework health-check endpoint.
 * GET /api/health/
 */
export async function fetchHealthStatus() {
  const response = await apiClient.get('/health/')
  return response.data
}
