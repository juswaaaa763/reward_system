from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from . import models
from .models import User
from django.utils import timezone
class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    password2 = serializers.CharField(write_only=True, required=True)
    
    class Meta:
        model = User
        fields = (
            'id', 'email', 'password', 'password2',
            'first_name', 'middle_name', 'last_name',
            'age', 'birthdate', 'address', 'phone_number',
            'barangay', 'purok', 'voter_id', 'national_id', 'id_type',
            'profile_picture'
        )
        extra_kwargs = {
            'first_name': {'required': True},
            'last_name': {'required': True},
        }
    
    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        return attrs
    
    def create(self, validated_data):
        validated_data.pop('password2')
        password = validated_data.pop('password')
        
        user = User.objects.create(
            **validated_data,
            role='CITIZEN',
            is_verified=False,
            verification_status='PENDING'
        )
        user.set_password(password)
        user.save()
        
        return user

class UserProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    profile_picture_url = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = (
            'id', 'email', 'role', 'full_name',
            'first_name', 'middle_name', 'last_name',
            'age', 'birthdate', 'address', 'phone_number',
            'barangay', 'purok', 'voter_id', 'national_id', 'id_type',
            'profile_picture', 'profile_picture_url',
            'points_balance', 'is_verified', 'verification_status',
            'is_duplicate_flagged', 'duplicate_flagged_reason',
            'is_active', 'date_joined'
        )
        read_only_fields = ('id', 'email', 'points_balance', 'date_joined', 'is_duplicate_flagged', 'duplicate_flagged_reason', 'is_active', 'is_verified', 'verification_status', 'role')
    
    def get_full_name(self, obj):
        return obj.get_full_name()
    
    def get_profile_picture_url(self, obj):
        if obj.profile_picture:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.profile_picture.url)
        return None

class UserListSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    profile_picture_url = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = (
            'id', 'email', 'role', 'full_name',
            'first_name', 'last_name', 'phone_number',
            'barangay', 'purok', 'voter_id', 'national_id', 'id_type',
            'profile_picture_url',
            'points_balance', 'is_verified', 'verification_status',
            'is_duplicate_flagged', 'is_active',
            'date_joined'
        )
    
    def get_full_name(self, obj):
        return obj.get_full_name()
    
    def get_profile_picture_url(self, obj):
        if obj.profile_picture:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.profile_picture.url)
        return None

class UserVerificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'verification_status', 'verification_notes')
    
    def validate_verification_status(self, value):
        if value not in ['VERIFIED', 'REJECTED']:
            raise serializers.ValidationError("Status must be either VERIFIED or REJECTED")
        return value
    
    def update(self, instance, validated_data):
        instance.verification_status = validated_data.get('verification_status', instance.verification_status)
        instance.verification_notes = validated_data.get('verification_notes', instance.verification_notes)
        
        if instance.verification_status == 'VERIFIED':
            instance.is_verified = True
        else:
            instance.is_verified = False
        
        instance.verified_by = self.context['request'].user
        instance.verified_at = timezone.now()
        
        instance.save()
        return instance

class StaffCreationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    
    class Meta:
        model = User
        fields = (
            'email', 'password', 'first_name', 'middle_name', 
            'last_name', 'phone_number'
        )
    
    def create(self, validated_data):
        password = validated_data.pop('password')
        
        user = User.objects.create(
            **validated_data,
            role='STAFF',
            is_verified=True,
            verification_status='VERIFIED',
            is_staff=True
        )
        user.set_password(password)
        user.save()

        return user

# Barangay and Address Serializers
class BarangaySerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Barangay
        fields = ('id', 'name', 'code', 'is_active')
        read_only_fields = ('id',)


class AddressSerializer(serializers.ModelSerializer):
    barangay_name = serializers.CharField(source='barangay.name', read_only=True)
    
    class Meta:
        model = models.Address
        fields = ('id', 'barangay', 'barangay_name', 'purok', 'street', 'description', 'is_active', 'created_at')
        read_only_fields = ('id', 'created_at')


class AddressListSerializer(serializers.ModelSerializer):
    full_address = serializers.SerializerMethodField()
    barangay_name = serializers.CharField(source='barangay.name', read_only=True)
    
    class Meta:
        model = models.Address
        fields = ('id', 'barangay', 'barangay_name', 'full_address', 'purok', 'is_active')
        read_only_fields = ('id',)
    
    def get_full_address(self, obj):
        return f"{obj.barangay.name} - {obj.purok}"


# ============================================================================
# STAFF MANAGEMENT SERIALIZERS
# ============================================================================

class StaffProfileSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source='user.email', read_only=True)
    user_full_name = serializers.SerializerMethodField()
    barangay_name = serializers.CharField(source='assigned_barangay.name', read_only=True)
    
    class Meta:
        model = models.StaffProfile
        fields = (
            'id', 'user', 'user_email', 'user_full_name', 'assigned_barangay',
            'barangay_name', 'specialization', 'is_on_duty', 'total_verifications',
            'total_attendances', 'total_points_awarded', 'created_at', 'updated_at'
        )
        read_only_fields = ('id', 'total_verifications', 'total_attendances', 'total_points_awarded', 'created_at', 'updated_at')
    
    def get_user_full_name(self, obj):
        return obj.user.get_full_name()


class ShiftSerializer(serializers.ModelSerializer):
    staff_name = serializers.CharField(source='staff.get_full_name', read_only=True)
    barangay_name = serializers.CharField(source='barangay.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    class Meta:
        model = models.Shift
        fields = (
            'id', 'staff', 'staff_name', 'barangay', 'barangay_name', 'start_time',
            'end_time', 'status', 'notes', 'created_by', 'created_by_name',
            'created_at', 'updated_at'
        )
        read_only_fields = ('id', 'created_at', 'updated_at')


class StaffPerformanceSerializer(serializers.ModelSerializer):
    staff_name = serializers.CharField(source='staff.get_full_name', read_only=True)
    
    class Meta:
        model = models.StaffPerformance
        fields = (
            'id', 'staff', 'staff_name', 'date', 'verifications_completed',
            'attendances_processed', 'points_awarded', 'issues_resolved',
            'citizen_feedback_score', 'notes', 'created_at'
        )
        read_only_fields = ('id', 'created_at')


class BulkOperationSerializer(serializers.ModelSerializer):
    performed_by_name = serializers.CharField(source='performed_by.get_full_name', read_only=True)
    completion_percentage = serializers.SerializerMethodField()
    
    class Meta:
        model = models.BulkOperation
        fields = (
            'id', 'operation_type', 'status', 'performed_by', 'performed_by_name',
            'total_records', 'successful_records', 'failed_records', 'completion_percentage',
            'parameters', 'error_details', 'created_at', 'completed_at'
        )
        read_only_fields = ('id', 'created_at')
    
    def get_completion_percentage(self, obj):
        return obj.completion_percentage()


class ActivityLogSerializer(serializers.ModelSerializer):
    performed_by_name = serializers.CharField(source='performed_by.get_full_name', read_only=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)
    resource_type_display = serializers.CharField(source='get_resource_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = models.ActivityLog
        fields = (
            'id', 'action', 'action_display', 'resource_type', 'resource_type_display',
            'resource_id', 'performed_by', 'performed_by_name', 'ip_address', 'user_agent',
            'http_method', 'endpoint', 'status', 'status_display', 'description',
            'changes', 'error_details', 'metadata', 'created_at'
        )
        read_only_fields = ('id', 'created_at')
