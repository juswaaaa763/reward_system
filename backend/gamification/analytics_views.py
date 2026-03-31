"""
API views for analytics endpoints
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from accounts.permissions import IsAdminOrStaff
from django.utils import timezone
from django.db.models import Q
from datetime import timedelta
import logging

from gamification.analytics_models import (
    DailyAnalytics,
    UserEngagementMetric,
    AchievementAnalytics,
    RewardAnalytics,
    EventAnalytics
)
from gamification.analytics_serializers import (
    DailyAnalyticsSerializer,
    UserEngagementMetricSerializer,
    AchievementAnalyticsSerializer,
    RewardAnalyticsSerializer,
    EventAnalyticsSerializer,
    SystemReportSerializer,
    UserReportSerializer,
    TopPerformersSerializer
)
from gamification.analytics_service import AnalyticsService
from gamification.models import Achievement
from rewards.models import Item
from events.models import Event
from accounts.models import User

logger = logging.getLogger(__name__)


class DailyAnalyticsViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for daily analytics data
    Admins and Staff can access
    """
    serializer_class = DailyAnalyticsSerializer
    permission_classes = [IsAuthenticated]
    queryset = DailyAnalytics.objects.all()
    
    def get_queryset(self):
        """Filter by date range if provided"""
        queryset = super().get_queryset()
        
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        
        if start_date:
            queryset = queryset.filter(date__gte=start_date)
        if end_date:
            queryset = queryset.filter(date__lte=end_date)
        
        return queryset.order_by('-date')
    
    def list(self, request, *args, **kwargs):
        """List daily analytics with filtering"""
        return super().list(request, *args, **kwargs)
    
    @action(detail=False, methods=['get'])
    def latest(self, request):
        """Get latest daily analytics"""
        latest = DailyAnalytics.objects.latest('date') if DailyAnalytics.objects.exists() else None
        if latest:
            serializer = self.get_serializer(latest)
            return Response(serializer.data)
        return Response({'detail': 'No analytics data available'}, status=status.HTTP_404_NOT_FOUND)
    
    @action(detail=False, methods=['post'])
    def compute_today(self, request):
        """Manually compute analytics for today"""
        try:
            daily = AnalyticsService.compute_daily_analytics()
            serializer = self.get_serializer(daily)
            return Response(serializer.data)
        except Exception as e:
            logger.error(f"Error computing daily analytics: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class UserEngagementMetricViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for user engagement metrics
    Admins can view all, users can view their own
    """
    serializer_class = UserEngagementMetricSerializer
    permission_classes = [IsAuthenticated]
    queryset = UserEngagementMetric.objects.all()
    
    def get_queryset(self):
        """Filter based on user role"""
        if self.request.user.is_superuser or self.request.user.role in ['ADMIN', 'STAFF']:
            return UserEngagementMetric.objects.all()
        else:
            # Citizens can only see their own
            return UserEngagementMetric.objects.filter(user=self.request.user)
    
    @action(detail=False, methods=['get'])
    def my_engagement(self, request):
        """Get current user's engagement metrics"""
        try:
            metric = UserEngagementMetric.objects.get(user=request.user)
        except UserEngagementMetric.DoesNotExist:
            metric = AnalyticsService.compute_user_engagement_metric(request.user)
        
        if metric:
            serializer = self.get_serializer(metric)
            return Response(serializer.data)
        return Response({'detail': 'User is not a citizen'}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['get'])
    def top_performers(self, request):
        """Get top performing citizens"""
        metric = request.query_params.get('metric', 'points')
        limit = int(request.query_params.get('limit', 10))
        
        top_users = AnalyticsService.get_top_performers(limit=limit, metric=metric)
        serializer = TopPerformersSerializer(top_users, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def compute_all(self, request):
        """Compute engagement metrics for all users"""
        if not (request.user.is_superuser or request.user.role in ['ADMIN', 'STAFF']):
            return Response(
                {'detail': 'Only admins can compute metrics for all users'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            citizens = User.objects.filter(role='CITIZEN')
            count = 0
            for citizen in citizens:
                AnalyticsService.compute_user_engagement_metric(citizen)
                count += 1
            
            return Response({
                'message': f'Computed engagement metrics for {count} users',
                'count': count
            })
        except Exception as e:
            logger.error(f"Error computing engagement metrics: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class AchievementAnalyticsViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for achievement analytics
    """
    serializer_class = AchievementAnalyticsSerializer
    permission_classes = [IsAuthenticated]
    queryset = AchievementAnalytics.objects.all()
    
    def get_queryset(self):
        """Filter and order by popularity"""
        queryset = super().get_queryset()
        
        sort_by = self.request.query_params.get('sort_by', 'times_unlocked')
        if sort_by in ['times_unlocked', 'adoption_rate', '-times_unlocked', '-adoption_rate']:
            queryset = queryset.order_by(f'-{sort_by}')
        
        return queryset
    
    @action(detail=False, methods=['get'])
    def most_popular(self, request):
        """Get most popular achievements"""
        limit = int(request.query_params.get('limit', 10))
        most_popular = AchievementAnalytics.objects.order_by('-times_unlocked')[:limit]
        serializer = self.get_serializer(most_popular, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def hardest_achievements(self, request):
        """Get hardest achievements (lowest adoption rate)"""
        limit = int(request.query_params.get('limit', 10))
        hardest = AchievementAnalytics.objects.order_by('adoption_rate')[:limit]
        serializer = self.get_serializer(hardest, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def compute_all(self, request):
        """Compute analytics for all achievements"""
        try:
            achievements = Achievement.objects.all()
            count = 0
            for achievement in achievements:
                AnalyticsService.compute_achievement_analytics(achievement)
                count += 1
            
            return Response({
                'message': f'Computed analytics for {count} achievements',
                'count': count
            })
        except Exception as e:
            logger.error(f"Error computing achievement analytics: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class RewardAnalyticsViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for reward item analytics
    """
    serializer_class = RewardAnalyticsSerializer
    permission_classes = [IsAuthenticated]
    queryset = RewardAnalytics.objects.all()
    
    def get_queryset(self):
        """Filter and order by popularity"""
        queryset = super().get_queryset()
        
        category = self.request.query_params.get('category')
        if category:
            queryset = queryset.filter(item__category=category)
        
        sort_by = self.request.query_params.get('sort_by', 'total_redeemed')
        if sort_by in ['total_redeemed', 'stock_turnover_rate', '-total_redeemed', '-stock_turnover_rate']:
            queryset = queryset.order_by(f'-{sort_by}')
        
        return queryset
    
    @action(detail=False, methods=['get'])
    def most_popular(self, request):
        """Get most redeemed reward items"""
        limit = int(request.query_params.get('limit', 10))
        most_popular = RewardAnalytics.objects.order_by('-total_redeemed')[:limit]
        serializer = self.get_serializer(most_popular, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def low_stock_alerts(self, request):
        """Get items with low stock"""
        threshold = int(request.query_params.get('threshold', 5))
        low_stock = RewardAnalytics.objects.filter(
            quantity_available__lt=threshold
        ).order_by('quantity_available')
        serializer = self.get_serializer(low_stock, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def compute_all(self, request):
        """Compute analytics for all reward items"""
        try:
            items = Item.objects.all()
            count = 0
            for item in items:
                AnalyticsService.compute_reward_analytics(item)
                count += 1
            
            return Response({
                'message': f'Computed analytics for {count} reward items',
                'count': count
            })
        except Exception as e:
            logger.error(f"Error computing reward analytics: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class EventAnalyticsViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for event analytics
    """
    serializer_class = EventAnalyticsSerializer
    permission_classes = [IsAuthenticated]
    queryset = EventAnalytics.objects.all()
    
    def get_queryset(self):
        """Filter by date range if provided"""
        queryset = super().get_queryset()
        
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        
        if start_date:
            queryset = queryset.filter(event__event_date__gte=start_date)
        if end_date:
            queryset = queryset.filter(event__event_date__lte=end_date)
        
        return queryset.order_by('-event__event_date')
    
    @action(detail=False, methods=['get'])
    def most_attended(self, request):
        """Get most attended events"""
        limit = int(request.query_params.get('limit', 10))
        most_attended = EventAnalytics.objects.order_by('-verified_attendances')[:limit]
        serializer = self.get_serializer(most_attended, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def compute_all(self, request):
        """Compute analytics for all events"""
        try:
            events = Event.objects.all()
            count = 0
            for event in events:
                AnalyticsService.compute_event_analytics(event)
                count += 1
            
            return Response({
                'message': f'Computed analytics for {count} events',
                'count': count
            })
        except Exception as e:
            logger.error(f"Error computing event analytics: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class SystemReportViewSet(viewsets.ViewSet):
    """
    ViewSet for system-wide reports
    """
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def system_report(self, request):
        """Get system-wide report for date range"""
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        days = int(request.query_params.get('days', 30))
        
        try:
            from datetime import datetime
            if start_date:
                start_date = datetime.fromisoformat(start_date).date()
            if end_date:
                end_date = datetime.fromisoformat(end_date).date()
            else:
                end_date = timezone.now().date()
            if not start_date:
                start_date = end_date - timedelta(days=days)
            
            report = AnalyticsService.get_system_report(start_date, end_date)
            serializer = SystemReportSerializer(report)
            return Response(serializer.data)
        except Exception as e:
            logger.error(f"Error generating system report: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

    @action(detail=False, methods=['get'])
    def dashboard(self, request):
        """Get comprehensive dashboard analytics"""
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        try:
            data = AnalyticsService.get_dashboard_analytics(start_date, end_date)
            return Response(data)
        except Exception as e:
            logger.error(f"Error generating dashboard analytics: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['get'])
    def user_report(self, request):
        """Get detailed report for a specific user"""
        user_id = request.query_params.get('user_id')
        days = int(request.query_params.get('days', 90))
        
        if not user_id:
            return Response(
                {'error': 'user_id parameter required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            user = User.objects.get(id=user_id)
            report = AnalyticsService.get_user_report(user, days=days)
            serializer = UserReportSerializer(report)
            return Response(serializer.data)
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            logger.error(f"Error generating user report: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
