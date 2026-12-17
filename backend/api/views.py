from datetime import datetime, timezone

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(['GET'])
def health_check(request):
    """Return service health metadata for frontend connectivity verification."""
    return Response(
        {
            'status': 'ok',
            'service': 'weather-aware-truck-routing-api',
            'version': '1.0.0',
            'timestamp': datetime.now(timezone.utc).isoformat(),
        },
        status=status.HTTP_200_OK,
    )
