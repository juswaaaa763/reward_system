from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status
from django.db import models
from core.cached_analytics import cached_analytics_service
from core.serializers import PublicStatisticsSerializer
from django.utils import timezone
from events.models import Event, EventAttendance
from accounts.models import User


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def analytics_view(request):
    """
    Analytics API endpoint providing comprehensive system insights.
    Uses CachedAnalyticsService for improved performance (1-hour TTL caching).
    Delegates to centralized AnalyticsService to avoid duplication.
    Supports optional filtering by date range via query parameters:
    - start_date: YYYY-MM-DD format (default: 180 days ago)
    - end_date: YYYY-MM-DD format (default: today)
    """
    try:
        start_date_str = request.query_params.get('start_date')
        end_date_str = request.query_params.get('end_date')
        
        analytics_data = cached_analytics_service.get_complete_analytics(start_date_str, end_date_str)
        return Response(analytics_data, status=status.HTTP_200_OK)
    
    except Exception as e:
        return Response(
            {'error': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def public_statistics_view(request):
    """
    Public API endpoint for landing page statistics.
    Returns basic system statistics without requiring authentication.
    
    Returns:
    - active_events: Count of active events (is_active=True and future/ongoing)
    - registered_citizens: Count of verified citizens (role=CITIZEN and is_verified=True)
    - total_points_distributed: Sum of all points awarded via verified event attendances
    """
    try:
        # Count active events (future or ongoing)
        now = timezone.now()
        active_events = Event.objects.filter(is_active=True).count()
        
        # Count verified citizens
        registered_citizens = User.objects.filter(
            role='CITIZEN',
            is_verified=True
        ).count()
        
        # Sum total points distributed (from verified attendances)
        total_points_distributed = EventAttendance.objects.filter(
            is_verified=True
        ).aggregate(total=models.Sum('points_awarded'))['total'] or 0
        
        data = {
            'active_events': active_events,
            'registered_citizens': registered_citizens,
            'total_points_distributed': total_points_distributed
        }
        
        serializer = PublicStatisticsSerializer(data)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    except Exception as e:
        return Response(
            {'error': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
