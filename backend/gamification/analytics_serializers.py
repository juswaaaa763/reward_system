"""
Serializers for analytics endpoints
"""
from rest_framework import serializers
from gamification.analytics_models import (
    DailyAnalytics,
    UserEngagementMetric,
    AchievementAnalytics,
    RewardAnalytics,
    EventAnalytics
)


class DailyAnalyticsSerializer(serializers.ModelSerializer):
    """Serializer for daily analytics data"""
    
    class Meta:
        model = DailyAnalytics
        fields = [
            'date',
            'total_active_citizens',
            'new_citizens_registered',
            'new_verifications',
            'total_events',
            'total_event_attendances',
            'unique_event_attendees',
            'total_points_from_events',
            'total_redemptions',
            'approved_redemptions',
            'rejected_redemptions',
            'claimed_redemptions',
            'total_points_redeemed',
            'total_achievements_unlocked',
            'unique_citizens_unlocking_achievements',
            'total_bonus_points_from_achievements',
            'total_points_earned',
            'total_points_spent',
            'net_points_change',
            'average_points_per_citizen',
            'average_achievements_per_citizen',
        ]
        read_only_fields = fields


class UserEngagementMetricSerializer(serializers.ModelSerializer):
    """Serializer for user engagement metrics"""
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    user_email = serializers.CharField(source='user.email', read_only=True)
    
    class Meta:
        model = UserEngagementMetric
        fields = [
            'user_id',
            'user_name',
            'user_email',
            'events_attended',
            'achievements_unlocked',
            'items_redeemed',
            'total_points_earned',
            'total_points_spent',
            'engagement_score',
            'engagement_level',
            'last_activity_date',
            'days_since_activity',
            'activity_frequency',
            'week_over_week_change',
            'month_over_month_change',
        ]
        read_only_fields = fields


class AchievementAnalyticsSerializer(serializers.ModelSerializer):
    """Serializer for achievement analytics"""
    achievement_id = serializers.IntegerField(source='achievement.id', read_only=True)
    achievement_name = serializers.CharField(source='achievement.name', read_only=True)
    achievement_tier = serializers.CharField(source='achievement.tier', read_only=True)
    
    class Meta:
        model = AchievementAnalytics
        fields = [
            'achievement_id',
            'achievement_name',
            'achievement_tier',
            'times_unlocked',
            'unique_users_unlocked',
            'adoption_rate',
            'first_unlocked_at',
            'last_unlocked_at',
            'total_bonus_points_awarded',
            'difficulty_level',
        ]
        read_only_fields = fields


class RewardAnalyticsSerializer(serializers.ModelSerializer):
    """Serializer for reward item analytics"""
    item_id = serializers.IntegerField(source='item.id', read_only=True)
    item_name = serializers.CharField(source='item.name', read_only=True)
    item_category = serializers.CharField(source='item.category', read_only=True)
    item_points_cost = serializers.IntegerField(source='item.points_cost', read_only=True)
    
    class Meta:
        model = RewardAnalytics
        fields = [
            'item_id',
            'item_name',
            'item_category',
            'item_points_cost',
            'total_redeemed',
            'total_quantities_claimed',
            'unique_redeemers',
            'total_redemption_requests',
            'approval_rate',
            'rejection_rate',
            'average_processing_time',
            'total_points_spent',
            'average_points_per_redemption',
            'quantity_available',
            'stock_turnover_rate',
            'estimated_stock_exhaustion_days',
            'popularity_rank',
        ]
        read_only_fields = fields


class EventAnalyticsSerializer(serializers.ModelSerializer):
    """Serializer for event analytics"""
    event_id = serializers.IntegerField(source='event.id', read_only=True)
    event_title = serializers.CharField(source='event.title', read_only=True)
    event_date = serializers.DateField(source='event.event_date', read_only=True)
    
    class Meta:
        model = EventAnalytics
        fields = [
            'event_id',
            'event_title',
            'event_date',
            'total_scans',
            'unique_attendees',
            'verified_attendances',
            'attendance_rate',
            'pending_verifications',
            'rejected_attendances',
            'total_points_awarded',
            'average_points_per_attendee',
            'achievements_triggered',
            'popularity_rank',
        ]
        read_only_fields = fields


class SystemReportSerializer(serializers.Serializer):
    """Serializer for system-wide report"""
    period = serializers.DictField(child=serializers.CharField())
    summary = serializers.DictField()
    events = serializers.DictField()
    redemptions = serializers.DictField()
    achievements = serializers.DictField()
    points_economy = serializers.DictField()
    daily_data = serializers.ListField(child=serializers.DictField())


class UserReportSerializer(serializers.Serializer):
    """Serializer for user-specific report"""
    user_id = serializers.IntegerField()
    user_name = serializers.CharField()
    period_days = serializers.IntegerField()
    engagement = serializers.DictField()
    events = serializers.DictField()
    achievements = serializers.DictField()
    redemptions = serializers.DictField()
    summary = serializers.DictField()


class TopPerformersSerializer(serializers.Serializer):
    """Serializer for top performers list"""
    rank = serializers.IntegerField()
    user_id = serializers.IntegerField()
    name = serializers.CharField()
    value = serializers.IntegerField()
