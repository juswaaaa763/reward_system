"""
Analytics models for caching and tracking system metrics
These models store pre-computed analytics data for better query performance
"""
from django.db import models
from django.conf import settings
from django.utils import timezone


class DailyAnalytics(models.Model):
    """
    Pre-computed daily analytics snapshot
    Stores aggregate metrics for each day for performance optimization
    """
    date = models.DateField(unique=True, db_index=True)
    
    # User engagement metrics
    total_active_citizens = models.IntegerField(default=0, help_text="Citizens who earned points or attended events")
    new_citizens_registered = models.IntegerField(default=0, help_text="New citizens joined this day")
    new_verifications = models.IntegerField(default=0, help_text="Citizens verified this day")
    
    # Event metrics
    total_events = models.IntegerField(default=0, help_text="Total events conducted")
    total_event_attendances = models.IntegerField(default=0, help_text="Total verified attendances")
    unique_event_attendees = models.IntegerField(default=0, help_text="Unique citizens who attended events")
    total_points_from_events = models.IntegerField(default=0, help_text="Points awarded from event attendance")
    
    # Redemption metrics
    total_redemptions = models.IntegerField(default=0, help_text="Total redemptions requested")
    approved_redemptions = models.IntegerField(default=0, help_text="Approved redemptions")
    rejected_redemptions = models.IntegerField(default=0, help_text="Rejected redemptions")
    claimed_redemptions = models.IntegerField(default=0, help_text="Claimed by citizens")
    total_points_redeemed = models.IntegerField(default=0, help_text="Points spent on redemptions")
    
    # Achievement metrics
    total_achievements_unlocked = models.IntegerField(default=0, help_text="Achievements unlocked this day")
    unique_citizens_unlocking_achievements = models.IntegerField(default=0, help_text="Unique citizens unlocking achievements")
    total_bonus_points_from_achievements = models.IntegerField(default=0, help_text="Bonus points awarded from achievements")
    
    # Points economy metrics
    total_points_earned = models.IntegerField(default=0, help_text="Total points earned (events + achievements)")
    total_points_spent = models.IntegerField(default=0, help_text="Total points spent on redemptions")
    net_points_change = models.IntegerField(default=0, help_text="Total earned - total spent")
    
    # Aggregated metrics
    average_points_per_citizen = models.FloatField(default=0.0, help_text="Average points balance across all citizens")
    average_achievements_per_citizen = models.FloatField(default=0.0, help_text="Average achievements unlocked per citizen")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Daily Analytics'
        verbose_name_plural = 'Daily Analytics'
        ordering = ['-date']
        indexes = [
            models.Index(fields=['-date']),
        ]
    
    def __str__(self):
        return f"Analytics for {self.date}"


class UserEngagementMetric(models.Model):
    """
    Per-user engagement metrics for trending and segmentation
    """
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='engagement_metric'
    )
    
    # Engagement scores
    events_attended = models.IntegerField(default=0, help_text="Total verified event attendances")
    achievements_unlocked = models.IntegerField(default=0, help_text="Total achievements unlocked")
    items_redeemed = models.IntegerField(default=0, help_text="Total items redeemed (approved)")
    total_points_earned = models.IntegerField(default=0, help_text="Total points earned from all sources")
    total_points_spent = models.IntegerField(default=0, help_text="Total points spent on redemptions")
    
    # Engagement level (calculated)
    engagement_score = models.FloatField(default=0.0, help_text="Composite engagement score 0-100")
    engagement_level = models.CharField(
        max_length=20,
        choices=[
            ('INACTIVE', 'Inactive'),
            ('LOW', 'Low'),
            ('MEDIUM', 'Medium'),
            ('HIGH', 'High'),
            ('VERY_HIGH', 'Very High'),
        ],
        default='INACTIVE'
    )
    
    # Activity windows
    last_activity_date = models.DateTimeField(null=True, blank=True, help_text="Last time user earned points or attended event")
    days_since_activity = models.IntegerField(default=0, help_text="Days since last activity")
    activity_frequency = models.CharField(
        max_length=20,
        choices=[
            ('DAILY', 'Daily'),
            ('WEEKLY', 'Weekly'),
            ('MONTHLY', 'Monthly'),
            ('RARELY', 'Rarely'),
            ('NEVER', 'Never'),
        ],
        default='NEVER'
    )
    
    # Trends
    week_over_week_change = models.FloatField(default=0.0, help_text="Percentage change in activity week over week")
    month_over_month_change = models.FloatField(default=0.0, help_text="Percentage change in activity month over month")
    
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'User Engagement Metric'
        verbose_name_plural = 'User Engagement Metrics'
    
    def __str__(self):
        return f"Engagement: {self.user.get_full_name()} ({self.engagement_level})"


