from unittest.mock import MagicMock, patch

from django.test import override_settings
from rest_framework.test import APITestCase


class GenerateRoutesTests(APITestCase):
    URL = '/api/routes/generate/'

    def test_missing_origin_or_destination_returns_400(self):
        response = self.client.post(self.URL, {'origin': 'Dallas, Texas'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.data)

    @override_settings(OPENROUTESERVICE_API_KEY='')
    def test_missing_api_key_returns_503(self):
        response = self.client.post(
            self.URL,
            {'origin': 'Dallas, Texas', 'destination': 'Houston, Texas'},
            format='json',
        )
        self.assertEqual(response.status_code, 503)
        self.assertIn('error', response.data)

    @override_settings(OPENROUTESERVICE_API_KEY='secret-test-key')
    @patch('routing.services.openrouteservice.requests.get')
    def test_invalid_location_returns_404_without_exposing_key(self, mock_get):
        mock_resp = MagicMock(ok=True, status_code=200)
        mock_resp.json.return_value = {'features': []}
        mock_get.return_value = mock_resp

        response = self.client.post(
            self.URL,
            {'origin': 'NowhereXYZ123', 'destination': 'Houston, Texas'},
            format='json',
        )
        self.assertEqual(response.status_code, 404)
        self.assertNotIn('secret-test-key', str(response.data))

    @override_settings(OPENROUTESERVICE_API_KEY='secret-test-key')
    @patch('routing.services.openrouteservice.requests.get')
    def test_rate_limit_returns_429(self, mock_get):
        mock_resp = MagicMock(ok=False, status_code=429)
        mock_get.return_value = mock_resp

        response = self.client.post(
            self.URL,
            {'origin': 'Dallas, Texas', 'destination': 'Houston, Texas'},
            format='json',
        )
        self.assertEqual(response.status_code, 429)
        self.assertNotIn('secret-test-key', str(response.data))

    @override_settings(OPENROUTESERVICE_API_KEY='secret-test-key')
    @patch('routing.services.openrouteservice.requests.post')
    @patch('routing.services.openrouteservice.requests.get')
    def test_generate_three_alternative_routes_success(self, mock_get, mock_post):
        geo_origin = MagicMock(ok=True, status_code=200)
        geo_origin.json.return_value = {
            'features': [
                {
                    'geometry': {'coordinates': [-96.797, 32.7767]},
                    'properties': {'label': 'Dallas, TX, USA'},
                }
            ]
        }
        geo_dest = MagicMock(ok=True, status_code=200)
        geo_dest.json.return_value = {
            'features': [
                {
                    'geometry': {'coordinates': [-95.3698, 29.7604]},
                    'properties': {'label': 'Houston, TX, USA'},
                }
            ]
        }
        mock_get.side_effect = [geo_origin, geo_dest]

        directions_resp = MagicMock(ok=True, status_code=200)
        directions_resp.json.return_value = {
            'features': [
                {
                    'geometry': {
                        'type': 'LineString',
                        'coordinates': [[-96.797, 32.7767], [-95.3698, 29.7604]],
                    },
                    'properties': {'summary': {'distance': 385000, 'duration': 13200}},
                },
                {
                    'geometry': {
                        'type': 'LineString',
                        'coordinates': [[-96.797, 32.7767], [-95.5, 30.5], [-95.3698, 29.7604]],
                    },
                    'properties': {'summary': {'distance': 402000, 'duration': 14100}},
                },
                {
                    'geometry': {
                        'type': 'LineString',
                        'coordinates': [[-96.797, 32.7767], [-96.0, 31.0], [-95.3698, 29.7604]],
                    },
                    'properties': {'summary': {'distance': 415000, 'duration': 14700}},
                },
            ]
        }
        mock_post.return_value = directions_resp

        response = self.client.post(
            self.URL,
            {'origin': 'Dallas, Texas', 'destination': 'Houston, Texas'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 3)
        self.assertEqual(len(response.data['routes']), 3)
        first = response.data['routes'][0]
        self.assertEqual(first['route_id'], 'route-1')
        self.assertIn('route_name', first)
        self.assertAlmostEqual(first['distance_miles'], 239.23, places=2)
        self.assertAlmostEqual(first['duration_minutes'], 220.0, places=1)
        self.assertEqual(first['geometry']['type'], 'LineString')
        self.assertIn('summary', first)
        self.assertNotIn('secret-test-key', str(response.data))


def _make_cp(
    cp_id: str,
    status: str = 'live',
    risk: str = 'LOW',
    wind: float = 8.0,
    precip: float = 0.0,
    vis: float = 10.0,
) -> dict:
    return {
        'checkpoint_id': cp_id,
        'risk_level': risk,
        'weather': {
            'data_status': status,
            'wind_speed_mph': wind if status == 'live' else None,
            'precipitation_in': precip if status == 'live' else None,
            'visibility_miles': vis if status == 'live' else None,
        },
    }


class RouteComparisonTests(APITestCase):
    URL = '/api/routes/compare/'

    def test_single_route_reports_comparison_unavailable(self):
        payload = {
            'routes': [
                {'route_id': 'route-1', 'route_name': 'Route 1 (Primary Route)', 'distance_miles': 235.48, 'duration_minutes': 275.4}
            ],
            'analyses': [
                {
                    'route_id': 'route-1',
                    'overall_risk': 'LOW',
                    'checkpoint_count': 2,
                    'live_checkpoints': 2,
                    'unavailable_checkpoints': 0,
                    'checkpoints': [_make_cp('cp-1'), _make_cp('cp-2')],
                }
            ],
        }
        response = self.client.post(self.URL, payload, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['comparison_available'])
        self.assertTrue(response.data['weather_recommendation_available'])
        self.assertEqual(response.data['recommended_route_id'], 'route-1')
        self.assertIn('unavailable', response.data['comparison_note'].lower())
        self.assertEqual(len(response.data['rankings']), 1)

    def test_multiple_routes_prefers_safer_weather_over_faster_high_risk(self):
        payload = {
            'routes': [
                {'route_id': 'route-1', 'route_name': 'Route 1 (Fastest)', 'distance_miles': 100.0, 'duration_minutes': 100.0},
                {'route_id': 'route-2', 'route_name': 'Route 2 (Safer)', 'distance_miles': 115.0, 'duration_minutes': 115.0},
            ],
            'analyses': [
                {
                    'route_id': 'route-1',
                    'overall_risk': 'HIGH',
                    'checkpoint_count': 2,
                    'live_checkpoints': 2,
                    'unavailable_checkpoints': 0,
                    'checkpoints': [
                        _make_cp('cp-1', risk='HIGH', wind=42.0, precip=0.4, vis=0.8),
                        _make_cp('cp-2', risk='MEDIUM', wind=25.0, precip=0.1, vis=3.0),
                    ],
                },
                {
                    'route_id': 'route-2',
                    'overall_risk': 'LOW',
                    'checkpoint_count': 2,
                    'live_checkpoints': 2,
                    'unavailable_checkpoints': 0,
                    'checkpoints': [
                        _make_cp('cp-1', risk='LOW', wind=8.0, precip=0.0, vis=10.0),
                        _make_cp('cp-2', risk='LOW', wind=10.0, precip=0.0, vis=10.0),
                    ],
                },
            ],
        }
        response = self.client.post(self.URL, payload, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['comparison_available'])
        self.assertEqual(response.data['recommended_route_id'], 'route-2')
        r2, r1 = response.data['rankings'][0], response.data['rankings'][1]
        self.assertTrue(r2['is_recommended'])
        self.assertFalse(r1['is_recommended'])
        self.assertGreater(r2['weather_safety_score'], r1['weather_safety_score'])
        self.assertGreater(r1['efficiency_score'], r2['efficiency_score'])
        self.assertIn('score_breakdown', r2)

    def test_unknown_weather_is_never_treated_as_low_risk(self):
        payload = {
            'routes': [
                {'route_id': 'route-1', 'route_name': 'Route 1 (Unknown)', 'distance_miles': 100.0, 'duration_minutes': 100.0},
                {'route_id': 'route-2', 'route_name': 'Route 2 (Clear)', 'distance_miles': 110.0, 'duration_minutes': 110.0},
            ],
            'analyses': [
                {
                    'route_id': 'route-1',
                    'overall_risk': 'UNKNOWN',
                    'checkpoint_count': 2,
                    'live_checkpoints': 0,
                    'unavailable_checkpoints': 2,
                    'checkpoints': [_make_cp('cp-1', status='unavailable', risk='UNKNOWN'), _make_cp('cp-2', status='unavailable', risk='UNKNOWN')],
                },
                {
                    'route_id': 'route-2',
                    'overall_risk': 'LOW',
                    'checkpoint_count': 2,
                    'live_checkpoints': 2,
                    'unavailable_checkpoints': 0,
                    'checkpoints': [_make_cp('cp-1'), _make_cp('cp-2')],
                },
            ],
        }
        response = self.client.post(self.URL, payload, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['recommended_route_id'], 'route-2')
        unknown_entry = next(r for r in response.data['rankings'] if r['route_id'] == 'route-1')
        self.assertIn('cannot be assumed safe', unknown_entry['explanation'])
        self.assertLess(unknown_entry['weather_safety_score'], 50.0)

    def test_all_routes_unknown_or_missing_checkpoint_data_disables_recommendation(self):
        payload = {
            'routes': [
                {'route_id': 'route-1', 'route_name': 'Route 1', 'distance_miles': 50.0, 'duration_minutes': 55.0},
                {'route_id': 'route-2', 'route_name': 'Route 2', 'distance_miles': 55.0, 'duration_minutes': 60.0},
            ],
            'analyses': [],
        }
        response = self.client.post(self.URL, payload, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['weather_recommendation_available'])
        self.assertIsNone(response.data['recommended_route_id'])
        self.assertIn('unavailable', response.data['recommendation_summary'].lower())
        for entry in response.data['rankings']:
            self.assertFalse(entry['is_recommended'])
            self.assertEqual(entry['overall_risk'], 'UNKNOWN')

    def test_tie_breaking_prefers_faster_when_scores_equal(self):
        payload = {
            'routes': [
                {'route_id': 'route-slow', 'route_name': 'Route Slow', 'distance_miles': 60.0, 'duration_minutes': 60.0},
                {'route_id': 'route-fast', 'route_name': 'Route Fast', 'distance_miles': 60.0, 'duration_minutes': 60.0},
            ],
            'analyses': [
                {
                    'route_id': 'route-slow',
                    'overall_risk': 'LOW',
                    'checkpoint_count': 1,
                    'live_checkpoints': 1,
                    'unavailable_checkpoints': 0,
                    'checkpoints': [_make_cp('cp-1')],
                },
                {
                    'route_id': 'route-fast',
                    'overall_risk': 'LOW',
                    'checkpoint_count': 1,
                    'live_checkpoints': 1,
                    'unavailable_checkpoints': 0,
                    'checkpoints': [_make_cp('cp-1')],
                },
            ],
        }
        response = self.client.post(self.URL, payload, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['rankings'][0]['total_score'], response.data['rankings'][1]['total_score'])
        self.assertEqual(response.data['rankings'][0]['rank'], 1)
        self.assertEqual(response.data['rankings'][1]['rank'], 2)


class SafetyReportPdfTests(APITestCase):
    URL = '/api/routes/safety-report/'

    def test_missing_route_returns_400(self):
        response = self.client.post(self.URL, {'origin': 'Dallas, TX'}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_generates_valid_pdf_with_weather_and_single_route_comparison(self):
        payload = {
            'origin': 'Dallas, TX, USA',
            'destination': 'Houston, TX, USA',
            'route': {
                'route_id': 'route-1',
                'route_name': 'Route 1 (Primary Route)',
                'distance_miles': 235.48,
                'duration_minutes': 275.4,
            },
            'weather_analysis': {
                'route_id': 'route-1',
                'overall_risk': 'LOW',
                'checkpoint_count': 2,
                'live_checkpoints': 2,
                'unavailable_checkpoints': 0,
                'checkpoints': [
                    {
                        'checkpoint_id': 'cp-1',
                        'label': 'Origin',
                        'mile_marker': 0.0,
                        'estimated_arrival_utc': '2026-12-17T10:00:00+00:00',
                        'risk_level': 'LOW',
                        'weather': {
                            'data_status': 'live',
                            'temperature_f': 48.0,
                            'wind_speed_mph': 10.0,
                            'precipitation_in': 0.0,
                            'visibility_miles': 10.0,
                            'condition': 'Clear sky',
                        },
                    },
                    {
                        'checkpoint_id': 'cp-2',
                        'label': 'Destination',
                        'mile_marker': 235.5,
                        'estimated_arrival_utc': '2026-12-17T14:35:00+00:00',
                        'risk_level': 'LOW',
                        'weather': {
                            'data_status': 'live',
                            'temperature_f': 52.0,
                            'wind_speed_mph': 9.0,
                            'precipitation_in': 0.0,
                            'visibility_miles': 10.0,
                            'condition': 'Overcast',
                        },
                    },
                ],
                'risky_sections': [],
                'warnings': [],
                'recommendations': ['Standard highway vigilance recommended.'],
            },
            'comparison': {
                'comparison_available': False,
                'weather_recommendation_available': True,
                'comparison_note': 'Only one route was returned by OpenRouteService; multi-route comparison is unavailable for this corridor.',
                'recommendation_summary': 'Route 1 (Primary Route) is the only route returned.',
                'rankings': [
                    {
                        'route_id': 'route-1',
                        'total_score': 99.7,
                        'weather_safety_score': 99.5,
                        'efficiency_score': 100.0,
                        'explanation': 'LOW weather risk (2/2 live checkpoints).',
                    }
                ],
            },
        }
        response = self.client.post(self.URL, payload, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('driver-safety-report-route-1.pdf', response['Content-Disposition'])
        self.assertTrue(response.content.startswith(b'%PDF-'))

    def test_generates_multipage_pdf_for_many_checkpoints_and_unknown_weather(self):
        checkpoints = [
            {
                'checkpoint_id': f'cp-{i}',
                'label': f'Checkpoint {i}',
                'mile_marker': float(i * 25),
                'estimated_arrival_utc': '2026-12-17T12:00:00+00:00',
                'risk_level': 'UNKNOWN',
                'weather': {'data_status': 'unavailable', 'condition': 'Unavailable'},
            }
            for i in range(1, 36)
        ]
        payload = {
            'origin': 'Dallas, TX',
            'destination': 'Chicago, IL',
            'route': {'route_id': 'route-1', 'route_name': 'Route 1', 'distance_miles': 925.0, 'duration_minutes': 850.0},
            'weather_analysis': {
                'route_id': 'route-1',
                'overall_risk': 'UNKNOWN',
                'checkpoint_count': 35,
                'live_checkpoints': 0,
                'unavailable_checkpoints': 35,
                'checkpoints': checkpoints,
                'risky_sections': [],
                'warnings': ['All checkpoints lacked live weather data.'],
                'recommendations': ['Verify local DOT advisories manually.'],
            },
        }
        response = self.client.post(self.URL, payload, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b'%PDF-'))
        # Verify multiple PDF pages were generated
        self.assertGreaterEqual(response.content.count(b'/Type /Page\n'), 2)
