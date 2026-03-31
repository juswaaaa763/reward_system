from django.db import models
from accounts.models import User


class NotificationType(models.TextChoices):
    EVENT_REMINDER = 'EVENT_REMINDER', 'Event Reminder'
    EVENT_STARTED = 'EVENT_STARTED', 'Event Started'
    REDEMPTION_APPROVED = 'REDEMPTION_APPROVED', 'Redemption Approved'
    REDEMPTION_REJECTED = 'REDEMPTION_REJECTED', 'Redemption Rejected'
    REDEMPTION_CLAIMED = 'REDEMPTION_CLAIMED', 'Redemption Claimed'
    POINTS_AWARDED = 'POINTS_AWARDED', 'Points Awarded'
    NEW_ITEM = 'NEW_ITEM', 'New Item Available'
    ITEM_BACK_IN_STOCK = 'ITEM_BACK_IN_STOCK', 'Item Back in Stock'
    LOW_STOCK_ALERT = 'LOW_STOCK_ALERT', 'Low Stock Alert'
    ACHIEVEMENT_UNLOCKED = 'ACHIEVEMENT_UNLOCKED', 'Achievement Unlocked'
    GENERAL = 'GENERAL', 'General Notification'


class FCMToken(models.Model):
    """
    Store FCM tokens for push notifications
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='fcm_tokens'
    )
    token = models.TextField(unique=True)
    device_type = models.CharField(
        max_length=10,
        choices=[('android', 'Android'), ('ios', 'iOS'), ('web', 'Web')],
        default='android'
    )
    device_name = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_used_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['user', 'is_active']),
            models.Index(fields=['token']),
        ]

    def __str__(self):
        return f"{self.user.email} - {self.device_type}"


class Notification(models.Model):
    """
    Track all notifications sent
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        default=NotificationType.GENERAL
    )
    title = models.CharField(max_length=100)
    body = models.TextField()
    data = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional data payload for notification"
    )

    # Navigation data
    screen = models.CharField(
        max_length=50,
        blank=True,
        help_text="Screen to navigate to when tapped"
    )
    screen_params = models.JSONField(
        default=dict,
        blank=True,
        help_text="Parameters for navigation"
    )

    # Delivery tracking
    is_sent = models.BooleanField(default=False)
    sent_at = models.DateTimeField(null=True, blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    # FCM response
    fcm_message_id = models.CharField(max_length=255, blank=True)
    error_message = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'is_read']),
            models.Index(fields=['notification_type', 'created_at']),
        ]

    def __str__(self):
        return f"{self.user.email} - {self.title}"

    def mark_as_read(self):
        """Mark notification as read"""
        from django.utils import timezone
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save()


class NotificationPreference(models.Model):
    """
    User notification preferences
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='notification_preferences'
    )

    # Event notifications
    event_reminders = models.BooleanField(default=True)
    event_started = models.BooleanField(default=True)
    event_updates = models.BooleanField(default=True)

    # Redemption notifications
    redemption_updates = models.BooleanField(default=True)

    # Points notifications
    points_awarded = models.BooleanField(default=True)
    points_milestones = models.BooleanField(default=True)

    # Rewards notifications
    new_items = models.BooleanField(default=True)
    item_back_in_stock = models.BooleanField(default=False)
    low_stock_alerts = models.BooleanField(default=False)

    # General
    achievements = models.BooleanField(default=True)
    general_announcements = models.BooleanField(default=True)

    # Timing
    quiet_hours_enabled = models.BooleanField(default=False)
    quiet_hours_start = models.TimeField(null=True, blank=True)
    quiet_hours_end = models.TimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Preferences for {self.user.email}"

    def can_send_notification(self, notification_type):
        """
        Check if user wants to receive this type of notification
        """
        from django.utils import timezone

        # Check quiet hours
        if self.quiet_hours_enabled and self.quiet_hours_start and self.quiet_hours_end:
            now = timezone.localtime().time()
            if self.quiet_hours_start <= now <= self.quiet_hours_end:
                return False

        # Check notification type preferences
        type_mapping = {
            NotificationType.EVENT_REMINDER: self.event_reminders,
            NotificationType.EVENT_STARTED: self.event_started,
            NotificationType.REDEMPTION_APPROVED: self.redemption_updates,
            NotificationType.REDEMPTION_REJECTED: self.redemption_updates,
            NotificationType.REDEMPTION_CLAIMED: self.redemption_updates,
            NotificationType.POINTS_AWARDED: self.points_awarded,
            NotificationType.NEW_ITEM: self.new_items,
            NotificationType.ITEM_BACK_IN_STOCK: self.item_back_in_stock,
            NotificationType.LOW_STOCK_ALERT: self.low_stock_alerts,
            NotificationType.ACHIEVEMENT_UNLOCKED: self.achievements,
            NotificationType.GENERAL: self.general_announcements,
        }

        return type_mapping.get(notification_type, True)
