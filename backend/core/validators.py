"""
Comprehensive validation layer for all ViewSet inputs.
Provides reusable validators and validation mixins for data quality.
"""

from rest_framework import serializers
from django.core.exceptions import ValidationError as DjangoValidationError
from datetime import datetime, time
from decimal import Decimal


class PointsValidator:
    """Validators for points-related fields"""
    
    @staticmethod
    def validate_points_cost(value):
        """Validate points cost is positive"""
        if not isinstance(value, int):
            raise serializers.ValidationError("Points cost must be an integer")
        if value < 1:
            raise serializers.ValidationError("Points cost must be at least 1 point")
        if value > 1000000:
            raise serializers.ValidationError("Points cost cannot exceed 1,000,000")
        return value
    
    @staticmethod
    def validate_points_balance(value, context=None):
        """Validate points balance is non-negative"""
        if not isinstance(value, int):
            raise serializers.ValidationError("Points balance must be an integer")
        if value < 0:
            raise serializers.ValidationError("Points balance cannot be negative")
        return value


class QuantityValidator:
    """Validators for quantity-related fields"""
    
    @staticmethod
    def validate_quantity(value, min_qty=1, max_qty=10000):
        """Validate quantity is within acceptable range"""
        if not isinstance(value, int):
            raise serializers.ValidationError("Quantity must be an integer")
        if value < min_qty:
            raise serializers.ValidationError(f"Quantity must be at least {min_qty}")
        if value > max_qty:
            raise serializers.ValidationError(f"Quantity cannot exceed {max_qty}")
        return value
    
    @staticmethod
    def validate_non_negative(value):
        """Validate quantity is non-negative"""
        if not isinstance(value, int):
            raise serializers.ValidationError("Quantity must be an integer")
        if value < 0:
            raise serializers.ValidationError("Quantity cannot be negative")
        return value


class EventValidator:
    """Validators for event-related fields"""
    
    @staticmethod
    def validate_event_date(value):
        """Validate event date is in future"""
        from django.utils import timezone
        if isinstance(value, str):
            try:
                value = datetime.strptime(value, '%Y-%m-%d').date()
            except (ValueError, TypeError):
                raise serializers.ValidationError("Invalid date format. Use YYYY-MM-DD")
        
        today = timezone.now().date()
        if value < today:
            raise serializers.ValidationError("Event date must be in the future")
        return value
    
    @staticmethod
    def validate_event_time_range(start_time, end_time):
        """Validate event start and end times"""
        if not isinstance(start_time, time):
            raise serializers.ValidationError({
                'start_time': "Invalid time format"
            })
        if not isinstance(end_time, time):
            raise serializers.ValidationError({
                'end_time': "Invalid time format"
            })
        
        if end_time <= start_time:
            raise serializers.ValidationError({
                'end_time': "End time must be after start time"
            })
        
        # Validate reasonable event duration (max 12 hours)
        duration_seconds = (
            datetime.combine(datetime.today(), end_time) -
            datetime.combine(datetime.today(), start_time)
        ).total_seconds()
        
        if duration_seconds > 12 * 3600:
            raise serializers.ValidationError({
                'end_time': "Event duration cannot exceed 12 hours"
            })
        
        return True
    
    @staticmethod
    def validate_location(value):
        """Validate location string"""
        if not isinstance(value, str):
            raise serializers.ValidationError("Location must be a string")
        
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("Location must be at least 3 characters")
        if len(value) > 300:
            raise serializers.ValidationError("Location cannot exceed 300 characters")
        
        return value
    
    @staticmethod
    def validate_coordinates(latitude, longitude):
        """Validate GPS coordinates"""
        if latitude is not None:
            if not isinstance(latitude, (int, float, Decimal)):
                raise serializers.ValidationError({
                    'latitude': "Latitude must be a number"
                })
            if not -90 <= float(latitude) <= 90:
                raise serializers.ValidationError({
                    'latitude': "Latitude must be between -90 and 90"
                })
        
        if longitude is not None:
            if not isinstance(longitude, (int, float, Decimal)):
                raise serializers.ValidationError({
                    'longitude': "Longitude must be a number"
                })
            if not -180 <= float(longitude) <= 180:
                raise serializers.ValidationError({
                    'longitude': "Longitude must be between -180 and 180"
                })
        
        return True


class ItemValidator:
    """Validators for item/reward-related fields"""
    
    @staticmethod
    def validate_item_name(value):
        """Validate item name"""
        if not isinstance(value, str):
            raise serializers.ValidationError("Item name must be a string")
        
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("Item name must be at least 3 characters")
        if len(value) > 200:
            raise serializers.ValidationError("Item name cannot exceed 200 characters")
        
        return value
    
    @staticmethod
    def validate_item_description(value):
        """Validate item description"""
        if not isinstance(value, str):
            raise serializers.ValidationError("Description must be a string")
        
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Description must be at least 10 characters")
        if len(value) > 2000:
            raise serializers.ValidationError("Description cannot exceed 2000 characters")
        
        return value
    
    @staticmethod
    def validate_category(value):
        """Validate item category"""
        if not isinstance(value, str):
            raise serializers.ValidationError("Category must be a string")
        
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("Category must be at least 2 characters")
        if len(value) > 50:
            raise serializers.ValidationError("Category cannot exceed 50 characters")
        
        return value


