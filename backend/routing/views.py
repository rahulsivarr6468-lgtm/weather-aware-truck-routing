from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .services.openrouteservice import RoutingServiceError, generate_truck_routes
from .services.route_comparison import compare_routes
from .services.safety_report_pdf import build_safety_report_pdf


@api_view(['POST'])
def generate_routes(request):
    """Generate up to 3 alternative truck routes between origin and destination."""
    origin = (request.data.get('origin') or '').strip()
    destination = (request.data.get('destination') or '').strip()

    if not origin or not destination:
        return Response(
            {'error': 'Both "origin" and "destination" are required.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        result = generate_truck_routes(origin, destination)
    except RoutingServiceError as exc:
        return Response({'error': exc.message}, status=exc.status_code)

    return Response(result, status=status.HTTP_200_OK)


@api_view(['POST'])
def compare_routes_view(request):
    """Compare actual routes using existing route and weather analysis payloads."""
    routes = request.data.get('routes')
    analyses = request.data.get('analyses')

    if not isinstance(routes, list) or not routes:
        return Response(
            {'error': '"routes" must be a non-empty list of route objects.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if analyses is not None and not isinstance(analyses, list):
        return Response(
            {'error': '"analyses" must be a list of weather analysis objects when provided.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    result = compare_routes(routes, analyses)
    return Response(result, status=status.HTTP_200_OK)


@api_view(['POST'])
def safety_report_pdf_view(request):
    """Generate a downloadable A4 Driver Safety & Route Assessment PDF."""
    route = request.data.get('route')
    if not isinstance(route, dict) or not route.get('route_id'):
        return Response(
            {'error': '"route" object with a valid "route_id" is required.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    origin = str(request.data.get('origin') or '')
    destination = str(request.data.get('destination') or '')
    weather_analysis = request.data.get('weather_analysis')
    comparison = request.data.get('comparison')

    if weather_analysis is not None and not isinstance(weather_analysis, dict):
        return Response(
            {'error': '"weather_analysis" must be a JSON object when provided.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if comparison is not None and not isinstance(comparison, dict):
        return Response(
            {'error': '"comparison" must be a JSON object when provided.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    pdf_bytes = build_safety_report_pdf(
        origin=origin,
        destination=destination,
        route=route,
        weather_analysis=weather_analysis,
        comparison=comparison,
    )

    safe_route_id = ''.join(
        ch for ch in str(route.get('route_id', 'route')) if ch.isalnum() or ch in ('-', '_')
    ) or 'route'
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = (
        f'attachment; filename="driver-safety-report-{safe_route_id}.pdf"'
    )
    return response
