from __future__ import annotations

import requests
from django.conf import settings

ORS_GEOCODE_URL = 'https://api.heigit.org/pelias/v1/search'
ORS_DIRECTIONS_URL = 'https://api.heigit.org/openrouteservice/v2/directions/driving-hgv/geojson'
METERS_TO_MILES = 0.000621371
REQUEST_TIMEOUT_SECONDS = 15


class RoutingServiceError(Exception):
    """Base exception for routing service failures with HTTP status mapping."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _get_api_key() -> str:
    api_key = getattr(settings, 'OPENROUTESERVICE_API_KEY', '').strip()
    if not api_key:
        raise RoutingServiceError(
            'OpenRouteService API key is not configured on the server.',
            status_code=503,
        )
    return api_key


def _handle_ors_http_error(response: requests.Response, context: str) -> None:
    """Raise a sanitized RoutingServiceError for non-2xx ORS responses."""
    if response.status_code == 429:
        raise RoutingServiceError(
            'OpenRouteService rate limit exceeded. Please try again shortly.',
            status_code=429,
        )
    if response.status_code in (401, 403):
        raise RoutingServiceError(
            'OpenRouteService authentication failed. Check server API key configuration.',
            status_code=502,
        )

    detail = ''
    try:
        payload = response.json()
        err = payload.get('error')
        if isinstance(err, dict):
            detail = err.get('message', '')
        elif isinstance(err, str):
            detail = err
    except ValueError:
        detail = ''

    message = f'{context} failed (HTTP {response.status_code}).'
    if detail:
        message = f'{context} failed: {detail}'
    raise RoutingServiceError(message, status_code=502)


def geocode_location(place_name: str, api_key: str) -> dict:
    """Geocode a place name using OpenRouteService Pelias search."""
    try:
        response = requests.get(
            ORS_GEOCODE_URL,
            params={'api_key': api_key, 'text': place_name, 'size': 1},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise RoutingServiceError(
            f'Unable to reach geocoding service: {exc.__class__.__name__}.',
            status_code=502,
        ) from exc

    if not response.ok:
        _handle_ors_http_error(response, 'Geocoding request')

    data = response.json()
    features = data.get('features') or []
    if not features:
        raise RoutingServiceError(
            f'Could not find location: "{place_name}".',
            status_code=404,
        )

    feature = features[0]
    coordinates = feature.get('geometry', {}).get('coordinates') or []
    if len(coordinates) < 2:
        raise RoutingServiceError(
            f'Invalid coordinates returned for location: "{place_name}".',
            status_code=502,
        )

    label = feature.get('properties', {}).get('label') or place_name
    return {
        'label': label,
        'coordinates': [coordinates[0], coordinates[1]],
    }


def _request_directions(
    origin_coords: list[float],
    dest_coords: list[float],
    api_key: str,
    include_alternatives: bool = True,
) -> requests.Response:
    body: dict = {
        'coordinates': [origin_coords, dest_coords],
    }
    if include_alternatives:
        body['alternative_routes'] = {
            'target_count': 3,
            'weight_factor': 1.4,
            'share_factor': 0.6,
        }

    headers = {
        'Authorization': api_key,
        'Content-Type': 'application/json',
        'Accept': 'application/json, application/geo+json',
    }

    try:
        return requests.post(
            ORS_DIRECTIONS_URL,
            json=body,
            headers=headers,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise RoutingServiceError(
            f'Unable to reach routing service: {exc.__class__.__name__}.',
            status_code=502,
        ) from exc


def _format_route_feature(
    feature: dict,
    index: int,
    origin_label: str,
    dest_label: str,
) -> dict:
    props = feature.get('properties') or {}
    summary_data = props.get('summary') or {}
    distance_meters = float(summary_data.get('distance', 0.0))
    duration_seconds = float(summary_data.get('duration', 0.0))

    distance_miles = round(distance_meters * METERS_TO_MILES, 2)
    duration_minutes = round(duration_seconds / 60.0, 1)

    route_label = 'Primary Route' if index == 0 else f'Alternative {index}'
    route_name = f'Route {index + 1} ({route_label})'

    return {
        'route_id': f'route-{index + 1}',
        'route_name': route_name,
        'distance_miles': distance_miles,
        'duration_minutes': duration_minutes,
        'geometry': feature.get('geometry'),
        'summary': (
            f'{origin_label} to {dest_label} — '
            f'{distance_miles} mi, {duration_minutes} min'
        ),
    }


def generate_truck_routes(origin: str, destination: str) -> dict:
    """Geocode origin/destination and fetch up to 3 alternative truck routes."""
    api_key = _get_api_key()
    origin_geo = geocode_location(origin, api_key)
    dest_geo = geocode_location(destination, api_key)

    response = _request_directions(
        origin_geo['coordinates'],
        dest_geo['coordinates'],
        api_key,
        include_alternatives=True,
    )

    # ORS rejects alternative_routes on some long corridors (HTTP 400);
    # fall back to generating the primary route cleanly.
    if response.status_code == 400:
        response = _request_directions(
            origin_geo['coordinates'],
            dest_geo['coordinates'],
            api_key,
            include_alternatives=False,
        )

    if not response.ok:
        _handle_ors_http_error(response, 'Route generation')

    data = response.json()
    features = data.get('features') or []
    if not features:
        raise RoutingServiceError(
            'No drivable truck route found between the specified locations.',
            status_code=404,
        )

    routes = [
        _format_route_feature(
            feature,
            idx,
            origin_geo['label'],
            dest_geo['label'],
        )
        for idx, feature in enumerate(features[:3])
    ]

    return {
        'origin': origin_geo['label'],
        'destination': dest_geo['label'],
        'count': len(routes),
        'routes': routes,
    }
