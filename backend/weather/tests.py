from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import requests
from rest_framework.test import APITestCase

from weather.services.checkpoints import InvalidGeometryError, sample_route_checkpoints
from weather.services.risk_analyzer import assess_checkpoint_risk


class CheckpointSamplingTests(APITestCase):
    def test_samples_origin_intermediate_and_destination(self):
        geometry = {
            'type': 'LineString',
            'coordinates': [
                [-96.797, 32.7767],
                [-96.5, 32.0],
                [-96.0, 31.0],
                [-95.3698, 29.7604],
            ],
        }
        cps = sample_route_checkpoints(
            geometry,
            total_distance_miles=235.48,
            total_duration_minutes=275.4,
            departure_time_utc=datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc),
            interval_miles=50.0,
            max_checkpoints=8,
        )
        self.assertGreaterEqual(len(cps), 3)
        self.assertEqual(cps[0]['label'], 'Origin')
        self.assertEqual(cps[0]['mile_marker'], 0.0)
        self.assertEqual(cps[-1]['label'], 'Destination')
        self.assertAlmostEqual(cps[-1]['mile_marker'], 235.48, places=1)

    def test_invalid_coordinates_raise_error(self):
        with self.assertRaises(InvalidGeometryError):
            sample_route_checkpoints(
                {'type': 'LineString', 'coordinates': [[-200.0, 32.0], [-95.3, 29.7]]}
            )


class RiskClassificationTests(APITestCase):
    def test_low_medium_high_and_unknown_levels(self):
        self.assertEqual(
            assess_checkpoint_risk({'data_status': 'unavailable', 'error': 'Timeout'})['risk_level'],
            'UNKNOWN',
        )
        self.assertEqual(
            assess_checkpoint_risk(
                {
                    'data_status': 'live',
                    'temperature_f': 72.0,
                    'precipitation_in': 0.0,
                    'wind_speed_mph': 8.0,
                    'visibility_miles': 10.0,
                    'weather_code': 1,
                    'condition': 'Mainly clear',
                }
            )['risk_level'],
            'LOW',
        )
        self.assertEqual(
            assess_checkpoint_risk(
                {
                    'data_status': 'live',
                    'temperature_f': 65.0,
                    'precipitation_in': 0.08,
                    'wind_speed_mph': 24.0,
                    'visibility_miles': 5.0,
                    'weather_code': 61,
                    'condition': 'Slight rain',
                }
            )['risk_level'],
            'MEDIUM',
        )
        self.assertEqual(
            assess_checkpoint_risk(
                {
                    'data_status': 'live',
                    'temperature_f': 58.0,
                    'precipitation_in': 0.45,
                    'wind_speed_mph': 42.0,
                    'visibility_miles': 0.5,
                    'weather_code': 95,
                    'condition': 'Thunderstorm',
                }
            )['risk_level'],
            'HIGH',
        )


