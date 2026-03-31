"""
Enhanced serializers with comprehensive validation.
These replace or extend the basic serializers with additional field validation.
"""

from rest_framework import serializers
from core.validators import (
    PointsValidator, QuantityValidator, EventValidator,
    ItemValidator, UserValidator, NotificationValidator,
    DataIntegrityValidator
)


class ValidatedItemSerializer(serializers.Serializer):
    """
    Enhanced validator for Item create/update operations
    """
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(max_length=2000)
    category = serializers.CharField(max_length=50)
    points_cost = serializers.IntegerField()
    quantity_available = serializers.IntegerField()
    terms_conditions = serializers.CharField(required=False, allow_blank=True)
    
    def validate_name(self, value):
        return ItemValidator.validate_item_name(value)
    
    def validate_description(self, value):
        return ItemValidator.validate_item_description(value)
    
    def validate_category(self, value):
        return ItemValidator.validate_category(value)
    
    def validate_points_cost(self, value):
        return PointsValidator.validate_points_cost(value)
    
    def validate_quantity_available(self, value):
        return QuantityValidator.validate_non_negative(value)


class ValidatedRedemptionSerializer(serializers.Serializer):
    """
    Enhanced validator for Redemption create operations
    """
    item_id = serializers.IntegerField()
    quantity = serializers.IntegerField(default=1)
    
    def validate_quantity(self, value):
        return QuantityValidator.validate_quantity(value, min_qty=1, max_qty=100)
    
    def validate(self, data):
        """Validate redemption data integrity"""
        # Will be checked in view with citizen context
        return data


class ValidatedEventSerializer(serializers.Serializer):
    """
    Enhanced validator for Event create/update operations
    """
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(max_length=2000)
    event_date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    location = serializers.CharField(max_length=300)
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    reward_points = serializers.IntegerField()
    
    def validate_title(self, value):
        if len(value.strip()) < 3:
            raise serializers.ValidationError("Title must be at least 3 characters")
        if len(value) > 200:
            raise serializers.ValidationError("Title cannot exceed 200 characters")
        return value
    
    def validate_description(self, value):
        if len(value.strip()) < 10:
            raise serializers.ValidationError("Description must be at least 10 characters")
        if len(value) > 2000:
            raise serializers.ValidationError("Description cannot exceed 2000 characters")
        return value
    
    def validate_event_date(self, value):
        return EventValidator.validate_event_date(value)
    
    def validate_location(self, value):
        return EventValidator.validate_location(value)
    
    def validate_reward_points(self, value):
        return PointsValidator.validate_points_cost(value)
    
    def validate(self, data):
        """Validate time range"""
        start_time = data.get('start_time')
        end_time = data.get('end_time')
        
        if start_time and end_time:
            EventValidator.validate_event_time_range(start_time, end_time)
        
        if data.get('latitude') is not None or data.get('longitude') is not None:
            EventValidator.validate_coordinates(
                data.get('latitude'),
                data.get('longitude')
            )
        
        return data


class ValidatedFCMTokenSerializer(serializers.Serializer):
    """
    Enhanced validator for FCM Token registration
    """
    token = serializers.CharField()
    device_type = serializers.CharField()
    device_name = serializers.CharField(required=False, allow_blank=True)
    
    def validate_token(self, value):
        return NotificationValidator.validate_fcm_token(value)
    
    def validate_device_type(self, value):
        return NotificationValidator.validate_device_type(value)


class ValidatedNotificationSerializer(serializers.Serializer):
    """
    Enhanced validator for Notification creation
    """
    title = serializers.CharField(max_length=100)
    body = serializers.CharField(max_length=500)
    screen = serializers.CharField(required=False, allow_blank=True)
    screen_params = serializers.JSONField(required=False)
    data = serializers.JSONField(required=False)
    
    def validate_title(self, value):
        return NotificationValidator.validate_notification_title(value)
    
    def validate_body(self, value):
        return NotificationValidator.validate_notification_body(value)


