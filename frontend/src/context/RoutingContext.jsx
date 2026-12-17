import { createContext, useContext, useState } from 'react'

const RoutingContext = createContext(null)

export function RoutingProvider({ children }) {
  const [origin, setOrigin] = useState('')
  const [destination, setDestination] = useState('')
  const [routeData, setRouteData] = useState(null)
  const [weatherMap, setWeatherMap] = useState({})
  const [comparisonData, setComparisonData] = useState(null)
  const [selectedRouteId, setSelectedRouteId] = useState(null)

  return (
    <RoutingContext.Provider
      value={{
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
      }}
    >
      {children}
    </RoutingContext.Provider>
  )
}

export function useRoutingState() {
  const ctx = useContext(RoutingContext)
  if (!ctx) {
    throw new Error('useRoutingState must be used inside RoutingProvider')
  }
  return ctx
}
