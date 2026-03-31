"""
Consolidated analytics service to avoid duplication between endpoints.
Provides reusable methods for aggregating system metrics and trends.
"""

from django.db.models import Count, Sum, Q, Avg
from django.utils import timezone
from datetime import datetime, timedelta
from django.db.models.functions import TruncMonth, TruncDate
from events.models import Event, EventAttendance
from rewards.models import Item, Redemption
from accounts.models import User


class AnalyticsService:
    """
    Service layer for analytics operations.
    Consolidates aggregation logic used by both events.AnalyticsView and core.analytics_view
    """

    @staticmethod
    def parse_date_range(start_date_str=None, end_date_str=None, default_days=180):
        """
        Parse date range from string parameters.
        Returns (start_date, end_date) as datetime objects.
        """
        end_date = timezone.now()
        
        if start_date_str:
            try:
                start_date = datetime.strptime(start_date_str, '%Y-%m-%d')
            except (ValueError, TypeError):
                start_date = end_date - timedelta(days=default_days)
        else:
            start_date = end_date - timedelta(days=default_days)
        
        if end_date_str:
            try:
                end_date = datetime.strptime(end_date_str, '%Y-%m-%d')
            except (ValueError, TypeError):
                end_date = timezone.now()
        
        return start_date, end_date

    @staticmethod
    def get_overview_statistics():
        """Get system-wide overview statistics"""
        return {
            'total_events': Event.objects.count(),
            'total_citizens': User.objects.filter(role='CITIZEN').count(),
            'verified_citizens': User.objects.filter(role='CITIZEN', verification_status='VERIFIED').count(),
            'total_attendances': EventAttendance.objects.filter(is_verified=True).count(),
            'total_points_distributed': EventAttendance.objects.filter(
                is_verified=True
            ).aggregate(total=Sum('points_awarded'))['total'] or 0,
            'total_items': Item.objects.count(),
            'active_items': Item.objects.filter(is_active=True).count(),
            'total_redemptions': Redemption.objects.count(),
            'approved_redemptions': Redemption.objects.filter(status='APPROVED').count(),
            'claimed_redemptions': Redemption.objects.filter(status='CLAIMED').count(),
        }

    @staticmethod
    def get_event_trends(start_date, end_date):
        """Get event creation trends by month"""
        return Event.objects.filter(
            event_date__gte=start_date.date(),
            event_date__lte=end_date.date()
        ).annotate(
            month=TruncMonth('event_date')
        ).values('month').annotate(
            count=Count('id'),
            total_attendees=Count('attendances', filter=Q(attendances__is_verified=True)),
            total_points=Sum('reward_points')
        ).order_by('month')

    @staticmethod
    def get_attendance_trends(start_date, end_date):
        """Get attendance trends by month"""
        return EventAttendance.objects.filter(
            scanned_at__gte=start_date,
            scanned_at__lte=end_date,
            is_verified=True
        ).annotate(
            month=TruncMonth('scanned_at')
        ).values('month').annotate(
            count=Count('id'),
            total_points=Sum('points_awarded')
        ).order_by('month')

    @staticmethod
    def get_top_events(limit=10):
        """Get top events by attendance"""
        return Event.objects.annotate(
            attendance_count=Count('attendances', filter=Q(attendances__is_verified=True))
        ).order_by('-attendance_count')[:limit].values(
            'id', 'title', 'event_date', 'attendance_count', 'reward_points'
        )

    @staticmethod
    def get_popular_items(limit=10):
        """Get most popular items by redemption count"""
        return Item.objects.annotate(
            redemption_count=Count('redemptions', filter=Q(
                redemptions__status__in=['APPROVED', 'CLAIMED']
            )),
            total_quantity_redeemed=Sum('redemptions__quantity', filter=Q(
                redemptions__status__in=['APPROVED', 'CLAIMED']
            ))
        ).order_by('-redemption_count')[:limit].values(
            'id', 'name', 'category', 'points_cost', 'redemption_count', 'total_quantity_redeemed'
        )

    @staticmethod
    def get_top_citizens(limit=10):
        """Get top contributing citizens by points earned"""
        return User.objects.filter(
            role='CITIZEN',
            verification_status='VERIFIED'
        ).annotate(
            events_attended=Count('event_attendances', filter=Q(event_attendances__is_verified=True)),
            total_points_earned=Sum('event_attendances__points_awarded', filter=Q(event_attendances__is_verified=True))
        ).order_by('-total_points_earned')[:limit].values(
            'id', 'first_name', 'last_name', 'email', 'events_attended', 'total_points_earned', 'points_balance'
        )

    @staticmethod
    def get_redemption_statistics():
        """Get comprehensive redemption statistics with success rate"""
        stats = {
            'total': Redemption.objects.count(),
            'pending': Redemption.objects.filter(status='PENDING').count(),
            'approved': Redemption.objects.filter(status='APPROVED').count(),
            'claimed': Redemption.objects.filter(status='CLAIMED').count(),
            'rejected': Redemption.objects.filter(status='REJECTED').count(),
            'cancelled': Redemption.objects.filter(status='CANCELLED').count(),
            'success_rate': 0,
        }

        total_processed = stats['approved'] + stats['claimed'] + stats['rejected']
        if total_processed > 0:
            stats['success_rate'] = round(
                ((stats['approved'] + stats['claimed']) / total_processed) * 100,
                2
            )

        return stats

    @staticmethod
    def get_redemption_trends(start_date, end_date):
        """Get redemption trends by month"""
        return Redemption.objects.filter(
            requested_at__gte=start_date,
            requested_at__lte=end_date
        ).annotate(
            month=TruncMonth('requested_at')
        ).values('month').annotate(
            count=Count('id'),
            total_points=Sum('total_points')
        ).order_by('month')

    @staticmethod
    def get_engagement_metrics():
        """Get citizen engagement metrics"""
        total_citizens = User.objects.filter(role='CITIZEN', verification_status='VERIFIED').count()
        active_citizens = User.objects.filter(
            role='CITIZEN',
            verification_status='VERIFIED',
            event_attendances__is_verified=True
        ).distinct().count()

        return {
            'total_verified_citizens': total_citizens,
            'active_citizens': active_citizens,
            'inactive_citizens': total_citizens - active_citizens,
            'engagement_rate': round((active_citizens / total_citizens * 100), 2) if total_citizens > 0 else 0,
            'avg_events_per_citizen': round(
                EventAttendance.objects.filter(is_verified=True).count() / total_citizens,
                2
            ) if total_citizens > 0 else 0,
        }

    @staticmethod
    def get_points_analysis():
        """Get points distribution analysis"""
        overview = AnalyticsService.get_overview_statistics()
        
        points_analysis = {
            'total_points_distributed': overview['total_points_distributed'],
            'total_points_redeemed': Redemption.objects.filter(
                status__in=['APPROVED', 'CLAIMED']
            ).aggregate(total=Sum('total_points'))['total'] or 0,
            'points_in_circulation': User.objects.filter(
                role='CITIZEN'
            ).aggregate(total=Sum('points_balance'))['total'] or 0,
        }
        
        points_analysis['redemption_rate'] = round(
            (points_analysis['total_points_redeemed'] / points_analysis['total_points_distributed'] * 100),
            2
        ) if points_analysis['total_points_distributed'] > 0 else 0

        return points_analysis

    @staticmethod
    def get_recent_activity(days=30):
        """Get recent activity statistics (last N days)"""
        lookback_date = timezone.now() - timedelta(days=days)

        return {
            'new_citizens': User.objects.filter(
                role='CITIZEN',
                date_joined__gte=lookback_date
            ).count(),
            'events_created': Event.objects.filter(
                created_at__gte=lookback_date
            ).count(),
            'attendances': EventAttendance.objects.filter(
                scanned_at__gte=lookback_date,
                is_verified=True
            ).count(),
            'redemptions': Redemption.objects.filter(
                requested_at__gte=lookback_date
            ).count(),
        }

    @staticmethod
    def get_complete_analytics(start_date=None, end_date=None, default_days=180):
        """
        Get complete analytics dashboard data.
        Combines all analytics methods into a single comprehensive response.
        """
        start_date, end_date = AnalyticsService.parse_date_range(start_date, end_date, default_days)

        return {
            'overview': AnalyticsService.get_overview_statistics(),
            'event_trends': list(AnalyticsService.get_event_trends(start_date, end_date)),
            'attendance_trends': list(AnalyticsService.get_attendance_trends(start_date, end_date)),
            'top_events': list(AnalyticsService.get_top_events()),
            'popular_items': list(AnalyticsService.get_popular_items()),
            'top_citizens': list(AnalyticsService.get_top_citizens()),
            'redemption_stats': AnalyticsService.get_redemption_statistics(),
            'redemption_trends': list(AnalyticsService.get_redemption_trends(start_date, end_date)),
            'engagement_metrics': AnalyticsService.get_engagement_metrics(),
            'points_analysis': AnalyticsService.get_points_analysis(),
            'recent_activity': AnalyticsService.get_recent_activity(),
            'date_range': {
                'start': start_date.strftime('%Y-%m-%d'),
                'end': end_date.strftime('%Y-%m-%d'),
            }
        }