class UserValidator:
    """Validators for user-related fields"""
    
    @staticmethod
    def validate_name(value, field_name="Name"):
        """Validate user name fields"""
        if not isinstance(value, str):
            raise serializers.ValidationError(f"{field_name} must be a string")
        
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError(f"{field_name} must be at least 2 characters")
        if len(value) > 100:
            raise serializers.ValidationError(f"{field_name} cannot exceed 100 characters")
        
        # Check for valid characters (letters, spaces, hyphens)
        if not all(c.isalpha() or c.isspace() or c == '-' for c in value):
            raise serializers.ValidationError(f"{field_name} can only contain letters, spaces, and hyphens")
        
        return value
    
    @staticmethod
    def validate_email(value):
        """Validate email format"""
        if not isinstance(value, str):
            raise serializers.ValidationError("Email must be a string")
        
        value = value.strip().lower()
        
        # Basic email validation
        if '@' not in value or '.' not in value.split('@')[-1]:
            raise serializers.ValidationError("Invalid email format")
        
        if len(value) > 254:
            raise serializers.ValidationError("Email cannot exceed 254 characters")
        
        return value
    
    @staticmethod
    def validate_phone_number(value):
        """Validate phone number format"""
        if not isinstance(value, str):
            raise serializers.ValidationError("Phone number must be a string")
        
        value = value.strip()
        
        # Remove common formatting characters
        cleaned = ''.join(c for c in value if c.isdigit() or c in '+-() ')
        
        if len(cleaned) < 7:
            raise serializers.ValidationError("Phone number must have at least 7 digits")
        if len(cleaned) > 20:
            raise serializers.ValidationError("Phone number cannot exceed 20 digits")
        
        return value
    
    @staticmethod
    def validate_age(value):
        """Validate user age"""
        if value is not None:
            if not isinstance(value, int):
                raise serializers.ValidationError("Age must be an integer")
            if value < 1:
                raise serializers.ValidationError("Age must be at least 1")
            if value > 150:
                raise serializers.ValidationError("Age cannot exceed 150")
        
        return value


class NotificationValidator:
    """Validators for notification-related fields"""
    
    @staticmethod
    def validate_fcm_token(value):
        """Validate FCM token format"""
        if not isinstance(value, str):
            raise serializers.ValidationError("FCM token must be a string")
        
        value = value.strip()
        if len(value) < 50:
            raise serializers.ValidationError("Invalid FCM token format (too short)")
        if len(value) > 500:
            raise serializers.ValidationError("Invalid FCM token format (too long)")
        
        return value
    
    @staticmethod
    def validate_device_type(value):
        """Validate device type"""
        valid_types = ['ios', 'android', 'web']
        if value not in valid_types:
            raise serializers.ValidationError(
                f"Device type must be one of: {', '.join(valid_types)}"
            )
        return value
    
    @staticmethod
    def validate_notification_title(value):
        """Validate notification title"""
        if not isinstance(value, str):
            raise serializers.ValidationError("Title must be a string")
        
        value = value.strip()
        if len(value) < 5:
            raise serializers.ValidationError("Title must be at least 5 characters")
        if len(value) > 100:
            raise serializers.ValidationError("Title cannot exceed 100 characters")
        
        return value
    
    @staticmethod
    def validate_notification_body(value):
        """Validate notification body"""
        if not isinstance(value, str):
            raise serializers.ValidationError("Body must be a string")
        
        value = value.strip()
        if len(value) < 5:
            raise serializers.ValidationError("Body must be at least 5 characters")
        if len(value) > 500:
            raise serializers.ValidationError("Body cannot exceed 500 characters")
        
        return value


class ValidationMixin:
    """
    Mixin to provide common validation error responses across ViewSets.
    Include this in your ViewSet to get standardized error handling.
    """
    
    def handle_validation_error(self, serializer):
        """
        Extract validation errors and return formatted response.
        """
        errors = {}
        for field, messages in serializer.errors.items():
            if isinstance(messages, list):
                errors[field] = [str(m) for m in messages]
            else:
                errors[field] = str(messages)
        return errors
    
    def validate_and_save(self, serializer, context=None):
        """
        Validate serializer and return saved instance or error dict.
        """
        if serializer.is_valid():
            return {'success': True, 'data': serializer.save()}
        else:
            return {
                'success': False,
                'errors': self.handle_validation_error(serializer)
            }


class DataIntegrityValidator:
    """Validators for ensuring data integrity across operations"""
    
    @staticmethod
    def validate_redemption_availability(item, quantity, citizen=None):
        """Validate item is available for redemption"""
        errors = {}
        
        if not item.is_active:
            errors['item'] = "This item is not available for redemption"
        
        if item.quantity_available < quantity:
            errors['quantity'] = f"Only {item.quantity_available} units available. Requested: {quantity}"
        
        if citizen and citizen.points_balance < (item.points_cost * quantity):
            required_points = item.points_cost * quantity
            errors['points'] = (
                f"Insufficient points. "
                f"Required: {required_points}, "
                f"Available: {citizen.points_balance}"
            )
        
        return errors if errors else None
    
    @staticmethod
    def validate_event_attendance(event, citizen):
        """Validate event and citizen are valid for attendance"""
        errors = {}
        
        if not event.is_active:
            errors['event'] = "This event is not active"
        
        if not citizen.is_verified:
            errors['citizen'] = "Only verified citizens can attend events"
        
        # Check if already attended
        if event.attendances.filter(citizen=citizen).exists():
            errors['attendance'] = "You have already scanned this event"
        
        return errors if errors else None
    
    @staticmethod
    def validate_verification_update(user, new_status):
        """Validate user verification status transition"""
        errors = {}
        
        if new_status not in ['VERIFIED', 'REJECTED']:
            errors['status'] = "Invalid verification status"
        
        if user.verification_status == 'VERIFIED' and new_status == 'VERIFIED':
            errors['status'] = "User is already verified"
        
        return errors if errors else None