class AnalyzeWeatherEndpointTests(APITestCase):
    URL = '/api/weather/analyze/'

    def test_rejects_empty_routes(self):
        response = self.client.post(self.URL, {'routes': []}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_rejects_invalid_geometry(self):
        response = self.client.post(
            self.URL,
            {'routes': [{'route_id': 'route-1', 'geometry': {'type': 'Point', 'coordinates': [0, 0]}}]},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    @patch('weather.services.open_meteo.requests.get')
    def test_handles_weather_api_failure_without_fabricating_data(self, mock_get):
        mock_get.side_effect = requests.Timeout('Connection timed out')
        response = self.client.post(
            self.URL,
            {
                'routes': [
                    {
                        'route_id': 'route-1',
                        'distance_miles': 235.48,
                        'duration_minutes': 275.4,
                        'geometry': {
                            'type': 'LineString',
                            'coordinates': [[-96.797, 32.7767], [-95.3698, 29.7604]],
                        },
                    }
                ]
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        analysis = response.data['analyses'][0]
        self.assertEqual(analysis['overall_risk'], 'UNKNOWN')
        self.assertEqual(analysis['live_checkpoints'], 0)
        self.assertEqual(analysis['unavailable_checkpoints'], 2)
        self.assertEqual(analysis['checkpoints'][0]['weather']['data_status'], 'unavailable')

    @patch('weather.services.open_meteo.requests.get')
    def test_returns_live_weather_analysis(self, mock_get):
        mock_resp = MagicMock(ok=True, status_code=200)
        mock_resp.json.return_value = {
            'hourly': {
                'time': ['2026-12-17T09:00', '2026-12-17T10:00', '2026-12-17T14:00'],
                'temperature_2m': [64.0, 66.5, 71.2],
                'precipitation': [0.0, 0.0, 0.0],
                'wind_speed_10m': [9.0, 11.2, 14.5],
                'weather_code': [1, 2, 2],
                'visibility': [16093.4, 16093.4, 16093.4],
            }
        }
        mock_get.return_value = mock_resp

        response = self.client.post(
            self.URL,
            {
                'routes': [
                    {
                        'route_id': 'route-1',
                        'distance_miles': 235.48,
                        'duration_minutes': 275.4,
                        'geometry': {
                            'type': 'LineString',
                            'coordinates': [[-96.797, 32.7767], [-95.3698, 29.7604]],
                        },
                    }
                ]
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        analysis = response.data['analyses'][0]
        self.assertEqual(analysis['overall_risk'], 'LOW')
        self.assertEqual(analysis['live_checkpoints'], 2)
        self.assertEqual(analysis['checkpoints'][0]['weather']['data_status'], 'live')
        self.assertEqual(analysis['checkpoints'][0]['weather']['source'], 'open-meteo')


class LocationForecastEndpointTests(APITestCase):
    URL = '/api/weather/forecast/'

    def test_missing_parameters_returns_400(self):
        response = self.client.get(self.URL)
        self.assertEqual(response.status_code, 400)

    def test_invalid_coordinates_returns_400(self):
        response = self.client.get(self.URL, {'lat': '999', 'lon': '-96.79'})
        self.assertEqual(response.status_code, 400)

    @patch('weather.services.open_meteo.requests.get')
    def test_unavailable_weather_returns_unknown_risk(self, mock_get):
        mock_get.side_effect = requests.Timeout('Timeout')
        response = self.client.get(self.URL, {'lat': '32.7767', 'lon': '-96.797'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['data_status'], 'unavailable')
        self.assertEqual(response.data['overall_risk'], 'UNKNOWN')
        self.assertIsNone(response.data['current'])
        self.assertEqual(response.data['hourly'], [])
        self.assertEqual(response.data['daily'], [])

    @patch('weather.services.open_meteo.requests.get')
    def test_valid_coordinates_return_current_hourly_and_daily(self, mock_get):
        mock_resp = MagicMock(ok=True, status_code=200)
        mock_resp.json.return_value = {
            'timezone': 'America/Chicago',
            'timezone_abbreviation': 'CST',
            'current': {
                'time': '2026-12-17T06:00',
                'temperature_2m': 48.2,
                'apparent_temperature': 43.5,
                'precipitation': 0.0,
                'rain': 0.0,
                'weather_code': 1,
                'wind_speed_10m': 11.4,
                'wind_gusts_10m': 17.2,
                'wind_direction_10m': 185,
            },
            'hourly': {
                'time': ['2026-12-17T06:00', '2026-12-17T07:00'],
                'temperature_2m': [48.2, 50.1],
                'apparent_temperature': [43.5, 45.8],
                'precipitation': [0.0, 0.02],
                'rain': [0.0, 0.02],
                'wind_speed_10m': [11.4, 12.0],
                'wind_gusts_10m': [17.2, 18.0],
                'wind_direction_10m': [185, 190],
                'visibility': [16093.4, 14000.0],
                'weather_code': [1, 2],
            },
            'daily': {
                'time': ['2026-12-17'],
                'weather_code': [2],
                'temperature_2m_max': [64.0],
                'temperature_2m_min': [42.0],
                'precipitation_sum': [0.02],
                'rain_sum': [0.02],
                'wind_speed_10m_max': [14.0],
                'wind_gusts_10m_max': [21.0],
            },
        }
        mock_get.return_value = mock_resp

        response = self.client.get(self.URL, {'lat': '32.7767', 'lon': '-96.797', 'location': 'Dallas, TX'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['data_status'], 'live')
        self.assertEqual(response.data['timezone'], 'America/Chicago')
        self.assertEqual(response.data['current']['observation_type'], 'current')
        self.assertEqual(response.data['current']['feels_like_f'], 43.5)
        self.assertEqual(response.data['current']['wind_gusts_mph'], 17.2)
        self.assertEqual(len(response.data['hourly']), 2)
        self.assertEqual(response.data['hourly'][0]['observation_type'], 'forecast')
        self.assertEqual(len(response.data['daily']), 1)
        self.assertEqual(response.data['daily'][0]['observation_type'], 'forecast')
