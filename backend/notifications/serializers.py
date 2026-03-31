from rest_framework import serializers
from .models import FCMToken, Notification, NotificationPreference


class FCMTokenSerializer(serializers.ModelSerializer):
    """
    Serializer for FCM Token registration
    """
    class Meta:
        model = FCMToken
        fields = ['id', 'token', 'device_type', 'device_name', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def create(self, validated_data):
        """
        Create or update FCM token for the user
        """
        user = self.context['request'].user
        token = validated_data['token']

        # Check if token already exists
        existing_token = FCMToken.objects.filter(token=token).first()

        if existing_token:
            # Update existing token
            for key, value in validated_data.items():
                setattr(existing_token, key, value)
            existing_token.user = user
            existing_token.is_active = True
            existing_token.save()
            return existing_token

        # Create new token
        return FCMToken.objects.create(user=user, **validated_data)


class NotificationSerializer(serializers.ModelSerializer):
    """
    Serializer for Notification model
    """
    class Meta:
        model = Notification
        fields = [
            'id',
            'notification_type',
            'title',
            'body',
            'data',
            'screen',
            'screen_params',
            'is_sent',
            'sent_at',
            'is_read',
            'read_at',
            'created_at'
        ]
        read_only_fields = ['id', 'is_sent', 'sent_at', 'created_at']


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    """
    Serializer for Notification Preferences
    """
    class Meta:
        model = NotificationPreference
        fields = [
            'event_reminders',
            'event_started',
            'event_updates',
            'redemption_updates',
            'points_awarded',
            'points_milestones',
            'new_items',
            'item_back_in_stock',
            'low_stock_alerts',
            'achievements',
            'general_announcements',
            'quiet_hours_enabled',
            'quiet_hours_start',
            'quiet_hours_end',
            'updated_at'
        ]
        read_only_fields = ['updated_at']


class SendNotificationSerializer(serializers.Serializer):
    """
    Serializer for sending custom notifications (Admin only)
    """
    user_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text="List of user IDs to send to. If empty, sends to all users."
    )
    role = serializers.ChoiceField(
        choices=[('CITIZEN', 'Citizens'), ('STAFF', 'Staff'), ('ADMIN', 'Admins')],
        required=False,
        help_text="Send to all users of this role"
    )
    title = serializers.CharField(max_length=100)
    body = serializers.CharField()
    screen = serializers.CharField(required=False, allow_blank=True)
    screen_params = serializers.JSONField(required=False)
    data = serializers.JSONField(required=False)

    def validate(self, data):
        """
        Ensure either user_ids or role is provided
        """
        if not data.get('user_ids') and not data.get('role'):
            raise serializers.ValidationError(
                "Either 'user_ids' or 'role' must be provided"
            )
        return data
