from django.db import models
from django.conf import settings
from django.utils import timezone


class Achievement(models.Model):
    """
    Represents an achievement/badge that can be unlocked by users
    """
    TIER_CHOICES = (
        ('BRONZE', 'Bronze'),
        ('SILVER', 'Silver'),
        ('GOLD', 'Gold'),
        ('PLATINUM', 'Platinum'),
    )

    CRITERIA_TYPE_CHOICES = (
        ('POINTS', 'Points Earned'),
        ('EVENTS', 'Events Attended'),
        ('REDEMPTIONS', 'Items Redeemed'),
        ('STREAK', 'Consecutive Event Attendance'),
        ('CUSTOM', 'Custom Criteria'),
    )

    name = models.CharField(max_length=100)
    description = models.TextField()
    icon = models.CharField(max_length=50, default='trophy', help_text='Bootstrap icon name')
    tier = models.CharField(max_length=10, choices=TIER_CHOICES, default='BRONZE')
    criteria_type = models.CharField(max_length=20, choices=CRITERIA_TYPE_CHOICES)
    criteria_value = models.IntegerField(help_text='The value to reach (e.g., 100 for 100 points)')
    points_reward = models.IntegerField(default=0, help_text='Bonus points awarded when unlocked')

    # Display settings
    is_active = models.BooleanField(default=True)
    is_secret = models.BooleanField(default=False, help_text='Hide achievement until unlocked')
    display_order = models.IntegerField(default=0, help_text='Display order in lists')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['display_order', 'tier', 'criteria_value']
        verbose_name = 'Achievement'
        verbose_name_plural = 'Achievements'

    def __str__(self):
        return f"{self.name} ({self.tier})"

    def get_progress_for_user(self, user):
        """
        Calculate user's progress towards this achievement
        Returns a tuple (current_value, target_value, percentage)
        """
        from events.models import EventAttendance
        from rewards.models import Redemption

        target = self.criteria_value
        current = 0

        if self.criteria_type == 'POINTS':
            current = user.points_balance
        elif self.criteria_type == 'EVENTS':
            current = EventAttendance.objects.filter(
                citizen=user,
                is_verified=True
            ).count()
        elif self.criteria_type == 'REDEMPTIONS':
            current = Redemption.objects.filter(
                citizen=user,
                status='APPROVED'
            ).count()
        elif self.criteria_type == 'STREAK':
            # Calculate current streak
            current = self._calculate_streak(user)

        percentage = min(100, int((current / target) * 100)) if target > 0 else 0

        return (current, target, percentage)

    def _calculate_streak(self, user):
        """Calculate user's current event attendance streak"""
        from events.models import EventAttendance

        attendances = EventAttendance.objects.filter(
            citizen=user,
            is_verified=True
        ).select_related('event').order_by('-scanned_at')

        if not attendances.exists():
            return 0

        streak = 0
        last_date = None

        for attendance in attendances:
            event_date = attendance.scanned_at.date()

            if last_date is None:
                streak = 1
                last_date = event_date
            else:
                # Check if events are consecutive (within 7 days)
                days_diff = (last_date - event_date).days
                if 1 <= days_diff <= 7:
                    streak += 1
                    last_date = event_date
                else:
                    break

        return streak


class UserAchievement(models.Model):
    """
    Tracks achievements unlocked by users
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='achievements'
    )
    achievement = models.ForeignKey(
        Achievement,
        on_delete=models.CASCADE,
        related_name='user_achievements'
    )
    unlocked_at = models.DateTimeField(default=timezone.now)
    notified = models.BooleanField(default=False, help_text='Whether user has been notified')

    class Meta:
        unique_together = ('user', 'achievement')
        ordering = ['-unlocked_at']
        verbose_name = 'User Achievement'
        verbose_name_plural = 'User Achievements'

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.achievement.name}"


class UserStreak(models.Model):
    """
    Tracks user's current and longest streaks for event attendance
    """
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='streak'
    )
    current_streak = models.IntegerField(default=0)
    longest_streak = models.IntegerField(default=0)
    last_event_date = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'User Streak'
        verbose_name_plural = 'User Streaks'

    def __str__(self):
        return f"{self.user.get_full_name()} - Streak: {self.current_streak}"

    def update_streak(self, event_date):
        """
        Update streak when user attends an event
        """
        if self.last_event_date is None:
            # First event
            self.current_streak = 1
            self.longest_streak = 1
        else:
            days_diff = (event_date - self.last_event_date).days

            if 1 <= days_diff <= 7:
                # Consecutive event (within a week)
                self.current_streak += 1
                if self.current_streak > self.longest_streak:
                    self.longest_streak = self.current_streak
            elif days_diff > 7:
                # Streak broken
                self.current_streak = 1
            # If days_diff <= 0, same day or past event, don't update

        self.last_event_date = event_date
        self.save()

    def reset_streak(self):
        """Reset current streak (called when too much time has passed)"""
        self.current_streak = 0
        self.save()


class LeaderboardEntry(models.Model):
    """
    Cached leaderboard entries for performance
    Updated periodically or after significant events
    """
    LEADERBOARD_TYPE_CHOICES = (
        ('POINTS_ALL_TIME', 'Points - All Time'),
        ('POINTS_MONTHLY', 'Points - Monthly'),
        ('POINTS_WEEKLY', 'Points - Weekly'),
        ('EVENTS_ALL_TIME', 'Events - All Time'),
        ('EVENTS_MONTHLY', 'Events - Monthly'),
        ('EVENTS_WEEKLY', 'Events - Weekly'),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='leaderboard_entries'
    )
    leaderboard_type = models.CharField(max_length=20, choices=LEADERBOARD_TYPE_CHOICES)
    rank = models.IntegerField()
    value = models.IntegerField(help_text='Points or event count')
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['leaderboard_type', 'rank']
        unique_together = ('user', 'leaderboard_type', 'period_start')
        verbose_name = 'Leaderboard Entry'
        verbose_name_plural = 'Leaderboard Entries'
        indexes = [
            models.Index(fields=['leaderboard_type', 'rank']),
        ]

    def __str__(self):
        return f"#{self.rank} {self.user.get_full_name()} - {self.leaderboard_type}"
