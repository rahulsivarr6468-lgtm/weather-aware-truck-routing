from __future__ import annotations

from .checkpoints import sample_route_checkpoints
from .open_meteo import fetch_checkpoint_weather

HIGH_RISK_WMO_CODES = {56, 57, 65, 66, 67, 75, 82, 86, 95, 96, 99}
MEDIUM_RISK_WMO_CODES = {45, 48, 51, 53, 55, 61, 63, 71, 73, 80, 81, 85}


def assess_checkpoint_risk(weather: dict) -> dict:
    """Classify checkpoint truck-driving weather risk as LOW, MEDIUM, HIGH, or UNKNOWN."""
    if weather.get('data_status') != 'live':
        return {
            'risk_level': 'UNKNOWN',
            'reasons': [weather.get('error') or 'Live weather data unavailable.'],
            'recommendations': [
                'Verify local weather and DOT road advisories manually before passing this checkpoint.'
            ],
        }

    high_reasons: list[str] = []
    medium_reasons: list[str] = []
    recommendations: list[str] = []

    temp_f = weather.get('temperature_f')
    precip_in = weather.get('precipitation_in')
    wind_mph = weather.get('wind_speed_mph')
    vis_miles = weather.get('visibility_miles')
    wmo_code = weather.get('weather_code')
    condition = weather.get('condition') or ''

    if wmo_code in HIGH_RISK_WMO_CODES:
        high_reasons.append(f'Severe weather condition: {condition}')
        recommendations.append(
            'Consider delaying dispatch or staging at a safe truck stop until severe weather clears.'
        )
    elif wmo_code in MEDIUM_RISK_WMO_CODES:
        medium_reasons.append(f'Adverse weather condition: {condition}')
        recommendations.append('Reduce cruising speed and increase following distance.')

    if wind_mph is not None:
        if wind_mph >= 35.0:
            high_reasons.append(f'High wind speed ({wind_mph} mph) poses trailer sway/rollover risk')
            recommendations.append(
                'Exercise extreme caution with empty or high-profile trailers; monitor crosswind gusts.'
            )
        elif wind_mph >= 20.0:
            medium_reasons.append(f'Elevated wind speed ({wind_mph} mph)')
            recommendations.append('Maintain firm steering control on open highways and bridges.')

    if vis_miles is not None:
        if vis_miles < 1.0:
            high_reasons.append(f'Severely reduced visibility ({vis_miles} mi)')
            recommendations.append('Use low beams/hazards as appropriate and prepare to pull off safely.')
        elif vis_miles < 3.0:
            medium_reasons.append(f'Reduced visibility ({vis_miles} mi)')
            recommendations.append('Increase braking margin and avoid sudden lane changes.')

    if precip_in is not None:
        if precip_in >= 0.3:
            high_reasons.append(f'Heavy precipitation ({precip_in} in/hr)')
            recommendations.append('Watch for standing water and hydroplaning on highway grades.')
        elif precip_in >= 0.05:
            medium_reasons.append(f'Active precipitation ({precip_in} in/hr)')
            recommendations.append('Allow extra stopping distance on wet pavement.')

    if temp_f is not None:
        if temp_f <= 32.0 and (precip_in or 0.0) > 0.0:
            high_reasons.append(f'Freezing temperature ({temp_f} °F) with precipitation (icing risk)')
            recommendations.append('Watch for black ice on bridges and overpasses.')
        elif temp_f <= 34.0:
            medium_reasons.append(f'Near-freezing temperature ({temp_f} °F)')
            recommendations.append('Monitor bridge decks for frost or slick spots.')
        elif temp_f >= 100.0:
            medium_reasons.append(f'Extreme heat ({temp_f} °F)')
            recommendations.append('Monitor tire pressures, coolant temperature, and brake temperatures.')

    if high_reasons:
        return {
            'risk_level': 'HIGH',
            'reasons': high_reasons + medium_reasons,
            'recommendations': list(dict.fromkeys(recommendations)),
        }

    if medium_reasons:
        return {
            'risk_level': 'MEDIUM',
            'reasons': medium_reasons,
            'recommendations': list(dict.fromkeys(recommendations)),
        }

    return {
        'risk_level': 'LOW',
        'reasons': ['No significant weather hazards detected in forecast.'],
        'recommendations': ['Standard highway vigilance recommended.'],
    }


def analyze_route_weather(route_payload: dict) -> dict:
    """Sample checkpoints along a route, fetch Open-Meteo forecasts, and assess risk."""
    checkpoints = sample_route_checkpoints(
        geometry=route_payload.get('geometry'),
        total_distance_miles=route_payload.get('distance_miles'),
        total_duration_minutes=route_payload.get('duration_minutes') or 0.0,
    )

    analyzed_checkpoints: list[dict] = []
    risky_sections: list[dict] = []
    all_warnings: list[str] = []
    all_recommendations: list[str] = []

    live_count = 0
    unavailable_count = 0

    for cp in checkpoints:
        weather = fetch_checkpoint_weather(
            latitude=cp['latitude'],
            longitude=cp['longitude'],
            estimated_arrival_utc=cp['estimated_arrival_utc'],
        )
        assessment = assess_checkpoint_risk(weather)

        if weather['data_status'] == 'live':
            live_count += 1
        else:
            unavailable_count += 1

        enriched = {
            **cp,
            'weather': weather,
            'risk_level': assessment['risk_level'],
            'risk_reasons': assessment['reasons'],
            'recommendations': assessment['recommendations'],
        }
        analyzed_checkpoints.append(enriched)

        if assessment['risk_level'] in ('HIGH', 'MEDIUM', 'UNKNOWN'):
            risky_sections.append(
                {
                    'checkpoint_id': cp['checkpoint_id'],
                    'label': cp['label'],
                    'mile_marker': cp['mile_marker'],
                    'risk_level': assessment['risk_level'],
                    'reasons': assessment['reasons'],
                }
            )
            for reason in assessment['reasons']:
                all_warnings.append(f"{cp['label']} (Mile {cp['mile_marker']}): {reason}")
            all_recommendations.extend(assessment['recommendations'])

    levels = {cp['risk_level'] for cp in analyzed_checkpoints}
    if 'HIGH' in levels:
        overall_risk = 'HIGH'
    elif 'MEDIUM' in levels:
        overall_risk = 'MEDIUM'
    elif live_count == 0:
        overall_risk = 'UNKNOWN'
    else:
        overall_risk = 'LOW'

    if unavailable_count > 0 and live_count > 0:
        all_warnings.append(
            f'{unavailable_count} of {len(checkpoints)} checkpoints lacked live weather data.'
        )

    if not all_recommendations:
        all_recommendations = ['Conditions look favorable; maintain standard pre-trip and en-route checks.']

    return {
        'route_id': route_payload.get('route_id', 'route-1'),
        'overall_risk': overall_risk,
        'checkpoint_count': len(analyzed_checkpoints),
        'live_checkpoints': live_count,
        'unavailable_checkpoints': unavailable_count,
        'checkpoints': analyzed_checkpoints,
        'risky_sections': risky_sections,
        'warnings': list(dict.fromkeys(all_warnings)),
        'recommendations': list(dict.fromkeys(all_recommendations)),
    }
