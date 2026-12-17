from django.conf import settings
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from routing.services.openrouteservice import RoutingServiceError, geocode_location
from .services.checkpoints import InvalidGeometryError, is_valid_coordinate
from .services.open_meteo import fetch_location_forecast
from .services.risk_analyzer import analyze_route_weather


@api_view(['POST'])
def analyze_weather(request):
    """Analyze weather checkpoints and truck risk levels for one or more routes."""
    routes = request.data.get('routes')
    if not isinstance(routes, list) or not routes:
        return Response(
            {'error': '"routes" must be a non-empty list of route objects.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    analyses = []
    for route_item in routes:
        if not isinstance(route_item, dict):
            return Response(
                {'error': 'Each item in "routes" must be a JSON object.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            analyses.append(analyze_route_weather(route_item))
        except InvalidGeometryError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {'count': len(analyses), 'analyses': analyses},
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
def location_forecast(request):
    """Retrieve current conditions, hourly forecast, and daily forecast by coordinates or place name."""
    lat_param = request.query_params.get('lat')
    lon_param = request.query_params.get('lon')
    location_query = (request.query_params.get('location') or '').strip()

    if lat_param is not None and lon_param is not None:
        try:
            latitude = float(lat_param)
            longitude = float(lon_param)
        except ValueError:
            return Response(
                {'error': 'Query parameters "lat" and "lon" must be valid numbers.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not is_valid_coordinate(longitude, latitude):
            return Response(
                {'error': f'Coordinates out of valid range: ({latitude}, {longitude}).'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        label = location_query or f'{round(latitude, 4)}, {round(longitude, 4)}'
        result = fetch_location_forecast(latitude, longitude, label)
        return Response(result, status=status.HTTP_200_OK)

    if location_query:
        api_key = getattr(settings, 'OPENROUTESERVICE_API_KEY', '').strip()
        if not api_key:
            return Response(
                {'error': 'Geocoding service is not configured; provide lat and lon coordinates.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        try:
            geo = geocode_location(location_query, api_key)
        except RoutingServiceError as exc:
            return Response({'error': exc.message}, status=exc.status_code)

        lon, lat = geo['coordinates'][0], geo['coordinates'][1]
        result = fetch_location_forecast(lat, lon, geo['label'])
        return Response(result, status=status.HTTP_200_OK)

    return Response(
        {'error': 'Provide either "location" or both "lat" and "lon" query parameters.'},
        status=status.HTTP_400_BAD_REQUEST,
    )
