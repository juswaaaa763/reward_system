from django.contrib import admin
from .models import Achievement, UserAchievement, UserStreak, LeaderboardEntry
from .analytics_models import (
    DailyAnalytics,
    UserEngagementMetric,
    AchievementAnalytics,
    RewardAnalytics,
    EventAnalytics
)
from .bulk_models import BulkOperation, BulkOperationLog


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ('name', 'tier', 'criteria_type', 'criteria_value', 'points_reward', 'is_active', 'display_order')
    list_filter = ('tier', 'criteria_type', 'is_active', 'is_secret')
    search_fields = ('name', 'description')
    ordering = ('display_order', 'tier', 'criteria_value')

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'description', 'icon', 'tier')
        }),
        ('Criteria', {
            'fields': ('criteria_type', 'criteria_value', 'points_reward')
        }),
        ('Display Settings', {
            'fields': ('is_active', 'is_secret', 'display_order')
        }),
    )


@admin.register(UserAchievement)
class UserAchievementAdmin(admin.ModelAdmin):
    list_display = ('user', 'achievement', 'unlocked_at', 'notified')
    list_filter = ('achievement__tier', 'notified', 'unlocked_at')
    search_fields = ('user__email', 'user__first_name', 'user__last_name', 'achievement__name')
    readonly_fields = ('unlocked_at',)
    ordering = ('-unlocked_at',)


@admin.register(UserStreak)
class UserStreakAdmin(admin.ModelAdmin):
    list_display = ('user', 'current_streak', 'longest_streak', 'last_event_date', 'updated_at')
    list_filter = ('current_streak', 'longest_streak')
    search_fields = ('user__email', 'user__first_name', 'user__last_name')
    readonly_fields = ('updated_at',)
    ordering = ('-current_streak',)


@admin.register(LeaderboardEntry)
class LeaderboardEntryAdmin(admin.ModelAdmin):
    list_display = ('rank', 'user', 'leaderboard_type', 'value', 'period_start', 'period_end', 'updated_at')
    list_filter = ('leaderboard_type', 'period_start', 'period_end')
    search_fields = ('user__email', 'user__first_name', 'user__last_name')
    readonly_fields = ('updated_at',)
    ordering = ('leaderboard_type', 'rank')


@admin.register(DailyAnalytics)
class DailyAnalyticsAdmin(admin.ModelAdmin):
    list_display = (
        'date', 'total_active_citizens', 'total_events', 'total_event_attendances',
        'total_redemptions', 'total_achievements_unlocked', 'net_points_change'
    )
    list_filter = ('date', 'date')
    readonly_fields = (
        'total_active_citizens', 'new_citizens_registered', 'new_verifications',
        'total_events', 'total_event_attendances', 'unique_event_attendees',
        'total_points_from_events', 'total_redemptions', 'approved_redemptions',
        'rejected_redemptions', 'claimed_redemptions', 'total_points_redeemed',
        'total_achievements_unlocked', 'unique_citizens_unlocking_achievements',
        'total_bonus_points_from_achievements', 'total_points_earned',
        'total_points_spent', 'net_points_change', 'average_points_per_citizen',
        'average_achievements_per_citizen', 'updated_at'
    )
    ordering = ('-date',)
    fieldsets = (
        ('Date', {'fields': ('date',)}),
        ('User Metrics', {
            'fields': ('total_active_citizens', 'new_citizens_registered', 'new_verifications')
        }),
        ('Event Metrics', {
            'fields': ('total_events', 'total_event_attendances', 'unique_event_attendees', 'total_points_from_events')
        }),
        ('Redemption Metrics', {
            'fields': ('total_redemptions', 'approved_redemptions', 'rejected_redemptions', 'claimed_redemptions', 'total_points_redeemed')
        }),
        ('Achievement Metrics', {
            'fields': ('total_achievements_unlocked', 'unique_citizens_unlocking_achievements', 'total_bonus_points_from_achievements')
        }),
        ('Points Economy', {
            'fields': ('total_points_earned', 'total_points_spent', 'net_points_change')
        }),
        ('Aggregated', {
            'fields': ('average_points_per_citizen', 'average_achievements_per_citizen', 'updated_at')
        }),
    )


@admin.register(UserEngagementMetric)
class UserEngagementMetricAdmin(admin.ModelAdmin):
    list_display = ('user', 'engagement_score', 'engagement_level', 'activity_frequency', 'last_activity_date', 'updated_at')
    list_filter = ('engagement_level', 'activity_frequency', 'engagement_level')
    search_fields = ('user__email', 'user__first_name', 'user__last_name')
    readonly_fields = (
        'events_attended', 'achievements_unlocked', 'items_redeemed',
        'total_points_earned', 'total_points_spent', 'engagement_score',
        'engagement_level', 'days_since_activity', 'activity_frequency',
        'week_over_week_change', 'month_over_month_change', 'updated_at'
    )
    ordering = ('-engagement_score',)


