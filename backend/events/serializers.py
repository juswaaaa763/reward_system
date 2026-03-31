from rest_framework import serializers
from django.utils import timezone
from .models import Event, EventAttendance
from django.db.models import Sum, Count, Avg

class EventSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()
    total_attendees = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    qr_code_url = serializers.SerializerMethodField()
    
    class Meta:
        model = Event
        fields = ('id', 'title', 'description', 'event_date', 'start_time', 'end_time', 'location', 'latitude', 'longitude', 'reward_points', 'qr_code_url', 'is_active', 'created_by', 'created_by_name', 'created_at', 'updated_at', 'total_attendees', 'status', 'event_uuid')
        read_only_fields = ('id', 'created_at', 'updated_at', 'event_uuid', 'qr_code_url')
    
    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else None
    
    def get_total_attendees(self, obj):
        return obj.total_attendees()
    
    def get_status(self, obj):
        if obj.is_past():
            return 'PAST'
        elif obj.is_ongoing():
            return 'ONGOING'
        elif obj.is_future():
            return 'UPCOMING'
        return 'UNKNOWN'
     
    def get_qr_code_url(self, obj):
        if obj.qr_code:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.qr_code.url)
        return None
    
    def validate_event_date(self, value):
        # Only validate date in the past for new events, not for updates
        if self.instance is None and value < timezone.now().date():
            raise serializers.ValidationError("Event date cannot be in the past")
        return value
    
    def validate(self, data):
        if 'start_time' in data and 'end_time' in data:
            if data['end_time'] <= data['start_time']:
                raise serializers.ValidationError({"end_time": "End time must be after start time"})
        return data
    

class EventTotalPointsSerializer(serializers.ModelSerializer):
    total_points_distributed = serializers.SerializerMethodField()
    total_participants = serializers.SerializerMethodField()
    average_points = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            'id',
            'title',
            'event_date',
            'reward_points',
            'total_participants',
            'total_points_distributed',
            'average_points',
        ]

    def get_total_participants(self, obj):
        # Count only verified attendances
        return obj.attendances.filter(is_verified=True).count()

    def get_total_points_distributed(self, obj):
        # Sum the points actually awarded (to avoid overcounting)
        return (
            obj.attendances.filter(is_verified=True)
            .aggregate(total=Sum('points_awarded'))['total']
            or 0
        )

    def get_average_points(self, obj):
        # Average points per verified participant
        return (
            obj.attendances.filter(is_verified=True)
            .aggregate(avg=Avg('points_awarded'))['avg']
            or 0
        )

class EventListSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    total_attendees = serializers.SerializerMethodField()
    
    class Meta:
        model = Event
        fields = ('id', 'title', 'event_date', 'start_time', 'end_time', 'location', 'reward_points', 'is_active', 'total_attendees', 'status')
    
    def get_status(self, obj):
        if obj.is_past():
            return 'PAST'
        elif obj.is_ongoing():
            return 'ONGOING'
        elif obj.is_future():
            return 'UPCOMING'
        return 'UNKNOWN'
    
    def get_total_attendees(self, obj):
        return obj.total_attendees()

class EventAttendanceSerializer(serializers.ModelSerializer):
    citizen_name = serializers.SerializerMethodField()
    citizen_email = serializers.SerializerMethodField()
    event_title = serializers.SerializerMethodField()
    verified_by_name = serializers.SerializerMethodField()
    
    class Meta:
        model = EventAttendance
        fields = ('id', 'citizen', 'citizen_name', 'citizen_email', 'event', 'event_title', 'scanned_at', 'scan_data', 'points_awarded', 'is_verified', 'verification_status', 'verification_notes', 'verified_by', 'verified_by_name', 'verified_at', 'created_at')
        read_only_fields = ('id', 'scanned_at', 'created_at', 'points_awarded', 'is_verified', 'verified_at')
    
    def get_citizen_name(self, obj):
        return obj.citizen.get_full_name()
    
    def get_citizen_email(self, obj):
        return obj.citizen.email
    
    def get_event_title(self, obj):
        return obj.event.title
    
    def get_verified_by_name(self, obj):
        return obj.verified_by.get_full_name() if obj.verified_by else None

class ScanSubmissionSerializer(serializers.Serializer):
    qr_data = serializers.JSONField()
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    device_info = serializers.JSONField(required=False, allow_null=True)
    
    def validate_qr_data(self, value):
        required_fields = ['event_uuid', 'event_id', 'timestamp', 'signature']
        for field in required_fields:
            if field not in value:
                raise serializers.ValidationError(f"Missing required field: {field}")
        return value

class MyAttendanceSerializer(serializers.ModelSerializer):
    event_title = serializers.SerializerMethodField()
    event_date = serializers.SerializerMethodField()
    event_location = serializers.SerializerMethodField()
    
    class Meta:
        model = EventAttendance
        fields = ('id', 'event_title', 'event_date', 'event_location', 'scanned_at', 'points_awarded', 'is_verified', 'verification_status')
    
    def get_event_title(self, obj):
        return obj.event.title
    
    def get_event_date(self, obj):
        return obj.event.event_date
    
    def get_event_location(self, obj):
        return obj.event.location