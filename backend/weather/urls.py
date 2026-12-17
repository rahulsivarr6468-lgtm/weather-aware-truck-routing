from django.urls import path

from .views import analyze_weather, location_forecast

urlpatterns = [
    path('analyze/', analyze_weather, name='analyze-weather'),
    path('forecast/', location_forecast, name='location-forecast'),
]