@admin.register(AchievementAnalytics)
class AchievementAnalyticsAdmin(admin.ModelAdmin):
    list_display = ('achievement', 'times_unlocked', 'adoption_rate', 'difficulty_level', 'last_unlocked_at', 'updated_at')
    list_filter = ('difficulty_level', 'achievement__tier')
    search_fields = ('achievement__name', 'achievement__description')
    readonly_fields = (
        'times_unlocked', 'unique_users_unlocked', 'adoption_rate',
        'first_unlocked_at', 'last_unlocked_at', 'average_days_to_unlock',
        'total_bonus_points_awarded', 'average_user_engagement_after_unlock',
        'difficulty_level', 'updated_at'
    )
    ordering = ('-times_unlocked',)


@admin.register(RewardAnalytics)
class RewardAnalyticsAdmin(admin.ModelAdmin):
    list_display = ('item', 'total_redeemed', 'approval_rate', 'popularity_rank', 'quantity_available', 'updated_at')
    list_filter = ('item__category', 'popularity_rank')
    search_fields = ('item__name', 'item__description')
    readonly_fields = (
        'total_redeemed', 'total_quantities_claimed', 'unique_redeemers',
        'total_redemption_requests', 'approval_rate', 'rejection_rate',
        'average_processing_time', 'total_points_spent', 'average_points_per_redemption',
        'quantity_available', 'stock_turnover_rate', 'estimated_stock_exhaustion_days',
        'popularity_rank', 'updated_at'
    )
    ordering = ('-popularity_rank',)


@admin.register(EventAnalytics)
class EventAnalyticsAdmin(admin.ModelAdmin):
    list_display = ('event', 'verified_attendances', 'attendance_rate', 'total_points_awarded', 'popularity_rank', 'updated_at')
    list_filter = ('event__event_date', 'popularity_rank')
    search_fields = ('event__title', 'event__description', 'event__location')
    readonly_fields = (
        'total_scans', 'unique_attendees', 'verified_attendances', 'attendance_rate',
        'pending_verifications', 'rejected_attendances', 'total_points_awarded',
        'average_points_per_attendee', 'achievements_triggered', 'popularity_rank',
        'updated_at'
    )
    ordering = ('-event__event_date',)


@admin.register(BulkOperation)
class BulkOperationAdmin(admin.ModelAdmin):
    list_display = ('get_operation_type_display', 'status', 'total_items', 'successful_items', 'failed_items', 'created_at', 'updated_at')
    list_filter = ('operation_type', 'status', 'created_at')
    search_fields = ('parameters', 'error_log')
    readonly_fields = (
        'status', 'total_items', 'successful_items', 'failed_items', 'processed_items',
        'started_at', 'completed_at', 'created_at', 'updated_at',
        'progress_percentage', 'estimated_completion_time', 'error_log', 'is_active', 'is_completed', 'duration_seconds', 'success_rate'
    )
    ordering = ('-created_at',)
    fieldsets = (
        ('Operation Information', {
            'fields': ('operation_type', 'status', 'submitted_by')
        }),
        ('Progress', {
            'fields': ('total_items', 'processed_items', 'successful_items', 'failed_items', 'progress_percentage')
        }),
        ('Timing', {
            'fields': ('started_at', 'completed_at', 'estimated_completion_time', 'created_at', 'updated_at')
        }),
        ('Error Information', {
            'fields': ('error_log',)
        }),
        ('Results', {
            'fields': ('result_summary',)
        }),
        ('Parameters', {
            'fields': ('parameters',)
        }),
        ('Computed Properties', {
            'fields': ('is_active', 'is_completed', 'duration_seconds', 'success_rate')
        }),
    )


@admin.register(BulkOperationLog)
class BulkOperationLogAdmin(admin.ModelAdmin):
    list_display = ('bulk_operation', 'item_id', 'item_identifier', 'result', 'processed_at')
    list_filter = ('bulk_operation__operation_type', 'result', 'processed_at')
    search_fields = ('item_identifier', 'message', 'bulk_operation__id')
    readonly_fields = ('processed_at', 'bulk_operation')
    ordering = ('-processed_at',)
    fieldsets = (
        ('Operation Reference', {
            'fields': ('bulk_operation', 'item_id', 'item_identifier')
        }),
        ('Execution Details', {
            'fields': ('result', 'message', 'processed_at')
        }),
        ('Additional Information', {
            'fields': ('details',)
        }),
    )
