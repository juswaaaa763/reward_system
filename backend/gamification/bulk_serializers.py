"""
Serializers for bulk operations API
"""
from rest_framework import serializers
from gamification.bulk_models import BulkOperation, BulkOperationLog


class BulkOperationLogSerializer(serializers.ModelSerializer):
    """Serializer for individual operation logs"""
    
    class Meta:
        model = BulkOperationLog
        fields = [
            'id',
            'item_id',
            'item_identifier',
            'result',
            'message',
            'details',
            'processed_at',
        ]
        read_only_fields = fields


class BulkOperationSerializer(serializers.ModelSerializer):
    """Serializer for bulk operations"""
    submitted_by_email = serializers.CharField(source='submitted_by.email', read_only=True)
    duration_seconds = serializers.SerializerMethodField()
    success_rate = serializers.SerializerMethodField()
    
    class Meta:
        model = BulkOperation
        fields = [
            'id',
            'operation_type',
            'status',
            'submitted_by',
            'submitted_by_email',
            'total_items',
            'processed_items',
            'successful_items',
            'failed_items',
            'progress_percentage',
            'parameters',
            'result_summary',
            'error_log',
            'created_at',
            'started_at',
            'completed_at',
            'duration_seconds',
            'success_rate',
            'estimated_completion_time',
        ]
        read_only_fields = [
            'id',
            'status',
            'processed_items',
            'successful_items',
            'failed_items',
            'progress_percentage',
            'result_summary',
            'error_log',
            'created_at',
            'started_at',
            'completed_at',
            'duration_seconds',
            'success_rate',
            'estimated_completion_time',
        ]
    
    def get_duration_seconds(self, obj):
        return obj.duration_seconds
    
    def get_success_rate(self, obj):
        return round(obj.success_rate, 2)


class BulkOperationCreateSerializer(serializers.Serializer):
    """Serializer for creating bulk operations"""
    operation_type = serializers.ChoiceField(
        choices=[
            ('VERIFY_USERS', 'Verify Users'),
            ('REJECT_USERS', 'Reject Users'),
            ('APPROVE_ATTENDANCE', 'Approve Event Attendance'),
            ('REJECT_ATTENDANCE', 'Reject Event Attendance'),
            ('APPROVE_REDEMPTIONS', 'Approve Redemptions'),
            ('BULK_APPROVE_REDEMPTIONS', 'Bulk Approve Redemptions'),
            ('REJECT_REDEMPTIONS', 'Reject Redemptions'),
            ('CHECK_ACHIEVEMENTS', 'Check and Unlock Achievements'),
            ('AWARD_POINTS', 'Award Points to Users'),
            ('IMPORT_USERS', 'Import Users'),
        ]
    )
    user_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text="List of user IDs (for user operations)"
    )
    attendance_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text="List of attendance IDs (for attendance operations)"
    )
    redemption_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text="List of redemption IDs (for redemption operations)"
    )
    points = serializers.IntegerField(
        required=False,
        help_text="Points to award (for award_points operation)"
    )
    reason = serializers.CharField(
        required=False,
        max_length=255,
        help_text="Reason for operation"
    )
    notes = serializers.CharField(
        required=False,
        max_length=500,
        help_text="Notes or comments"
    )
    action = serializers.CharField(
        required=False,
        max_length=50,
        help_text="Action for redemption operations (approve, reject, claim)"
    )
    file = serializers.FileField(
        required=False,
        help_text="CSV file for import operations"
    )


class BulkOperationDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer with logs"""
    submitted_by_email = serializers.CharField(source='submitted_by.email', read_only=True)
    item_logs = BulkOperationLogSerializer(many=True, read_only=True)
    duration_seconds = serializers.SerializerMethodField()
    success_rate = serializers.SerializerMethodField()
    
    class Meta:
        model = BulkOperation
        fields = [
            'id',
            'operation_type',
            'status',
            'submitted_by',
            'submitted_by_email',
            'total_items',
            'processed_items',
            'successful_items',
            'failed_items',
            'progress_percentage',
            'parameters',
            'result_summary',
            'error_log',
            'created_at',
            'started_at',
            'completed_at',
            'duration_seconds',
            'success_rate',
            'estimated_completion_time',
            'item_logs',
        ]
        read_only_fields = fields
    
    def get_duration_seconds(self, obj):
        return obj.duration_seconds
    
    def get_success_rate(self, obj):
        return round(obj.success_rate, 2)


class BulkOperationReportSerializer(serializers.Serializer):
    """Serializer for bulk operation reports"""
    operation_id = serializers.IntegerField()
    operation_type = serializers.CharField()
    status = serializers.CharField()
    submitted_by = serializers.CharField()
    created_at = serializers.CharField()
    started_at = serializers.CharField(allow_null=True)
    completed_at = serializers.CharField(allow_null=True)
    duration_seconds = serializers.IntegerField(allow_null=True)
    metrics = serializers.DictField()
    summary = serializers.DictField()
    errors = serializers.CharField()
    item_logs = serializers.ListField(child=serializers.DictField())
