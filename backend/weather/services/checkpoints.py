from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

EARTH_RADIUS_MILES = 3958.8


class InvalidGeometryError(ValueError):
    """Raised when route GeoJSON geometry is missing or malformed."""


def is_valid_coordinate(lon: float, lat: float) -> bool:
    """Validate longitude [-180, 180] and latitude [-90, 90] finite bounds."""
    if not (isinstance(lon, (int, float)) and isinstance(lat, (int, float))):
        return False
    if math.isnan(lon) or math.isnan(lat) or math.isinf(lon) or math.isinf(lat):
        return False
    return -180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in miles between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_MILES * c


def sample_route_checkpoints(
    geometry: dict,
    total_distance_miles: float | None = None,
    total_duration_minutes: float = 0.0,
    departure_time_utc: datetime | None = None,
    interval_miles: float = 50.0,
    max_checkpoints: int = 8,
) -> list[dict]:
    """Sample weather checkpoints along a GeoJSON LineString route geometry."""
    if not isinstance(geometry, dict) or geometry.get('type') != 'LineString':
        raise InvalidGeometryError('Route geometry must be a GeoJSON LineString.')

    coords = geometry.get('coordinates')
    if not isinstance(coords, list) or len(coords) < 2:
        raise InvalidGeometryError('Route geometry must contain at least 2 coordinates.')

    validated: list[tuple[float, float]] = []
    for pt in coords:
        if not isinstance(pt, (list, tuple)) or len(pt) < 2:
            raise InvalidGeometryError('Each GeoJSON coordinate must be [lon, lat].')
        lon, lat = pt[0], pt[1]
        if not is_valid_coordinate(lon, lat):
            raise InvalidGeometryError(f'Invalid coordinate in route geometry: [{lon}, {lat}].')
        validated.append((float(lon), float(lat)))

    cumulative_miles = [0.0]
    for i in range(1, len(validated)):
        lon1, lat1 = validated[i - 1]
        lon2, lat2 = validated[i]
        cumulative_miles.append(cumulative_miles[-1] + haversine_miles(lat1, lon1, lat2, lon2))

    geom_total_miles = cumulative_miles[-1]
    effective_total_miles = (
        float(total_distance_miles)
        if total_distance_miles and total_distance_miles > 0
        else geom_total_miles
    )

    effective_interval = max(interval_miles, geom_total_miles / max(max_checkpoints - 1, 1))
    selected_indices = [0]
    next_target = effective_interval

    for idx in range(1, len(validated) - 1):
        if cumulative_miles[idx] >= next_target and len(selected_indices) < max_checkpoints - 1:
            selected_indices.append(idx)
            next_target = cumulative_miles[idx] + effective_interval

    if selected_indices[-1] != len(validated) - 1:
        selected_indices.append(len(validated) - 1)

    base_time = departure_time_utc or datetime.now(timezone.utc)
    checkpoints: list[dict] = []

    for cp_num, idx in enumerate(selected_indices, start=1):
        lon, lat = validated[idx]
        ratio = (cumulative_miles[idx] / geom_total_miles) if geom_total_miles > 0 else 0.0
        mile_marker = round(ratio * effective_total_miles, 1)
        eta_minutes = round(ratio * max(float(total_duration_minutes or 0.0), 0.0), 1)
        arrival_dt = base_time + timedelta(minutes=eta_minutes)

        if cp_num == 1:
            label = 'Origin'
        elif cp_num == len(selected_indices):
            label = 'Destination'
        else:
            label = f'Mile {mile_marker}'

        checkpoints.append(
            {
                'checkpoint_id': f'cp-{cp_num}',
                'label': label,
                'latitude': round(lat, 6),
                'longitude': round(lon, 6),
                'mile_marker': mile_marker,
                'eta_minutes': eta_minutes,
                'estimated_arrival_utc': arrival_dt.isoformat(),
            }
        )

    return checkpoints
