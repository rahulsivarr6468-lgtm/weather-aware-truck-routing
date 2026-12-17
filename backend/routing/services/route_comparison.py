from __future__ import annotations

WEATHER_WEIGHT = 0.65
EFFICIENCY_WEIGHT = 0.35

# Non-overlapping Weather Safety sub-components (total = 100 points):
# 1. Corridor Hazard Tier (40 pts): derived from overall_risk classification.
# 2. Live Weather Metric Margin (40 pts): derived from quantitative wind (14),
#    precipitation (13), and visibility (13) observations across live checkpoints.
# 3. Data Coverage (20 pts): fraction of checkpoints with live weather data.
TIER_SCORES = {
    'LOW': 40.0,
    'MEDIUM': 24.0,
    'UNKNOWN': 14.0,
    'HIGH': 6.0,
}


def _score_wind_margin(max_wind_mph: float | None) -> float:
    if max_wind_mph is None:
        return 5.0
    if max_wind_mph <= 15.0:
        return 14.0
    if max_wind_mph >= 35.0:
        return 0.0
    return round(14.0 * (35.0 - max_wind_mph) / 20.0, 2)


def _score_precip_margin(max_precip_in: float | None) -> float:
    if max_precip_in is None:
        return 4.0
    if max_precip_in <= 0.0:
        return 13.0
    if max_precip_in >= 0.30:
        return 0.0
    return round(13.0 * (0.30 - max_precip_in) / 0.30, 2)


def _score_visibility_margin(min_vis_miles: float | None) -> float:
    if min_vis_miles is None:
        return 4.0
    if min_vis_miles >= 5.0:
        return 13.0
    if min_vis_miles <= 1.0:
        return 0.0
    return round(13.0 * (min_vis_miles - 1.0) / 4.0, 2)


def _extract_route_metrics(route: dict, analysis: dict | None) -> dict:
    analysis = analysis or {}
    checkpoints = analysis.get('checkpoints') or []
    checkpoint_count = analysis.get('checkpoint_count', len(checkpoints))
    live_checkpoints = analysis.get('live_checkpoints')
    unavailable_checkpoints = analysis.get('unavailable_checkpoints')

    if live_checkpoints is None:
        live_checkpoints = sum(
            1 for cp in checkpoints if (cp.get('weather') or {}).get('data_status') == 'live'
        )
    if unavailable_checkpoints is None:
        unavailable_checkpoints = max(checkpoint_count - live_checkpoints, 0)

    overall_risk = analysis.get('overall_risk') or 'UNKNOWN'
    if checkpoint_count == 0 or live_checkpoints == 0:
        overall_risk = 'UNKNOWN'

    winds = []
    precips = []
    visibilities = []
    for cp in checkpoints:
        w = cp.get('weather') or {}
        if w.get('data_status') != 'live':
            continue
        if w.get('wind_speed_mph') is not None:
            winds.append(float(w['wind_speed_mph']))
        if w.get('precipitation_in') is not None:
            precips.append(float(w['precipitation_in']))
        if w.get('visibility_miles') is not None:
            visibilities.append(float(w['visibility_miles']))

    max_wind_mph = round(max(winds), 1) if winds else None
    max_precip_in = round(max(precips), 3) if precips else None
    min_vis_miles = round(min(visibilities), 2) if visibilities else None

    tier_score = TIER_SCORES.get(overall_risk, TIER_SCORES['UNKNOWN'])
    wind_score = _score_wind_margin(max_wind_mph)
    precip_score = _score_precip_margin(max_precip_in)
    vis_score = _score_visibility_margin(min_vis_miles)
    metric_margin_score = round(wind_score + precip_score + vis_score, 2)

    coverage_ratio = (live_checkpoints / checkpoint_count) if checkpoint_count > 0 else 0.0
    coverage_score = round(20.0 * coverage_ratio, 2)

    weather_safety_score = round(
        min(100.0, max(0.0, tier_score + metric_margin_score + coverage_score)),
        1,
    )

    return {
        'route_id': route.get('route_id', 'route-1'),
        'route_name': route.get('route_name', route.get('route_id', 'Route')),
        'distance_miles': float(route.get('distance_miles') or 0.0),
        'duration_minutes': float(route.get('duration_minutes') or 0.0),
        'overall_risk': overall_risk,
        'checkpoint_count': checkpoint_count,
        'live_checkpoints': live_checkpoints,
        'unavailable_checkpoints': unavailable_checkpoints,
        'max_wind_mph': max_wind_mph,
        'max_precipitation_in': max_precip_in,
        'min_visibility_miles': min_vis_miles,
        'weather_safety_score': weather_safety_score,
        'weather_breakdown': {
            'tier_score': tier_score,
            'wind_margin_score': wind_score,
            'precip_margin_score': precip_score,
            'visibility_margin_score': vis_score,
            'coverage_score': coverage_score,
        },
    }


