"""
Analytics Service for computing and caching system metrics
Provides methods for generating reports and insights
"""
from django.db import models, transaction
from django.db.models import Count, Sum, Q, F, Avg, Max, Min
from django.utils import timezone
from datetime import timedelta, datetime
from decimal import Decimal
import logging

from accounts.models import User
from events.models import Event, EventAttendance
from rewards.models import Item, Redemption
from gamification.models import Achievement, UserAchievement
from gamification.analytics_models import (
    DailyAnalytics,
    UserEngagementMetric,
    AchievementAnalytics,
    RewardAnalytics,
    EventAnalytics
)

logger = logging.getLogger(__name__)


class AnalyticsService:
    """
    Service for calculating and caching analytics metrics
    """
    
    # Engagement score weights
    ENGAGEMENT_WEIGHTS = {
        'events_attended': 0.35,
        'achievements_unlocked': 0.30,
        'items_redeemed': 0.20,
        'points_balance': 0.15,
    }
    
    @staticmethod
    @transaction.atomic
    def compute_daily_analytics(date=None):
        """
        Compute all daily analytics for a specific date
        If date not provided, uses today
        """
        if date is None:
            date = timezone.now().date()
        
        logger.info(f"Computing daily analytics for {date}")
        
        # Get or create daily analytics record
        daily_analytics, created = DailyAnalytics.objects.get_or_create(date=date)
        
        # User metrics
        daily_analytics.new_citizens_registered = User.objects.filter(
            role='CITIZEN',
            date_joined__date=date
        ).count()
        
        daily_analytics.new_verifications = User.objects.filter(
            role='CITIZEN',
            verification_status='VERIFIED',
            verified_at__date=date
        ).count()
        
        # Active citizens (earned points or attended events today)
        active_citizens = set()
        active_citizens.update(
            EventAttendance.objects.filter(
                is_verified=True,
                verified_at__date=date
            ).values_list('citizen_id', flat=True)
        )
        daily_analytics.total_active_citizens = len(active_citizens)
        
        # Event metrics
        daily_analytics.total_events = Event.objects.filter(
            event_date=date
        ).count()
        
        attendances = EventAttendance.objects.filter(
            is_verified=True,
            verified_at__date=date
        )
        daily_analytics.total_event_attendances = attendances.count()
        daily_analytics.unique_event_attendees = attendances.values('citizen').distinct().count()
        daily_analytics.total_points_from_events = attendances.aggregate(
            total=Sum('points_awarded')
        )['total'] or 0
        
        # Redemption metrics
        redemptions_today = Redemption.objects.filter(
            requested_at__date=date
        )
        daily_analytics.total_redemptions = redemptions_today.count()
        daily_analytics.approved_redemptions = redemptions_today.filter(status='APPROVED').count()
        daily_analytics.rejected_redemptions = redemptions_today.filter(status='REJECTED').count()
        daily_analytics.claimed_redemptions = redemptions_today.filter(status='CLAIMED').count()
        daily_analytics.total_points_redeemed = redemptions_today.filter(
            status__in=['APPROVED', 'CLAIMED']
        ).aggregate(total=Sum('total_points'))['total'] or 0
        
        # Achievement metrics
        achievements_today = UserAchievement.objects.filter(
            unlocked_at__date=date
        )
        daily_analytics.total_achievements_unlocked = achievements_today.count()
        daily_analytics.unique_citizens_unlocking_achievements = achievements_today.values(
            'user'
        ).distinct().count()
        daily_analytics.total_bonus_points_from_achievements = achievements_today.aggregate(
            total=Sum('achievement__points_reward')
        )['total'] or 0
        
        # Points economy
        daily_analytics.total_points_earned = (
            daily_analytics.total_points_from_events +
            daily_analytics.total_bonus_points_from_achievements
        )
        daily_analytics.total_points_spent = daily_analytics.total_points_redeemed
        daily_analytics.net_points_change = (
            daily_analytics.total_points_earned -
            daily_analytics.total_points_spent
        )
        
        # Average metrics
        all_citizens = User.objects.filter(role='CITIZEN')
        if all_citizens.exists():
            daily_analytics.average_points_per_citizen = float(
                all_citizens.aggregate(avg=Avg('points_balance'))['avg'] or 0
            )
            daily_analytics.average_achievements_per_citizen = float(
                all_citizens.aggregate(
                    avg=Avg('achievements__id', filter=Q(achievements__isnull=False))
                )['avg'] or 0
            )
        
        daily_analytics.save()
        logger.info(f"Daily analytics computed successfully for {date}")
        return daily_analytics
    
    @staticmethod
    @transaction.atomic
    def compute_user_engagement_metric(user):
        """
        Compute engagement metrics for a specific user
        """
        if user.role != 'CITIZEN':
            logger.warning(f"Skipping engagement metric for non-citizen user {user.id}")
            return None
        
        logger.debug(f"Computing engagement metrics for user {user.id}")
        
        metric, created = UserEngagementMetric.objects.get_or_create(user=user)
        
        # Event attendance
        metric.events_attended = EventAttendance.objects.filter(
            citizen=user,
            is_verified=True
        ).count()
        
        # Achievements
        metric.achievements_unlocked = UserAchievement.objects.filter(
            user=user
        ).count()
        
        # Redemptions
        metric.items_redeemed = Redemption.objects.filter(
            citizen=user,
            status__in=['APPROVED', 'CLAIMED']
        ).count()
        
        # Points
        metric.total_points_earned = user.points_balance  # Can be extended to track history
        metric.total_points_spent = Redemption.objects.filter(
            citizen=user,
            status__in=['APPROVED', 'CLAIMED']
        ).aggregate(total=Sum('total_points'))['total'] or 0
        
        # Last activity
        last_activity = EventAttendance.objects.filter(
            citizen=user,
            is_verified=True
        ).aggregate(max_date=Max('verified_at'))['max_date']
        
        if last_activity:
            metric.last_activity_date = last_activity
            metric.days_since_activity = (timezone.now() - last_activity).days
        
        # Engagement score calculation
        metric.engagement_score = AnalyticsService._calculate_engagement_score(metric)
        metric.engagement_level = AnalyticsService._calculate_engagement_level(
            metric.engagement_score
        )
        
        # Activity frequency
        metric.activity_frequency = AnalyticsService._calculate_activity_frequency(user)
        
        # Week over week and month over month changes
        metric.week_over_week_change = AnalyticsService._calculate_wow_change(user)
        metric.month_over_month_change = AnalyticsService._calculate_mom_change(user)
        
        metric.save()
        logger.debug(f"Engagement metric computed for user {user.id}: {metric.engagement_level}")
        return metric
    
    @staticmethod
    def _calculate_engagement_score(metric):
        """Calculate engagement score 0-100"""
        max_events = 50  # Normalize to 50 events
        max_achievements = 30  # Normalize to 30 achievements
        max_redemptions = 20  # Normalize to 20 redemptions
        max_points = 10000  # Normalize to 10k points
        
        events_score = min(100, (metric.events_attended / max_events) * 100)
        achievements_score = min(100, (metric.achievements_unlocked / max_achievements) * 100)
        redemptions_score = min(100, (metric.items_redeemed / max_redemptions) * 100)
        points_score = min(100, (metric.total_points_earned / max_points) * 100)
        
        weights = AnalyticsService.ENGAGEMENT_WEIGHTS
        score = (
            events_score * weights['events_attended'] +
            achievements_score * weights['achievements_unlocked'] +
            redemptions_score * weights['items_redeemed'] +
            points_score * weights['points_balance']
        )
        
        return round(score, 2)
    
    @staticmethod
    def _calculate_engagement_level(score):
        """Determine engagement level from score"""
        if score == 0:
            return 'INACTIVE'
        elif score < 25:
            return 'LOW'
        elif score < 50:
            return 'MEDIUM'
        elif score < 75:
            return 'HIGH'
        else:
            return 'VERY_HIGH'
    
    @staticmethod
    def _calculate_activity_frequency(user):
        """Calculate how frequently user is active"""
        if not user.event_attendances.filter(is_verified=True).exists():
            return 'NEVER'
        
        recent_activities = EventAttendance.objects.filter(
            citizen=user,
            is_verified=True,
            verified_at__gte=timezone.now() - timedelta(days=30)
        ).count()
        
        if recent_activities >= 12:  # ~3 per week
            return 'DAILY'
        elif recent_activities >= 4:  # ~1 per week
            return 'WEEKLY'
        elif recent_activities >= 1:  # ~1 per month
            return 'MONTHLY'
        else:
            return 'RARELY'
    
    @staticmethod
    def _calculate_wow_change(user):
        """Calculate week-over-week activity change"""
        this_week = EventAttendance.objects.filter(
            citizen=user,
            is_verified=True,
            verified_at__gte=timezone.now() - timedelta(days=7)
        ).count()
        
        last_week = EventAttendance.objects.filter(
            citizen=user,
            is_verified=True,
            verified_at__gte=timezone.now() - timedelta(days=14),
            verified_at__lt=timezone.now() - timedelta(days=7)
        ).count()
        
        if last_week == 0:
            return 0.0 if this_week == 0 else 100.0
        
        return round(((this_week - last_week) / last_week) * 100, 2)
    
    @staticmethod
    def _calculate_mom_change(user):
        """Calculate month-over-month activity change"""
        this_month = EventAttendance.objects.filter(
            citizen=user,
            is_verified=True,
            verified_at__gte=timezone.now() - timedelta(days=30)
        ).count()
        
        last_month = EventAttendance.objects.filter(
            citizen=user,
            is_verified=True,
            verified_at__gte=timezone.now() - timedelta(days=60),
            verified_at__lt=timezone.now() - timedelta(days=30)
        ).count()
        
        if last_month == 0:
            return 0.0 if this_month == 0 else 100.0
        
        return round(((this_month - last_month) / last_month) * 100, 2)
    
    @staticmethod
    @transaction.atomic
    def compute_achievement_analytics(achievement):
        """
        Compute analytics for an achievement
        """
        logger.debug(f"Computing analytics for achievement {achievement.id}")
        
        analytics, created = AchievementAnalytics.objects.get_or_create(achievement=achievement)
        
        user_achievements = UserAchievement.objects.filter(achievement=achievement)
        
        analytics.times_unlocked = user_achievements.count()
        analytics.unique_users_unlocked = user_achievements.values('user').distinct().count()
        
        total_citizens = User.objects.filter(role='CITIZEN').count()
        analytics.adoption_rate = (
            (analytics.unique_users_unlocked / total_citizens * 100)
            if total_citizens > 0 else 0
        )
        
        first_unlock = user_achievements.aggregate(min=Min('unlocked_at'))['min']
        last_unlock = user_achievements.aggregate(max=Max('unlocked_at'))['max']
        
        analytics.first_unlocked_at = first_unlock
        analytics.last_unlocked_at = last_unlock
        
        analytics.total_bonus_points_awarded = user_achievements.aggregate(
            total=Sum(F('achievement__points_reward'), output_field=models.IntegerField())
        )['total'] or 0
        
        # Calculate difficulty
        if analytics.adoption_rate < 5:
            analytics.difficulty_level = 'EXTREME'
        elif analytics.adoption_rate < 15:
            analytics.difficulty_level = 'HARD'
        elif analytics.adoption_rate < 40:
            analytics.difficulty_level = 'MEDIUM'
        elif analytics.adoption_rate < 70:
            analytics.difficulty_level = 'EASY'
        else:
            analytics.difficulty_level = 'TRIVIAL'
        
        analytics.save()
        logger.debug(f"Achievement analytics computed: {analytics.times_unlocked} unlocks")
        return analytics
    
    @staticmethod
    @transaction.atomic
    def compute_reward_analytics(item):
        """
        Compute analytics for a reward item
        """
        logger.debug(f"Computing analytics for reward item {item.id}")
        
        analytics, created = RewardAnalytics.objects.get_or_create(item=item)
        
        # Redemption metrics
        approved_redemptions = Redemption.objects.filter(
            item=item,
            status__in=['APPROVED', 'CLAIMED']
        )
        
        analytics.total_redeemed = approved_redemptions.count()
        analytics.total_quantities_claimed = approved_redemptions.aggregate(
            total=Sum('quantity')
        )['total'] or 0
        analytics.unique_redeemers = approved_redemptions.values('citizen').distinct().count()
        
        # Request pipeline
        all_redemptions = Redemption.objects.filter(item=item)
        analytics.total_redemption_requests = all_redemptions.count()
        
        if analytics.total_redemption_requests > 0:
            analytics.approval_rate = (
                approved_redemptions.count() / analytics.total_redemption_requests * 100
            )
            analytics.rejection_rate = (
                all_redemptions.filter(status='REJECTED').count() /
                analytics.total_redemption_requests * 100
            )
        
        # Processing time
        processed = all_redemptions.filter(
            status__in=['APPROVED', 'REJECTED'],
            processed_at__isnull=False
        )
        
        if processed.exists():
            # Calculate average processing time in hours
            total_time = timedelta()
            for redemption in processed:
                if redemption.processed_at:
                    total_time += (redemption.processed_at - redemption.requested_at)
            avg_hours = (total_time.total_seconds() / processed.count()) / 3600 if processed.count() > 0 else 0
            analytics.average_processing_time = float(avg_hours)
        
        # Revenue metrics
        analytics.total_points_spent = all_redemptions.aggregate(
            total=Sum('total_points')
        )['total'] or 0
        
        if analytics.total_redemption_requests > 0:
            analytics.average_points_per_redemption = (
                analytics.total_points_spent / analytics.total_redemption_requests
            )
        
        # Inventory
        analytics.quantity_available = item.quantity_available
        
        # Stock turnover (redeemed per week)
        if analytics.total_redeemed > 0:
            days_active = (timezone.now() - item.created_at).days
            weeks_active = max(1, days_active / 7)
            analytics.stock_turnover_rate = analytics.total_redeemed / weeks_active
            
            if analytics.stock_turnover_rate > 0:
                analytics.estimated_stock_exhaustion_days = int(
                    item.quantity_available / analytics.stock_turnover_rate * 7
                )
            else:
                analytics.estimated_stock_exhaustion_days = -1
        
        analytics.save()
        logger.debug(f"Reward analytics computed: {analytics.total_redeemed} redeemed")
        return analytics
    
    @staticmethod
    @transaction.atomic
    def compute_event_analytics(event):
        """
        Compute analytics for an event
        """
        logger.debug(f"Computing analytics for event {event.id}")
        
        analytics, created = EventAnalytics.objects.get_or_create(event=event)
        
        attendances = EventAttendance.objects.filter(event=event)
        verified = attendances.filter(is_verified=True)
        
        analytics.total_scans = attendances.count()
        analytics.unique_attendees = attendances.values('citizen').distinct().count()
        analytics.verified_attendances = verified.count()
        
        if analytics.total_scans > 0:
            analytics.attendance_rate = (
                analytics.verified_attendances / analytics.total_scans * 100
            )
        
        analytics.pending_verifications = attendances.filter(
            verification_status='PENDING'
        ).count()
        analytics.rejected_attendances = attendances.filter(
            verification_status='REJECTED'
        ).count()
        
        # Points
        analytics.total_points_awarded = verified.aggregate(
            total=Sum('points_awarded')
        )['total'] or 0
        
        if analytics.verified_attendances > 0:
            analytics.average_points_per_attendee = (
                analytics.total_points_awarded / analytics.verified_attendances
            )
        
        analytics.save()
        logger.debug(f"Event analytics computed: {analytics.verified_attendances} verified")
        return analytics
    
    @staticmethod
    def get_system_report(start_date=None, end_date=None):
        """
        Generate comprehensive system report for date range
        """
        if end_date is None:
            end_date = timezone.now().date()
        if start_date is None:
            start_date = end_date - timedelta(days=30)
        
        logger.info(f"Generating system report for {start_date} to {end_date}")
        
        daily_records = DailyAnalytics.objects.filter(
            date__range=[start_date, end_date]
        ).order_by('date')
        
        report = {
            'period': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'days': (end_date - start_date).days + 1,
            },
            'summary': {
                'total_active_citizens': daily_records.aggregate(
                    total=Sum('total_active_citizens')
                )['total'] or 0,
                'total_new_registrations': daily_records.aggregate(
                    total=Sum('new_citizens_registered')
                )['total'] or 0,
                'total_verifications': daily_records.aggregate(
                    total=Sum('new_verifications')
                )['total'] or 0,
            },
            'events': {
                'total_events': daily_records.aggregate(
                    total=Sum('total_events')
                )['total'] or 0,
                'total_attendances': daily_records.aggregate(
                    total=Sum('total_event_attendances')
                )['total'] or 0,
                'unique_attendees': daily_records.aggregate(
                    total=Sum('unique_event_attendees')
                )['total'] or 0,
                'total_points_awarded': daily_records.aggregate(
                    total=Sum('total_points_from_events')
                )['total'] or 0,
            },
            'redemptions': {
                'total_requests': daily_records.aggregate(
                    total=Sum('total_redemptions')
                )['total'] or 0,
                'approved': daily_records.aggregate(
                    total=Sum('approved_redemptions')
                )['total'] or 0,
                'rejected': daily_records.aggregate(
                    total=Sum('rejected_redemptions')
                )['total'] or 0,
                'claimed': daily_records.aggregate(
                    total=Sum('claimed_redemptions')
                )['total'] or 0,
                'total_points_spent': daily_records.aggregate(
                    total=Sum('total_points_redeemed')
                )['total'] or 0,
            },
            'achievements': {
                'total_unlocked': daily_records.aggregate(
                    total=Sum('total_achievements_unlocked')
                )['total'] or 0,
                'unique_citizens': daily_records.aggregate(
                    total=Sum('unique_citizens_unlocking_achievements')
                )['total'] or 0,
                'bonus_points': daily_records.aggregate(
                    total=Sum('total_bonus_points_from_achievements')
                )['total'] or 0,
            },
            'points_economy': {
                'total_earned': daily_records.aggregate(
                    total=Sum('total_points_earned')
                )['total'] or 0,
                'total_spent': daily_records.aggregate(
                    total=Sum('total_points_spent')
                )['total'] or 0,
                'net_change': daily_records.aggregate(
                    total=Sum('net_points_change')
                )['total'] or 0,
                'average_per_citizen': float(
                    daily_records.aggregate(avg=Avg('average_points_per_citizen'))['avg'] or 0
                ),
            },
            'daily_data': [
                {
                    'date': record.date.isoformat(),
                    'active_citizens': record.total_active_citizens,
                    'events': record.total_events,
                    'attendances': record.total_event_attendances,
                    'points_earned': record.total_points_from_events,
                    'achievements_unlocked': record.total_achievements_unlocked,
                }
                for record in daily_records
            ]
        }
        
        return report
    
    @staticmethod
    def get_user_report(user, days=90):
        """
        Generate personal analytics report for a user
        """
        logger.info(f"Generating user report for user {user.id}")
        
        start_date = timezone.now() - timedelta(days=days)
        
        # Get or compute engagement metric
        try:
            engagement = UserEngagementMetric.objects.get(user=user)
        except UserEngagementMetric.DoesNotExist:
            engagement = AnalyticsService.compute_user_engagement_metric(user)
        
        # Event metrics
        event_attendances = EventAttendance.objects.filter(
            citizen=user,
            is_verified=True,
            verified_at__gte=start_date
        )
        
        # Achievement metrics
        achievements = UserAchievement.objects.filter(
            user=user,
            unlocked_at__gte=start_date
        ).select_related('achievement')
        
        # Redemption metrics
        redemptions = Redemption.objects.filter(
            citizen=user,
            status__in=['APPROVED', 'CLAIMED'],
            requested_at__gte=start_date
        )
        
        report = {
            'user_id': user.id,
            'user_name': user.get_full_name(),
            'period_days': days,
            'engagement': {
                'score': engagement.engagement_score,
                'level': engagement.engagement_level,
                'frequency': engagement.activity_frequency,
                'wow_change': engagement.week_over_week_change,
                'mom_change': engagement.month_over_month_change,
            },
            'events': {
                'attended': event_attendances.count(),
                'points_earned': event_attendances.aggregate(
                    total=Sum('points_awarded')
                )['total'] or 0,
                'recent_events': [
                    {
                        'event': att.event.title,
                        'date': att.verified_at.isoformat(),
                        'points': att.points_awarded,
                    }
                    for att in event_attendances.order_by('-verified_at')[:5]
                ],
            },
            'achievements': {
                'unlocked': achievements.count(),
                'bonus_points': achievements.aggregate(
                    total=Sum('achievement__points_reward')
                )['total'] or 0,
                'recent_achievements': [
                    {
                        'name': ach.achievement.name,
                        'tier': ach.achievement.tier,
                        'date': ach.unlocked_at.isoformat(),
                        'bonus_points': ach.achievement.points_reward,
                    }
                    for ach in achievements.order_by('-unlocked_at')[:5]
                ],
            },
            'redemptions': {
                'claimed': redemptions.count(),
                'points_spent': redemptions.aggregate(
                    total=Sum('total_points')
                )['total'] or 0,
                'recent_redemptions': [
                    {
                        'item': red.item.name,
                        'quantity': red.quantity,
                        'points': red.total_points,
                        'status': red.status,
                        'date': red.requested_at.isoformat(),
                    }
                    for red in redemptions.order_by('-requested_at')[:5]
                ],
            },
            'summary': {
                'total_points': user.points_balance,
                'total_events_attended': engagement.events_attended,
                'total_achievements_unlocked': engagement.achievements_unlocked,
                'total_items_redeemed': engagement.items_redeemed,
            },
        }
        
        return report
    
    @staticmethod
    def get_top_performers(limit=10, metric='points'):
        """
        Get top performing citizens by various metrics
        """
        users = User.objects.filter(role='CITIZEN')
        
        if metric == 'points':
            users = users.order_by('-points_balance')[:limit]
            key = 'points_balance'
        elif metric == 'events':
            users = users.annotate(
                events=Count('event_attendances', filter=Q(event_attendances__is_verified=True))
            ).order_by('-events')[:limit]
            key = 'events'
        elif metric == 'achievements':
            users = users.annotate(
                achievements=Count('achievements')
            ).order_by('-achievements')[:limit]
            key = 'achievements'
        elif metric == 'engagement':
            users = users.filter(
                engagement_metric__isnull=False
            ).order_by('-engagement_metric__engagement_score')[:limit]
            key = 'engagement_score'
        
        return [
            {
                'rank': idx + 1,
                'user_id': user.id,
                'name': user.get_full_name(),
                'value': getattr(user, key, 0),
            }
            for idx, user in enumerate(users)
        ]

    @staticmethod
    def get_dashboard_analytics(start_date=None, end_date=None):
        """
        Generate comprehensive dashboard analytics data
        """
        if not end_date:
            end_date = timezone.now().date()
        if not start_date:
            start_date = end_date - timedelta(days=180) # Default 6 months

        # Ensure dates are date objects
        if isinstance(start_date, str):
            start_date = datetime.fromisoformat(start_date).date()
        if isinstance(end_date, str):
            end_date = datetime.fromisoformat(end_date).date()

        # 1. Overview Stats
        total_events = Event.objects.filter(event_date__range=[start_date, end_date]).count()
        verified_citizens = User.objects.filter(role='CITIZEN', is_verified=True).count()
        total_attendances = EventAttendance.objects.filter(
            is_verified=True, 
            verified_at__date__range=[start_date, end_date]
        ).count()
        total_points_distributed = EventAttendance.objects.filter(
            is_verified=True,
            verified_at__date__range=[start_date, end_date]
        ).aggregate(total=Sum('points_awarded'))['total'] or 0
        
        active_items = Item.objects.filter(is_active=True).count()
        
        redemptions_qs = Redemption.objects.filter(requested_at__date__range=[start_date, end_date])
        total_redemptions = redemptions_qs.count()
        claimed_redemptions = redemptions_qs.filter(status='CLAIMED').count()
        approved_redemptions = redemptions_qs.filter(status='APPROVED').count()

        overview = {
            'total_events': total_events,
            'verified_citizens': verified_citizens,
            'total_attendances': total_attendances,
            'total_points_distributed': total_points_distributed,
            'active_items': active_items,
            'total_redemptions': total_redemptions,
            'claimed_redemptions': claimed_redemptions,
            'approved_redemptions': approved_redemptions
        }

        # 2. Event Trends (Monthly)
        daily_stats = DailyAnalytics.objects.filter(date__range=[start_date, end_date]).order_by('date')
        
        event_trends_map = {}
        attendance_trends_map = {}
        
        for stat in daily_stats:
            month_key = stat.date.strftime('%Y-%m-01')
            
            if month_key not in event_trends_map:
                event_trends_map[month_key] = {'count': 0, 'total_attendees': 0}
                attendance_trends_map[month_key] = {'count': 0, 'total_points': 0}
            
            event_trends_map[month_key]['count'] += stat.total_events
            event_trends_map[month_key]['total_attendees'] += stat.total_event_attendances
            
            attendance_trends_map[month_key]['count'] += stat.total_event_attendances
            attendance_trends_map[month_key]['total_points'] += stat.total_points_from_events

        event_trends = [{'month': k, **v} for k, v in event_trends_map.items()]
        attendance_trends = [{'month': k, **v} for k, v in attendance_trends_map.items()]
        
        event_trends.sort(key=lambda x: x['month'])
        attendance_trends.sort(key=lambda x: x['month'])

        # 3. Redemption Stats
        redemption_stats = {
            'claimed': claimed_redemptions,
            'approved': approved_redemptions,
            'pending': redemptions_qs.filter(status='PENDING').count(),
            'rejected': redemptions_qs.filter(status='REJECTED').count(),
            'cancelled': redemptions_qs.filter(status='CANCELLED').count(),
        }
        total_processed = redemption_stats['claimed'] + redemption_stats['approved'] + redemption_stats['rejected']
        success_count = redemption_stats['claimed'] + redemption_stats['approved']
        redemption_stats['success_rate'] = round((success_count / total_processed * 100), 1) if total_processed > 0 else 0

        # 4. Engagement Metrics
        active_citizens_count = EventAttendance.objects.filter(
            is_verified=True,
            verified_at__date__range=[start_date, end_date]
        ).values('citizen').distinct().count()
        
        engagement_metrics = {
            'active_citizens': active_citizens_count,
            'inactive_citizens': max(0, verified_citizens - active_citizens_count),
            'engagement_rate': round((active_citizens_count / verified_citizens * 100), 1) if verified_citizens > 0 else 0
        }

        # 5. Points Analysis
        total_redeemed_points = redemptions_qs.filter(status__in=['APPROVED', 'CLAIMED']).aggregate(total=Sum('total_points'))['total'] or 0
        points_in_circulation = User.objects.aggregate(total=Sum('points_balance'))['total'] or 0
        
        points_analysis = {
            'total_points_distributed': total_points_distributed,
            'total_points_redeemed': total_redeemed_points,
            'points_in_circulation': points_in_circulation,
            'redemption_rate': round((total_redeemed_points / total_points_distributed * 100), 1) if total_points_distributed > 0 else 0
        }

        # 6. Top Events
        top_events_qs = Event.objects.filter(event_date__range=[start_date, end_date]).annotate(
            attendance_count=Count('attendances', filter=Q(attendances__is_verified=True))
        ).order_by('-attendance_count')[:5]
        
        top_events = [{
            'title': e.title,
            'event_date': e.event_date,
            'attendance_count': e.attendance_count,
            'reward_points': e.reward_points
        } for e in top_events_qs]

        # 7. Popular Items
        popular_items_qs = Item.objects.annotate(
            redemption_count=Count('redemptions', filter=Q(redemptions__requested_at__date__range=[start_date, end_date]))
        ).order_by('-redemption_count')[:5]
        
        popular_items = [{
            'name': i.name,
            'category': i.category,
            'redemption_count': i.redemption_count,
            'points_cost': i.points_cost
        } for i in popular_items_qs]

        # 8. Top Citizens
        top_citizens_qs = User.objects.filter(role='CITIZEN').annotate(
            events_attended=Count('event_attendances', filter=Q(event_attendances__is_verified=True, event_attendances__verified_at__date__range=[start_date, end_date])),
            total_points_earned=Sum('event_attendances__points_awarded', filter=Q(event_attendances__is_verified=True, event_attendances__verified_at__date__range=[start_date, end_date]))
        ).order_by('-total_points_earned')[:10]
        
        top_citizens = [{
            'first_name': u.first_name,
            'last_name': u.last_name,
            'email': u.email,
            'events_attended': u.events_attended,
            'total_points_earned': u.total_points_earned or 0,
            'points_balance': u.points_balance
        } for u in top_citizens_qs]

        # 9. Recent Activity (Last 30 days from end_date)
        recent_start = end_date - timedelta(days=30)
        recent_activity = {
            'new_citizens': User.objects.filter(date_joined__date__range=[recent_start, end_date], role='CITIZEN').count(),
            'events_created': Event.objects.filter(created_at__date__range=[recent_start, end_date]).count(),
            'attendances': EventAttendance.objects.filter(verified_at__date__range=[recent_start, end_date]).count(),
            'redemptions': Redemption.objects.filter(requested_at__date__range=[recent_start, end_date]).count()
        }

        return {
            'overview': overview,
            'event_trends': event_trends,
            'attendance_trends': attendance_trends,
            'redemption_stats': redemption_stats,
            'engagement_metrics': engagement_metrics,
            'points_analysis': points_analysis,
            'top_events': top_events,
            'popular_items': popular_items,
            'top_citizens': top_citizens,
            'recent_activity': recent_activity
        }
