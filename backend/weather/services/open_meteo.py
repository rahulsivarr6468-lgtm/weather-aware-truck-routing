from __future__ import annotations

from datetime import datetime, timezone

import requests

from .checkpoints import is_valid_coordinate

OPEN_METEO_FORECAST_URL = 'https://api.open-meteo.com/v1/forecast'
METERS_TO_MILES = 0.000621371
REQUEST_TIMEOUT_SECONDS = 12

WMO_WEATHER_CODES = {
    0: 'Clear sky',
    1: 'Mainly clear',
    2: 'Partly cloudy',
    3: 'Overcast',
    45: 'Fog',
    48: 'Depositing rime fog',
    51: 'Light drizzle',
    53: 'Moderate drizzle',
    55: 'Dense drizzle',
    56: 'Light freezing drizzle',
    57: 'Dense freezing drizzle',
    61: 'Slight rain',
    63: 'Moderate rain',
    65: 'Heavy rain',
    66: 'Light freezing rain',
    67: 'Heavy freezing rain',
    71: 'Slight snow fall',
    73: 'Moderate snow fall',
    75: 'Heavy snow fall',
    77: 'Snow grains',
    80: 'Slight rain showers',
    81: 'Moderate rain showers',
    82: 'Violent rain showers',
    85: 'Slight snow showers',
    86: 'Heavy snow showers',
    95: 'Thunderstorm',
    96: 'Thunderstorm with slight hail',
    99: 'Thunderstorm with heavy hail',
}


def _parse_iso_utc(value: str) -> datetime:
    normalized = value.replace('Z', '+00:00')
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _select_closest_hour_index(times: list[str], target_iso: str) -> int:
    target_dt = _parse_iso_utc(target_iso)
    best_idx = 0
    best_diff = float('inf')

    for idx, time_str in enumerate(times):
        try:
            slot_dt = _parse_iso_utc(time_str)
        except ValueError:
            continue
        diff = abs((slot_dt - target_dt).total_seconds())
        if diff < best_diff:
            best_diff = diff
            best_idx = idx

    return best_idx


def _unavailable(reason: str) -> dict:
    return {
        'data_status': 'unavailable',
        'source': 'open-meteo',
        'error': reason,
        'forecast_time_utc': None,
        'temperature_f': None,
        'precipitation_in': None,
        'wind_speed_mph': None,
        'visibility_miles': None,
        'weather_code': None,
        'condition': 'Unavailable',
    }


