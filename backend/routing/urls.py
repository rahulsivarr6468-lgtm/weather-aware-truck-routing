from django.urls import path

from .views import compare_routes_view, generate_routes, safety_report_pdf_view

urlpatterns = [
    path('generate/', generate_routes, name='generate-routes'),
    path('compare/', compare_routes_view, name='compare-routes'),
    path('safety-report/', safety_report_pdf_view, name='safety-report-pdf'),
]