class ValidatedUserRegistrationSerializer(serializers.Serializer):
    """
    Enhanced validator for User registration
    """
    email = serializers.EmailField()
    password = serializers.CharField(min_length=8, write_only=True)
    password2 = serializers.CharField(min_length=8, write_only=True)
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)
    middle_name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    phone_number = serializers.CharField(required=False, allow_blank=True)
    age = serializers.IntegerField(required=False)
    birthdate = serializers.DateField(required=False)
    address = serializers.CharField(required=False, allow_blank=True)
    
    def validate_email(self, value):
        return UserValidator.validate_email(value)
    
    def validate_password(self, value):
        """Validate password strength"""
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters")
        
        has_upper = any(c.isupper() for c in value)
        has_lower = any(c.islower() for c in value)
        has_digit = any(c.isdigit() for c in value)
        
        if not (has_upper and has_lower and has_digit):
            raise serializers.ValidationError(
                "Password must contain uppercase, lowercase, and numeric characters"
            )
        
        return value
    
    def validate_first_name(self, value):
        return UserValidator.validate_name(value, "First name")
    
    def validate_last_name(self, value):
        return UserValidator.validate_name(value, "Last name")
    
    def validate_middle_name(self, value):
        if value:
            return UserValidator.validate_name(value, "Middle name")
        return value
    
    def validate_phone_number(self, value):
        if value:
            return NotificationValidator.validate_fcm_token(value) if len(value) > 20 else value
        return value
    
    def validate_age(self, value):
        return UserValidator.validate_age(value)
    
    def validate(self, data):
        """Validate password match"""
        if data.get('password') != data.get('password2'):
            raise serializers.ValidationError({
                'password': "Passwords do not match"
            })
        
        # Check email uniqueness
        from accounts.models import User
        if User.objects.filter(email=data.get('email')).exists():
            raise serializers.ValidationError({
                'email': "This email is already registered"
            })
        
        return data


class ValidatedVerificationSerializer(serializers.Serializer):
    """
    Enhanced validator for User verification status updates
    """
    verification_status = serializers.ChoiceField(choices=['VERIFIED', 'REJECTED'])
    verification_notes = serializers.CharField(required=False, allow_blank=True)
    
    def validate_verification_notes(self, value):
        if value and len(value) > 1000:
            raise serializers.ValidationError("Notes cannot exceed 1000 characters")
        return value


class ValidatedRedemptionProcessSerializer(serializers.Serializer):
    """
    Enhanced validator for Redemption processing (approve/reject/claim)
    """
    action = serializers.ChoiceField(choices=['approve', 'reject', 'claim'])
    notes = serializers.CharField(required=False, allow_blank=True, max_length=500)
    
    def validate_notes(self, value):
        if value and len(value) < 5:
            raise serializers.ValidationError("Notes must be at least 5 characters if provided")
        return value


class ValidatedBulkOperationSerializer(serializers.Serializer):
    """
    Enhanced validator for bulk operations
    """
    user_ids = serializers.ListField(
        child=serializers.IntegerField(),
        min_length=1,
        max_length=1000
    )
    action = serializers.ChoiceField(choices=['verify', 'award_points', 'send_notification'])
    points = serializers.IntegerField(required=False)
    title = serializers.CharField(required=False)
    body = serializers.CharField(required=False)
    
    def validate_points(self, value):
        if value is not None:
            return PointsValidator.validate_points_cost(value)
        return value
    
    def validate_title(self, value):
        if value:
            return NotificationValidator.validate_notification_title(value)
        return value
    
    def validate_body(self, value):
        if value:
            return NotificationValidator.validate_notification_body(value)
        return value
    
    def validate(self, data):
        """Validate action-specific requirements"""
        action = data.get('action')
        
        if action == 'award_points' and not data.get('points'):
            raise serializers.ValidationError({
                'points': "Points required for award_points action"
            })
        
        if action == 'send_notification':
            if not data.get('title'):
                raise serializers.ValidationError({
                    'title': "Title required for send_notification action"
                })
            if not data.get('body'):
                raise serializers.ValidationError({
                    'body': "Body required for send_notification action"
                })
        
        return data


class ValidatedScanSubmissionSerializer(serializers.Serializer):
    """
    Enhanced validator for QR Code scan submissions
    """
    qr_data = serializers.JSONField()
    latitude = serializers.DecimalField(
        max_digits=9, 
        decimal_places=6, 
        required=False, 
        allow_null=True
    )
    longitude = serializers.DecimalField(
        max_digits=9, 
        decimal_places=6, 
        required=False, 
        allow_null=True
    )
    device_info = serializers.JSONField(required=False, allow_null=True)
    
    def validate_qr_data(self, value):
        """Validate QR code data contains required fields"""
        required_fields = ['event_uuid', 'event_id', 'timestamp', 'signature']
        missing_fields = [f for f in required_fields if f not in value]
        
        if missing_fields:
            raise serializers.ValidationError(
                f"Missing required QR fields: {', '.join(missing_fields)}"
            )
        
        return value
    
    def validate(self, data):
        """Validate coordinates if provided"""
        if data.get('latitude') is not None or data.get('longitude') is not None:
            EventValidator.validate_coordinates(
                data.get('latitude'),
                data.get('longitude')
            )
        
        return data