def fetch_checkpoint_weather(
    latitude: float,
    longitude: float,
    estimated_arrival_utc: str,
) -> dict:
    """Fetch live Open-Meteo hourly forecast matched to checkpoint arrival time."""
    if not is_valid_coordinate(longitude, latitude):
        return _unavailable(f'Invalid coordinates ({latitude}, {longitude}).')

    params = {
        'latitude': latitude,
        'longitude': longitude,
        'hourly': 'temperature_2m,precipitation,wind_speed_10m,weather_code,visibility',
        'temperature_unit': 'fahrenheit',
        'wind_speed_unit': 'mph',
        'precipitation_unit': 'inch',
        'timezone': 'UTC',
        'forecast_days': 2,
    }

    try:
        response = requests.get(
            OPEN_METEO_FORECAST_URL,
            params=params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        return _unavailable(f'Weather API request failed: {exc.__class__.__name__}.')

    if not response.ok:
        return _unavailable(f'Weather API returned HTTP {response.status_code}.')

    try:
        payload = response.json()
    except ValueError:
        return _unavailable('Weather API returned invalid JSON.')

    hourly = payload.get('hourly') or {}
    times = hourly.get('time') or []
    if not times:
        return _unavailable('Weather API response missing hourly forecast timestamps.')

    idx = _select_closest_hour_index(times, estimated_arrival_utc)

    def _pick(key: str):
        arr = hourly.get(key)
        if isinstance(arr, list) and idx < len(arr):
            return arr[idx]
        return None

    temp_f = _pick('temperature_2m')
    precip_in = _pick('precipitation')
    wind_mph = _pick('wind_speed_10m')
    weather_code = _pick('weather_code')
    visibility_m = _pick('visibility')

    if temp_f is None and precip_in is None and wind_mph is None and weather_code is None:
        return _unavailable('Weather API returned empty observations for forecast slot.')

    visibility_miles = (
        round(float(visibility_m) * METERS_TO_MILES, 2)
        if visibility_m is not None
        else None
    )
    condition = (
        WMO_WEATHER_CODES.get(int(weather_code), f'Weather code {weather_code}')
        if weather_code is not None
        else 'Unknown condition'
    )

    return {
        'data_status': 'live',
        'source': 'open-meteo',
        'forecast_time_utc': times[idx],
        'temperature_f': round(float(temp_f), 1) if temp_f is not None else None,
        'precipitation_in': round(float(precip_in), 3) if precip_in is not None else None,
        'wind_speed_mph': round(float(wind_mph), 1) if wind_mph is not None else None,
        'visibility_miles': visibility_miles,
        'weather_code': int(weather_code) if weather_code is not None else None,
        'condition': condition,
    }


def _round_or_none(val, digits: int = 1):
    return round(float(val), digits) if val is not None else None


def _forecast_unavailable(
    latitude: float,
    longitude: float,
    location_label: str | None,
    reason: str,
) -> dict:
    return {
        'data_status': 'unavailable',
        'source': 'open-meteo',
        'error': reason,
        'location': location_label or f'{latitude}, {longitude}',
        'latitude': latitude,
        'longitude': longitude,
        'timezone': None,
        'timezone_abbreviation': None,
        'overall_risk': 'UNKNOWN',
        'current': None,
        'hourly': [],
        'daily': [],
    }


def fetch_location_forecast(
    latitude: float,
    longitude: float,
    location_label: str | None = None,
) -> dict:
    """Fetch current conditions, 24h hourly forecast, and 7-day daily forecast from Open-Meteo."""
    from .risk_analyzer import assess_checkpoint_risk

    if not is_valid_coordinate(longitude, latitude):
        return _forecast_unavailable(
            latitude,
            longitude,
            location_label,
            f'Invalid coordinates ({latitude}, {longitude}).',
        )

    params = {
        'latitude': latitude,
        'longitude': longitude,
        'current': (
            'temperature_2m,apparent_temperature,precipitation,rain,'
            'weather_code,wind_speed_10m,wind_gusts_10m,wind_direction_10m'
        ),
        'hourly': (
            'temperature_2m,apparent_temperature,precipitation,rain,'
            'wind_speed_10m,wind_gusts_10m,wind_direction_10m,visibility,weather_code'
        ),
        'daily': (
            'weather_code,temperature_2m_max,temperature_2m_min,'
            'precipitation_sum,rain_sum,wind_speed_10m_max,wind_gusts_10m_max'
        ),
        'temperature_unit': 'fahrenheit',
        'wind_speed_unit': 'mph',
        'precipitation_unit': 'inch',
        'timezone': 'auto',
        'forecast_days': 7,
    }

    try:
        response = requests.get(
            OPEN_METEO_FORECAST_URL,
            params=params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        return _forecast_unavailable(
            latitude,
            longitude,
            location_label,
            f'Weather API request failed: {exc.__class__.__name__}.',
        )

    if not response.ok:
        return _forecast_unavailable(
            latitude,
            longitude,
            location_label,
            f'Weather API returned HTTP {response.status_code}.',
        )

    try:
        payload = response.json()
    except ValueError:
        return _forecast_unavailable(
            latitude,
            longitude,
            location_label,
            'Weather API returned invalid JSON.',
        )

    current_raw = payload.get('current') or {}
    hourly_raw = payload.get('hourly') or {}
    daily_raw = payload.get('daily') or {}

    hourly_times = hourly_raw.get('time') or []
    daily_times = daily_raw.get('time') or []

    if not current_raw and not hourly_times:
        return _forecast_unavailable(
            latitude,
            longitude,
            location_label,
            'Weather API returned no current or forecast data.',
        )

    def _h_pick(key: str, idx: int):
        arr = hourly_raw.get(key)
        return arr[idx] if isinstance(arr, list) and idx < len(arr) else None

    def _d_pick(key: str, idx: int):
        arr = daily_raw.get(key)
        return arr[idx] if isinstance(arr, list) and idx < len(arr) else None

    current_time = current_raw.get('time')
    start_idx = 0
    if current_time and hourly_times:
        prefix = current_time[:13]
        for i, t in enumerate(hourly_times):
            if t.startswith(prefix):
                start_idx = i
                break

    current_vis_m = _h_pick('visibility', start_idx) if hourly_times else None
    current_wmo = current_raw.get('weather_code')
    current_condition = (
        WMO_WEATHER_CODES.get(int(current_wmo), f'Weather code {current_wmo}')
        if current_wmo is not None
        else 'Unknown condition'
    )
    current_vis_miles = (
        round(float(current_vis_m) * METERS_TO_MILES, 2)
        if current_vis_m is not None
        else None
    )

    current_risk = assess_checkpoint_risk(
        {
            'data_status': 'live' if current_raw else 'unavailable',
            'temperature_f': _round_or_none(current_raw.get('temperature_2m'), 1),
            'precipitation_in': _round_or_none(current_raw.get('precipitation'), 3),
            'wind_speed_mph': _round_or_none(current_raw.get('wind_speed_10m'), 1),
            'visibility_miles': current_vis_miles,
            'weather_code': int(current_wmo) if current_wmo is not None else None,
            'condition': current_condition,
        }
    )

    current_obj = {
        'observation_type': 'current',
        'time': current_time,
        'temperature_f': _round_or_none(current_raw.get('temperature_2m'), 1),
        'feels_like_f': _round_or_none(current_raw.get('apparent_temperature'), 1),
        'precipitation_in': _round_or_none(current_raw.get('precipitation'), 3),
        'rain_in': _round_or_none(current_raw.get('rain'), 3),
        'wind_speed_mph': _round_or_none(current_raw.get('wind_speed_10m'), 1),
        'wind_gusts_mph': _round_or_none(current_raw.get('wind_gusts_10m'), 1),
        'wind_direction_deg': _round_or_none(current_raw.get('wind_direction_10m'), 0),
        'visibility_miles': current_vis_miles,
        'weather_code': int(current_wmo) if current_wmo is not None else None,
        'condition': current_condition,
        'risk_level': current_risk['risk_level'],
        'risk_reasons': current_risk['reasons'],
    }

    hourly_list: list[dict] = []
    for idx in range(start_idx, min(start_idx + 24, len(hourly_times))):
        wmo = _h_pick('weather_code', idx)
        cond = (
            WMO_WEATHER_CODES.get(int(wmo), f'Weather code {wmo}')
            if wmo is not None
            else 'Unknown condition'
        )
        vis_m = _h_pick('visibility', idx)
        vis_mi = round(float(vis_m) * METERS_TO_MILES, 2) if vis_m is not None else None
        temp_f = _round_or_none(_h_pick('temperature_2m', idx), 1)
        precip_in = _round_or_none(_h_pick('precipitation', idx), 3)
        wind_mph = _round_or_none(_h_pick('wind_speed_10m', idx), 1)

        slot_risk = assess_checkpoint_risk(
            {
                'data_status': 'live',
                'temperature_f': temp_f,
                'precipitation_in': precip_in,
                'wind_speed_mph': wind_mph,
                'visibility_miles': vis_mi,
                'weather_code': int(wmo) if wmo is not None else None,
                'condition': cond,
            }
        )

        hourly_list.append(
            {
                'observation_type': 'forecast',
                'time': hourly_times[idx],
                'temperature_f': temp_f,
                'feels_like_f': _round_or_none(_h_pick('apparent_temperature', idx), 1),
                'precipitation_in': precip_in,
                'rain_in': _round_or_none(_h_pick('rain', idx), 3),
                'wind_speed_mph': wind_mph,
                'wind_gusts_mph': _round_or_none(_h_pick('wind_gusts_10m', idx), 1),
                'wind_direction_deg': _round_or_none(_h_pick('wind_direction_10m', idx), 0),
                'visibility_miles': vis_mi,
                'weather_code': int(wmo) if wmo is not None else None,
                'condition': cond,
                'risk_level': slot_risk['risk_level'],
            }
        )

    daily_list: list[dict] = []
    for idx, date_str in enumerate(daily_times):
        wmo = _d_pick('weather_code', idx)
        cond = (
            WMO_WEATHER_CODES.get(int(wmo), f'Weather code {wmo}')
            if wmo is not None
            else 'Unknown condition'
        )
        t_max = _round_or_none(_d_pick('temperature_2m_max', idx), 1)
        t_min = _round_or_none(_d_pick('temperature_2m_min', idx), 1)
        p_sum = _round_or_none(_d_pick('precipitation_sum', idx), 3)
        w_max = _round_or_none(_d_pick('wind_speed_10m_max', idx), 1)

        day_risk = assess_checkpoint_risk(
            {
                'data_status': 'live',
                'temperature_f': t_min,
                'precipitation_in': p_sum,
                'wind_speed_mph': w_max,
                'visibility_miles': None,
                'weather_code': int(wmo) if wmo is not None else None,
                'condition': cond,
            }
        )

        daily_list.append(
            {
                'observation_type': 'forecast',
                'date': date_str,
                'temp_max_f': t_max,
                'temp_min_f': t_min,
                'precipitation_sum_in': p_sum,
                'rain_sum_in': _round_or_none(_d_pick('rain_sum', idx), 3),
                'wind_speed_max_mph': w_max,
                'wind_gusts_max_mph': _round_or_none(_d_pick('wind_gusts_10m_max', idx), 1),
                'weather_code': int(wmo) if wmo is not None else None,
                'condition': cond,
                'risk_level': day_risk['risk_level'],
            }
        )

    return {
        'data_status': 'live',
        'source': 'open-meteo',
        'location': location_label or f'{round(latitude, 4)}, {round(longitude, 4)}',
        'latitude': round(float(latitude), 6),
        'longitude': round(float(longitude), 6),
        'timezone': payload.get('timezone'),
        'timezone_abbreviation': payload.get('timezone_abbreviation'),
        'overall_risk': current_risk['risk_level'],
        'current': current_obj,
        'hourly': hourly_list,
        'daily': daily_list,
    }
