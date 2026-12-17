import { Link } from 'react-router-dom'
import SectionCard from '../components/common/SectionCard'
import RouteComparisonDashboard from '../components/routing/RouteComparisonDashboard'
import { useRoutingState } from '../context/RoutingContext'

export default function RouteAnalysisPage() {
  const { routeData, comparisonData, setSelectedRouteId } = useRoutingState()

  if (!routeData || !comparisonData) {
    return (
      <SectionCard
        title="Route Analysis & Comparison"
        subtitle="Weather-aware route scoring, safety trade-offs, and corridor comparison"
      >
        <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-700/80 bg-[#081123] px-6 py-14 text-center">
          <p className="text-base font-semibold text-slate-100">
            No routes evaluated yet
          </p>
          <p className="mt-2 max-w-md text-sm text-slate-400">
            Generate routes in the Route Planner first to view weather-aware scoring, explanations, and comparison charts.
          </p>
          <Link
            to="/route-planner"
            className="mt-5 rounded-lg bg-teal-500 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-teal-400"
          >
            Go to Route Planner
          </Link>
        </div>
      </SectionCard>
    )
  }

  return (
    <RouteComparisonDashboard
      routeData={routeData}
      comparisonData={comparisonData}
      onSelectRoute={setSelectedRouteId}
    />
  )
}
