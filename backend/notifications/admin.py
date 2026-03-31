from django.contrib import admin
from .models import FCMToken, Notification, NotificationPreference


@admin.register(FCMToken)
class FCMTokenAdmin(admin.ModelAdmin):
    list_display = ['user', 'device_type', 'device_name', 'is_active', 'created_at', 'last_used_at']
    list_filter = ['device_type', 'is_active', 'created_at']
    search_fields = ['user__email', 'device_name', 'token']
    readonly_fields = ['token', 'created_at', 'updated_at', 'last_used_at']
    date_hierarchy = 'created_at'

    def has_add_permission(self, request):
        # Tokens should be created via API
        return False


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = [
        'user',
        'notification_type',
        'title',
        'is_sent',
        'is_read',
        'sent_at',
        'created_at'
    ]
    list_filter = ['notification_type', 'is_sent', 'is_read', 'created_at']
    search_fields = ['user__email', 'title', 'body']
    readonly_fields = [
        'user',
        'fcm_message_id',
        'error_message',
        'sent_at',
        'read_at',
        'created_at'
    ]
    date_hierarchy = 'created_at'

    fieldsets = (
        ('Recipient', {
            'fields': ('user',)
        }),
        ('Content', {
            'fields': ('notification_type', 'title', 'body', 'data')
        }),
        ('Navigation', {
            'fields': ('screen', 'screen_params')
        }),
        ('Status', {
            'fields': ('is_sent', 'sent_at', 'is_read', 'read_at')
        }),
        ('FCM Response', {
            'fields': ('fcm_message_id', 'error_message'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )

    def has_add_permission(self, request):
        # Notifications should be created programmatically
        return False


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ['user', 'event_reminders', 'redemption_updates', 'points_awarded', 'new_items']
    search_fields = ['user__email']
    readonly_fields = ['user', 'created_at', 'updated_at']

    fieldsets = (
        ('User', {
            'fields': ('user',)
        }),
        ('Event Notifications', {
            'fields': ('event_reminders', 'event_started', 'event_updates')
        }),
        ('Redemption Notifications', {
            'fields': ('redemption_updates',)
        }),
        ('Points Notifications', {
            'fields': ('points_awarded', 'points_milestones')
        }),
        ('Rewards Notifications', {
            'fields': ('new_items', 'item_back_in_stock', 'low_stock_alerts')
        }),
        ('General', {
            'fields': ('achievements', 'general_announcements')
        }),
        ('Quiet Hours', {
            'fields': ('quiet_hours_enabled', 'quiet_hours_start', 'quiet_hours_end')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
