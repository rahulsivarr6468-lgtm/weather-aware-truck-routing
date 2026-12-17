import { useCallback, useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from './components/layout/AppLayout'
import { RoutingProvider } from './context/RoutingContext'
import OverviewPage from './pages/OverviewPage'
import RouteAnalysisPage from './pages/RouteAnalysisPage'
import RoutePlannerPage from './pages/RoutePlannerPage'
import WeatherForecastPage from './pages/WeatherForecastPage'
import { fetchHealthStatus } from './services/healthService'

export default function App() {
  const [healthState, setHealthState] = useState({
    status: 'checking',
    data: null,
    error: null,
  })

  const checkBackendHealth = useCallback(async () => {
    setHealthState((prev) => ({ ...prev, status: 'checking', error: null }))
    try {
      const data = await fetchHealthStatus()
      setHealthState({
        status: data?.status === 'ok' ? 'online' : 'offline',
        data,
        error: null,
      })
    } catch (err) {
      setHealthState({
        status: 'offline',
        data: null,
        error: err.message || 'Unable to reach backend health endpoint.',
      })
    }
  }, [])

  useEffect(() => {
    checkBackendHealth()
  }, [checkBackendHealth])

  return (
    <RoutingProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<AppLayout healthState={healthState} />}>
            <Route
              path="/"
              element={
                <OverviewPage
                  healthState={healthState}
                  onRefreshHealth={checkBackendHealth}
                />
              }
            />
            <Route path="/route-planner" element={<RoutePlannerPage />} />
            <Route path="/route-analysis" element={<RouteAnalysisPage />} />
            <Route path="/weather-forecast" element={<WeatherForecastPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </RoutingProvider>
  )
}