def _build_route_explanation(
    entry: dict,
    min_distance: float,
    min_duration: float,
    all_unknown: bool,
    total_routes: int,
) -> str:
    risk = entry['overall_risk']
    parts: list[str] = []

    if risk == 'UNKNOWN':
        parts.append(
            f"Weather risk is UNKNOWN ({entry['live_checkpoints']}/{entry['checkpoint_count']} live checkpoints); "
            "cannot be assumed safe."
        )
    else:
        parts.append(
            f"{risk} weather risk ({entry['live_checkpoints']}/{entry['checkpoint_count']} live checkpoints"
            + (
                f", {entry['unavailable_checkpoints']} unavailable"
                if entry['unavailable_checkpoints'] > 0
                else ''
            )
            + ').'
        )

    obs_bits: list[str] = []
    if entry['max_wind_mph'] is not None:
        obs_bits.append(f"peak wind {entry['max_wind_mph']} mph")
    if entry['max_precipitation_in'] is not None:
        obs_bits.append(f"peak rain {entry['max_precipitation_in']} in/hr")
    if entry['min_visibility_miles'] is not None:
        obs_bits.append(f"min visibility {entry['min_visibility_miles']} mi")
    if obs_bits:
        parts.append('Observed ' + ', '.join(obs_bits) + '.')

    if total_routes > 1:
        extra_min = round(entry['duration_minutes'] - min_duration, 1)
        extra_mi = round(entry['distance_miles'] - min_distance, 2)
        if extra_min <= 0.1 and extra_mi <= 0.05:
            parts.append('Fastest and shortest corridor option.')
        else:
            parts.append(f'+{extra_min} min / +{extra_mi} mi vs. fastest/shortest route.')

    if all_unknown:
        parts.append('Weather-based safety comparison is unavailable.')

    return ' '.join(parts)


def compare_routes(routes: list[dict], analyses: list[dict] | None = None) -> dict:
    """Compare actual routes using non-overlapping weather safety and efficiency scores."""
    if not routes:
        return {
            'comparison_available': False,
            'weather_recommendation_available': False,
            'comparison_note': 'No routes were provided for comparison.',
            'recommended_route_id': None,
            'recommendation_summary': 'No routes available to evaluate.',
            'scoring_weights': {
                'weather_safety': WEATHER_WEIGHT,
                'travel_efficiency': EFFICIENCY_WEIGHT,
            },
            'rankings': [],
        }

    analysis_by_id = {
        item.get('route_id'): item
        for item in (analyses or [])
        if isinstance(item, dict) and item.get('route_id')
    }

    entries = [
        _extract_route_metrics(route, analysis_by_id.get(route.get('route_id')))
        for route in routes
    ]

    positive_distances = [e['distance_miles'] for e in entries if e['distance_miles'] > 0]
    positive_durations = [e['duration_minutes'] for e in entries if e['duration_minutes'] > 0]
    min_distance = min(positive_distances) if positive_distances else 0.0
    min_duration = min(positive_durations) if positive_durations else 0.0

    for entry in entries:
        if len(entries) == 1 or min_distance <= 0 or min_duration <= 0:
            duration_score = 100.0
            distance_score = 100.0
        else:
            duration_score = round(100.0 * (min_duration / max(entry['duration_minutes'], 0.1)), 1)
            distance_score = round(100.0 * (min_distance / max(entry['distance_miles'], 0.1)), 1)

        efficiency_score = round(0.6 * duration_score + 0.4 * distance_score, 1)
        total_score = round(
            WEATHER_WEIGHT * entry['weather_safety_score'] + EFFICIENCY_WEIGHT * efficiency_score,
            1,
        )

        entry['efficiency_score'] = efficiency_score
        entry['total_score'] = total_score
        entry['score_breakdown'] = {
            **entry.pop('weather_breakdown'),
            'weather_safety_score': entry['weather_safety_score'],
            'duration_score': duration_score,
            'distance_score': distance_score,
            'efficiency_score': efficiency_score,
            'total_score': total_score,
        }

    all_unknown = all(e['overall_risk'] == 'UNKNOWN' for e in entries)

    # Sort by total_score desc, then weather_safety_score desc, then duration asc, distance asc
    entries.sort(
        key=lambda e: (
            -e['total_score'],
            -e['weather_safety_score'],
            e['duration_minutes'],
            e['distance_miles'],
        )
    )

    comparison_available = len(entries) > 1
    weather_recommendation_available = not all_unknown
    recommended_route_id = (
        entries[0]['route_id'] if weather_recommendation_available else None
    )

    for idx, entry in enumerate(entries, start=1):
        entry['rank'] = idx
        entry['is_recommended'] = (
            weather_recommendation_available and entry['route_id'] == recommended_route_id
        )
        entry['explanation'] = _build_route_explanation(
            entry,
            min_distance,
            min_duration,
            all_unknown,
            len(entries),
        )

    if not comparison_available:
        comparison_note = (
            'Only one route was returned by OpenRouteService; multi-route comparison is unavailable for this corridor.'
        )
    else:
        comparison_note = (
            f'Compared {len(entries)} actual routes using {int(WEATHER_WEIGHT * 100)}% weather safety '
            f'and {int(EFFICIENCY_WEIGHT * 100)}% travel efficiency.'
        )

    if all_unknown:
        recommendation_summary = (
            'Weather-based recommendation is unavailable because all routes have UNKNOWN weather data. '
            'Verify local DOT and weather advisories before dispatch.'
        )
    elif not comparison_available:
        top = entries[0]
        recommendation_summary = (
            f"{top['route_name']} is the only route returned by OpenRouteService "
            f"(Score {top['total_score']}/100, {top['overall_risk']} weather risk). "
            f'Multi-route comparison is unavailable.'
        )
    else:
        top = entries[0]
        recommendation_summary = (
            f"Recommended: {top['route_name']} with a composite score of {top['total_score']}/100 "
            f"(Weather Safety {top['weather_safety_score']}/100, Efficiency {top['efficiency_score']}/100, "
            f"{top['overall_risk']} weather risk)."
        )

    return {
        'comparison_available': comparison_available,
        'weather_recommendation_available': weather_recommendation_available,
        'comparison_note': comparison_note,
        'recommended_route_id': recommended_route_id,
        'recommendation_summary': recommendation_summary,
        'scoring_weights': {
            'weather_safety': WEATHER_WEIGHT,
            'travel_efficiency': EFFICIENCY_WEIGHT,
        },
        'rankings': entries,
    }