class AchievementAnalytics(models.Model):
    """
    Analytics for achievement performance and adoption
    """
    achievement = models.OneToOneField(
        'Achievement',
        on_delete=models.CASCADE,
        related_name='analytics'
    )
    
    # Adoption metrics
    times_unlocked = models.IntegerField(default=0, help_text="Total times this achievement was unlocked")
    unique_users_unlocked = models.IntegerField(default=0, help_text="Unique users who unlocked")
    adoption_rate = models.FloatField(default=0.0, help_text="Percentage of citizens who unlocked")
    
    # Unlock timing
    first_unlocked_at = models.DateTimeField(null=True, blank=True)
    last_unlocked_at = models.DateTimeField(null=True, blank=True)
    average_days_to_unlock = models.FloatField(default=0.0, help_text="Average days from verification to unlock")
    
    # Engagement impact
    total_bonus_points_awarded = models.IntegerField(default=0, help_text="Total bonus points from this achievement")
    average_user_engagement_after_unlock = models.FloatField(default=0.0, help_text="Average engagement score of users who unlocked")
    
    difficulty_level = models.CharField(
        max_length=20,
        choices=[
            ('TRIVIAL', 'Trivial - Very Easy'),
            ('EASY', 'Easy'),
            ('MEDIUM', 'Medium'),
            ('HARD', 'Hard'),
            ('EXTREME', 'Extreme - Very Hard'),
        ],
        default='MEDIUM'
    )
    
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Achievement Analytics'
        verbose_name_plural = 'Achievement Analytics'
    
    def __str__(self):
        return f"Analytics: {self.achievement.name} ({self.times_unlocked} unlocks)"


class RewardAnalytics(models.Model):
    """
    Analytics for reward item performance and popularity
    """
    item = models.OneToOneField(
        'rewards.Item',
        on_delete=models.CASCADE,
        related_name='analytics'
    )
    
    # Popularity metrics
    total_redeemed = models.IntegerField(default=0, help_text="Total times redeemed (approved)")
    total_quantities_claimed = models.IntegerField(default=0, help_text="Total quantity units claimed")
    unique_redeemers = models.IntegerField(default=0, help_text="Unique citizens who redeemed")
    
    # Request pipeline metrics
    total_redemption_requests = models.IntegerField(default=0, help_text="Total redemption requests")
    approval_rate = models.FloatField(default=0.0, help_text="Percentage of requests approved")
    rejection_rate = models.FloatField(default=0.0, help_text="Percentage of requests rejected")
    average_processing_time = models.FloatField(default=0.0, help_text="Average hours from request to approval")
    
    # Revenue metrics (in points)
    total_points_spent = models.IntegerField(default=0, help_text="Total points spent on this item")
    average_points_per_redemption = models.FloatField(default=0.0, help_text="Average points per redemption request")
    
    # Inventory metrics
    quantity_available = models.IntegerField(default=0, help_text="Current stock level (cached)")
    stock_turnover_rate = models.FloatField(default=0.0, help_text="Turnover rate per week")
    estimated_stock_exhaustion_days = models.IntegerField(default=-1, help_text="Estimated days until stock runs out (-1 = never)")
    
    popularity_rank = models.IntegerField(default=0, help_text="Rank among all items by redemptions")
    
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Reward Analytics'
        verbose_name_plural = 'Reward Analytics'
    
    def __str__(self):
        return f"Analytics: {self.item.name} ({self.total_redeemed} redeemed)"


class EventAnalytics(models.Model):
    """
    Analytics for event performance and attendance
    """
    event = models.OneToOneField(
        'events.Event',
        on_delete=models.CASCADE,
        related_name='analytics'
    )
    
    # Attendance metrics
    total_scans = models.IntegerField(default=0, help_text="Total QR code scans")
    unique_attendees = models.IntegerField(default=0, help_text="Unique citizens who scanned")
    verified_attendances = models.IntegerField(default=0, help_text="Verified attendances")
    attendance_rate = models.FloatField(default=0.0, help_text="Percentage of scans that were verified")
    
    # Pending attendance
    pending_verifications = models.IntegerField(default=0, help_text="Attendances awaiting verification")
    rejected_attendances = models.IntegerField(default=0, help_text="Rejected attendances")
    
    # Points metrics
    total_points_awarded = models.IntegerField(default=0, help_text="Total points awarded for attendance")
    average_points_per_attendee = models.FloatField(default=0.0, help_text="Average points per verified attendee")
    
    # Achievement trigger metrics
    achievements_triggered = models.IntegerField(default=0, help_text="Achievements unlocked due to this event")
    
    popularity_rank = models.IntegerField(default=0, help_text="Rank among all events by attendance")
    
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Event Analytics'
        verbose_name_plural = 'Event Analytics'
    
    def __str__(self):
        return f"Analytics: {self.event.title} ({self.verified_attendances} verified)"
